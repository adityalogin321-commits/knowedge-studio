import sys
"""Major 4K Anime Clip Sources Hub & Smart Multi-Site Clip Downloader.

Supports:
  1. Direct WordPress REST / HTML extraction from animeclips.online and similar raw clip sites
  2. Direct MP4/WebM extraction from Internet Archive metadata API
  3. Direct Sakugabooru MP4/WebM downloads
  4. Public 4K 60fps downloads via yt-dlp (no cookies, strict SSRF guard)
  5. Optional FFmpeg True 4K 60fps clarity remaster (Lanczos + AMD FidelityFX CAS + BT.709)
  6. Curated 10-site 4K Twixtor / Scenepack search hub
"""
import asyncio
import re
import subprocess
import urllib.parse
import uuid
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import httpx

from app.config import FFMPEG_BIN, UPLOADS_DIR, USER_AGENT
from app.services.render_engine import probe_media
from app.services.ytdlp_service import download_media, download_search_media, validate_public_url

ProgressCB = Optional[Callable[[int, str], None]]

MAJOR_CLIP_SITES: List[Dict[str, str]] = [
    {
        "id": "animeclips_online",
        "name": "animeclips.online",
        "badge": "4K RAW",
        "desc": "Pre-cut clean anime clips across seasons, free, zero login",
        "search_tpl": "https://animeclips.online/?s={q}",
    },
    {
        "id": "sakugabooru",
        "name": "sakugabooru.com",
        "badge": "API LIVE",
        "desc": "Raw textless studio sakuga animation cuts (direct MP4/WebM)",
        "search_tpl": "https://www.sakugabooru.com/post?tags={q_tag}",
    },
    {
        "id": "animeworldtwixtor",
        "name": "animeworldtwixtor.com",
        "badge": "4K60",
        "desc": "4K 60fps Twixtor anime clips organized by series",
        "search_tpl": "https://www.animeworldtwixtor.com/?s={q}",
    },
    {
        "id": "animetwixtor",
        "name": "animetwixtor.com",
        "badge": "4K TWIXTOR",
        "desc": "4K Twixtor character & fight scenes",
        "search_tpl": "https://animetwixtor.com/?s={q}",
    },
    {
        "id": "animeclipsraw",
        "name": "animeclipsraw.fr",
        "badge": "RAW",
        "desc": "Raw textless 1080p/4K scenes & Twixtor packs",
        "search_tpl": "https://animeclipsraw.fr/?s={q}",
    },
    {
        "id": "hiitwixtor",
        "name": "hiitwixtor.com",
        "badge": "4K60",
        "desc": "4K Twixtor-enhanced anime edits & scenes",
        "search_tpl": "https://hiitwixtor.com/?s={q}",
    },
    {
        "id": "ringwitdatwixtor",
        "name": "ringwitdatwixtor.com",
        "badge": "SMOOTH",
        "desc": "Ultra-smooth Twixtor slow-motion anime scenes",
        "search_tpl": "https://ringwitdatwixtor.com/?s={q}",
    },
    {
        "id": "scenepacks",
        "name": "scenepacks.com",
        "badge": "PACKS",
        "desc": "Curated HD/4K anime movie & series scenepacks",
        "search_tpl": "https://scenepacks.com/?s={q}",
    },
    {
        "id": "youpro",
        "name": "youpro.cloud",
        "badge": "CLEAN",
        "desc": "Tagged watermark-free MP4 anime scenepacks",
        "search_tpl": "https://www.youpro.cloud/scene-packs/anime",
    },
    {
        "id": "archive_org",
        "name": "archive.org",
        "badge": "OPEN API",
        "desc": "High-bitrate open-archive animation & cinema footage",
        "search_tpl": "https://archive.org/search?query={q}+AND+mediatype%3Amovies",
    },
]


def get_major_clip_sites(query: str = "") -> List[Dict[str, str]]:
    q = urllib.parse.quote((query or "anime").strip())
    q_tag = "_".join(re.sub(r"[^a-z0-9 ]", "", (query or "anime").lower()).split()) or "anime"
    out = []
    for s in MAJOR_CLIP_SITES:
        out.append({
            "id": s["id"],
            "name": s["name"],
            "badge": s["badge"],
            "desc": s["desc"],
            "search_url": s["search_tpl"].format(q=q, q_tag=q_tag),
        })
    return out


async def search_animeclips_wp_or_html(query: str, limit: int = 8) -> List[dict]:
    """Query animeclips.online via WordPress REST API first, then polite HTML fallback."""
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36",
        "Accept": "application/json,text/html;q=0.9,*/*;q=0.8",
    }
    timeout = httpx.Timeout(8.0, connect=5.0)
    out: List[dict] = []

    # 1. WordPress REST API (cleanest JSON results!)
    wp_url = f"https://animeclips.online/wp-json/wp/v2/posts?search={urllib.parse.quote(query)}&per_page={min(12, limit)}&_embed=1"
    try:
        async with httpx.AsyncClient(headers=headers, timeout=timeout, follow_redirects=True, verify=False) as client:
            r = await client.get(wp_url)
            if r.status_code == 200:
                posts = r.json()
                if isinstance(posts, list):
                    for p in posts[:limit]:
                        title = re.sub(r"<[^>]+>", "", str((p.get("title") or {}).get("rendered") or "")).strip()
                        link = str(p.get("link") or "")
                        content_html = str((p.get("content") or {}).get("rendered") or "")
                        mp4_match = re.search(r'https?://[^\s"\'<>]+\.(?:mp4|webm)', content_html, re.I)
                        media_url = mp4_match.group(0) if mp4_match else link
                        # Featured image if embedded
                        preview = ""
                        emb = (p.get("_embedded") or {}).get("wp:featuredmedia") or []
                        if emb and isinstance(emb, list) and isinstance(emb[0], dict):
                            preview = str(emb[0].get("source_url") or "")
                        if title and media_url:
                            out.append({
                                "id": f"animeclips_wp_{p.get('id')}",
                                "source": "animeclips_online",
                                "title": title[:100],
                                "media_type": "video",
                                "url": media_url,
                                "page_url": link,
                                "preview_url": preview,
                                "width": 3840 if "4k" in title.lower() else 1920,
                                "height": 2160 if "4k" in title.lower() else 1080,
                                "score": 95 if "4k" in title.lower() else 84,
                                "tags": f"animeclips.online, {'4k, ' if '4k' in title.lower() else ''}{query.lower()}",
                            })
                    if out:
                        return out
    except Exception:
        pass

    # 2. Polite HTML fallback
    try:
        search_url = f"https://animeclips.online/?s={urllib.parse.quote(query)}"
        async with httpx.AsyncClient(headers=headers, timeout=timeout, follow_redirects=True, verify=False) as client:
            r = await client.get(search_url)
            if r.status_code != 200:
                return []
            html = r.text or ""
        matches = re.findall(r'href="(https://animeclips\.online/[^"]+)"[^>]*>([^<]{4,90})</a>', html)
        seen = set()
        for href, label in matches:
            low_h = href.lower()
            if any(skip in low_h for skip in ("/tag/", "/category/", "/author/", "/page/", "?", "#")):
                continue
            if href in seen:
                continue
            seen.add(href)
            clean_title = " ".join(label.split()).strip()
            if not clean_title:
                continue
            out.append({
                "id": f"animeclips_{abs(hash(href)) % 1000000}",
                "source": "animeclips_online",
                "title": clean_title,
                "media_type": "video",
                "url": href,
                "preview_url": "",
                "width": 3840 if "4k" in clean_title.lower() else 1920,
                "height": 2160 if "4k" in clean_title.lower() else 1080,
                "score": 88 if "4k" in clean_title.lower() else 78,
                "tags": f"animeclips.online, twixtor, {query.lower()}",
            })
            if len(out) >= limit:
                break
    except Exception:
        pass
    return out


async def _extract_direct_video_urls(page_url: str) -> List[str]:
    """Extract direct .mp4/.webm or YouTube/embed video URLs from a clip page (e.g. animeclips.online)."""
    safe_url = validate_public_url(page_url)
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36",
    }
    try:
        async with httpx.AsyncClient(headers=headers, timeout=httpx.Timeout(12.0, connect=6.0, verify=False), follow_redirects=True) as client:
            r = await client.get(safe_url)
            if r.status_code != 200:
                return []
            html = r.text or ""
    except Exception:
        return []

    found: List[str] = []
    # Direct mp4 / webm URLs
    for m in re.findall(r'https?://[^\s"\'<>\\]+\.(?:mp4|webm|mkv)(?:\?[^\s"\'<>\\]*)?', html, re.I):
        clean = m.replace("\\/", "/")
        if clean not in found:
            found.append(clean)
    # Internet Archive details page -> metadata MP4 lookup
    if "archive.org/details/" in safe_url:
        ident = safe_url.rstrip("/").split("/details/")[-1].split("?")[0]
        try:
            async with httpx.AsyncClient(headers={"User-Agent": USER_AGENT}, timeout=10.0, verify=False) as client:
                mr = await client.get(f"https://archive.org/metadata/{ident}")
                if mr.status_code == 200:
                    files = mr.json().get("files") or []
                    mp4s = [f for f in files if str(f.get("name", "")).lower().endswith((".mp4", ".mkv", ".webm"))]
                    mp4s.sort(key=lambda f: int(f.get("size") or 0), reverse=True)
                    for f in mp4s[:3]:
                        name = urllib.parse.quote(str(f["name"]))
                        found.insert(0, f"https://archive.org/download/{ident}/{name}")
        except Exception:
            pass
    # Embedded YouTube / Streamable / Vimeo links
    for m in re.findall(r'https?://(?:www\.)?(?:youtube\.com/(?:watch\?v=|embed/)|youtu\.be/|streamable\.com/|vimeo\.com/)[^\s"\'<>]+', html, re.I):
        if m not in found:
            found.append(m)
    return found[:8]


async def _download_direct_file(url: str, ext: str = ".mp4") -> Path:
    validate_public_url(url)
    uid = uuid.uuid4().hex[:12]
    dest = UPLOADS_DIR / f"{uid}{ext}"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36",
    }
    async with httpx.AsyncClient(headers=headers, timeout=httpx.Timeout(60.0, connect=8.0, verify=False), follow_redirects=True) as client:
        async with client.stream("GET", url) as resp:
            resp.raise_for_status()
            ctype = (resp.headers.get("content-type") or "").lower()
            if "text/html" in ctype:
                raise RuntimeError("Target URL returned an HTML page instead of a direct video file.")
            with dest.open("wb") as f:
                async for chunk in resp.aiter_bytes(chunk_size=524288):
                    f.write(chunk)
    if dest.stat().st_size < 16384:
        dest.unlink(missing_ok=True)
        raise RuntimeError("Downloaded video file was empty or blocked.")
    return dest


def remaster_clip_to_4k60(input_path: str, aspect: str = "16:9") -> str:
    """Remaster any clip below 4K or 60fps to crisp True 4K 60fps BT.709 using Lanczos + AMD FidelityFX CAS."""
    src = Path(input_path)
    if not src.exists():
        raise FileNotFoundError(f"Clip not found: {input_path}")

    info = probe_media(str(src))
    vs = next((s for s in info.get("streams", []) if s.get("codec_type") == "video"), {})
    cur_w = int(vs.get("width") or 0)
    cur_h = int(vs.get("height") or 0)
    fps_raw = str(vs.get("r_frame_rate") or "0/1")
    try:
        num, den = fps_raw.split("/")
        cur_fps = float(num) / max(1.0, float(den))
    except Exception:
        cur_fps = 0.0

    target_w, target_h = (2160, 3840) if aspect == "9:16" else (3840, 2160)
    if cur_w >= target_w and cur_h >= target_h and cur_fps >= 59.5:
        return str(src)

    uid = uuid.uuid4().hex[:10]
    out_path = UPLOADS_DIR / f"4k60_{uid}.mp4"
    vf = (
        f"scale={target_w}:{target_h}:flags=lanczos:force_original_aspect_ratio=increase,"
        f"crop={target_w}:{target_h},"
        f"cas=strength=0.55:planes=1,"
        f"unsharp=3:3:0.35:3:3:0.0,"
        f"fps=60,format=yuv420p"
    )
    cmd = [
        FFMPEG_BIN, "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(src),
        "-vf", vf,
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "15",
        "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
        "-c:a", "aac", "-b:a", "256k", "-ar", "48000",
        "-movflags", "+faststart",
        str(out_path),
    ]
    proc = subprocess.run(cmd, creationflags=(0x08000000 if sys.platform == 'win32' else 0), capture_output=True, text=True, timeout=300)
    if proc.returncode != 0 or not out_path.exists():
        raise RuntimeError(f"4K60 remaster failed: {proc.stderr[-300:]}")
    return str(out_path)


def smart_download_clip_sync(
    url: str,
    max_height: int = 2160,
    remaster_4k60: bool = False,
    aspect: str = "16:9",
    smart_clip_sec: Optional[float] = 6.5,
    progress_callback: ProgressCB = None,
) -> Dict[str, Any]:
    """Download a clip from direct MP4/WebM, animeclips.online page, Archive.org, Sakugabooru, or YouTube."""
    safe_url = validate_public_url(url)

    def emit(pct: int, stage: str):
        if progress_callback:
            progress_callback(pct, stage)

    emit(10, "Inspecting clip source...")
    low = safe_url.lower()
    dest_path: Optional[Path] = None
    title = ""
    source_used = "direct"

    # Case 1: Direct video file URL (Sakugabooru / CDN / MP4 / WebM)
    if any(low.split("?")[0].endswith(ext) for ext in (".mp4", ".webm", ".mkv", ".mov")):
        ext = Path(low.split("?")[0]).suffix or ".mp4"
        emit(35, f"Downloading raw {ext.upper()} clip directly...")
        dest_path = asyncio.run(_download_direct_file(safe_url, ext=ext))
        title = Path(urllib.parse.unquote(low.split("?")[0])).stem[:64]
        source_used = "sakugabooru" if "sakugabooru" in low else "direct_mp4"

    # Case 2: Page URL like animeclips.online / archive.org / WordPress Twixtor site
    elif not any(h in low for h in ("youtube.com", "youtu.be", "vimeo.com", "dailymotion.com", "streamable.com")):
        emit(25, "Scanning page for direct 4K/HD video streams...")
        candidates = asyncio.run(_extract_direct_video_urls(safe_url))
        for cand in candidates:
            c_low = cand.lower()
            try:
                if any(c_low.split("?")[0].endswith(ext) for ext in (".mp4", ".webm", ".mkv")):
                    emit(50, "Downloading extracted raw video stream...")
                    c_ext = Path(c_low.split("?")[0]).suffix or ".mp4"
                    dest_path = asyncio.run(_download_direct_file(cand, ext=c_ext))
                    title = Path(urllib.parse.unquote(c_low.split("?")[0])).stem[:64]
                    source_used = "animeclips_online" if "animeclips" in low else "page_extract"
                    break
                else:
                    emit(50, "Downloading embedded video via yt-dlp (4K60 preferred)...")
                    dl = download_media(cand, media_kind="video", max_height=max_height)
                    dest_path = Path(dl["path"])
                    title = dl.get("title") or dest_path.stem
                    source_used = "embedded_ytdlp"
                    break
            except Exception:
                continue

    # Case 3: yt-dlp fallback for YouTube & all supported major video hosts
    if dest_path is None:
        emit(42, "Downloading via yt-dlp (4K 60fps preferred)...")
        dl = download_media(safe_url, media_kind="video", max_height=max_height)
        dest_path = Path(dl["path"])
        title = dl.get("title") or dest_path.stem
        source_used = "yt-dlp"

    # Optional True 4K 60fps clarity remaster
    if remaster_4k60 and dest_path.exists():
        emit(78, "Remastering clip to True 4K 60fps (Lanczos + CAS BT.709)...")
        try:
            remastered = remaster_clip_to_4k60(str(dest_path), aspect=aspect)
            dest_path = Path(remastered)
        except Exception:
            pass

    info = probe_media(str(dest_path))
    vs = next((s for s in info.get("streams", []) if s.get("codec_type") == "video"), {})
    size_mb = round(dest_path.stat().st_size / (1024 * 1024), 2)
    emit(100, "Clip ready in Selected Bin!")

    return {
        "upload_id": dest_path.stem,
        "filename": dest_path.name,
        "path": str(dest_path),
        "url": f"/storage/uploads/{dest_path.name}",
        "kind": "video",
        "source": source_used,
        "title": title or dest_path.stem,
        "width": int(vs.get("width") or 0),
        "height": int(vs.get("height") or 0),
        "fps": str(vs.get("r_frame_rate") or ""),
        "size_mb": size_mb,
        "remastered_4k60": remaster_4k60,
    }


def auto_fetch_clips_sync(
    query: str,
    count: int = 6,
    max_height: int = 1080,
    remaster_4k60: bool = False,
    aspect: str = "16:9",
    smart_clip_sec: Optional[float] = 6.5,
    progress_callback: ProgressCB = None,
) -> List[Dict[str, Any]]:
    """Automatically search & download clean anime clips from animeclips.online, Sakugabooru, Archive.org, and YouTube."""
    clean_q = (query or "").strip()
    if not clean_q:
        raise ValueError("Enter an anime name first.")
    target_n = max(1, min(10, int(count or 6)))

    def emit(pct: int, stage: str):
        if progress_callback:
            progress_callback(pct, stage)

    emit(10, f'Searching animeclips.online & major sources for "{clean_q}"...')
    candidates: List[str] = []

    try:
        ac_items = asyncio.run(search_animeclips_wp_or_html(clean_q, limit=6))
        for item in ac_items:
            u = item.get("url") or item.get("page_url")
            if u and u not in candidates:
                candidates.append(u)
    except Exception:
        pass

    try:
        from app.services.media_proxy import search_clips_all
        res = asyncio.run(search_clips_all(clean_q, limit=10, include_visuals=False))
        for item in (res.get("clips") or []):
            if item.get("media_type") == "video" and item.get("url"):
                u = item["url"]
                if u not in candidates:
                    candidates.append(u)
    except Exception:
        pass

    downloaded: List[Dict[str, Any]] = []
    for url in candidates:
        if len(downloaded) >= target_n:
            break
        pct = 20 + int((len(downloaded) / target_n) * 60)
        emit(pct, f"Downloading clip {len(downloaded) + 1}/{target_n} from source...")
        try:
            clip = smart_download_clip_sync(
                url,
                max_height=max_height,
                remaster_4k60=remaster_4k60,
                aspect=aspect,
            )
            downloaded.append(clip)
        except Exception:
            continue

    yt_queries = [
        f"{clean_q} anime 4k twixtor scenepack",
        f"{clean_q} anime raw clips 4k",
        f"{clean_q} sakuga edit clips",
    ]
    for yq in yt_queries:
        if len(downloaded) >= target_n:
            break
        emit(72 + len(downloaded) * 6, f"Grabbing HD clip {len(downloaded) + 1}/{target_n} from YouTube...")
        try:
            dl = download_search_media(yq, media_kind="video", max_height=max_height)
            dest_path = Path(dl["path"])
            if remaster_4k60 and dest_path.exists():
                try:
                    dest_path = Path(remaster_clip_to_4k60(str(dest_path), aspect=aspect))
                except Exception:
                    pass
            info = probe_media(str(dest_path))
            downloaded.append({
                "upload_id": dest_path.stem,
                "filename": dest_path.name,
                "path": str(dest_path),
                "url": f"/storage/uploads/{dest_path.name}",
                "title": dl.get("title") or clean_q,
                "source": "youtube_auto",
                "width": int(info.get("width") or 1920),
                "height": int(info.get("height") or 1080),
                "fps": info.get("fps") or "60/1",
                "duration_sec": round(float(info.get("duration") or dl.get("duration_sec") or 0), 2),
                "size_mb": round(dest_path.stat().st_size / (1024 * 1024), 2),
                "remastered_4k60": remaster_4k60,
            })
        except Exception:
            continue

    if not downloaded:
        raise RuntimeError(f'Could not auto-download clips for "{clean_q}". Try another anime name or drop local MP4s.')

    emit(100, f"Auto-grabbed {len(downloaded)} clips ready for editing!")
    return downloaded
