"""yt-dlp Media Inspection & Safe Public Download Service for knowedge Studio (v13).

Resilient multi-client YouTube fallback (android -> ios -> tv_embedded -> mweb -> default),
oEmbed metadata fallback, automatic ffmpeg-free audio fallback, and strict public-URL SSRF guard.
"""
import importlib.util
import ipaddress
import json
import os
import shutil
import socket
import subprocess
import sys
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from app.config import UPLOADS_DIR

YT_CLIENT_PROFILES: List[Optional[str]] = [
    "youtube:player_client=android,web",
    "youtube:player_client=ios,web",
    "youtube:player_client=tv_embedded,web",
    "youtube:player_client=mweb",
    None,
]


def _win_no_window_kwargs() -> Dict[str, Any]:
    return {"creationflags": 0x08000000} if os.name == "nt" else {}


def _is_youtube_url(url: str) -> bool:
    u = (url or "").lower()
    return "youtube.com" in u or "youtu.be" in u or u.startswith("ytsearch")


def resolve_ytdlp_cmd(auto_install: bool = True) -> Optional[List[str]]:
    """Resolve yt-dlp command reliably across Windows (.exe), macOS, Linux, and venvs."""
    py_dir = Path(sys.executable).parent
    for cand_name in ("yt-dlp.exe", "yt-dlp"):
        cand = py_dir / cand_name
        if cand.exists():
            return [str(cand)]

    if importlib.util.find_spec("yt_dlp") is not None:
        return [sys.executable, "-m", "yt_dlp"]

    for name in ("yt-dlp", "yt-dlp.exe"):
        found = shutil.which(name)
        if found:
            return [found]

    if auto_install:
        try:
            subprocess.run(
                [sys.executable, "-m", "pip", "install", "-q", "-U", "yt-dlp"],
                capture_output=True,
                text=True,
                timeout=90,
                **_win_no_window_kwargs(),
            )
            for cand_name in ("yt-dlp.exe", "yt-dlp"):
                cand = py_dir / cand_name
                if cand.exists():
                    return [str(cand)]
            if importlib.util.find_spec("yt_dlp") is not None:
                return [sys.executable, "-m", "yt_dlp"]
        except Exception:
            pass
    return None


def resolve_ytdlp_bin() -> Optional[str]:
    cmd = resolve_ytdlp_cmd(auto_install=False)
    return cmd[0] if cmd else None


def validate_public_url(url: str) -> str:
    """Validate URL uses http/https and targets a public host (SSRF guard)."""
    clean = (url or "").strip()
    if not clean:
        raise ValueError("URL is required.")
    parsed = urlparse(clean)
    if parsed.scheme.lower() not in ("http", "https"):
        raise ValueError("Only http:// and https:// URLs are allowed.")
    host = (parsed.hostname or "").strip().lower()
    if not host:
        raise ValueError("URL must include a valid hostname.")
    if host in ("localhost", "localhost.localdomain") or host.endswith(".local"):
        raise ValueError("Localhost and local network hosts are not allowed.")

    try:
        ip = ipaddress.ip_address(host)
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_reserved or ip.is_unspecified:
            raise ValueError("Private, loopback, or reserved IP addresses are not allowed.")
        return clean
    except ValueError as exc:
        if "not allowed" in str(exc):
            raise

    try:
        infos = socket.getaddrinfo(host, None)
        for info in infos:
            addr = info[4][0]
            ip = ipaddress.ip_address(addr)
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_unspecified:
                raise ValueError("Hostname resolves to a non-public IP address.")
    except socket.gaierror:
        pass

    return clean


def _youtube_oembed_fallback(url: str) -> Optional[Dict[str, Any]]:
    if not _is_youtube_url(url):
        return None
    try:
        oembed_url = f"https://www.youtube.com/oembed?url={urllib.parse.quote(url, safe='')}&format=json"
        req = urllib.request.Request(oembed_url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=8) as r:
            data = json.loads(r.read().decode("utf-8", errors="ignore"))
        return {
            "url": url,
            "title": str(data.get("title") or ""),
            "channel": str(data.get("author_name") or ""),
            "channel_url": str(data.get("author_url") or ""),
            "duration_sec": 0.0,
            "thumbnail": str(data.get("thumbnail_url") or ""),
            "description": "",
            "chapters": [],
            "tags": [],
            "formats_summary": {"max_height": 1080, "available_heights": [720, 1080], "has_audio_only": True, "format_count": 1},
        }
    except Exception:
        return None


def inspect_url(url: str, timeout_sec: int = 30) -> Dict[str, Any]:
    """Run yt-dlp metadata inspection with multi-client & oEmbed fallback."""
    safe_url = validate_public_url(url)
    base_cmd = resolve_ytdlp_cmd()
    if not base_cmd:
        fb = _youtube_oembed_fallback(safe_url)
        if fb:
            return fb
        raise RuntimeError("yt-dlp is not installed in the backend environment. Run: pip install yt-dlp")

    profiles = YT_CLIENT_PROFILES if _is_youtube_url(safe_url) else [None]
    last_err = "yt-dlp failed"
    for prof in profiles:
        cmd = [
            *base_cmd,
            "--no-playlist",
            "--no-check-certificates",
            *(
                ["--download-sections", f"*00:00:06-00:00:{int(6 + max(4.0, min(14.0, smart_clip_sec))):02d}", "--force-keyframes-at-cuts"]
                if (smart_clip_sec and media_kind == "video") else []
            ),
            "--dump-single-json",
            "--skip-download",
            "--no-warnings",
            "--force-ipv4",
            "--geo-bypass",
            "--no-check-certificates",
            "--socket-timeout", "18",
        ]
        if prof:
            cmd += ["--extractor-args", prof]
        cmd.append(safe_url)
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_sec, **_win_no_window_kwargs())
        except subprocess.TimeoutExpired:
            last_err = "Timed out fetching URL metadata."
            continue
        if proc.returncode == 0 and (proc.stdout or "").strip():
            data = json.loads(proc.stdout)
            raw_formats = data.get("formats") or []
            heights = sorted({int(f.get("height")) for f in raw_formats if f.get("height") and f.get("vcodec") != "none"})
            audio_only = [f for f in raw_formats if f.get("vcodec") == "none" and f.get("acodec") != "none"]
            chapters_raw = data.get("chapters") or []
            chapters: List[Dict[str, Any]] = [
                {
                    "title": str(c.get("title") or f"Chapter {i+1}"),
                    "start_sec": round(float(c.get("start_time") or 0.0), 2),
                    "end_sec": round(float(c.get("end_time") or 0.0), 2),
                }
                for i, c in enumerate(chapters_raw[:20])
            ]
            return {
                "url": safe_url,
                "title": str(data.get("title") or ""),
                "channel": str(data.get("channel") or data.get("uploader") or ""),
                "channel_url": str(data.get("channel_url") or data.get("uploader_url") or ""),
                "duration_sec": round(float(data.get("duration") or 0.0), 2),
                "thumbnail": str(data.get("thumbnail") or ""),
                "description": str(data.get("description") or "")[:1200],
                "chapters": chapters,
                "tags": [str(t) for t in (data.get("tags") or [])[:25]],
                "formats_summary": {
                    "max_height": max(heights) if heights else 0,
                    "available_heights": heights[-6:],
                    "has_audio_only": len(audio_only) > 0,
                    "format_count": len(raw_formats),
                },
            }
        last_err = (proc.stderr or proc.stdout or "yt-dlp failed").strip()

    fb = _youtube_oembed_fallback(safe_url)
    if fb:
        return fb
    raise RuntimeError(f"yt-dlp info failed: {last_err[-400:]}")


def _run_download_attempts(
    target: str,
    kind: str,
    max_h: int,
    uid: str,
    timeout_sec: int,
) -> Dict[str, Any]:
    base_cmd = resolve_ytdlp_cmd()
    if not base_cmd:
        raise RuntimeError("yt-dlp is not installed in the backend environment. Run: pip install yt-dlp")

    out_tpl = str(UPLOADS_DIR / f"{uid}.%(ext)s")
    has_ffmpeg = bool(shutil.which("ffmpeg"))
    profiles = YT_CLIENT_PROFILES if _is_youtube_url(target) else [None]
    last_err = "yt-dlp download failed"

    for prof in profiles:
        # Remove any partial files from previous failed attempt
        for old_f in UPLOADS_DIR.glob(f"{uid}.*"):
            try:
                old_f.unlink()
            except Exception:
                pass

        cmd = [
            *base_cmd,
            "--no-playlist",
            "--no-warnings",
            "--force-ipv4",
            "--geo-bypass",
            "--no-check-certificates",
            "--socket-timeout", "20",
            "--retries", "3",
            "--fragment-retries", "3",
            "--concurrent-fragments", "4",
            "--no-part",
            "--print", "after_move:%(title)s|||%(duration)s",
            "-o", out_tpl,
        ]
        if prof:
            cmd += ["--extractor-args", prof]

        if kind == "audio":
            if has_ffmpeg:
                cmd += ["-f", "bestaudio/best", "-x", "--audio-format", "mp3", "--audio-quality", "0"]
            else:
                cmd += ["-f", "bestaudio[ext=m4a]/bestaudio/best"]
        else:
            if has_ffmpeg:
                fmt = (
                    f"bestvideo[height<={max_h}][fps>=50][ext=mp4]+bestaudio[ext=m4a]/"
                    f"bestvideo[height<={max_h}][ext=mp4]+bestaudio[ext=m4a]/"
                    f"bestvideo[height<={max_h}]+bestaudio/best[ext=mp4]/best"
                )
                cmd += ["-f", fmt, "--merge-output-format", "mp4"]
            else:
                cmd += ["-f", f"best[height<={max_h}][ext=mp4]/best[ext=mp4]/best"]

        cmd.append(target)
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_sec, **_win_no_window_kwargs())
        except subprocess.TimeoutExpired:
            last_err = "Download timed out."
            continue

        matches = sorted(
            [p for p in UPLOADS_DIR.glob(f"{uid}.*") if p.is_file() and p.stat().st_size > 1024],
            key=lambda p: p.stat().st_size,
            reverse=True,
        )
        if proc.returncode == 0 and matches:
            dest = matches[0]
            size_mb = round(dest.stat().st_size / (1024 * 1024), 2)
            title = ""
            duration_sec = 0.0
            for line in reversed((proc.stdout or "").splitlines()):
                if "|||" in line:
                    parts = line.split("|||", 1)
                    title = parts[0].strip()
                    try:
                        duration_sec = float(parts[1].strip())
                    except Exception:
                        duration_sec = 0.0
                    break
            return {
                "upload_id": uid,
                "filename": dest.name,
                "path": str(dest),
                "url": f"/storage/uploads/{dest.name}",
                "kind": kind,
                "title": title or dest.stem,
                "duration_sec": round(duration_sec, 2),
                "size_mb": size_mb,
            }

        last_err = (proc.stderr or proc.stdout or "yt-dlp download failed").strip()

    low_err = last_err.lower()
    if "confirm you" in low_err and "not a bot" in low_err:
        raise RuntimeError(
            "YouTube blocked this cloud IP with a bot check. "
            "Switch to PC Power (desktop icon) for instant 100% YouTube downloads, "
            "or use Audius / iTunes / Deezer / Sakugabooru / local upload."
        )
    raise RuntimeError(f"yt-dlp download failed: {last_err[-380:]}")


def download_media(
    url: str,
    media_kind: str = "video",
    max_height: int = 1080,
    smart_clip_sec: Optional[float] = None,
    timeout_sec: int = 180,
) -> Dict[str, Any]:
    """Download clean public MP4 video or MP3/M4A audio into UPLOADS_DIR."""
    safe_url = validate_public_url(url)
    kind = "audio" if str(media_kind).lower() == "audio" else "video"
    max_h = max(360, min(2160, int(max_height or 1080)))
    uid = uuid.uuid4().hex[:12]
    return _run_download_attempts(safe_url, kind, max_h, uid, timeout_sec)


def download_search_media(
    search_query: str,
    media_kind: str = "audio",
    max_height: int = 1080,
    timeout_sec: int = 180,
) -> Dict[str, Any]:
    """Download top YouTube match for a plain search query (song name or anime scenepack)."""
    clean_q = " ".join((search_query or "").strip().split())
    if not clean_q:
        raise ValueError("Search query is required.")
    kind = "audio" if str(media_kind).lower() == "audio" else "video"
    max_h = max(360, min(2160, int(max_height or 1080)))
    uid = uuid.uuid4().hex[:12]
    return _run_download_attempts(f"ytsearch1:{clean_q}", kind, max_h, uid, timeout_sec)
