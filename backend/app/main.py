"""knowedge Studio — FastAPI Media Engine Entrypoint."""
import sys
import subprocess as _std_subprocess

# Permanently suppress all black CMD window flashes on Windows for ffmpeg/ffprobe/yt-dlp/etc.
if sys.platform == "win32":
    _orig_popen = _std_subprocess.Popen
    class _SilentPopen(_orig_popen):
        def __init__(self, *args, **kwargs):
            kwargs["creationflags"] = kwargs.get("creationflags", 0) | 0x08000000
            if "startupinfo" not in kwargs or kwargs["startupinfo"] is None:
                si = _std_subprocess.STARTUPINFO()
                si.dwFlags |= _std_subprocess.STARTF_USESHOWWINDOW
                si.wShowWindow = 0
                kwargs["startupinfo"] = si
            super().__init__(*args, **kwargs)
    _std_subprocess.Popen = _SilentPopen

import asyncio
from concurrent.futures import ThreadPoolExecutor
import importlib.util
import json
import shutil
import threading
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx
from fastapi import FastAPI, File, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.config import (
    BASE_DIR,
    CACHE_DIR,
    CHANNEL_MODES,
    CHANNEL_PRESETS,
    CORS_ORIGINS,
    FFMPEG_BIN,
    PROJECTS_DIR,
    RENDERS_DIR,
    STORAGE_DIR,
    THUMBNAILS_DIR,
    UPLOADS_DIR,
    USER_AGENT,
)
from app.services.audio_engine import analyze_audio_beats, generate_ass_subtitles, sync_lyrics_pipeline
from app.services.color_grader import list_luts
from app.services.director_parser import parse_director_instructions
from app.services.media_proxy import (
    analyze_youtube_reference,
    search_clips_all,
    search_music_all,
)
from app.services.render_engine import (
    build_pro_ai_cuts,
    extract_hero_frame,
    is_real_logo_available,
    render_knowedge_video,
)
from app.services.scene_detector import extract_and_rank_scenes
from app.services.seo_engine import build_power_seo_kit
from app.services.series_service import is_skill_series_available, plan_series
from app.services.thumbnail_engine import build_nano_banana_prompts, generate_5_wallpapers
from app.services.ai_commander import plan_ai_studio_command
from app.services.topics_service import build_5line_blueprint_preview, list_top20_topics
from app.services.trends_service import list_trends
from app.services.ytdlp_service import download_media, inspect_url
from app.services.ae_presets_service import (
    list_ae_presets,
    list_learned_trends,
    save_learned_trend,
)
from app.services.smart_music_service import (
    auto_download_music_sync,
    suggest_best_songs,
)
from app.services.clip_sources_service import (
    get_major_clip_sites,
    remaster_clip_to_4k60,
    auto_fetch_clips_sync,
    smart_download_clip_sync,
)
from app.services.autonomous_learner import (
    get_autonomous_status,
    get_unique_recommendations,
    run_learning_cycle,
    start_autonomous_learner,
)
from app.services.skill_updater_service import (
    get_learned_skill_status,
    ingest_skill_upload,
)

app = FastAPI(
    title="knowedge Studio Media Engine",
    description="Native 4K UHD 60fps Anime & Cinema Editing Engine for @weknowedge",
    version="4.5.0",
)

import inspect as _inspect

_cors_kwargs: Dict[str, Any] = {
    "allow_origins": CORS_ORIGINS,
    "allow_origin_regex": r"https?://.*",
    "allow_credentials": True,
    "allow_methods": ["*"],
    "allow_headers": ["*"],
}
if "allow_private_network" in _inspect.signature(CORSMiddleware.__init__).parameters:
    _cors_kwargs["allow_private_network"] = True

app.add_middleware(CORSMiddleware, **_cors_kwargs)
app.add_middleware(GZipMiddleware, minimum_size=1024)


@app.middleware("http")
async def private_network_access_middleware(request, call_next):
    # Chrome/Edge require this header for HTTPS websites (*.pages.dev) calling http://127.0.0.1:8000
    response = await call_next(request)
    if (
        request.headers.get("access-control-request-private-network", "").lower() == "true"
        or request.headers.get("origin")
    ):
        response.headers["Access-Control-Allow-Private-Network"] = "true"
    return response

app.mount("/storage", StaticFiles(directory=str(STORAGE_DIR)), name="storage")

# In-memory job registry (thread-safe updates via lock)
RENDER_JOBS: Dict[str, Dict[str, Any]] = {}
_JOBS_LOCK = threading.Lock()
THUMB_JOBS: Dict[str, Dict[str, Any]] = {}
_THUMB_LOCK = threading.Lock()


class ReferenceRequest(BaseModel):
    url: str


class DirectorParseRequest(BaseModel):
    instructions: str = ""
    mode: str = "long_story_flow"


class SceneDetectRequest(BaseModel):
    file_path: Optional[str] = None
    upload_id: Optional[str] = None
    max_cuts: int = 24
    min_scene_sec: float = 0.45


class AudioAnalyzeRequest(BaseModel):
    file_path: Optional[str] = None
    upload_id: Optional[str] = None
    shorts_target_sec: float = 42.0


class LyricsSyncRequest(BaseModel):
    song_title: str = ""
    artist_name: str = ""
    file_path: Optional[str] = None
    upload_id: Optional[str] = None
    language: str = "auto"
    nudge_ms: int = 0
    manual_lyrics: str = ""
    duration_sec: float = 30.0


class SeoRequest(BaseModel):
    anime_title: str
    character_or_arc: str = ""
    song_title: str = ""
    artist_name: str = ""
    mood: str = "emotional"
    mode: str = "long_story_flow"
    duration_sec: float = 28.0
    audio_start_sec: float = 0.0
    drop_time_sec: Optional[float] = None
    song_lyrics: str = ""
    related_long_title: str = ""
    part_badge: Optional[str] = None


class ThumbnailRequest(BaseModel):
    anime_title: str
    song_title: str = ""
    aspect: str = "16:9"
    source_frame_path: Optional[str] = None
    video_path: Optional[str] = None
    clip_paths: List[str] = Field(default_factory=list)
    resolution: str = "4k"
    custom_hero_text: str = ""
    custom_subtitle: str = ""
    character_or_arc: str = ""
    rendered_video_url: Optional[str] = None
    remote_thumbnails: List[str] = Field(default_factory=list)
    upload_ids: List[str] = Field(default_factory=list)


class ThumbnailFromVideoRequest(BaseModel):
    anime_title: str
    song_title: str = ""
    aspect: str = "16:9"
    resolution: str = "4k"
    video_path: Optional[str] = None
    upload_id: Optional[str] = None
    frame_time_sec: Optional[float] = None
    time_sec: Optional[float] = None
    custom_hero_text: str = ""
    custom_subtitle: str = ""


class SeriesPlanRequest(BaseModel):
    series_title: str = ""
    anime_title: str = ""
    dialogue_segments: List[dict] = Field(default_factory=list)
    lyrics: List[dict] = Field(default_factory=list)
    dialogue_lines: List[str] = Field(default_factory=list)
    total_duration_sec: float = 0.0
    target_part_sec: float = 46.0
    min_part_sec: float = 30.0
    max_part_sec: float = 57.5
    breath_tail_sec: float = 0.24
    recap_overlap_sec: float = 1.8
    max_parts: Optional[int] = None
    bgm_title: str = ""


class RenderRequest(BaseModel):
    mode: str = "long_story_flow"
    clip_paths: List[str] = Field(default_factory=list)
    upload_ids: List[str] = Field(default_factory=list)
    remote_clips: List[Dict[str, Any]] = Field(default_factory=list)
    timeline_cuts: Optional[List[dict]] = None
    trend_id: Optional[str] = None
    audio_path: Optional[str] = None
    audio_upload_id: Optional[str] = None
    lyrics: Optional[List[dict]] = None
    lut: str = "natural_original"
    caption_style: str = "shinkai_comet"
    part_badge: Optional[str] = None
    target_duration_sec: float = 0.0
    audio_start_sec: float = 0.0
    quality: str = "4k"
    enable_anime4k: bool = True
    seamless_loop: bool = False
    related_video_cta: bool = False
    include_logo_outro: bool = True
    music_duck_db: int = -13
    director_instructions: str = ""
    edit_grade: Optional[Dict[str, Any]] = None
    mute_audio: bool = False
    bpm: float = 120.0
    drop_time_sec: Optional[float] = None
    strong_beats: Optional[List[float]] = None


def _image_to_ken_burns_mp4(img_path: Path, is_shorts: bool = False, duration_sec: float = 4.0) -> str:
    """Convert a downloaded key-art image into a silky 4-second 60fps BT.709 Ken Burns zoom MP4."""
    import subprocess as _sp
    w, h = (720, 1280) if is_shorts else (1280, 720)
    frames = max(60, int(round(duration_sec * 60)))
    out_path = UPLOADS_DIR / f"kb_{uuid.uuid4().hex[:10]}.mp4"
    vf = (
        f"scale={int(w * 1.15)}:{int(h * 1.15)}:force_original_aspect_ratio=increase,"
        f"crop={int(w * 1.15)}:{int(h * 1.15)},"
        f"zoompan=z='min(zoom+0.0007,1.12)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={w}x{h}:fps=60,"
        f"format=yuv420p"
    )
    cmd = [
        FFMPEG_BIN, "-y", "-hide_banner", "-loglevel", "error",
        "-loop", "1", "-i", str(img_path),
        "-vf", vf,
        "-t", f"{duration_sec:.2f}",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-threads", "0",
        "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
        str(out_path),
    ]
    _sp.run(cmd, check=True, timeout=60)
    if not out_path.exists() or out_path.stat().st_size < 1024:
        raise RuntimeError("Ken Burns MP4 conversion produced empty output")
    return str(out_path)


def _materialize_remote_clips(
    remote_clips: List[Dict[str, Any]],
    mode: str = "long_story_flow",
    progress_callback=None,
) -> Dict[str, Any]:
    """Download remote search clips (video or key-art image) into UPLOADS_DIR.
    Gracefully skips individual failures so 1 blocked URL never crashes the render.
    """
    from app.services.ytdlp_service import validate_public_url

    is_shorts = mode.startswith("shorts_")
    resolved_paths: List[str] = []
    skipped = 0
    total = len(remote_clips)

    def _fetch_one(idx_rc):
        idx, rc = idx_rc
        if not isinstance(rc, dict):
            return (idx, None)
        raw_url = str(rc.get("url") or "").strip()
        if not raw_url or not raw_url.startswith(("http://", "https://")):
            return (idx, None)
        if progress_callback:
            pct = 4 + int((idx / max(1, total)) * 12)
            progress_callback(pct, f"Fetching clip {idx + 1}/{total}...")
        media_type = str(rc.get("media_type") or "").lower()
        try:
            safe_url = validate_public_url(raw_url)
            if media_type == "image" or any(safe_url.lower().split("?")[0].endswith(ext) for ext in (".jpg", ".jpeg", ".png", ".webp")):
                ext = Path(safe_url.split("?")[0]).suffix.lower()
                if ext not in (".jpg", ".jpeg", ".png", ".webp"):
                    ext = ".jpg"
                img_dest = UPLOADS_DIR / f"remimg_{uuid.uuid4().hex[:10]}{ext}"
                with httpx.Client(headers={"User-Agent": USER_AGENT}, follow_redirects=True, timeout=20.0, verify=False) as client:
                    resp = client.get(safe_url)
                    resp.raise_for_status()
                    img_dest.write_bytes(resp.content)
                return (idx, _image_to_ken_burns_mp4(img_dest, is_shorts=is_shorts, duration_sec=4.0))
            dl = smart_download_clip_sync(safe_url, max_height=1080, remaster_4k60=False)
            p = str(dl.get("path") or "")
            return (idx, p if (p and Path(p).exists()) else None)
        except Exception:
            return (idx, None)

    workers = min(3, max(1, total))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(_fetch_one, enumerate(remote_clips)))
    for _, path_res in sorted(results, key=lambda x: x[0]):
        if path_res:
            resolved_paths.append(path_res)
        else:
            skipped += 1

    return {
        "paths": resolved_paths,
        "remote_resolved_count": len(resolved_paths),
        "skipped_remote_count": skipped,
    }


def _resolve_upload(upload_id: Optional[str], file_path: Optional[str]) -> Optional[str]:
    if file_path and Path(file_path).exists():
        return file_path
    if upload_id:
        matches = list(UPLOADS_DIR.glob(f"{upload_id}*"))
        if matches:
            return str(matches[0])
    return None


def _has_module(name: str) -> bool:
    return importlib.util.find_spec(name) is not None


def _prepare_render_kwargs(req: RenderRequest) -> Dict[str, Any]:
    clips = list(req.clip_paths)
    for uid in req.upload_ids:
        resolved = _resolve_upload(uid, None)
        if resolved:
            clips.append(resolved)

    cuts: Optional[List[dict]] = None
    if req.timeline_cuts:
        cuts = []
        for item in req.timeline_cuts:
            if not isinstance(item, dict):
                continue
            resolved_c = _resolve_upload(item.get("upload_id"), item.get("clip_path") or item.get("path"))
            if resolved_c:
                c_copy = dict(item)
                c_copy["clip_path"] = resolved_c
                cuts.append(c_copy)

    audio_path = _resolve_upload(req.audio_upload_id, req.audio_path)

    # Apply freeform director instructions overrides
    overrides = parse_director_instructions(req.director_instructions, req.mode)
    lut = overrides["lut"] or req.lut
    caption_style = overrides["caption_style"] or req.caption_style
    part_badge = overrides["part_badge"] or req.part_badge
    target_dur = overrides["target_duration_sec"] or req.target_duration_sec
    enable_a4k = overrides["enable_anime4k"] if overrides["enable_anime4k"] is not None else req.enable_anime4k
    seamless = overrides["seamless_loop"] if overrides["seamless_loop"] is not None else req.seamless_loop
    duck = overrides["music_duck_db"] if overrides["music_duck_db"] is not None else req.music_duck_db

    return {
        "mode": req.mode,
        "clip_paths": clips,
        "timeline_cuts": cuts,
        "trend_id": req.trend_id,
        "audio_path": audio_path,
        "lyrics": req.lyrics,
        "lut": lut,
        "caption_style": caption_style,
        "part_badge": part_badge,
        "target_duration_sec": target_dur,
        "audio_start_sec": req.audio_start_sec,
        "quality": req.quality,
        "enable_anime4k": enable_a4k,
        "seamless_loop": seamless,
        "include_logo_outro": req.include_logo_outro,
        "music_duck_db": duck,
        "edit_grade": req.edit_grade,
        "bpm": req.bpm,
        "drop_time_sec": req.drop_time_sec,
        "strong_beats": req.strong_beats,
        "mute_audio": req.mute_audio,
        "rules_applied": overrides["rules_applied"],
    }




class AiCommandRequest(BaseModel):
    message: str
    current_state: Dict[str, Any] = Field(default_factory=dict)


@app.post("/api/ai/command")
async def api_ai_command(req: AiCommandRequest):
    """High-intelligence AI Director Commander controlling all studio steps & YouTube link analysis."""
    return await plan_ai_studio_command(req.message, req.current_state)


@app.get("/api/health")
async def health():
    ffmpeg_ok = shutil.which(FFMPEG_BIN) is not None
    skill_dir = BASE_DIR.parent / "skill_bundle"
    trends = list_trends()
    return {
        "status": "ok",
        "brand": "knowedge",
        "version": app.version,
        "channel": "https://www.youtube.com/@weknowedge",
        "ffmpeg_available": ffmpeg_ok,
        "modes_count": len(CHANNEL_MODES),
        "luts_count": len(list_luts()),
        "trends_count": len(trends),
        "skill_bundle_loaded": is_skill_series_available() and len(trends) > 0,
        "real_logo_available": is_real_logo_available(),
        "optional_tools": {
            "yt_dlp": _has_module("yt_dlp"),
            "faster_whisper": _has_module("faster_whisper"),
            "librosa": _has_module("librosa"),
            "scenedetect": _has_module("scenedetect"),
        },
        "storage_dir": str(STORAGE_DIR),
    }


@app.on_event("startup")
async def _boot_autonomous_learner():
    start_autonomous_learner()


@app.get("/api/autonomous/status")
async def api_autonomous_status():
    return get_autonomous_status()


@app.get("/api/autonomous/recommendations")
async def api_autonomous_recommendations(count: int = Query(6, ge=1, le=12)):
    return {
        "status": get_autonomous_status(),
        "ideas": get_unique_recommendations(count=count),
    }


@app.post("/api/autonomous/learn-now")
async def api_autonomous_learn_now():
    loop = asyncio.get_running_loop()
    status = await loop.run_in_executor(None, run_learning_cycle)
    return {
        "ok": True,
        "status": status,
        "ideas": get_unique_recommendations(count=6),
    }


@app.get("/api/presets")
async def get_presets():
    return {
        "modes": list(CHANNEL_MODES.values()),
        "presets": CHANNEL_PRESETS,
        "luts": list_luts(),
    }


@app.get("/api/trends")
async def get_trends():
    trends = list_trends()
    return {"count": len(trends), "trends": trends}


@app.get("/api/trends/learned")
async def get_learned_trends():
    items = list_learned_trends()
    return {"count": len(items), "trends": items}


@app.get("/api/ae-presets")
async def get_ae_presets():
    presets = list_ae_presets()
    return {"count": len(presets), "presets": presets}


@app.get("/api/skill/status")
async def api_skill_status():
    return get_learned_skill_status()


@app.post("/api/skill/upload")
async def api_skill_upload(file: UploadFile = File(...)):
    try:
        raw = await file.read()
        if not raw:
            raise HTTPException(status_code=400, detail="Uploaded skill file is empty.")
        summary = ingest_skill_upload(raw, file.filename or "SKILL.md")
        return {"ok": True, "skill": summary}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/luts")
async def get_luts():
    return {"luts": list_luts()}


@app.get("/api/search/clips")
async def api_search_clips(q: str = Query(..., min_length=1), limit: int = Query(16, ge=1, le=30), visuals: bool = True):
    return await search_clips_all(q, limit=limit, include_visuals=visuals)


CLIP_JOBS: Dict[str, Dict[str, Any]] = {}
_CLIP_LOCK = threading.Lock()


class ClipSmartDownloadRequest(BaseModel):
    url: str
    max_height: int = 2160
    remaster_4k60: bool = False
    aspect: str = "16:9"


class ClipRemasterRequest(BaseModel):
    upload_id: Optional[str] = None
    file_path: Optional[str] = None
    aspect: str = "16:9"


@app.get("/api/clips/major-sites")
async def api_clips_major_sites(q: str = Query("")):
    sites = get_major_clip_sites(q)
    return {"count": len(sites), "query": q, "sites": sites}


class AutoFetchClipsRequest(BaseModel):
    query: str
    count: int = 6
    max_height: int = 1080
    remaster_4k60: bool = False
    aspect: str = "16:9"


@app.post("/api/clips/auto-fetch/start")
def start_auto_fetch_clips(req: AutoFetchClipsRequest):
    """Background 1-click auto-download of clips from animeclips.online, Sakugabooru, Archive.org, and YouTube."""
    if not (req.query or "").strip():
        raise HTTPException(status_code=400, detail="Enter an anime or movie name to auto-fetch clips.")
    job_id = uuid.uuid4().hex[:10]
    with _JOBS_LOCK:
        RENDER_JOBS[job_id] = {
            "job_id": job_id,
            "status": "queued",
            "progress": 4,
            "stage": "Starting automatic clip grab...",
        }

    def _run():
        def _cb(pct: int, stage: str):
            with _JOBS_LOCK:
                if job_id in RENDER_JOBS:
                    RENDER_JOBS[job_id]["status"] = "running"
                    RENDER_JOBS[job_id]["progress"] = pct
                    RENDER_JOBS[job_id]["stage"] = stage

        try:
            clips = auto_fetch_clips_sync(
                query=req.query,
                count=req.count,
                max_height=req.max_height,
                remaster_4k60=req.remaster_4k60,
                aspect=req.aspect,
                progress_callback=_cb,
            )
            with _JOBS_LOCK:
                RENDER_JOBS[job_id] = {
                    "job_id": job_id,
                    "status": "completed",
                    "progress": 100,
                    "stage": f"Auto-grabbed {len(clips)} clips!",
                    "clips": clips,
                }
        except Exception as e:
            with _JOBS_LOCK:
                RENDER_JOBS[job_id] = {
                    "job_id": job_id,
                    "status": "failed",
                    "progress": 0,
                    "stage": "Auto-grab failed",
                    "error": str(e),
                }

    threading.Thread(target=_run, daemon=True).start()
    return {"job_id": job_id, "status": "queued"}


@app.get("/api/clips/auto-fetch/{job_id}")
def poll_auto_fetch_clips(job_id: str):
    with _JOBS_LOCK:
        job = RENDER_JOBS.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Auto-fetch job not found")
    return job


@app.post("/api/clips/download-url/start")
async def api_clips_download_start(req: ClipSmartDownloadRequest):
    if not req.url.strip():
        raise HTTPException(status_code=400, detail="Clip URL is required")
    job_id = uuid.uuid4().hex[:10]
    with _CLIP_LOCK:
        CLIP_JOBS[job_id] = {
            "job_id": job_id,
            "status": "queued",
            "progress": 5,
            "stage": "Queued for clip download...",
        }

    def _run():
        def _cb(pct: int, stage: str):
            with _CLIP_LOCK:
                CLIP_JOBS[job_id].update({"status": "running", "progress": pct, "stage": stage})

        try:
            res = smart_download_clip_sync(
                url=req.url.strip(),
                max_height=req.max_height,
                remaster_4k60=req.remaster_4k60,
                aspect=req.aspect,
                progress_callback=_cb,
            )
            with _CLIP_LOCK:
                CLIP_JOBS[job_id].update({
                    "status": "completed",
                    "progress": 100,
                    "stage": "Clip ready in Selected Bin!",
                    "clip": res,
                })
        except Exception as e:
            with _CLIP_LOCK:
                CLIP_JOBS[job_id].update({
                    "status": "failed",
                    "progress": 0,
                    "stage": "Clip download failed",
                    "error": str(e),
                })

    threading.Thread(target=_run, daemon=True).start()
    return {"job_id": job_id, "status": "queued", "progress": 5, "stage": "Queued for clip download..."}


@app.get("/api/clips/download-url/{job_id}")
async def api_clips_download_status(job_id: str):
    with _CLIP_LOCK:
        job = CLIP_JOBS.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Clip download job not found")
    return job


@app.post("/api/clips/remaster-4k60")
async def api_clips_remaster_4k60(req: ClipRemasterRequest):
    src = _resolve_upload(req.upload_id, req.file_path)
    if not src:
        raise HTTPException(status_code=404, detail="Clip file not found")
    try:
        out_path = await asyncio.to_thread(remaster_clip_to_4k60, src, req.aspect)
        p = Path(out_path)
        return {
            "upload_id": p.stem,
            "filename": p.name,
            "path": str(p),
            "url": f"/storage/uploads/{p.name}",
            "size_mb": round(p.stat().st_size / (1024 * 1024), 2),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/search/music")
async def api_search_music(q: str = Query(..., min_length=1), limit: int = Query(12, ge=1, le=24)):
    return await search_music_all(q, limit=limit)


MUSIC_JOBS: Dict[str, Dict[str, Any]] = {}
_MUSIC_LOCK = threading.Lock()


class MusicAutoDownloadRequest(BaseModel):
    query_or_url: str
    shorts_target_sec: float = 30.0


@app.get("/api/music/suggest")
async def api_music_suggest(
    anime: str = Query(""),
    mood: str = Query("emotional"),
    mode: str = Query("long_story_flow"),
    language: str = Query("all"),
    q: str = Query(""),
):
    items = suggest_best_songs(anime_title=anime, mood=mood, mode=mode, language=language, custom_query=q)
    return {"count": len(items), "suggestions": items}


@app.post("/api/music/auto-download/start")
async def api_music_auto_download_start(req: MusicAutoDownloadRequest):
    if not req.query_or_url.strip():
        raise HTTPException(status_code=400, detail="Song name or URL is required")
    job_id = uuid.uuid4().hex[:10]
    with _MUSIC_LOCK:
        MUSIC_JOBS[job_id] = {
            "job_id": job_id,
            "status": "queued",
            "progress": 5,
            "stage": "Queued for auto-download...",
        }

    def _run():
        def _cb(pct: int, stage: str):
            with _MUSIC_LOCK:
                MUSIC_JOBS[job_id].update({"status": "running", "progress": pct, "stage": stage})

        try:
            res = auto_download_music_sync(
                query_or_url=req.query_or_url.strip(),
                shorts_target_sec=req.shorts_target_sec,
                progress_callback=_cb,
            )
            with _MUSIC_LOCK:
                MUSIC_JOBS[job_id].update({
                    "status": "completed",
                    "progress": 100,
                    "stage": "Track downloaded & beat-synced!",
                    **res,
                })
        except Exception as e:
            with _MUSIC_LOCK:
                MUSIC_JOBS[job_id].update({
                    "status": "failed",
                    "progress": 0,
                    "stage": "Download failed",
                    "error": str(e),
                })

    threading.Thread(target=_run, daemon=True).start()
    return {"job_id": job_id, "status": "queued", "progress": 5, "stage": "Queued for auto-download..."}


@app.get("/api/music/auto-download/{job_id}")
async def api_music_auto_download_status(job_id: str):
    with _MUSIC_LOCK:
        job = MUSIC_JOBS.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Music download job not found")
    return job


@app.get("/api/proxy/audio")
async def proxy_audio(url: str = Query(...)):
    """Proxy external audio streams and rewrite iTunes audio/x-m4p header -> audio/mp4."""
    from app.services.ytdlp_service import validate_public_url
    try:
        url = validate_public_url(url)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    async def iter_stream():
        async with httpx.AsyncClient(headers={"User-Agent": USER_AGENT}, follow_redirects=True, timeout=30.0, verify=False) as client:
            async with client.stream("GET", url) as resp:
                async for chunk in resp.aiter_bytes(chunk_size=524288):
                    yield chunk

    content_type = "audio/mp4" if (".m4a" in url or "mzstatic.com" in url) else "audio/mpeg"
    return StreamingResponse(
        iter_stream(),
        media_type=content_type,
        headers={"Accept-Ranges": "bytes", "Access-Control-Allow-Origin": "*"},
    )


@app.get("/api/proxy/video")
async def proxy_video(request: Request, url: str = Query(...)):
    """Proxy external video clips with Range support and CORS headers for live canvas preview."""
    from app.services.ytdlp_service import validate_public_url
    try:
        url = validate_public_url(url)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    req_headers = {"User-Agent": USER_AGENT}
    if "range" in request.headers:
        req_headers["Range"] = request.headers["range"]

    client = httpx.AsyncClient(headers=req_headers, follow_redirects=True, timeout=45.0, verify=False)
    req = client.build_request("GET", url)
    resp = await client.send(req, stream=True)

    out_headers = {
        "Accept-Ranges": "bytes",
        "Access-Control-Allow-Origin": "*",
        "Cache-Control": "public, max-age=3600",
    }
    for h in ("content-length", "content-range"):
        if h in resp.headers:
            out_headers[h.title()] = resp.headers[h]
    media_type = resp.headers.get("content-type", "video/mp4")

    async def iter_video():
        try:
            async for chunk in resp.aiter_bytes(chunk_size=524288):
                yield chunk
        finally:
            await resp.aclose()
            await client.aclose()

    return StreamingResponse(
        iter_video(),
        status_code=resp.status_code,
        media_type=media_type,
        headers=out_headers,
    )


@app.post("/api/pc-power/stop")
async def stop_pc_power(request: Request):
    """Gracefully stop local PC Power server when triggered from localhost."""
    client_host = (request.client.host if request.client else "") or ""
    if client_host not in ("127.0.0.1", "::1", "localhost"):
        raise HTTPException(status_code=403, detail="Stop is only allowed on local PC Power.")
    import os
    import signal

    def _delayed_exit():
        import time
        time.sleep(0.45)
        try:
            os.kill(os.getpid(), signal.SIGTERM)
        except Exception:
            os._exit(0)

    threading.Thread(target=_delayed_exit, daemon=True).start()
    return {"ok": True, "message": "PC Power engine stopped."}


@app.post("/api/reference/analyze")
async def api_reference_analyze(req: ReferenceRequest):
    if not req.url.strip():
        raise HTTPException(status_code=400, detail="Reference URL is required")
    analysis = await analyze_youtube_reference(req.url.strip())
    try:
        analysis["learned_entry"] = save_learned_trend(analysis)
    except Exception:
        pass
    return analysis


class ReferenceExtractAssetsRequest(BaseModel):
    url: str
    anime_title: str = ""
    song_title: str = ""
    clip_count: int = 6
    mode: str = "long_story_flow"


@app.post("/api/reference/extract-assets/start")
def api_reference_extract_assets_start(req: ReferenceExtractAssetsRequest):
    if not (req.url or "").strip():
        raise HTTPException(status_code=400, detail="Reference URL is required.")
    job_id = uuid.uuid4().hex[:10]
    with _JOBS_LOCK:
        RENDER_JOBS[job_id] = {
            "job_id": job_id,
            "status": "queued",
            "progress": 5,
            "stage": "Extracting song & anime clips from reference...",
        }

    def _run():
        def _cb(pct: int, stage: str):
            with _JOBS_LOCK:
                if job_id in RENDER_JOBS:
                    RENDER_JOBS[job_id].update({"status": "running", "progress": pct, "stage": stage})

        try:
            is_shorts = (req.mode or "").startswith("shorts_")
            target_sec = 30.0 if is_shorts else 48.0
            aspect = "9:16" if is_shorts else "16:9"

            _cb(12, "Extracting untouched song audio & auto-detecting lyrics...")
            song_target = (req.song_title or "").strip() or req.url.strip()
            music_res = None
            try:
                music_res = auto_download_music_sync(
                    query_or_url=song_target,
                    shorts_target_sec=target_sec,
                    progress_callback=lambda p, s: _cb(12 + int(p * 0.40), s),
                )
            except Exception:
                if song_target != req.url.strip():
                    music_res = auto_download_music_sync(
                        query_or_url=req.url.strip(),
                        shorts_target_sec=target_sec,
                        progress_callback=lambda p, s: _cb(18 + int(p * 0.34), s),
                    )

            clips_list = []
            anime_q = (req.anime_title or "").strip()
            if anime_q:
                _cb(56, f'Auto-fetching clean HD clips for "{anime_q}"...')
                try:
                    clips_res = auto_fetch_clips_sync(
                        query=anime_q,
                        count=max(2, min(5, int(req.clip_count or 3))),
                        max_height=1080,
                        remaster_4k60=False,
                        aspect=aspect,
                        progress_callback=lambda p, s: _cb(56 + int(p * 0.40), s),
                    )
                    clips_list = clips_res.get("clips") or []
                except Exception:
                    clips_list = []

            with _JOBS_LOCK:
                RENDER_JOBS[job_id] = {
                    "job_id": job_id,
                    "status": "completed",
                    "progress": 100,
                    "stage": f"Extracted {len(clips_list)} clips & song with {len((music_res or {}).get('lyrics') or [])} synced lyrics!",
                    "clips": clips_list,
                    "track": (music_res or {}).get("track"),
                    "analysis": (music_res or {}).get("analysis") or {},
                    "lyrics": (music_res or {}).get("lyrics") or [],
                    "lyrics_source": (music_res or {}).get("lyrics_source") or "none",
                    "detected_language": (music_res or {}).get("detected_language") or "auto",
                }
        except Exception as e:
            with _JOBS_LOCK:
                RENDER_JOBS[job_id] = {
                    "job_id": job_id,
                    "status": "failed",
                    "progress": 0,
                    "stage": "Reference extraction failed",
                    "error": str(e),
                }

    threading.Thread(target=_run, daemon=True).start()
    return {"job_id": job_id, "status": "queued"}


@app.get("/api/reference/extract-assets/{job_id}")
def api_reference_extract_assets_status(job_id: str):
    with _JOBS_LOCK:
        job = RENDER_JOBS.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Reference extraction job not found.")
    return job


@app.post("/api/director/parse")
async def api_director_parse(req: DirectorParseRequest):
    return parse_director_instructions(req.instructions, req.mode)


@app.post("/api/series/plan")
async def api_series_plan(req: SeriesPlanRequest):
    try:
        effective_segs = req.dialogue_segments or req.lyrics
        effective_title = (req.series_title or req.anime_title or "Anime Series").strip()
        return await asyncio.to_thread(
            plan_series,
            dialogue_segments=effective_segs,
            total_duration_sec=req.total_duration_sec,
            series_title=effective_title,
            target_part_sec=req.target_part_sec,
            min_part_sec=req.min_part_sec,
            max_part_sec=req.max_part_sec,
            breath_tail_sec=req.breath_tail_sec,
            recap_overlap_sec=req.recap_overlap_sec,
            max_parts=req.max_parts,
            bgm_title=req.bgm_title,
            dialogue_lines=req.dialogue_lines,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/upload")
async def api_upload(file: UploadFile = File(...)):
    ext = Path(file.filename or "media.bin").suffix.lower() or ".bin"
    uid = uuid.uuid4().hex[:12]
    safe_name = f"{uid}{ext}"
    dest = UPLOADS_DIR / safe_name
    total_bytes = 0
    with dest.open("wb") as out_f:
        while True:
            chunk = await file.read(1024 * 1024)
            if not chunk:
                break
            out_f.write(chunk)
            total_bytes += len(chunk)

    kind = "video" if ext in (".mp4", ".mkv", ".mov", ".webm") else (
        "audio" if ext in (".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac") else "image"
    )
    return {
        "upload_id": uid,
        "filename": file.filename,
        "stored_name": safe_name,
        "path": str(dest),
        "url": f"/storage/uploads/{safe_name}",
        "kind": kind,
        "size_mb": round(total_bytes / (1024 * 1024), 2),
    }


@app.post("/api/scenes/detect")
async def api_scenes_detect(req: SceneDetectRequest):
    path = _resolve_upload(req.upload_id, req.file_path)
    if not path:
        raise HTTPException(status_code=404, detail="Video file not found")
    return await asyncio.to_thread(extract_and_rank_scenes, path, req.max_cuts, req.min_scene_sec)


@app.post("/api/audio/analyze")
async def api_audio_analyze(req: AudioAnalyzeRequest):
    path = _resolve_upload(req.upload_id, req.file_path)
    if not path:
        raise HTTPException(status_code=404, detail="Audio file not found")
    return await asyncio.to_thread(analyze_audio_beats, path, req.shorts_target_sec)


@app.post("/api/lyrics/sync")
async def api_lyrics_sync(req: LyricsSyncRequest):
    path = _resolve_upload(req.upload_id, req.file_path)
    return await sync_lyrics_pipeline(
        song_title=req.song_title,
        artist_name=req.artist_name,
        audio_path=path,
        language=req.language,
        nudge_ms=req.nudge_ms,
        manual_lyrics=req.manual_lyrics,
        duration_sec=req.duration_sec,
    )


@app.post("/api/lyrics/ass")
async def api_lyrics_ass(payload: Dict[str, Any]):
    ass = generate_ass_subtitles(
        lines=payload.get("lines") or [],
        style=payload.get("style") or "shinkai_comet",
        width=int(payload.get("width") or 3840),
        height=int(payload.get("height") or 2160),
        part_badge=payload.get("part_badge"),
        duration_sec=float(payload.get("duration_sec") or 30.0),
    )
    return {"ass": ass}


@app.get("/api/lyrics/download-ass")
async def api_lyrics_download_ass(
    lines_json: str = Query("[]"),
    style: str = Query("shinkai_comet"),
    width: int = Query(3840, ge=320, le=7680),
    height: int = Query(2160, ge=320, le=7680),
    part_badge: Optional[str] = Query(None),
    duration_sec: float = Query(30.0, gt=0.0, le=600.0),
    filename: str = Query("knowedge_captions.ass"),
):
    try:
        parsed_lines = json.loads(lines_json) if lines_json else []
        if not isinstance(parsed_lines, list):
            parsed_lines = []
    except Exception:
        parsed_lines = []

    ass = generate_ass_subtitles(
        lines=parsed_lines,
        style=style,
        width=width,
        height=height,
        part_badge=part_badge,
        duration_sec=duration_sec,
    )
    safe_fn = "".join(ch for ch in filename if ch.isalnum() or ch in ("_", "-", ".")) or "knowedge_captions.ass"
    if not safe_fn.endswith(".ass"):
        safe_fn += ".ass"
    return Response(
        content=ass,
        media_type="text/plain; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{safe_fn}"'},
    )


@app.post("/api/lyrics/download-ass")
async def api_lyrics_download_ass_post(payload: Dict[str, Any]):
    raw_lines = payload.get("lyrics") or payload.get("lines") or []
    is_shorts = bool(payload.get("is_shorts", False))
    w = int(payload.get("width") or (2160 if is_shorts else 3840))
    h = int(payload.get("height") or (3840 if is_shorts else 2160))
    style = str(payload.get("caption_style") or payload.get("style") or "shinkai_comet")
    part_badge = payload.get("part_badge")
    dur = float(payload.get("duration_sec") or 30.0)
    raw_name = str(payload.get("filename") or payload.get("title") or "knowedge_captions")
    safe_fn = "".join(ch for ch in raw_name.lower().replace(" ", "_") if ch.isalnum() or ch in ("_", "-", ".")) or "knowedge_captions"
    if not safe_fn.endswith(".ass"):
        safe_fn += ".ass"
    ass = generate_ass_subtitles(
        lines=raw_lines if isinstance(raw_lines, list) else [],
        style=style,
        width=w,
        height=h,
        part_badge=part_badge,
        duration_sec=dur,
    )
    return Response(
        content=ass,
        media_type="text/plain; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{safe_fn}"'},
    )


@app.post("/api/seo/generate")
async def api_seo_generate(req: SeoRequest):
    is_shorts = req.mode.startswith("shorts_")
    return build_power_seo_kit(
        subject_title=req.anime_title,
        character_or_arc=req.character_or_arc or req.anime_title,
        song_title=req.song_title or "Soundtrack",
        artist_name=req.artist_name,
        mood=req.mood,
        is_shorts=is_shorts,
        mode=req.mode,
        duration_sec=req.duration_sec,
        audio_start_sec=req.audio_start_sec,
        drop_time_sec=req.drop_time_sec,
        song_lyrics=req.song_lyrics,
        related_long_title=req.related_long_title,
        part_badge=req.part_badge,
    )


@app.post("/api/thumbnails/generate")
async def api_thumbnails_generate(req: ThumbnailRequest):
    thumbs = await asyncio.to_thread(
        generate_5_wallpapers,
        anime_title=req.anime_title,
        song_title=req.song_title,
        aspect=req.aspect,
        source_frame_path=req.source_frame_path,
        video_path=req.video_path,
        clip_paths=req.clip_paths,
        resolution=req.resolution,
        custom_hero_text=req.custom_hero_text,
        custom_subtitle=req.custom_subtitle,
        character_or_arc=req.character_or_arc,
        rendered_video_url=req.rendered_video_url,
        remote_thumbnails=req.remote_thumbnails,
        upload_ids=req.upload_ids,
    )
    return {"count": len(thumbs), "thumbnails": thumbs}


@app.post("/api/thumbnails/generate/start")
async def api_thumbnails_generate_start(req: ThumbnailRequest):
    job_id = uuid.uuid4().hex[:10]
    with _THUMB_LOCK:
        THUMB_JOBS[job_id] = {
            "job_id": job_id,
            "status": "queued",
            "progress": 5,
            "stage": "Queued for 5-style wallpaper generation...",
        }

    def _run():
        def _cb(pct: int, stage: str):
            with _THUMB_LOCK:
                if job_id in THUMB_JOBS:
                    THUMB_JOBS[job_id].update({"status": "running", "progress": pct, "stage": stage})

        try:
            thumbs = generate_5_wallpapers(
                anime_title=req.anime_title,
                song_title=req.song_title,
                aspect=req.aspect,
                source_frame_path=req.source_frame_path,
                video_path=req.video_path,
                clip_paths=req.clip_paths,
                resolution=req.resolution,
                custom_hero_text=req.custom_hero_text,
                custom_subtitle=req.custom_subtitle,
                character_or_arc=req.character_or_arc,
                rendered_video_url=req.rendered_video_url,
                remote_thumbnails=req.remote_thumbnails,
                upload_ids=req.upload_ids,
                progress_callback=_cb,
            )
            with _THUMB_LOCK:
                THUMB_JOBS[job_id] = {
                    "job_id": job_id,
                    "status": "completed",
                    "progress": 100,
                    "stage": "5 wallpapers ready!",
                    "count": len(thumbs),
                    "thumbnails": thumbs,
                }
        except Exception as e:
            with _THUMB_LOCK:
                THUMB_JOBS[job_id] = {
                    "job_id": job_id,
                    "status": "failed",
                    "progress": 0,
                    "stage": "Thumbnail generation failed",
                    "error": str(e),
                }

    threading.Thread(target=_run, daemon=True).start()
    return {"job_id": job_id, "status": "queued", "progress": 5, "stage": "Queued for 5-style wallpaper generation..."}


@app.post("/api/thumbnails/from-video")
async def api_thumbnails_from_video(req: ThumbnailFromVideoRequest):
    video_path = _resolve_upload(req.upload_id, req.video_path)
    if not video_path:
        raise HTTPException(status_code=404, detail="Video file not found for hero frame extraction")
    t_sec = req.frame_time_sec if req.frame_time_sec is not None else req.time_sec
    try:
        hero_frame = await asyncio.to_thread(extract_hero_frame, video_path, t_sec, THUMBNAILS_DIR)
        thumbs = await asyncio.to_thread(
            generate_5_wallpapers,
            anime_title=req.anime_title,
            song_title=req.song_title,
            aspect=req.aspect,
            source_frame_path=hero_frame,
            resolution=req.resolution,
            custom_hero_text=req.custom_hero_text,
            custom_subtitle=req.custom_subtitle,
        )
        return {
            "count": len(thumbs),
            "hero_frame_path": hero_frame,
            "hero_frame_url": f"/storage/thumbnails/{Path(hero_frame).name}",
            "thumbnails": thumbs,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/thumbnails/from-video/start")
async def api_thumbnails_from_video_start(req: ThumbnailFromVideoRequest):
    video_path = _resolve_upload(req.upload_id, req.video_path)
    if not video_path:
        raise HTTPException(status_code=404, detail="Video file not found for hero frame extraction")
    t_sec = req.frame_time_sec if req.frame_time_sec is not None else req.time_sec
    job_id = uuid.uuid4().hex[:10]
    with _THUMB_LOCK:
        THUMB_JOBS[job_id] = {
            "job_id": job_id,
            "status": "queued",
            "progress": 5,
            "stage": "Extracting crisp hero frame from video...",
        }

    def _run():
        def _cb(pct: int, stage: str):
            with _THUMB_LOCK:
                if job_id in THUMB_JOBS:
                    THUMB_JOBS[job_id].update({"status": "running", "progress": pct, "stage": stage})

        try:
            hero_frame = extract_hero_frame(video_path, time_sec=t_sec, output_dir=THUMBNAILS_DIR)
            _cb(14, "Hero frame extracted — grading 5 styles...")
            thumbs = generate_5_wallpapers(
                anime_title=req.anime_title,
                song_title=req.song_title,
                aspect=req.aspect,
                source_frame_path=hero_frame,
                resolution=req.resolution,
                custom_hero_text=req.custom_hero_text,
                custom_subtitle=req.custom_subtitle,
                progress_callback=_cb,
            )
            with _THUMB_LOCK:
                THUMB_JOBS[job_id] = {
                    "job_id": job_id,
                    "status": "completed",
                    "progress": 100,
                    "stage": "5 video-frame wallpapers ready!",
                    "count": len(thumbs),
                    "hero_frame_path": hero_frame,
                    "hero_frame_url": f"/storage/thumbnails/{Path(hero_frame).name}",
                    "thumbnails": thumbs,
                }
        except Exception as e:
            with _THUMB_LOCK:
                THUMB_JOBS[job_id] = {
                    "job_id": job_id,
                    "status": "failed",
                    "progress": 0,
                    "stage": "Video-frame thumbnail failed",
                    "error": str(e),
                }

    threading.Thread(target=_run, daemon=True).start()
    return {"job_id": job_id, "status": "queued", "progress": 5, "stage": "Extracting crisp hero frame from video..."}


@app.get("/api/thumbnails/job/{job_id}")
async def api_thumbnails_job_status(job_id: str):
    with _THUMB_LOCK:
        job = THUMB_JOBS.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Thumbnail job not found")
    return job


class NanoPromptsRequest(BaseModel):
    anime_title: str = "Suzume"
    song_title: str = ""
    aspect: str = "16:9"
    mood: str = "emotional"
    custom_hero_text: str = ""
    custom_subtitle: str = ""


@app.post("/api/thumbnails/nano-prompts")
async def api_thumbnails_nano_prompts(req: NanoPromptsRequest):
    prompts = build_nano_banana_prompts(
        anime_title=req.anime_title,
        song_title=req.song_title,
        aspect=req.aspect,
        custom_hero_text=req.custom_hero_text,
        custom_subtitle=req.custom_subtitle,
        mood=req.mood,
    )
    return {"count": len(prompts), "prompts": prompts}


@app.get("/api/topics/top20")
async def api_topics_top20(
    category: Optional[str] = Query(None),
    language: Optional[str] = Query(None),
):
    topics = list_top20_topics(category=category, language=language)
    return {"count": len(topics), "topics": topics}


@app.post("/api/director/blueprint-preview")
async def api_director_blueprint_preview(payload: Dict[str, Any]):
    return build_5line_blueprint_preview(payload)


class AutoEditClip(BaseModel):
    id: str
    title: str = "Clip"
    upload_id: Optional[str] = None
    local_path: Optional[str] = None
    duration_sec: Optional[float] = None


class AutoEditRequest(BaseModel):
    mode: str = "long_story_flow"
    clips: List[AutoEditClip] = Field(default_factory=list)
    target_duration_sec: float = 0.0
    bpm: float = 120.0
    drop_time_sec: Optional[float] = None
    strong_beats: Optional[List[float]] = None
    trend_id: Optional[str] = None
    director_instructions: str = ""


@app.post("/api/ai/auto-edit")
async def api_ai_auto_edit(req: AutoEditRequest):
    """Autonomous Pro 3-Act AI Cinema Cut Director for the Editor timeline.
    Mines non-repeating moments across all clips, syncs cuts to BPM/drop, and returns a full timeline.
    """
    from app.services.render_engine import get_media_duration, map_trend_to_xfade

    mode_cfg = CHANNEL_MODES.get(req.mode, CHANNEL_MODES["long_story_flow"])
    is_shorts = mode_cfg["format"] == "shorts"
    target_dur = float(req.target_duration_sec) if (req.target_duration_sec and req.target_duration_sec > 0) else 0.0
    if is_shorts:
        target_dur = max(10.0, min(58.0, target_dur))
    else:
        target_dur = max(12.0, min(240.0, target_dur))

    if not req.clips:
        raise HTTPException(status_code=400, detail="Add at least one clip before running AI Auto-Edit.")

    # Resolve real durations for local/uploaded clips; fall back to clip.duration_sec or 14s for remote clips
    resolved_clips: List[Dict[str, Any]] = []
    for cl in req.clips:
        p = _resolve_upload(cl.upload_id, cl.local_path)
        dur = get_media_duration(p) if p else (float(cl.duration_sec) if cl.duration_sec else 14.0)
        resolved_clips.append({
            "id": cl.id,
            "title": cl.title,
            "upload_id": cl.upload_id,
            "local_path": p or cl.local_path,
            "duration_sec": max(3.0, float(dur or 14.0)),
        })

    # If we have local files, run build_pro_ai_cuts directly; otherwise run the same 3-Act algorithm virtually
    local_paths = [c["local_path"] for c in resolved_clips if c["local_path"] and Path(c["local_path"]).exists()]
    xfade_pool = map_trend_to_xfade(req.trend_id, req.mode)
    palette = ["#e5b85b", "#38b28b", "#e85d3f", "#8b5cf6", "#38bdf8", "#f472b6"]

    out_cuts: List[Dict[str, Any]] = []
    if len(local_paths) == len(resolved_clips):
        path_to_meta = {c["local_path"]: c for c in resolved_clips}
        raw_cuts = await asyncio.to_thread(
            build_pro_ai_cuts,
            local_paths,
            req.mode,
            target_dur,
            xfade_pool,
            req.bpm,
            req.drop_time_sec,
            req.strong_beats,
            26,
        )
        t_cur = 0.0
        for idx, rc in enumerate(raw_cuts):
            meta = path_to_meta.get(rc["path"], resolved_clips[idx % len(resolved_clips)])
            out_cuts.append({
                "id": f"ai_{uuid.uuid4().hex[:7]}_{idx}",
                "clipId": meta["id"],
                "title": meta["title"],
                "start": round(t_cur, 2),
                "sourceStart": round(float(rc["start_sec"]), 2),
                "duration": round(float(rc["duration_sec"]), 2),
                "track": "video",
                "color": palette[idx % len(palette)],
                "upload_id": meta.get("upload_id"),
                "clip_path": meta.get("local_path"),
                "transition": rc["transition"],
                "phase": rc.get("phase", "build"),
                "motion": rc.get("motion", "zoom_in"),
            })
            t_cur += float(rc["duration_sec"])
    else:
        # Virtual 3-Act beat-synced cut plan for remote/mixed clips
        min_c, max_c = mode_cfg.get("cut_range", (1.2, 2.6))
        is_high = req.mode in ("shorts_velocity_drop", "long_high_impact")
        is_dlg = "dialogue" in req.mode
        beat_sec = 60.0 / max(65.0, min(210.0, float(req.bpm or 120.0)))
        avg = max((min_c + max_c) / 2.0, target_dur / 24.0)
        drop_t = float(req.drop_time_sec) if (req.drop_time_sec and 1.2 < req.drop_time_sec < target_dur * 0.72) else target_dur * 0.32
        outro_t = target_dur * 0.84
        cursor = 0.0
        idx = 0
        use_counts = {c["id"]: 0 for c in resolved_clips}
        while cursor < target_dur - 0.3 and idx < 24:
            rem = target_dur - cursor
            phase = "intro" if cursor < drop_t * 0.55 else ("build" if cursor < drop_t else ("drop" if cursor < outro_t else "outro"))
            mult = 1.25 if phase in ("intro", "outro") else (0.7 if (phase == "drop" and is_high) else 0.85)
            seg_d = rem if (rem <= avg * 1.2 or idx == 23) else max(0.4, round(min(rem - 0.35, avg * mult), 2))
            meta = resolved_clips[idx % len(resolved_clips)]
            u = use_counts[meta["id"]]
            use_counts[meta["id"]] += 1
            cd = meta["duration_sec"]
            usable = max(0.0, cd - seg_d - 0.4)
            src_s = round((usable * ((u * 0.618 + 0.12) % 0.88)), 2) if usable > 0.3 else 0.0
            tr = "dissolve" if (is_dlg or phase in ("intro", "outro")) else (["slideleft", "circleopen", "fadewhite", "slideright"][idx % 4])
            out_cuts.append({
                "id": f"ai_{uuid.uuid4().hex[:7]}_{idx}",
                "clipId": meta["id"],
                "title": meta["title"],
                "start": round(cursor, 2),
                "sourceStart": src_s,
                "duration": round(seg_d, 2),
                "track": "video",
                "color": palette[idx % len(palette)],
                "upload_id": meta.get("upload_id"),
                "clip_path": meta.get("local_path"),
                "transition": tr,
                "phase": phase,
                "motion": "punch" if (phase == "drop" and is_high) else ("zoom_in" if idx % 2 == 0 else "zoom_out"),
            })
            cursor += seg_d
            idx += 1

    overrides = parse_director_instructions(req.director_instructions, req.mode) if req.director_instructions else {}
    return {
        "ok": True,
        "cuts_count": len(out_cuts),
        "total_duration_sec": round(sum(c["duration"] for c in out_cuts), 2),
        "timeline_cuts": out_cuts,
        "recommended_lut": overrides.get("lut") or ("sakuga_teal_crimson_impact" if req.mode in ("shorts_velocity_drop", "long_high_impact") else "shinkai_golden_sunset"),
        "recommended_caption_style": overrides.get("caption_style") or ("clean_dialogue" if "dialogue" in req.mode else ("ae_kinetic" if req.mode in ("shorts_velocity_drop", "long_high_impact") else "shinkai_comet")),
        "enable_velocity_ramp": req.mode in ("shorts_velocity_drop", "long_high_impact"),
        "summary": f"AI directed {len(out_cuts)} pro 3-Act cuts ({round(req.bpm or 120)} BPM · Drop @ {round(req.drop_time_sec or target_dur * 0.32, 1)}s)",
    }


@app.post("/api/render")
async def api_render(req: RenderRequest):
    kw = _prepare_render_kwargs(req)
    rules_applied = kw.pop("rules_applied", [])
    remote_resolved = 0
    skipped_remote = 0
    if req.remote_clips:
        import asyncio as _asyncio
        mat = await _asyncio.to_thread(_materialize_remote_clips, req.remote_clips, req.mode, None)
        kw["clip_paths"].extend(mat["paths"])
        remote_resolved = mat["remote_resolved_count"]
        skipped_remote = mat["skipped_remote_count"]
    try:
        result = await asyncio.to_thread(render_knowedge_video, **kw)
        result["director_rules_applied"] = rules_applied
        result["clips_included_count"] = result.get("cuts_count", len(kw["clip_paths"]))
        result["remote_resolved_count"] = remote_resolved
        result["skipped_remote_count"] = skipped_remote
        with _JOBS_LOCK:
            RENDER_JOBS[result["job_id"]] = result
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/render/start")
async def api_render_start(req: RenderRequest):
    kw = _prepare_render_kwargs(req)
    rules_applied = kw.pop("rules_applied", [])
    has_remote = bool(req.remote_clips)
    if not kw["clip_paths"] and not kw["timeline_cuts"] and not has_remote:
        raise HTTPException(status_code=400, detail="No valid input video clips provided for rendering.")

    job_id = uuid.uuid4().hex[:10]
    with _JOBS_LOCK:
        RENDER_JOBS[job_id] = {
            "job_id": job_id,
            "status": "queued",
            "progress": 0,
            "stage": "Queued for rendering",
            "mode": req.mode,
            "trend_id": req.trend_id,
            "director_rules_applied": rules_applied,
        }

    def _on_progress(pct: int, stage: str) -> None:
        with _JOBS_LOCK:
            if job_id in RENDER_JOBS and RENDER_JOBS[job_id].get("status") not in ("completed", "failed"):
                RENDER_JOBS[job_id]["status"] = "rendering"
                RENDER_JOBS[job_id]["progress"] = pct
                RENDER_JOBS[job_id]["stage"] = stage

    def _worker() -> None:
        try:
            remote_resolved = 0
            skipped_remote = 0
            if req.remote_clips:
                _on_progress(3, "Fetching selected remote clips...")
                mat = _materialize_remote_clips(req.remote_clips, req.mode, _on_progress)
                kw["clip_paths"].extend(mat["paths"])
                remote_resolved = mat["remote_resolved_count"]
                skipped_remote = mat["skipped_remote_count"]
            if not kw["clip_paths"] and not kw["timeline_cuts"]:
                raise ValueError("Could not download any of the selected clips. Try uploading a local MP4 or choosing Sakugabooru/Archive clips.")

            _on_progress(18, "Initializing render pipeline")
            result = render_knowedge_video(**kw, progress_callback=_on_progress)
            result["job_id"] = job_id
            result["director_rules_applied"] = rules_applied
            result["clips_included_count"] = result.get("cuts_count", len(kw["clip_paths"]))
            result["remote_resolved_count"] = remote_resolved
            result["skipped_remote_count"] = skipped_remote
            with _JOBS_LOCK:
                RENDER_JOBS[job_id] = result
        except Exception as exc:
            with _JOBS_LOCK:
                RENDER_JOBS[job_id] = {
                    "job_id": job_id,
                    "status": "failed",
                    "progress": 0,
                    "stage": "Render failed",
                    "error": str(exc),
                }

    t = threading.Thread(target=_worker, daemon=True)
    t.start()
    return {"job_id": job_id, "status": "queued", "progress": 0, "stage": "Queued for rendering"}


@app.get("/api/render/{job_id}")
async def api_render_status(job_id: str):
    with _JOBS_LOCK:
        job = RENDER_JOBS.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Render job not found")
    return {
        "status": job.get("status", "unknown"),
        "progress": job.get("progress", 100 if job.get("status") == "completed" else 0),
        "stage": job.get("stage", "Complete" if job.get("status") == "completed" else ""),
        **job,
    }


@app.get("/api/projects")
async def list_projects():
    items = []
    for p in sorted(PROJECTS_DIR.glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True):
        try:
            items.append(json.loads(p.read_text(encoding="utf-8")))
        except Exception:
            pass
    return {"projects": items}


def _safe_project_id(pid: str) -> str:
    clean = "".join(ch for ch in (pid or "") if ch.isalnum() or ch in ("_", "-"))
    if not clean:
        raise HTTPException(status_code=400, detail="Invalid project ID")
    return clean


@app.post("/api/projects")
async def save_project(payload: Dict[str, Any]):
    raw_pid = str(payload.get("id") or uuid.uuid4().hex[:10])
    pid = _safe_project_id(raw_pid)
    payload["id"] = pid
    dest = PROJECTS_DIR / f"{pid}.json"
    dest.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return {"saved": True, "id": pid}


@app.get("/api/projects/{project_id}")
async def get_project(project_id: str):
    pid = _safe_project_id(project_id)
    dest = PROJECTS_DIR / f"{pid}.json"
    if not dest.exists():
        raise HTTPException(status_code=404, detail="Project not found")
    try:
        return json.loads(dest.read_text(encoding="utf-8"))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Corrupt project file: {e}")


@app.delete("/api/projects/{project_id}")
async def delete_project(project_id: str):
    pid = _safe_project_id(project_id)
    dest = PROJECTS_DIR / f"{pid}.json"
    if not dest.exists():
        raise HTTPException(status_code=404, detail="Project not found")
    dest.unlink(missing_ok=True)
    return {"deleted": True, "id": pid}


class YtdlpInfoRequest(BaseModel):
    url: str


class YtdlpDownloadRequest(BaseModel):
    url: str
    media_kind: str = "video"
    max_height: int = 1080


class WorkspaceClearRequest(BaseModel):
    include_projects: bool = False


def _dir_stats(directory: Path) -> Dict[str, Any]:
    count = 0
    total_bytes = 0
    if directory.exists():
        for p in directory.rglob("*"):
            if p.is_file():
                count += 1
                try:
                    total_bytes += p.stat().st_size
                except OSError:
                    pass
    return {"files": count, "size_mb": round(total_bytes / (1024 * 1024), 2)}


@app.post("/api/ytdlp/info")
async def api_ytdlp_info(req: YtdlpInfoRequest):
    try:
        return await asyncio.to_thread(inspect_url, req.url)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e))


@app.post("/api/ytdlp/download")
async def api_ytdlp_download(req: YtdlpDownloadRequest):
    try:
        return await asyncio.to_thread(download_media, req.url, req.media_kind, req.max_height)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e))


@app.get("/api/workspace/stats")
async def api_workspace_stats():
    subdirs = {
        "uploads": _dir_stats(UPLOADS_DIR),
        "renders": _dir_stats(RENDERS_DIR),
        "thumbnails": _dir_stats(THUMBNAILS_DIR),
        "cache": _dir_stats(CACHE_DIR),
        "projects": _dir_stats(PROJECTS_DIR),
    }
    total_files = sum(s["files"] for s in subdirs.values())
    total_mb = round(sum(s["size_mb"] for s in subdirs.values()), 2)
    return {
        "total_files": total_files,
        "total_mb": total_mb,
        "subdirs": subdirs,
    }


@app.post("/api/workspace/clear")
async def api_workspace_clear(req: WorkspaceClearRequest = WorkspaceClearRequest()):
    targets = [
        ("uploads", UPLOADS_DIR),
        ("renders", RENDERS_DIR),
        ("thumbnails", THUMBNAILS_DIR),
        ("cache", CACHE_DIR),
    ]
    if req.include_projects:
        targets.append(("projects", PROJECTS_DIR))

    removed_files = 0
    freed_bytes = 0
    cleared: Dict[str, int] = {}

    for label, d in targets:
        cnt = 0
        if d.exists():
            for item in list(d.iterdir()):
                try:
                    if item.is_file() or item.is_symlink():
                        freed_bytes += item.stat().st_size if item.exists() else 0
                        item.unlink(missing_ok=True)
                        cnt += 1
                    elif item.is_dir():
                        for sub in item.rglob("*"):
                            if sub.is_file():
                                freed_bytes += sub.stat().st_size
                                cnt += 1
                        shutil.rmtree(item, ignore_errors=True)
                except OSError:
                    pass
        d.mkdir(parents=True, exist_ok=True)
        cleared[label] = cnt
        removed_files += cnt

    with _JOBS_LOCK:
        RENDER_JOBS.clear()
    with _THUMB_LOCK:
        THUMB_JOBS.clear()

    return {
        "cleared": True,
        "removed_files": removed_files,
        "freed_mb": round(freed_bytes / (1024 * 1024), 2),
        "include_projects": req.include_projects,
        "breakdown": cleared,
    }


# Serve built frontend/dist directly when available (single-process PC Power mode — zero Node.js required!)
from fastapi.responses import FileResponse as _FileResponse

@app.get("/api/download/{subdir}/{filename}")
def fast_download_file(subdir: str, filename: str):
    """High-speed native attachment download for rendered MP4s, 4K thumbnails, and audio."""
    allowed = {"renders", "thumbnails", "uploads", "audio", "cache"}
    if subdir not in allowed:
        raise HTTPException(status_code=400, detail="Unsupported download directory.")
    safe_name = Path(filename).name
    target = (STORAGE_DIR / subdir / safe_name).resolve()
    base = (STORAGE_DIR / subdir).resolve()
    if not str(target).startswith(str(base)) or not target.is_file():
        raise HTTPException(status_code=404, detail="File not found.")
    return _FileResponse(
        str(target),
        filename=safe_name,
        headers={
            "Content-Disposition": f'attachment; filename="{safe_name}"',
            "Cache-Control": "public, max-age=3600",
        },
    )


_FRONTEND_DIST = BASE_DIR.parent / "frontend" / "dist"
if _FRONTEND_DIST.exists() and (_FRONTEND_DIST / "index.html").exists():
    if (_FRONTEND_DIST / "assets").exists():
        app.mount("/assets", StaticFiles(directory=str(_FRONTEND_DIST / "assets")), name="spa_assets")

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        if full_path.startswith("api/") or full_path.startswith("storage/"):
            raise HTTPException(status_code=404, detail="Not found")
        candidate = (_FRONTEND_DIST / full_path).resolve()
        if full_path and candidate.is_file() and str(candidate).startswith(str(_FRONTEND_DIST.resolve())):
            return _FileResponse(str(candidate))
        return _FileResponse(str(_FRONTEND_DIST / "index.html"))
