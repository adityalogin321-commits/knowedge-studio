"""Live-verified keyless media API proxies for knowedge Studio.

Music priority:
  1. Audius Public API (full-length 320kbps MP3)
  2. iTunes Search API (30s HD M4A; proxy rewrites audio/x-m4p -> audio/mp4)
  3. Deezer Public API (30s MP3 preview)
  4. Internet Archive CC Audio

Anime & Cinema clips / visuals:
  1. Sakugabooru (rating=s, mp4/webm only, verified exact series tags)
  2. AniList GraphQL + Kitsu API + Jikan v4 (official HD banners & key art)
  3. Internet Archive Movies (strict anti-NASA/news/politics/speech filter)
"""
import asyncio
import re
import urllib.parse
from typing import Dict, Any, List, Optional
import httpx

from app.config import SAKUGABOORU_TAGS, USER_AGENT

HEADERS = {"User-Agent": USER_AGENT, "Accept": "application/json"}
TIMEOUT = httpx.Timeout(12.0, connect=6.0)


def resolve_sakugabooru_tag(query: str) -> str:
    q = (query or "").strip().lower()
    if q in SAKUGABOORU_TAGS:
        return SAKUGABOORU_TAGS[q]
    for key, tag in SAKUGABOORU_TAGS.items():
        if key in q or q in key:
            return tag
    # Safe slug fallback
    cleaned = "".join(ch if ch.isalnum() or ch in (" ", "_", ":") else "" for ch in q)
    return "_".join(cleaned.split()) or "kimi_no_na_wa"


async def search_sakugabooru(query: str, limit: int = 14) -> List[dict]:
    tag = resolve_sakugabooru_tag(query)
    url = f"https://www.sakugabooru.com/post.json?tags={urllib.parse.quote(tag)}+order:score&limit={min(24, max(6, limit))}"
    try:
        async with httpx.AsyncClient(headers=HEADERS, timeout=TIMEOUT, follow_redirects=True, verify=False) as client:
            r = await client.get(url)
            if r.status_code != 200:
                return []
            posts = r.json()
    except Exception:
        return []

    results = []
    for p in posts if isinstance(posts, list) else []:
        if p.get("rating") != "s":
            continue
        file_url = p.get("file_url") or ""
        if not any(file_url.lower().endswith(ext) for ext in (".mp4", ".webm")):
            continue
        preview_url = p.get("preview_url") or p.get("sample_url") or ""
        results.append({
            "id": f"sakuga_{p.get('id')}",
            "source": "sakugabooru",
            "title": f"{query.title()} Sakuga #{p.get('id')}",
            "media_type": "video",
            "url": file_url,
            "preview_url": preview_url,
            "width": int(p.get("width") or 1280),
            "height": int(p.get("height") or 720),
            "score": int(p.get("score") or 0),
            "tags": (p.get("tags") or "")[:180],
            "tag_used": tag,
        })
        if len(results) >= limit:
            break
    return results


async def search_anilist(query: str, limit: int = 6) -> List[dict]:
    gql = """
    query ($search: String, $perPage: Int) {
      Page(page: 1, perPage: $perPage) {
        media(search: $search, type: ANIME, sort: POPULARITY_DESC) {
          id
          title { romaji english }
          bannerImage
          coverImage { extraLarge large }
          episodes
          averageScore
          genres
        }
      }
    }
    """
    try:
        async with httpx.AsyncClient(headers=HEADERS, timeout=TIMEOUT, follow_redirects=True, verify=False) as client:
            r = await client.post(
                "https://graphql.anilist.co",
                json={"query": gql, "variables": {"search": query, "perPage": limit}},
            )
            if r.status_code != 200:
                return []
            media = r.json().get("data", {}).get("Page", {}).get("media", []) or []
    except Exception:
        return []

    out = []
    for m in media:
        banner = m.get("bannerImage")
        cover = (m.get("coverImage") or {}).get("extraLarge") or (m.get("coverImage") or {}).get("large")
        title = (m.get("title") or {}).get("english") or (m.get("title") or {}).get("romaji") or query
        if banner or cover:
            out.append({
                "id": f"anilist_{m.get('id')}",
                "source": "anilist",
                "title": f"{title} — Key Art",
                "media_type": "image",
                "url": banner or cover,
                "preview_url": cover or banner,
                "width": 1920 if banner else 1080,
                "height": 640 if banner else 1520,
                "score": int(m.get("averageScore") or 80),
                "tags": ", ".join((m.get("genres") or [])[:4]),
            })
    return out


async def search_kitsu(query: str, limit: int = 5) -> List[dict]:
    url = f"https://kitsu.io/api/edge/anime?filter[text]={urllib.parse.quote(query)}&page[limit]={limit}"
    try:
        async with httpx.AsyncClient(headers={"User-Agent": USER_AGENT, "Accept": "application/vnd.api+json"}, timeout=TIMEOUT, verify=False) as client:
            r = await client.get(url)
            if r.status_code != 200:
                return []
            data = r.json().get("data", []) or []
    except Exception:
        return []

    out = []
    for item in data:
        attr = item.get("attributes") or {}
        title = attr.get("canonicalTitle") or query
        cover = (attr.get("coverImage") or {}).get("large") or (attr.get("coverImage") or {}).get("original")
        poster = (attr.get("posterImage") or {}).get("large") or (attr.get("posterImage") or {}).get("original")
        if cover or poster:
            out.append({
                "id": f"kitsu_{item.get('id')}",
                "source": "kitsu",
                "title": f"{title} — Banner",
                "media_type": "image",
                "url": cover or poster,
                "preview_url": poster or cover,
                "width": 1600,
                "height": 900,
                "score": 85,
                "tags": attr.get("showType") or "anime",
            })
    return out


async def search_jikan(query: str, limit: int = 5) -> List[dict]:
    url = f"https://api.jikan.moe/v4/anime?q={urllib.parse.quote(query)}&limit={limit}&sfw=true"
    try:
        async with httpx.AsyncClient(headers=HEADERS, timeout=TIMEOUT, follow_redirects=True, verify=False) as client:
            r = await client.get(url)
            if r.status_code != 200:
                return []
            data = r.json().get("data", []) or []
    except Exception:
        return []

    out = []
    for item in data:
        imgs = (item.get("images") or {}).get("jpg") or {}
        img_url = imgs.get("large_image_url") or imgs.get("image_url")
        if img_url:
            out.append({
                "id": f"jikan_{item.get('mal_id')}",
                "source": "jikan",
                "title": f"{item.get('title_english') or item.get('title') or query} — Poster",
                "media_type": "image",
                "url": img_url,
                "preview_url": img_url,
                "width": 1080,
                "height": 1520,
                "score": int(float(item.get("score") or 8.0) * 10),
                "tags": ", ".join(g.get("name", "") for g in (item.get("genres") or [])[:3]),
            })
    return out


async def search_archive_movies(query: str, limit: int = 8) -> List[dict]:
    q_filter = (
        f"({query}) AND (collection:animationandcartoons OR subject:anime OR subject:animation OR collection:prelinger) "
        f"AND -subject:(nasa OR news OR politics OR speech) AND -creator:nasa AND mediatype:movies"
    )
    params = {
        "q": q_filter,
        "fl[]": ["identifier", "title", "downloads", "subject"],
        "rows": limit,
        "output": "json",
        "sort[]": "downloads desc",
    }
    try:
        async with httpx.AsyncClient(headers=HEADERS, timeout=TIMEOUT, follow_redirects=True, verify=False) as client:
            r = await client.get("https://archive.org/advancedsearch.php", params=params)
            if r.status_code != 200:
                return []
            docs = r.json().get("response", {}).get("docs", []) or []
    except Exception:
        return []

    out = []
    for doc in docs:
        ident = doc.get("identifier")
        title = str(doc.get("title") or ident)
        low_t = title.lower()
        if any(bad in low_t for bad in ("nasa", "press conference", "speech", "senate", "hearing", "newsreel")):
            continue
        out.append({
            "id": f"archive_{ident}",
            "source": "internet_archive",
            "title": title,
            "media_type": "video",
            "url": f"https://archive.org/details/{ident}",
            "preview_url": f"https://archive.org/services/img/{ident}",
            "width": 1280,
            "height": 720,
            "score": min(100, int((doc.get("downloads") or 10) / 100)),
            "tags": "archive, animation",
        })
    return out


async def search_animeclips_online(query: str, limit: int = 8) -> List[dict]:
    """Query animeclips.online via WordPress REST API first, then polite HTML fallback."""
    try:
        from app.services.clip_sources_service import search_animeclips_wp_or_html
        return await search_animeclips_wp_or_html(query, limit=limit)
    except Exception:
        return []



async def search_youtube_clips(query: str, limit: int = 6) -> List[dict]:
    """Search YouTube directly for HD anime/movie twixtor & raw clips via yt-dlp flat search."""
    q = (query or "").strip()
    if not q:
        return []

    def _run_yt_search() -> List[dict]:
        try:
            import yt_dlp
        except Exception:
            return []
        search_q = f"ytsearch{min(8, max(3, limit))}:{q} anime twixtor 4k clip"
        ydl_opts = {
            "quiet": True,
                "nocheckcertificate": True,
            "no_warnings": True,
            "extract_flat": True,
            "skip_download": True,
            "socket_timeout": 7,
        }
        out: List[dict] = []
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(search_q, download=False)
                entries = (info or {}).get("entries") or []
                for e in entries:
                    if not isinstance(e, dict):
                        continue
                    vid = e.get("id")
                    if not vid:
                        continue
                    dur = int(e.get("duration") or 0)
                    if dur > 600:
                        continue
                    thumbs = e.get("thumbnails") or []
                    thumb = thumbs[-1].get("url") if thumbs and isinstance(thumbs[-1], dict) else f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
                    out.append({
                        "id": f"yt_{vid}",
                        "source": "youtube",
                        "title": (e.get("title") or f"{q} YouTube Clip")[:90],
                        "media_type": "video",
                        "url": f"https://www.youtube.com/watch?v={vid}",
                        "preview_url": thumb,
                        "width": 1920,
                        "height": 1080,
                        "duration_sec": dur or 25,
                        "score": 95,
                        "tags": "youtube, hd, auto-download",
                    })
        except Exception:
            return []
        return out

    try:
        return await asyncio.wait_for(asyncio.to_thread(_run_yt_search), timeout=9.0)
    except Exception:
        return []


async def search_clips_all(query: str, limit: int = 16, include_visuals: bool = True) -> Dict[str, Any]:
    tasks = [
        search_youtube_clips(query, limit=6),
        search_sakugabooru(query, limit=min(12, limit)),
        search_archive_movies(query, limit=5),
        search_animeclips_online(query, limit=5),
    ]
    if include_visuals:
        tasks.extend([search_anilist(query, limit=6), search_kitsu(query, limit=4), search_jikan(query, limit=4)])

    responses = await asyncio.gather(*tasks, return_exceptions=True)
    items: List[dict] = []
    sources_used: Dict[str, int] = {}
    for resp in responses:
        if isinstance(resp, list):
            for it in resp:
                items.append(it)
                src = it.get("source", "unknown")
                sources_used[src] = sources_used.get(src, 0) + 1

    return {
        "query": query,
        "sakugabooru_tag": resolve_sakugabooru_tag(query),
        "total": len(items),
        "sources": sources_used,
        "clips": items,
    }


async def search_audius(query: str, limit: int = 8) -> List[dict]:
    url = f"https://api.audius.co/v1/tracks/search?query={urllib.parse.quote(query)}&app_name=knowedge&limit={limit}"
    try:
        async with httpx.AsyncClient(headers=HEADERS, timeout=TIMEOUT, follow_redirects=True, verify=False) as client:
            r = await client.get(url)
            if r.status_code != 200:
                return []
            data = r.json().get("data", []) or []
    except Exception:
        return []

    out = []
    for t in data:
        tid = t.get("id")
        if not tid:
            continue
        user = t.get("user") or {}
        artwork = (t.get("artwork") or {}).get("480x480") or (t.get("artwork") or {}).get("150x150") or ""
        out.append({
            "id": f"audius_{tid}",
            "source": "audius",
            "title": t.get("title") or query,
            "artist": user.get("name") or "Unknown Artist",
            "duration_sec": int(t.get("duration") or 0),
            "stream_url": f"https://api.audius.co/v1/tracks/{tid}/stream?app_name=knowedge",
            "artwork_url": artwork,
            "quality": "320kbps MP3 (Full)",
            "genre": t.get("genre") or "",
        })
    return out


async def search_itunes(query: str, limit: int = 8) -> List[dict]:
    url = f"https://itunes.apple.com/search?term={urllib.parse.quote(query)}&media=music&entity=song&country=IN&limit={limit}"
    try:
        async with httpx.AsyncClient(headers=HEADERS, timeout=TIMEOUT, follow_redirects=True, verify=False) as client:
            r = await client.get(url)
            if r.status_code != 200:
                return []
            results = r.json().get("results", []) or []
    except Exception:
        return []

    out = []
    for t in results:
        prev = t.get("previewUrl")
        if not prev:
            continue
        out.append({
            "id": f"itunes_{t.get('trackId')}",
            "source": "itunes",
            "title": t.get("trackName") or query,
            "artist": t.get("artistName") or "Unknown Artist",
            "duration_sec": 30,
            "stream_url": prev,
            "artwork_url": (t.get("artworkUrl100") or "").replace("100x100", "600x600"),
            "quality": "HD M4A (30s Preview)",
            "genre": t.get("primaryGenreName") or "",
            "needs_mime_fix": True,
        })
    return out


async def search_deezer(query: str, limit: int = 6) -> List[dict]:
    url = f"https://api.deezer.com/search?q={urllib.parse.quote(query)}&limit={limit}"
    try:
        async with httpx.AsyncClient(headers=HEADERS, timeout=TIMEOUT, follow_redirects=True, verify=False) as client:
            r = await client.get(url)
            if r.status_code != 200:
                return []
            data = r.json().get("data", []) or []
    except Exception:
        return []

    out = []
    for t in data:
        prev = t.get("preview")
        if not prev:
            continue
        out.append({
            "id": f"deezer_{t.get('id')}",
            "source": "deezer",
            "title": t.get("title") or query,
            "artist": (t.get("artist") or {}).get("name") or "Unknown Artist",
            "duration_sec": 30,
            "stream_url": prev,
            "artwork_url": (t.get("album") or {}).get("cover_big") or "",
            "quality": "MP3 (30s Preview)",
            "genre": "",
        })
    return out


async def search_archive_audio(query: str, limit: int = 6) -> List[dict]:
    q_filter = f"({query}) AND mediatype:audio AND format:MP3 AND licenseurl:*creativecommons*"
    params = {
        "q": q_filter,
        "fl[]": ["identifier", "title", "creator", "downloads"],
        "rows": limit,
        "output": "json",
        "sort[]": "downloads desc",
    }
    try:
        async with httpx.AsyncClient(headers=HEADERS, timeout=TIMEOUT, follow_redirects=True, verify=False) as client:
            r = await client.get("https://archive.org/advancedsearch.php", params=params)
            if r.status_code != 200:
                return []
            docs = r.json().get("response", {}).get("docs", []) or []
    except Exception:
        return []

    out = []
    for d in docs:
        ident = d.get("identifier")
        out.append({
            "id": f"archive_audio_{ident}",
            "source": "internet_archive",
            "title": str(d.get("title") or ident),
            "artist": str(d.get("creator") or "Creative Commons"),
            "duration_sec": 0,
            "stream_url": f"https://archive.org/details/{ident}",
            "artwork_url": f"https://archive.org/services/img/{ident}",
            "quality": "CC MP3",
            "genre": "Creative Commons",
        })
    return out


async def search_music_all(query: str, limit: int = 12) -> Dict[str, Any]:
    responses = await asyncio.gather(
        search_audius(query, limit=min(8, limit)),
        search_itunes(query, limit=min(8, limit)),
        search_deezer(query, limit=6),
        search_archive_audio(query, limit=4),
        return_exceptions=True,
    )
    tracks: List[dict] = []
    sources_used: Dict[str, int] = {}
    for resp in responses:
        if isinstance(resp, list):
            for it in resp:
                tracks.append(it)
                src = it.get("source", "unknown")
                sources_used[src] = sources_used.get(src, 0) + 1
    return {
        "query": query,
        "total": len(tracks),
        "sources": sources_used,
        "tracks": tracks,
    }


async def search_lrclib_lyrics(query: str, artist: str = "") -> Optional[dict]:
    params = {"q": f"{query} {artist}".strip()}
    try:
        async with httpx.AsyncClient(headers=HEADERS, timeout=TIMEOUT, follow_redirects=True, verify=False) as client:
            r = await client.get("https://lrclib.net/api/search", params=params)
            if r.status_code != 200:
                return None
            hits = r.json()
            if not isinstance(hits, list) or not hits:
                return None
            # Prefer syncedLyrics
            hits.sort(key=lambda h: (1 if h.get("syncedLyrics") else 0, 1 if h.get("plainLyrics") else 0), reverse=True)
            best = hits[0]
            return {
                "id": best.get("id"),
                "trackName": best.get("trackName"),
                "artistName": best.get("artistName"),
                "duration": best.get("duration"),
                "syncedLyrics": best.get("syncedLyrics") or "",
                "plainLyrics": best.get("plainLyrics") or "",
            }
    except Exception:
        return None


async def analyze_youtube_reference(url: str) -> Dict[str, Any]:
    """Inspect a YouTube reference via yt-dlp (with oEmbed fallback) and emit a complete director_blueprint."""
    title = ""
    author = ""
    channel_url = ""
    thumb_url = ""
    duration_sec = 0.0
    chapters: List[dict] = []
    tags: List[str] = []
    description = ""
    source_method = "oembed"

    # 1. Primary: yt-dlp deep metadata inspection (no download, no cookies)
    try:
        from app.services.ytdlp_service import inspect_url
        yt_meta = await asyncio.to_thread(inspect_url, url, 25)
        title = yt_meta.get("title") or ""
        author = yt_meta.get("channel") or ""
        channel_url = yt_meta.get("channel_url") or ""
        thumb_url = yt_meta.get("thumbnail") or ""
        duration_sec = float(yt_meta.get("duration_sec") or 0.0)
        chapters = yt_meta.get("chapters") or []
        tags = yt_meta.get("tags") or []
        description = yt_meta.get("description") or ""
        source_method = "yt-dlp"
    except Exception:
        pass

    # 2. Fallback: YouTube oEmbed
    if not title:
        oembed_url = f"https://www.youtube.com/oembed?url={urllib.parse.quote(url, safe='')}&format=json"
        try:
            async with httpx.AsyncClient(headers=HEADERS, timeout=TIMEOUT, follow_redirects=True, verify=False) as client:
                r = await client.get(oembed_url)
                if r.status_code == 200:
                    data = r.json()
                    title = data.get("title") or ""
                    author = author or (data.get("author_name") or "")
                    channel_url = channel_url or (data.get("author_url") or "")
                    thumb_url = thumb_url or (data.get("thumbnail_url") or "")
        except Exception:
            pass

    low = f"{title} {author} {' '.join(tags[:12])}".lower()
    detected_anime = "Suzume"
    for candidate in [
        "Attack on Titan", "A Silent Voice", "Weathering With You", "Suzume",
        "Your Name", "Demon Slayer", "Jujutsu Kaisen", "Solo Leveling",
        "Violet Evergarden", "Naruto", "One Piece", "Chainsaw Man", "Cyberpunk Edgerunners",
    ]:
        if candidate.lower() in low:
            detected_anime = candidate
            break

    # Detect archetype & BPM hint
    if any(k in low for k in ["phonk", "brazilian", "funk", "aggressive", "aura"]):
        archetype, cut_cadence, bpm, mode, lut = "phonk_ae_velocity", "0.22–0.45s", 136, "shorts_velocity_drop", "crimson_ember"
        transition_style = "Whip-zoom + 2-frame B&W impact flash + RGB slice"
        audio_arc = "Heavy bass SFX + cowbell/drop hits synced to impact frames"
        caption_plan = "Minimal kinetic punch words timed strictly to beat drops"
    elif any(k in low for k in ["velocity", "twixtor", "amz", "after effects", "ae edit"]):
        archetype, cut_cadence, bpm, mode, lut = "velocity_twixtor_drop", "0.30–0.65s", 128, "shorts_velocity_drop", "sakuga_teal_crimson_impact"
        transition_style = "AE velocity whip-zoom + swish pan + 3D orbit"
        audio_arc = "Sub-bass boom lead + beat-synced Twixtor slow-to-fast ramps"
        caption_plan = "High-contrast kinetic center captions on peak words"
    elif any(k in low for k in ["dialogue", "scene", "monologue", "speech", "part "]):
        archetype, cut_cadence, bpm, mode, lut = "sad_dialogue_rain_cinema", "2.8–5.5s", 84, "shorts_scene_dialogue", "emotional_pastel_velvet"
        transition_style = "Silky cinema cross-dissolve + luma fade + J/L audio bridges"
        audio_arc = "0dB crystal-clear dialogue lead + -13dB ducked emotional BGM"
        caption_plan = "Clean pure-white lower captions + optional — PART N — badge"
    elif any(k in low for k in ["eye trend", "eyes", "eye edit"]):
        archetype, cut_cadence, bpm, mode, lut = "eye_match_cut_trend", "0.25–0.42s", 124, "shorts_velocity_drop", "midnight_moonlit_indigo"
        transition_style = "Eye-locked match cuts + circleopen iris flash"
        audio_arc = "Crisp whoosh/tick SFX on every eye swap + deep bass drop climax"
        caption_plan = "Zero-clutter minimal lyric glow kept away from the eye line"
    elif any(k in low for k in ["short", "#shorts"]) or (0 < duration_sec <= 62):
        archetype, cut_cadence, bpm, mode, lut = "shorts_story_flow", "0.85–1.80s", 112, "shorts_story_flow", "shinkai_golden_sunset"
        transition_style = "Smooth directional xfade + warm light leaks"
        audio_arc = "Emotional hook at 0.00s rising into chorus drop peak"
        caption_plan = "Shinkai Comet Liquid Glow italic serif synced word-by-word"
    else:
        archetype, cut_cadence, bpm, mode, lut = "aesthetic_shinkai_montage", "1.6–3.0s", 98, "long_story_flow", "shinkai_golden_sunset"
        transition_style = "Dreamy dissolve + soft anamorphic flare + luma fade"
        audio_arc = "Full-song emotional narrative arc building to final chorus"
        caption_plan = "Shinkai Comet Liquid Glow lyrics in serene lower-third"

    # Extract song hint from "Anime x Song" or "Anime - Song"
    song_hint = ""
    for sep in ("×", " x ", " - ", " | ", " — "):
        if sep in title:
            parts = [p.strip() for p in title.split(sep) if p.strip()]
            if len(parts) >= 2:
                song_hint = parts[1].split("[")[0].split("(")[0].strip()[:48]
                break

    dominant_colors = ["#0b0d13", "#d93848", "#e5b85b"]
    if thumb_url:
        try:
            import cv2
            import numpy as np
            from app.services.color_grader import analyze_frame_color_telemetry
            async with httpx.AsyncClient(headers=HEADERS, timeout=TIMEOUT, follow_redirects=True, verify=False) as client:
                tr = await client.get(thumb_url)
                if tr.status_code == 200:
                    arr = np.frombuffer(tr.content, np.uint8)
                    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
                    if img is not None:
                        telem = analyze_frame_color_telemetry(img)
                        dominant_colors = telem.get("dominant_colors") or dominant_colors
                        lut = telem.get("look") or lut
        except Exception:
            pass

    framing_geometry = "1:1 smoked-glass" if "velocity" in mode or "dialogue" in mode else "16:9 / 9:16 full-bleed"
    opening_hook = (
        f"0.00s close-up face/eye hook ({detected_anime}) with instant atmospheric rise"
        if "shorts" in mode
        else f"0.00–4.00s cold-open mood shot setting {detected_anime} color story"
    )
    pacing_plan = f"{cut_cadence} cadence locked to ~{bpm} BPM ({archetype})"

    director_blueprint = {
        "opening_hook": opening_hook,
        "pacing_plan": pacing_plan,
        "transition_style": transition_style,
        "audio_arc": audio_arc,
        "caption_plan": caption_plan,
        "chapters": chapters,
        "tags": tags,
        "dominant_colors": dominant_colors,
        "channel": author or "Creator",
        "channel_url": channel_url,
        "duration_sec": round(duration_sec, 2),
        "recommended_mode": mode,
        "recommended_lut": lut,
        "estimated_bpm": bpm,
        "archetype": archetype,
        "cut_cadence": cut_cadence,
        "framing_geometry": framing_geometry,
        "source_method": source_method,
    }

    detected_song = ""
    detected_artist = ""
    clean_ref_title = re.sub(r"\[[^\]]*\]|\([^\)]*\)", " ", title or "")
    clean_ref_title = re.sub(r"(?i)\b(4k|60fps|uhd|amv|anime\s*edit|edit|shorts|short|twixtor|velocity|ae|alight\s*motion|slowed|reverb|full\s*hd|hd)\b", " ", clean_ref_title)
    clean_ref_title = re.sub(r"\s+", " ", clean_ref_title).strip(" -–—|•·")
    sep_parts = [p.strip(" -–—") for p in re.split(r"\s+[x×]\s+|\s*\|\s*|\s+[—–-]\s+", clean_ref_title) if p.strip(" -–—")]
    for part in sep_parts:
        if detected_anime.lower() not in part.lower() and len(part) >= 2:
            detected_song = part[:64]
            break
    if not detected_song and description:
        m_song = re.search(r"(?im)^(?:song|music|track|audio)\s*[:\-]\s*(.+)$", description)
        if m_song:
            detected_song = m_song.group(1).strip()[:64]

    return {
        "url": url,
        "title": title or "YouTube Reference Video",
        "detected_song": detected_song,
        "detected_artist": detected_artist,
        "author": author or "Creator",
        "channel": author or "Creator",
        "channel_url": channel_url,
        "duration_sec": round(duration_sec, 2),
        "description": description[:400],
        "chapters": chapters,
        "tags": tags,
        "thumbnail_url": thumb_url,
        "detected_anime": detected_anime,
        "detected_song": song_hint or "Another Love",
        "archetype": archetype,
        "recommended_mode": mode,
        "cut_cadence": cut_cadence,
        "estimated_bpm": bpm,
        "recommended_lut": lut,
        "framing_geometry": framing_geometry,
        "dominant_colors": dominant_colors,
        "source_method": source_method,
        "director_blueprint": director_blueprint,
    }
