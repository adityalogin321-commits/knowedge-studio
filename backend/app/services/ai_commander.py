"""High-Intelligence AI Director Commander for knowedge Studio (v4.0.0).

Understands English + Hinglish natural language, reads pasted YouTube links,
inspects current studio state, and emits concrete executable actions that
control the entire knowedge Studio website end-to-end:
  - set_state (mode, animeTitle, characterArc, songTitle, artistName, mood, lut, captionStyle, partBadge, targetDurationSec, seamlessLoop, relatedVideoCta)
  - analyze_reference (live YouTube link DNA analysis + auto-apply)
  - fetch_clips (smart 6-10 partial-segment clip auto-fetch)
  - download_song (auto-download song + beat/drop + English-script lyrics)
  - auto_edit (3-Act beat-synced AI timeline cut director)
  - generate_thumbnails (5 real-artwork 4K Zero-Logo thumbnails)
  - generate_seo (unique Power SEO kit)
  - start_render (full 60fps master render + Shorts No-Music MP4)
  - navigate (/studio/style, /studio/clips, /studio/audio, /studio/editor, /studio/export)
"""
import re
from typing import Any, Dict, List, Optional

from app.services.media_proxy import analyze_youtube_reference


_YT_URL_RE = re.compile(
    r"(https?://(?:www\.|m\.)?(?:youtube\.com/(?:watch\?v=|shorts/)|youtu\.be/)[^\s\"'<>]+)",
    re.IGNORECASE,
)

_KNOWN_ANIME = [
    "Your Name", "Kimi no Na wa", "Suzume", "Weathering With You", "A Silent Voice",
    "Jujutsu Kaisen", "Demon Slayer", "Kimetsu no Yaiba", "Attack on Titan",
    "Solo Leveling", "Naruto", "Naruto Shippuden", "One Piece", "Bleach",
    "Chainsaw Man", "Death Note", "Vinland Saga", "Cyberpunk Edgerunners",
    "Violet Evergarden", "Oshi no Ko", "Frieren", "Dandadan", "Blue Lock",
    "My Hero Academia", "Tokyo Revengers", "Dragon Ball", "One Punch Man",
    "Hunter x Hunter", "Fullmetal Alchemist", "Steins Gate", "Code Geass",
    "Tokyo Ghoul", "Spirited Away", "I Want to Eat Your Pancreas", "5 Centimeters Per Second",
    "The Garden of Words", "Grave of the Fireflies", "Mahavatar Narsimha", "Buddha 2",
]

_KNOWN_CHARACTERS = [
    "Gojo Satoru", "Gojo", "Sukuna", "Itadori", "Megumi", "Toji",
    "Tanjiro", "Zenitsu", "Rengoku", "Nezuko", "Akaza", "Muzan",
    "Eren Yeager", "Eren", "Levi", "Mikasa", "Sung Jinwoo", "Jinwoo",
    "Naruto", "Sasuke", "Itachi", "Madara", "Kakashi", "Obito", "Pain",
    "Luffy", "Zoro", "Sanji", "Shanks", "Ichigo", "Aizen", "Saitama",
    "Taki", "Mitsuha", "Suzume", "Shoya", "Shoko", "Thorfinn", "Violet",
    "Denji", "Makima", "Lelouch", "Light Yagami", "Kaneki", "Goku", "Vegeta",
]


def _extract_mode(low: str) -> Optional[str]:
    is_shorts = any(k in low for k in ["short", "shorts", "reel", "reels", "9:16", "vertical"])
    is_long = any(k in low for k in ["long", "16:9", "landscape", "full song", "full video", "widescreen"])

    is_opt3 = any(k in low for k in ["option 3", "opt 3", "scene dialogue", "dialogue mode", "dialogue edit", "pure dialogue", "movie scene"])
    is_opt2 = any(k in low for k in ["option 2", "opt 2", "velocity", "phonk", "high impact", "ae edit", "amz", "fast cut", "hard edit", "beat drop edit", "1:1"])
    is_opt1 = any(k in low for k in ["option 1", "opt 1", "story flow", "storyflow", "emotional story", "smooth story"])

    if is_shorts:
        if is_opt3:
            return "shorts_scene_dialogue"
        if is_opt2:
            return "shorts_velocity_drop"
        if is_opt1:
            return "shorts_story_flow"
        return "shorts_velocity_drop"
    if is_long:
        if is_opt3:
            return "long_scene_dialogue"
        if is_opt2:
            return "long_high_impact"
        return "long_story_flow"
    if is_opt3:
        return "shorts_scene_dialogue"
    if is_opt2:
        return "shorts_velocity_drop"
    if is_opt1:
        return "long_story_flow"
    return None


def _extract_lut(low: str) -> Optional[str]:
    if any(k in low for k in ["original color", "no filter", "natural color", "raw color", "don't change color", "no lut"]):
        return "natural_original"
    if any(k in low for k in ["shinkai", "sunset", "golden hour", "twilight"]):
        return "shinkai_golden_sunset"
    if any(k in low for k in ["midnight", "indigo", "moonlit", "blue night"]):
        return "midnight_moonlit_indigo"
    if any(k in low for k in ["sakuga", "crimson", "red aura", "dark aura", "phonk"]):
        return "sakuga_teal_crimson_impact"
    if any(k in low for k in ["pastel", "velvet", "sakura", "soft pink", "dreamy"]):
        return "emotional_pastel_velvet"
    if any(k in low for k in ["emerald", "daylight", "green"]):
        return "daylight_film_emerald"
    if any(k in low for k in ["imax", "teal orange", "teal and orange"]):
        return "epic_teal_orange_imax"
    return None


def _extract_mood(low: str) -> Optional[str]:
    for mood, keys in [
        ("emotional", ["emotional", "sad", "cry", "heartbreak", "touching", "dukhi"]),
        ("romantic", ["romantic", "love", "pyaar", "ishq", "couple"]),
        ("intense", ["intense", "hype", "aggressive", "phonk", "badass", "action", "fight", "mass"]),
        ("epic", ["epic", "goosebumps", "god mode", "awakened", "legendary"]),
        ("nostalgic", ["nostalgic", "memories", "yaadein", "childhood"]),
        ("melancholic", ["melancholic", "lonely", "dark", "rain"]),
    ]:
        if any(k in low for k in keys):
            return mood
    return None


def _extract_anime_and_char(text: str) -> Dict[str, str]:
    out: Dict[str, str] = {}
    low = text.lower()
    for a in sorted(_KNOWN_ANIME, key=len, reverse=True):
        if a.lower() in low:
            out["animeTitle"] = a
            break
    for ch in sorted(_KNOWN_CHARACTERS, key=len, reverse=True):
        if re.search(rf"\b{re.escape(ch.lower())}\b", low):
            out["characterArc"] = ch
            break
    # Explicit pattern: "anime: X" or "of X with"
    if "animeTitle" not in out:
        m = re.search(r"(?i)\b(?:anime|movie|show|topic)\s*(?:is|:|=|-)\s*([A-Za-z0-9 &:'\-]{2,40})", text)
        if m:
            out["animeTitle"] = m.group(1).strip(" .,!?")
    return out


def _extract_song(text: str) -> Optional[str]:
    patterns = [
        r"(?i)\b(?:song|music|track|gaana|audio)\s*(?:is|:|=|-)\s*[\"']?([^\"',.\n]{2,55})[\"']?",
        r"(?i)\b(?:with|on|to)\s+[\"']([^\"']{2,55})[\"']\s*(?:song|music|track)?",
        r"(?i)\b(?:with|song)\s+([A-Za-z0-9 &'\-]{2,42}?)\s+(?:song|track|music|gaana)\b",
        r"(?i)\b(?:download|use|play|add|set)\s+(?:the\s+)?(?:song|track|music)\s+([A-Za-z0-9 &'\-]{2,45})",
    ]
    for pat in patterns:
        m = re.search(pat, text)
        if m:
            cand = m.group(1).strip(" .,!?-")
            if cand and cand.lower() not in ("a", "the", "my", "this", "that", "new", "best"):
                return cand
    return None


async def plan_ai_studio_command(
    message: str,
    current_state: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Parse user intent + optional YouTube link and emit concrete studio control actions."""
    msg = (message or "").strip()
    low = msg.lower()
    st = current_state or {}

    actions: List[Dict[str, Any]] = []
    state_patch: Dict[str, Any] = {}
    replies: List[str] = []

    # 1. Live YouTube Link Analysis if any URL is pasted in chat!
    yt_match = _YT_URL_RE.search(msg)
    ref_analysis = None
    if yt_match:
        yt_url = yt_match.group(1).rstrip(".,!?)")
        try:
            ref_analysis = await analyze_youtube_reference(yt_url)
            if ref_analysis:
                rec_mode = ref_analysis.get("recommended_mode")
                bp = ref_analysis.get("director_blueprint") or {}
                if rec_mode:
                    state_patch["mode"] = rec_mode
                if ref_analysis.get("recommended_lut"):
                    state_patch["lut"] = ref_analysis["recommended_lut"]
                if ref_analysis.get("detected_anime"):
                    state_patch["animeTitle"] = ref_analysis["detected_anime"]
                if ref_analysis.get("detected_song"):
                    state_patch["songTitle"] = ref_analysis["detected_song"]
                if bp.get("target_duration_sec"):
                    state_patch["targetDurationSec"] = bp["target_duration_sec"]
                state_patch["referenceAnalysis"] = ref_analysis
                actions.append({
                    "type": "apply_reference",
                    "label": f"Analyzed YouTube link: {str(ref_analysis.get('title') or yt_url)[:52]}",
                    "analysis": ref_analysis,
                })
                replies.append(
                    f"Analyzed your YouTube reference **{ref_analysis.get('title') or 'Video'}** "
                    f"and matched its pacing/style (`{rec_mode or 'auto'}`)."
                )
        except Exception as e:
            replies.append(f"Checked your link, but YouTube metadata returned: {str(e)[:120]}. Still applying your other instructions.")

    # 2. Extract explicit studio parameters from natural language / Hinglish
    mode = _extract_mode(low)
    if mode:
        state_patch["mode"] = mode

    lut = _extract_lut(low)
    if lut:
        state_patch["lut"] = lut

    mood = _extract_mood(low)
    if mood:
        state_patch["mood"] = mood

    ac = _extract_anime_and_char(msg)
    if ac.get("animeTitle"):
        state_patch["animeTitle"] = ac["animeTitle"]
    if ac.get("characterArc"):
        state_patch["characterArc"] = ac["characterArc"]

    song = _extract_song(msg)
    if song:
        state_patch["songTitle"] = song

    # Part badge (Mystery Part-Number Lock)
    m_part = re.search(r"(?i)\bpart\s*(\d+)\b", msg)
    if m_part:
        state_patch["partBadge"] = f"— PART {m_part.group(1)} —"

    # Duration
    m_dur = re.search(r"(?i)\b(\d{1,3})\s*(?:sec|secs|seconds|s)\b", msg)
    if m_dur:
        d_val = int(m_dur.group(1))
        eff_mode = state_patch.get("mode") or st.get("mode") or "shorts_velocity_drop"
        if str(eff_mode).startswith("shorts_"):
            d_val = max(8, min(58, d_val))
        else:
            d_val = max(10, min(600, d_val))
        state_patch["targetDurationSec"] = d_val

    # Toggles
    if any(k in low for k in ["seamless loop", "loop ending", "infinite loop"]):
        state_patch["seamlessLoop"] = True
    if any(k in low for k in ["related video cta", "watch full video cta", "spin-off cta", "spinoff cta"]):
        state_patch["relatedVideoCta"] = True
    if any(k in low for k in ["no captions", "remove captions", "disable captions", "hide lyrics"]):
        state_patch["captionStyle"] = "none"
    elif any(k in low for k in ["kinetic caption", "ae caption", "kinetic lyrics"]):
        state_patch["captionStyle"] = "ae_kinetic"
    elif any(k in low for k in ["shinkai caption", "comet caption", "clean caption"]):
        state_patch["captionStyle"] = "shinkai_comet"

    if state_patch:
        actions.append({
            "type": "set_state",
            "label": "Updated studio settings (" + ", ".join(k for k in state_patch.keys() if k != "referenceAnalysis") + ")",
            "patch": state_patch,
        })

    eff_anime = str(state_patch.get("animeTitle") or st.get("animeTitle") or "").strip()
    eff_song = str(state_patch.get("songTitle") or st.get("songTitle") or "").strip()
    eff_mode = str(state_patch.get("mode") or st.get("mode") or "shorts_velocity_drop")

    # Detect full pipeline request ("make full edit", "do everything", "sab kuch kar do", "complete video")
    is_full_auto = any(k in low for k in [
        "full edit", "full auto", "do everything", "do all steps", "make the video",
        "create the video", "sab kuch", "poora edit", "complete edit", "build the whole",
        "make a short", "make a video", "make an edit", "bana do", "banado",
    ])

    # 3. Clip count & Smart Partial-Segment Clip Fetch
    m_cnt = re.search(r"(?i)\b(\d{1,2})\s*clips?\b", msg)
    clip_count = max(3, min(10, int(m_cnt.group(1)))) if m_cnt else 6
    want_clips = is_full_auto or any(k in low for k in ["fetch clip", "grab clip", "get clip", "download clip", "find clip", "clips lao", "clips lo"])
    if want_clips and eff_anime:
        actions.append({
            "type": "fetch_clips",
            "label": f"Smart-fetching {clip_count} trimmed HD clips for {eff_anime}",
            "query": eff_anime,
            "count": clip_count,
            "smart_clip_sec": 6.0,
        })

    # 4. Song auto-download & lyrics sync
    want_song = is_full_auto or any(k in low for k in ["download song", "get song", "fetch song", "sync song", "add song", "load song", "song lao", "gaana"])
    if want_song and eff_song:
        actions.append({
            "type": "download_song",
            "label": f"Downloading & analyzing song: {eff_song}",
            "query_or_url": eff_song,
        })

    # 5. AI Auto-Edit (3-Act Timeline)
    want_auto_edit = is_full_auto or any(k in low for k in ["auto edit", "auto-edit", "build timeline", "cut timeline", "arrange clips", "edit timeline"])
    if want_auto_edit:
        actions.append({
            "type": "auto_edit",
            "label": "Running AI 3-Act Beat-Synced Timeline Director",
        })

    # 6. Thumbnails (5 Real-Artwork 4K Wallpapers)
    want_thumbs = is_full_auto or any(k in low for k in ["thumbnail", "thumbnails", "wallpaper", "wallpapers", "poster", "cover"])
    if want_thumbs:
        actions.append({
            "type": "generate_thumbnails",
            "label": f"Generating 5 Zero-Logo 4K anime thumbnails for {eff_anime or 'project'}",
        })

    # 7. SEO Kit
    want_seo = is_full_auto or any(k in low for k in ["seo", "title", "description", "tags", "hashtags", "publish kit"])
    if want_seo:
        actions.append({
            "type": "generate_seo",
            "label": "Generating unique YouTube SEO kit (titles, description, tags)",
        })

    # 8. Render Video
    want_render = any(k in low for k in ["render", "export video", "export mp4", "final video", "start render", "render kar"])
    if want_render:
        actions.append({
            "type": "start_render",
            "label": "Launching 60FPS studio render in background",
        })

    # 9. Smart Navigation
    nav_target = None
    if any(k in low for k in ["go to export", "open export", "step 5"]) or want_render or want_thumbs or want_seo:
        nav_target = "/studio/export"
    elif any(k in low for k in ["go to editor", "open editor", "timeline", "step 4"]) or want_auto_edit:
        nav_target = "/editor"
    elif any(k in low for k in ["go to audio", "open audio", "lyrics", "step 3"]) or (want_song and not want_clips):
        nav_target = "/studio/audio"
    elif any(k in low for k in ["go to clips", "open clips", "step 2"]) or want_clips:
        nav_target = "/studio/clips"
    elif any(k in low for k in ["go to style", "open style", "step 1"]):
        nav_target = "/studio/style"

    if nav_target:
        actions.append({
            "type": "navigate",
            "label": f"Opening {nav_target.replace('/studio/', 'Step: ').title()}",
            "path": nav_target,
        })

    # Build concise, helpful reply
    if not actions:
        reply_text = (
            "Tell me what you want to build and I'll control the studio for you — for example:\n"
            "• \"Make a Shorts Option 2 edit of Jujutsu Kaisen Gojo with Kesariya song, grab 6 clips, and make thumbnails + SEO\"\n"
            "• \"Analyze https://youtube.com/shorts/... and match its style\"\n"
            "• \"Switch to Long Story-Flow, set Original Color, and render the video\""
        )
    else:
        summary_bits = [a["label"] for a in actions]
        if replies:
            reply_text = " ".join(replies) + "\n\nExecuting:\n• " + "\n• ".join(summary_bits)
        else:
            reply_text = "On it! Controlling the studio now:\n• " + "\n• ".join(summary_bits)

    return {
        "reply": reply_text,
        "actions": actions,
        "mode": eff_mode,
        "anime_title": eff_anime,
        "song_title": eff_song,
    }
