"""Autonomous 24/7 Cloud Self-Learning Trend Engine for knowedge Studio (v14).

Runs continuously in a background daemon thread on Cloud (Render) and PC Power,
even when the browser tab is closed. Periodically fetches live trending anime
(AniList GraphQL + Jikan/MAL) and trending edit music (Audius / iTunes), persists
learned trends into storage/autonomous_brain.json, and generates fresh, non-repeating
unique video ideas across all 6 knowedge-channel-skill modes every time.
"""
import hashlib
import json
import random
import ssl
import threading
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.config import STORAGE_DIR, USER_AGENT

BRAIN_FILE = STORAGE_DIR / "autonomous_brain.json"
LEARN_INTERVAL_SEC = 45 * 60
_SSL_CTX = ssl._create_unverified_context()  # Auto-learn every 45 minutes in background

_LOCK = threading.Lock()
_STARTED = False

ALL_6_MODE_META = [
    {
        "mode": "long_story_flow",
        "label": "Long-Form Option 1 · Story-Flow",
        "lut": "shinkai_golden_sunset",
        "caption_style": "shinkai_comet",
        "angle": "Full-song emotional journey with silky 1.8–3.0s cuts and golden sunset atmosphere",
    },
    {
        "mode": "long_high_impact",
        "label": "Long-Form Option 2 · High-Impact (2.39:1)",
        "lut": "sakuga_teal_crimson_impact",
        "caption_style": "ae_kinetic",
        "angle": "2.39:1 IMAX anamorphic sakuga climax synced to the heaviest bass drop",
    },
    {
        "mode": "long_scene_dialogue",
        "label": "Long-Form Option 3 · Pure Scene-Dialogue",
        "lut": "emotional_pastel_velvet",
        "caption_style": "clean_dialogue",
        "angle": "Unbroken theatrical dialogue storytelling with -13dB ambient BGM ducking",
    },
    {
        "mode": "shorts_story_flow",
        "label": "Shorts Option 1 · Story-Flow (9:16)",
        "lut": "shinkai_golden_sunset",
        "caption_style": "shinkai_comet",
        "angle": "0.00s emotional eye-contact hook into a soaring chorus reveal",
    },
    {
        "mode": "shorts_velocity_drop",
        "label": "Shorts Option 2 · Velocity-Drop (1:1)",
        "lut": "crimson_ember",
        "caption_style": "ae_kinetic",
        "angle": "Locked 1:1 smoked-glass frame with Twixtor speed-ramps on every beat hit",
    },
    {
        "mode": "shorts_scene_dialogue",
        "label": "Shorts Option 3 · Pure Dialogue (1:1)",
        "lut": "midnight_moonlit_indigo",
        "caption_style": "clean_dialogue",
        "angle": "Raw iconic quote in locked 1:1 smoked-glass cinema with pure white lower-lane subs",
    },
]

FALLBACK_ANIME = [
    {"title": "Solo Leveling", "genre": "Action", "score": 88, "arc": "Arise Shadow Monarch"},
    {"title": "Frieren: Beyond Journey's End", "genre": "Emotional", "score": 91, "arc": "Memories of Himmel"},
    {"title": "Jujutsu Kaisen", "genre": "Action", "score": 87, "arc": "Shibuya Incident"},
    {"title": "Suzume", "genre": "Emotional", "score": 85, "arc": "Ever-After Doorway"},
    {"title": "Demon Slayer", "genre": "Action", "score": 86, "arc": "Infinity Castle"},
    {"title": "Attack on Titan", "genre": "Drama", "score": 90, "arc": "Freedom & The Rumbling"},
    {"title": "Dandadan", "genre": "Action", "score": 86, "arc": "Turbo Granny Awakening"},
    {"title": "Your Name", "genre": "Emotional", "score": 89, "arc": "Katawaredoki Twilight"},
    {"title": "Vinland Saga", "genre": "Dialogue", "score": 88, "arc": "I Have No Enemies"},
    {"title": "Chainsaw Man", "genre": "Action", "score": 85, "arc": "Reze & Darkness Devil"},
    {"title": "Violet Evergarden", "genre": "Emotional", "score": 89, "arc": "Letters Across Time"},
    {"title": "Blue Lock", "genre": "Action", "score": 84, "arc": "Egoist Flow State"},
]

FALLBACK_SONGS = [
    {"title": "Royalty", "artist": "Egzod & Maestro Chives (NCS)", "mood": "epic", "bpm": 110},
    {"title": "Skyfall", "artist": "Adele (Cinema Edit)", "mood": "dramatic", "bpm": 76},
    {"title": "Another Love", "artist": "Tom Odell", "mood": "emotional", "bpm": 123},
    {"title": "Memory Reboot", "artist": "VØJ & Narvent", "mood": "nostalgic", "bpm": 100},
    {"title": "Churake", "artist": "Vilen", "mood": "intense", "bpm": 128},
    {"title": "Sparkle", "artist": "RADWIMPS", "mood": "emotional", "bpm": 116},
    {"title": "Interstellar Main Theme", "artist": "Hans Zimmer", "mood": "dialogue", "bpm": 88},
    {"title": "Mortals", "artist": "Warriyo (NCS)", "mood": "action", "bpm": 128},
    {"title": "Past Lives", "artist": "sapientdream", "mood": "emotional", "bpm": 110},
    {"title": "Metamorphosis", "artist": "INTERWORLD", "mood": "velocity", "bpm": 135},
    {"title": "After Dark", "artist": "Mr.Kitty", "mood": "midnight", "bpm": 140},
    {"title": "Suzume", "artist": "RADWIMPS feat. Toaka", "mood": "emotional", "bpm": 96},
]

HOOK_TEMPLATES = [
    "Why {anime}'s {arc} hits differently at 2 AM",
    "The exact 3-second frame that broke {anime} fans",
    "{anime} × {song} — Pure 4K60 Goosebumps",
    "When {anime} stops being an anime and becomes cinema",
    "POV: You finally understand {arc} in {anime}",
    "One scene from {anime} that never leaves your head",
    "{anime} — {arc} (4K60 Cinema Cut)",
]


def _default_brain() -> Dict[str, Any]:
    return {
        "cycles_completed": 0,
        "last_learned_at": None,
        "last_sources": [],
        "trending_anime": list(FALLBACK_ANIME),
        "trending_songs": list(FALLBACK_SONGS),
        "seen_hashes": [],
        "unique_ideas_generated": 0,
    }


def _load_brain() -> Dict[str, Any]:
    if BRAIN_FILE.exists():
        try:
            data = json.loads(BRAIN_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                base = _default_brain()
                base.update(data)
                return base
        except Exception:
            pass
    return _default_brain()


def _save_brain(data: Dict[str, Any]) -> None:
    try:
        BRAIN_FILE.parent.mkdir(parents=True, exist_ok=True)
        BRAIN_FILE.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass


def _fetch_anilist_trending() -> List[Dict[str, Any]]:
    query = """
    query {
      Page(page: 1, perPage: 16) {
        media(type: ANIME, sort: TRENDING_DESC) {
          title { english romaji }
          genres
          averageScore
        }
      }
    }
    """
    payload = json.dumps({"query": query}).encode("utf-8")
    req = urllib.request.Request(
        "https://graphql.anilist.co",
        data=payload,
        headers={"Content-Type": "application/json", "User-Agent": USER_AGENT},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=10, context=_SSL_CTX) as r:
        data = json.loads(r.read().decode("utf-8", errors="ignore"))
    items = (((data or {}).get("data") or {}).get("Page") or {}).get("media") or []
    out: List[Dict[str, Any]] = []
    for m in items:
        t = m.get("title") or {}
        name = (t.get("english") or t.get("romaji") or "").strip()
        if not name:
            continue
        genres = m.get("genres") or ["Anime"]
        out.append({
            "title": name,
            "genre": str(genres[0]),
            "score": int(m.get("averageScore") or 82),
            "arc": f"{genres[0]} Peak Climax",
        })
    return out


def _fetch_jikan_airing() -> List[Dict[str, Any]]:
    req = urllib.request.Request(
        "https://api.jikan.moe/v4/top/anime?filter=airing&limit=10",
        headers={"User-Agent": USER_AGENT},
    )
    with urllib.request.urlopen(req, timeout=10, context=_SSL_CTX) as r:
        data = json.loads(r.read().decode("utf-8", errors="ignore"))
    out: List[Dict[str, Any]] = []
    for m in (data or {}).get("data") or []:
        name = (m.get("title_english") or m.get("title") or "").strip()
        if not name:
            continue
        genres = [g.get("name") for g in (m.get("genres") or []) if g.get("name")]
        out.append({
            "title": name,
            "genre": genres[0] if genres else "Trending",
            "score": int(round(float(m.get("score") or 8.2) * 10)),
            "arc": "Season Hype Moment",
        })
    return out


def _fetch_audius_trending_songs() -> List[Dict[str, Any]]:
    req = urllib.request.Request(
        "https://discoveryprovider.audius.co/v1/tracks/trending?limit=12&app_name=knowedge_studio",
        headers={"User-Agent": USER_AGENT},
    )
    with urllib.request.urlopen(req, timeout=10, context=_SSL_CTX) as r:
        data = json.loads(r.read().decode("utf-8", errors="ignore"))
    out: List[Dict[str, Any]] = []
    for tr in (data or {}).get("data") or []:
        title = str(tr.get("title") or "").strip()
        artist = str((tr.get("user") or {}).get("name") or "Trending Artist").strip()
        if not title or len(title) > 60:
            continue
        out.append({
            "title": title,
            "artist": artist,
            "mood": str(tr.get("mood") or tr.get("genre") or "trending").lower(),
            "bpm": 124,
        })
    return out


def run_learning_cycle() -> Dict[str, Any]:
    """Fetch live internet trends and merge into persistent autonomous brain."""
    discovered_anime: List[Dict[str, Any]] = []
    discovered_songs: List[Dict[str, Any]] = []
    sources: List[str] = []

    try:
        al = _fetch_anilist_trending()
        if al:
            discovered_anime.extend(al)
            sources.append(f"AniList ({len(al)})")
    except Exception:
        pass

    try:
        jk = _fetch_jikan_airing()
        if jk:
            discovered_anime.extend(jk)
            sources.append(f"MyAnimeList ({len(jk)})")
    except Exception:
        pass

    try:
        au = _fetch_audius_trending_songs()
        if au:
            discovered_songs.extend(au)
            sources.append(f"Audius ({len(au)})")
    except Exception:
        pass

    with _LOCK:
        brain = _load_brain()
        # Deduplicate anime by lowercase title, keeping freshest first
        seen_a = set()
        merged_a: List[Dict[str, Any]] = []
        for item in discovered_anime + brain.get("trending_anime", []) + FALLBACK_ANIME:
            key = item["title"].strip().lower()
            if key and key not in seen_a:
                seen_a.add(key)
                merged_a.append(item)
        brain["trending_anime"] = merged_a[:48]

        seen_s = set()
        merged_s: List[Dict[str, Any]] = []
        for item in discovered_songs + brain.get("trending_songs", []) + FALLBACK_SONGS:
            key = item["title"].strip().lower()
            if key and key not in seen_s:
                seen_s.add(key)
                merged_s.append(item)
        brain["trending_songs"] = merged_s[:48]

        brain["cycles_completed"] = int(brain.get("cycles_completed", 0)) + 1
        brain["last_learned_at"] = datetime.now(timezone.utc).isoformat()
        brain["last_sources"] = sources or ["Built-in Curated Pool"]
        _save_brain(brain)
        return get_autonomous_status()


def get_autonomous_status() -> Dict[str, Any]:
    with _LOCK:
        brain = _load_brain()
        return {
            "running": _STARTED,
            "cycles_completed": brain.get("cycles_completed", 0),
            "last_learned_at": brain.get("last_learned_at"),
            "last_sources": brain.get("last_sources", []),
            "total_anime_learned": len(brain.get("trending_anime", [])),
            "total_songs_learned": len(brain.get("trending_songs", [])),
            "unique_ideas_generated": brain.get("unique_ideas_generated", 0),
        }


def get_unique_recommendations(count: int = 6) -> List[Dict[str, Any]]:
    """Synthesize fresh, non-repeating unique edit ideas covering all 6 channel modes."""
    count = max(1, min(12, int(count)))
    with _LOCK:
        brain = _load_brain()
        anime_pool = list(brain.get("trending_anime") or FALLBACK_ANIME)
        song_pool = list(brain.get("trending_songs") or FALLBACK_SONGS)
        seen_hashes: List[str] = list(brain.get("seen_hashes") or [])
        seen_set = set(seen_hashes)

        rng = random.Random(time.time_ns())
        rng.shuffle(anime_pool)
        rng.shuffle(song_pool)

        ideas: List[Dict[str, Any]] = []
        for idx in range(count):
            mode_cfg = ALL_6_MODE_META[idx % len(ALL_6_MODE_META)]
            chosen_a = None
            chosen_s = None
            combo_hash = ""
            # Pick a never-before-recommended (anime, song, mode) combo
            for _ in range(40):
                a = rng.choice(anime_pool)
                s = rng.choice(song_pool)
                h = hashlib.md5(f"{a['title']}|{s['title']}|{mode_cfg['mode']}".lower().encode()).hexdigest()[:10]
                if h not in seen_set:
                    chosen_a, chosen_s, combo_hash = a, s, h
                    break
            if not chosen_a:
                # Reset history once exhausted so fresh combinations resume cleanly
                seen_hashes.clear()
                seen_set.clear()
                chosen_a = anime_pool[idx % len(anime_pool)]
                chosen_s = song_pool[idx % len(song_pool)]
                combo_hash = hashlib.md5(f"{chosen_a['title']}|{chosen_s['title']}|{mode_cfg['mode']}|{time.time_ns()}".encode()).hexdigest()[:10]

            seen_hashes.append(combo_hash)
            seen_set.add(combo_hash)
            hook = rng.choice(HOOK_TEMPLATES).format(
                anime=chosen_a["title"],
                arc=chosen_a.get("arc") or "Peak Moment",
                song=chosen_s["title"],
            )
            ideas.append({
                "id": f"auto_{combo_hash}",
                "anime": chosen_a["title"],
                "arc": chosen_a.get("arc") or chosen_a.get("genre", "Cinema Arc"),
                "genre": chosen_a.get("genre", "Anime"),
                "score": chosen_a.get("score", 85),
                "song": chosen_s["title"],
                "artist": chosen_s.get("artist", ""),
                "mode": mode_cfg["mode"],
                "mode_label": mode_cfg["label"],
                "lut": mode_cfg["lut"],
                "caption_style": mode_cfg["caption_style"],
                "hook": hook,
                "angle": mode_cfg["angle"],
                "director_prompt": f"{mode_cfg['label']}, {mode_cfg['angle']}, LUT {mode_cfg['lut']}",
            })

        brain["seen_hashes"] = seen_hashes[-300:]
        brain["unique_ideas_generated"] = int(brain.get("unique_ideas_generated", 0)) + len(ideas)
        _save_brain(brain)
        return ideas


def start_autonomous_learner() -> None:
    """Start the 24/7 background self-learning daemon thread (idempotent)."""
    global _STARTED
    if _STARTED:
        return
    _STARTED = True

    def _loop():
        # Initial quick learn 3 seconds after server boot
        time.sleep(3)
        while True:
            try:
                run_learning_cycle()
            except Exception:
                pass
            time.sleep(LEARN_INTERVAL_SEC)

    threading.Thread(target=_loop, daemon=True, name="knowedge-autonomous-learner").start()
