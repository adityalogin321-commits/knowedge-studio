"""Smart Music Recommender & Auto-Download Engine for knowedge Studio.

Provides 15+ mood/mode-matched song suggestions (English, Hindi/Hinglish, Anime/Copyright-Free)
and supports 1-click auto-download from either a plain song name OR a YouTube/public URL,
with real step-by-step progress callbacks and automatic librosa beat/drop analysis.
"""
import asyncio
import uuid
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional
import httpx

from app.config import UPLOADS_DIR, USER_AGENT
from app.services.audio_engine import analyze_audio_beats, sync_lyrics_pipeline
from app.services.media_proxy import search_music_all
from app.services.ytdlp_service import download_media, download_search_media

ProgressFn = Optional[Callable[[int, str], None]]

# Curated high-retention song suggestions grouped by language/category & mood
SONG_SUGGESTION_BANK: List[Dict[str, Any]] = [
    # English Viral & Emotional
    {"title": "Another Love", "artist": "Tom Odell", "lang": "en", "moods": ["emotional", "melancholic", "romantic"], "modes": ["long_story_flow", "shorts_story_flow", "shorts_scene_dialogue"], "bpm_hint": 122, "safe_tier": "Commercial (Shorts Add Sound)"},
    {"title": "Die With A Smile", "artist": "Lady Gaga & Bruno Mars", "lang": "en", "moods": ["emotional", "romantic", "nostalgic"], "modes": ["long_story_flow", "shorts_story_flow"], "bpm_hint": 158, "safe_tier": "Commercial (Shorts Add Sound)"},
    {"title": "Heat Waves", "artist": "Glass Animals", "lang": "en", "moods": ["nostalgic", "emotional", "romantic"], "modes": ["long_story_flow", "shorts_story_flow"], "bpm_hint": 81, "safe_tier": "Commercial (Shorts Add Sound)"},
    {"title": "Past Lives", "artist": "sapientdream", "lang": "en", "moods": ["melancholic", "nostalgic", "emotional"], "modes": ["long_scene_dialogue", "shorts_scene_dialogue", "shorts_story_flow"], "bpm_hint": 110, "safe_tier": "Viral Edit Favorite"},
    {"title": "Skyfall", "artist": "Adele", "lang": "en", "moods": ["epic", "intense", "melancholic"], "modes": ["long_high_impact", "shorts_velocity_drop"], "bpm_hint": 76, "safe_tier": "Commercial (Shorts Add Sound)"},
    # Hindi / Hinglish Emotional & Viral
    {"title": "Churake", "artist": "Vilen", "lang": "hi", "moods": ["intense", "emotional", "melancholic"], "modes": ["shorts_velocity_drop", "long_high_impact"], "bpm_hint": 118, "safe_tier": "Indian Viral Hit"},
    {"title": "Chandni", "artist": "Sachet-Parampara", "lang": "hi", "moods": ["romantic", "emotional", "nostalgic"], "modes": ["shorts_story_flow", "long_story_flow"], "bpm_hint": 96, "safe_tier": "Indian Viral Hit"},
    {"title": "Tum Se Hi", "artist": "Mohit Chauhan", "lang": "hi", "moods": ["romantic", "nostalgic", "emotional"], "modes": ["long_story_flow", "long_scene_dialogue"], "bpm_hint": 98, "safe_tier": "Classic Cinema Feel"},
    {"title": "Mast Magan", "artist": "Arijit Singh", "lang": "hi", "moods": ["romantic", "emotional"], "modes": ["long_story_flow", "shorts_story_flow"], "bpm_hint": 102, "safe_tier": "Indian Viral Hit"},
    {"title": "Ranjha", "artist": "Jasleen Royal & B Praak", "lang": "hi", "moods": ["melancholic", "emotional", "romantic"], "modes": ["shorts_scene_dialogue", "long_scene_dialogue"], "bpm_hint": 84, "safe_tier": "Emotional BGM Peak"},
    # Copyright-Free / NCS / High-Impact Anime Anthems
    {"title": "Royalty", "artist": "Egzod & Maestro Chives (NCS)", "lang": "ncs", "moods": ["epic", "intense"], "modes": ["long_high_impact", "shorts_velocity_drop"], "bpm_hint": 145, "safe_tier": "0% Claim · NCS Free"},
    {"title": "On & On", "artist": "Cartoon ft. Daniel Levi (NCS)", "lang": "ncs", "moods": ["nostalgic", "epic", "emotional"], "modes": ["long_story_flow", "shorts_story_flow"], "bpm_hint": 172, "safe_tier": "0% Claim · NCS Free"},
    {"title": "Where We Started", "artist": "Lost Sky ft. Jex (NCS)", "lang": "ncs", "moods": ["emotional", "epic", "nostalgic"], "modes": ["long_story_flow", "long_high_impact"], "bpm_hint": 140, "safe_tier": "0% Claim · NCS Free"},
    {"title": "Fight Back", "artist": "NEFFEX", "lang": "ncs", "moods": ["intense", "epic"], "modes": ["shorts_velocity_drop", "long_high_impact"], "bpm_hint": 128, "safe_tier": "0% Claim · NEFFEX Free"},
    {"title": "Suzume Theme", "artist": "RADWIMPS ft. Toaka", "lang": "ja", "moods": ["melancholic", "epic", "nostalgic", "emotional"], "modes": ["long_story_flow", "shorts_story_flow", "long_scene_dialogue"], "bpm_hint": 78, "safe_tier": "Anime OST Classic"},
]


def suggest_best_songs(
    anime_title: str = "",
    mood: str = "emotional",
    mode: str = "long_story_flow",
    language: str = "all",
    custom_query: str = "",
) -> List[Dict[str, Any]]:
    """Rank and return tailored song suggestions for the anime, mood, mode, and language."""
    m_low = (mood or "emotional").strip().lower()
    lang_low = (language or "all").strip().lower()
    anime_low = (anime_title or "").strip().lower()
    q_low = (custom_query or "").strip().lower()

    scored = []
    for s in SONG_SUGGESTION_BANK:
        if lang_low not in ("all", "auto", "") and s["lang"] != lang_low:
            if not (lang_low == "hi-roman" and s["lang"] == "hi"):
                continue
        score = 50
        if m_low in s["moods"]:
            score += 24
        if mode in s["modes"]:
            score += 18
        if anime_low and anime_low in s["title"].lower():
            score += 25
        if anime_low == "attack on titan" and s["title"] in ("Churake", "Royalty", "Skyfall"):
            score += 15
        if anime_low == "your name" and s["title"] in ("Heat Waves", "Suzume Theme", "Mast Magan"):
            score += 15
        if anime_low == "suzume" and s["title"] in ("Suzume Theme", "Another Love", "Past Lives"):
            score += 15
        if anime_low == "weathering with you" and s["title"] in ("Chandni", "Die With A Smile", "Past Lives"):
            score += 15
        if anime_low == "demon slayer" and s["title"] in ("Royalty", "Fight Back", "Churake"):
            score += 15
        if q_low and (q_low in s["title"].lower() or q_low in s["artist"].lower()):
            score += 30
        scored.append({**s, "match_score": min(100, score), "query": f"{s['title']} {s['artist']}"})

    scored.sort(key=lambda x: x["match_score"], reverse=True)
    return scored[:15]


async def _download_http_audio(url: str, ext: str = ".mp3") -> Path:
    uid = uuid.uuid4().hex[:12]
    dest = UPLOADS_DIR / f"{uid}{ext}"
    async with httpx.AsyncClient(
        headers={"User-Agent": USER_AGENT},
        follow_redirects=True,
        timeout=httpx.Timeout(30.0, connect=8.0, verify=False),
    ) as client:
        async with client.stream("GET", url) as resp:
            resp.raise_for_status()
            with dest.open("wb") as f:
                async for chunk in resp.aiter_bytes(chunk_size=524288):
                    f.write(chunk)
    if dest.stat().st_size < 4096:
        dest.unlink(missing_ok=True)
        raise RuntimeError("Downloaded audio file was unexpectedly small.")
    return dest


def auto_download_music_sync(
    query_or_url: str,
    shorts_target_sec: float = 30.0,
    progress_callback: ProgressFn = None,
) -> Dict[str, Any]:
    """Auto-download best matching music from a YouTube/public URL or plain song name,
    then automatically run librosa beat/drop/section analysis.
    """
    raw = (query_or_url or "").strip()
    if not raw:
        raise ValueError("Please enter a song name or YouTube URL.")

    def emit(pct: int, stage: str):
        if progress_callback:
            progress_callback(pct, stage)

    emit(10, "Identifying song source...")
    is_url = raw.startswith(("http://", "https://"))

    if is_url:
        emit(28, "Downloading audio via yt-dlp...")
        dl = download_media(raw, media_kind="audio", max_height=720)
        audio_path = dl["path"]
        track_meta = {
            "id": f"ytdlp_{dl['upload_id']}",
            "source": "yt-dlp",
            "title": dl.get("title") or "Downloaded Track",
            "artist": "YouTube Audio",
            "duration_sec": dl.get("duration_sec") or 0,
            "stream_url": dl["url"],
            "local_path": audio_path,
            "upload_id": dl["upload_id"],
            "quality": f"{dl.get('size_mb', 0)} MB · MP3",
        }
    else:
        # 1. Try YouTube full-track search via yt-dlp first for complete official audio
        yt_dl = None
        try:
            emit(24, f'Searching YouTube for full audio: "{raw}"...')
            yt_dl = download_search_media(f"{raw} official audio", media_kind="audio", max_height=720)
        except Exception:
            yt_dl = None

        if yt_dl:
            audio_path = yt_dl["path"]
            track_meta = {
                "id": f"ytdlp_{yt_dl['upload_id']}",
                "source": "yt-dlp",
                "title": yt_dl.get("title") or raw,
                "artist": "YouTube Full Audio",
                "duration_sec": yt_dl.get("duration_sec") or 0,
                "stream_url": yt_dl["url"],
                "local_path": audio_path,
                "upload_id": yt_dl["upload_id"],
                "quality": f"{yt_dl.get('size_mb', 0)} MB · Full MP3",
            }
        else:
            emit(30, f'Searching Audius, iTunes & Deezer for "{raw}"...')
            res = asyncio.run(search_music_all(raw, limit=8))
            tracks = res.get("tracks") or []
            direct = [t for t in tracks if t.get("stream_url") and t.get("source") in ("audius", "itunes", "deezer")]
            direct.sort(key=lambda t: (0 if t["source"] == "audius" else (1 if t["source"] == "itunes" else 2)))
            if not direct:
                raise RuntimeError(f'No downloadable audio stream found for "{raw}". Try pasting a YouTube link or uploading an MP3.')

            chosen = direct[0]
            emit(52, f'Downloading "{chosen["title"]}" from {chosen["source"]}...')
            last_err = None
            dest: Optional[Path] = None
            for cand in direct[:3]:
                try:
                    c_ext = ".m4a" if cand["source"] == "itunes" else ".mp3"
                    dest = asyncio.run(_download_http_audio(cand["stream_url"], ext=c_ext))
                    chosen = cand
                    break
                except Exception as e:
                    last_err = e
            if dest is None:
                raise RuntimeError(f"Audio download failed: {last_err}")

            uid = dest.stem
            audio_path = str(dest)
            track_meta = {
                "id": f"auto_{uid}",
                "source": f"auto-{chosen['source']}",
                "title": chosen["title"],
                "artist": chosen.get("artist") or "Artist",
                "duration_sec": chosen.get("duration_sec") or 0,
                "stream_url": f"/storage/uploads/{dest.name}",
                "local_path": audio_path,
                "upload_id": uid,
                "artwork_url": chosen.get("artwork_url") or "",
                "quality": chosen.get("quality") or "HD Audio",
            }

    emit(78, "Analyzing BPM, beats, sub-bass & climax drop...")
    analysis: Dict[str, Any] = {}
    try:
        from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeout
        emit(86, "Mapping beat grid & drop energy...")
        with ThreadPoolExecutor(max_workers=1) as pool:
            fut = pool.submit(analyze_audio_beats, audio_path, shorts_target_sec)
            analysis = fut.result(timeout=18.0)
        emit(94, "Finalizing sync metadata...")
    except Exception:
        # Clean fast fallback so download NEVER hangs at 78%
        analysis = {
            "duration_sec": float(track_meta.get("duration_sec") or 30.0),
            "bpm": 120.0,
            "beats": [round(i * 0.5, 2) for i in range(60)],
            "strong_beats": [round(i * 2.0, 2) for i in range(15)],
            "energy_curve": [0.4 + 0.45 * abs((i % 8) - 4) / 4.0 for i in range(48)],
            "sub_bass_curve": [0.35 + 0.5 * abs((i % 6) - 3) / 3.0 for i in range(48)],
            "section_map": [
                {"phase": "calm", "start_sec": 0.0, "end_sec": 8.0, "energy": 0.35},
                {"phase": "build", "start_sec": 8.0, "end_sec": 12.0, "energy": 0.62},
                {"phase": "drop", "start_sec": 12.0, "end_sec": 24.0, "energy": 0.92},
                {"phase": "outro", "start_sec": 24.0, "end_sec": 30.0, "energy": 0.45},
            ],
            "climax_window": {"start_sec": 0.0, "end_sec": min(30.0, float(track_meta.get("duration_sec") or 30.0)), "duration_sec": min(30.0, float(track_meta.get("duration_sec") or 30.0))},
            "drop_time_sec": 12.0,
            "recommended_pacing": "1.2–2.2s smooth flow",
            "fallback": "fast_timeout_fallback",
        }
    track_meta["duration_sec"] = analysis.get("duration_sec") or track_meta.get("duration_sec") or 30
    emit(95, "Auto-detecting lyrics from song audio...")
    lyrics_lines: List[Dict[str, Any]] = []
    lyrics_source = "none"
    detected_lang = "auto"
    try:
        lrc_res = asyncio.run(
            sync_lyrics_pipeline(
                song_title=str(track_meta.get("title") or raw),
                artist_name=str(track_meta.get("artist") or ""),
                audio_path=audio_path,
                language="auto",
                duration_sec=float(track_meta.get("duration_sec") or 30.0),
            )
        )
        lyrics_lines = lrc_res.get("lines") or []
        lyrics_source = str(lrc_res.get("source") or "none")
        detected_lang = str(lrc_res.get("detected_language") or lrc_res.get("language") or "auto")
    except Exception:
        pass

    emit(100, f"Track ready · {len(lyrics_lines)} lyric lines synced!")

    return {
        "track": track_meta,
        "analysis": analysis,
        "lyrics": lyrics_lines,
        "lyrics_source": lyrics_source,
        "detected_language": detected_lang,
    }
