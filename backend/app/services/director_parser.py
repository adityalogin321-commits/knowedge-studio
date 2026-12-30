"""AI Director & Natural-Language Edit Modifier for knowedge Studio (v13).

Trained on all 6 knowedge-channel-skill modes (Long-Form Options 1–3 & Shorts Options 1–3),
color grading, caption choreography, pacing, framing, and live Editor modifications.
"""
import re
from typing import Any, Dict, List


MODE_PROFILES: Dict[str, Dict[str, Any]] = {
    "long_story_flow": {
        "lut": "shinkai_golden_sunset",
        "caption_style": "shinkai_comet",
        "min_cut_sec": 1.6,
        "max_cut_sec": 3.2,
        "target_duration_sec": 180.0,
        "framing": "full_bleed_16x9",
        "enable_velocity_ramp": False,
        "label": "Long-Form Option 1 · Story-Flow (16:9 Full Song)",
    },
    "long_high_impact": {
        "lut": "sakuga_teal_crimson_impact",
        "caption_style": "ae_kinetic",
        "min_cut_sec": 0.45,
        "max_cut_sec": 1.0,
        "target_duration_sec": 52.0,
        "framing": "widescreen_239",
        "enable_velocity_ramp": True,
        "label": "Long-Form Option 2 · High-Impact (16:9 · 2.39:1)",
    },
    "long_scene_dialogue": {
        "lut": "emotional_pastel_velvet",
        "caption_style": "clean_dialogue",
        "min_cut_sec": 4.2,
        "max_cut_sec": 6.2,
        "target_duration_sec": 180.0,
        "framing": "full_bleed_16x9",
        "enable_velocity_ramp": False,
        "music_duck_db": -13,
        "label": "Long-Form Option 3 · Pure Scene-Dialogue (16:9)",
    },
    "shorts_story_flow": {
        "lut": "shinkai_golden_sunset",
        "caption_style": "shinkai_comet",
        "min_cut_sec": 0.85,
        "max_cut_sec": 1.85,
        "target_duration_sec": 28.0,
        "framing": "full_bleed_9x16",
        "enable_velocity_ramp": False,
        "label": "Shorts Option 1 · Story-Flow (9:16 Full-Bleed)",
    },
    "shorts_velocity_drop": {
        "lut": "sakuga_teal_crimson_impact",
        "caption_style": "ae_kinetic",
        "min_cut_sec": 0.25,
        "max_cut_sec": 0.55,
        "target_duration_sec": 28.0,
        "framing": "square_1x1_smoked_glass",
        "enable_velocity_ramp": True,
        "label": "Shorts Option 2 · Velocity-Drop (1:1 Smoked-Glass)",
    },
    "shorts_scene_dialogue": {
        "lut": "midnight_moonlit_indigo",
        "caption_style": "clean_dialogue",
        "min_cut_sec": 2.2,
        "max_cut_sec": 5.2,
        "target_duration_sec": 46.0,
        "framing": "square_1x1_smoked_glass",
        "enable_velocity_ramp": False,
        "music_duck_db": -13,
        "label": "Shorts Option 3 · Pure Scene-Dialogue (1:1 Smoked-Glass)",
    },
}


def parse_director_instructions(text: str, base_mode: str = "long_story_flow") -> Dict[str, Any]:
    raw = (text or "").strip()
    low = raw.lower()
    overrides: Dict[str, Any] = {
        "raw": raw,
        "rules_applied": [],
        "mode": None,
        "language": None,
        "cut_speed": None,
        "min_cut_sec": None,
        "max_cut_sec": None,
        "lut": None,
        "caption_style": None,
        "part_badge": None,
        "seamless_loop": None,
        "enable_anime4k": None,
        "enable_velocity_ramp": None,
        "enable_impact_frames": None,
        "enable_shake": None,
        "music_duck_db": None,
        "target_duration_sec": None,
        "framing": None,
        "font_mood": None,
        "edit_grade": {},
        "notes": [],
    }
    if not raw:
        return overrides

    rules: List[str] = []
    grade: Dict[str, Any] = {}

    # 0. Explicit 6-mode detection (Long-Form Options 1–3 & Shorts Options 1–3)
    detected_mode = None
    is_shorts_mention = any(k in low for k in ["short", "shorts", "9:16", "vertical", "reel"])
    is_long_mention = any(k in low for k in ["long form", "long-form", "16:9", "youtube video", "full song", "horizontal", "widescreen"])

    if any(k in low for k in ["option 3", "pure dialogue", "scene dialogue", "scene-dialogue", "dialogue cinema"]):
        detected_mode = "shorts_scene_dialogue" if is_shorts_mention else ("long_scene_dialogue" if is_long_mention or not base_mode.startswith("shorts_") else "shorts_scene_dialogue")
    elif any(k in low for k in ["option 2", "velocity drop", "velocity-drop", "high impact", "high-impact", "2.39"]):
        detected_mode = "shorts_velocity_drop" if is_shorts_mention else ("long_high_impact" if is_long_mention or "2.39" in low or "high impact" in low else "shorts_velocity_drop")
    elif any(k in low for k in ["option 1", "story flow", "story-flow", "full song amv", "emotional amv"]):
        detected_mode = "shorts_story_flow" if is_shorts_mention else "long_story_flow"
    elif is_long_mention and base_mode.startswith("shorts_"):
        detected_mode = "long_story_flow"
    elif is_shorts_mention and not base_mode.startswith("shorts_"):
        detected_mode = "shorts_velocity_drop"

    if detected_mode and detected_mode in MODE_PROFILES:
        prof = MODE_PROFILES[detected_mode]
        overrides["mode"] = detected_mode
        overrides["lut"] = prof["lut"]
        overrides["caption_style"] = prof["caption_style"]
        overrides["min_cut_sec"] = prof["min_cut_sec"]
        overrides["max_cut_sec"] = prof["max_cut_sec"]
        overrides["target_duration_sec"] = 0  # Auto: natural completion (dialogue / song / best part)
        overrides["framing"] = prof["framing"]
        overrides["enable_velocity_ramp"] = prof["enable_velocity_ramp"]
        if "music_duck_db" in prof:
            overrides["music_duck_db"] = prof["music_duck_db"]
        rules.append(f"Mode tuned to {prof['label']}")

    active_mode = detected_mode or base_mode

    # 1. Language detection
    for lang, keys in [
        ("hi-roman", ["hinglish", "romanized hindi", "hindi roman"]),
        ("hi", ["hindi", "devanagari"]),
        ("ja", ["japanese", "nihongo", "jp dub", "raw jp"]),
        ("ko", ["korean", "kdrama", "k-drama"]),
        ("es", ["spanish", "espanol", "español"]),
        ("ar", ["arabic"]),
        ("en", ["english", "eng sub", "english translation"]),
    ]:
        if any(k in low for k in keys):
            overrides["language"] = lang
            rules.append(f"Language locked to {lang}")
            break

    # 2. Cut speed / cadence
    m_range = re.search(r"(\d+(?:\.\d+)?)\s*[-–to]+\s*(\d+(?:\.\d+)?)\s*s", low)
    if m_range:
        a, b = float(m_range.group(1)), float(m_range.group(2))
        if 0.15 <= a < b <= 15.0:
            overrides["min_cut_sec"] = round(a, 2)
            overrides["max_cut_sec"] = round(b, 2)
            overrides["cut_speed"] = "custom"
            rules.append(f"Cut range locked to {a:.2f}–{b:.2f}s")
    elif any(k in low for k in ["ultra fast", "hyper fast", "sub-beat", "phonk fast", "rapid"]):
        overrides["cut_speed"] = "hyper"
        overrides["min_cut_sec"], overrides["max_cut_sec"] = 0.25, 0.50
        rules.append("Hyper-fast sub-beat pacing (0.25–0.50s)")
    elif any(k in low for k in ["fast", "punchy", "aggressive", "high impact", "energetic", "beat drop"]):
        overrides["cut_speed"] = "fast"
        overrides["min_cut_sec"], overrides["max_cut_sec"] = 0.45, 0.95
        rules.append("Fast beat-drop pacing (0.45–0.95s)")
    elif any(k in low for k in ["slow", "breathing", "calm", "theatrical", "unbroken", "long cut", "emotional"]):
        overrides["cut_speed"] = "slow"
        overrides["min_cut_sec"], overrides["max_cut_sec"] = 2.4, 4.8
        rules.append("Calm theatrical pacing (2.4–4.8s)")

    # 3. Target duration
    m_dur = re.search(r"(\d{2,3})\s*(?:sec|seconds|s)\b", low)
    if m_dur and not m_range:
        d = int(m_dur.group(1))
        if 12 <= d <= 420:
            if active_mode.startswith("shorts_"):
                d = min(d, 58)
            overrides["target_duration_sec"] = float(d)
            rules.append(f"Target duration set to {d}s")

    # 4. Color LUT
    lut_map = [
        ("shinkai_golden_sunset", ["shinkai", "sunset", "golden hour", "twilight gold", "warm gold", "warm glow"]),
        ("midnight_moonlit_indigo", ["midnight", "moonlit", "indigo", "night blue", "cold night", "sad night", "dark blue"]),
        ("crimson_ember", ["crimson", "red ember", "blood red", "dark red", "rumbling", "thriller", "villain"]),
        ("sakuga_teal_crimson_impact", ["teal crimson", "ufotable", "mappa", "imax impact", "teal slate", "sakuga", "action"]),
        ("emotional_pastel_velvet", ["pastel", "velvet", "soft pink", "sakura", "dreamy", "kodak", "romantic"]),
        ("daylight_film_emerald", ["emerald", "daylight", "fuji", "forest green", "fresh sky", "bright day"]),
        ("epic_teal_orange_imax", ["teal orange", "teal and orange", "imax", "blockbuster", "epic"]),
    ]
    for lut_id, keys in lut_map:
        if any(k in low for k in keys):
            overrides["lut"] = lut_id
            rules.append(f"Color LUT set to {lut_id}")
            break

    # 5. Live Editor Color, Zoom & Fade Grade Modifiers
    if any(k in low for k in ["brighter", "more bright", "lift exposure", "sunny"]):
        grade["exposure"] = 0.14
        rules.append("Exposure boosted (+0.14)")
    elif any(k in low for k in ["darker", "moody dark", "low exposure", "noir"]):
        grade["exposure"] = -0.14
        rules.append("Moody dark exposure (-0.14)")

    if any(k in low for k in ["high contrast", "punchy contrast", "crisp contrast", "dramatic"]):
        grade["contrast"] = 1.18
        rules.append("High contrast (1.18×)")
    elif any(k in low for k in ["soft contrast", "matte", "filmic soft"]):
        grade["contrast"] = 0.92
        rules.append("Soft filmic contrast (0.92×)")

    if any(k in low for k in ["vibrant", "rich color", "more saturation", "colorful"]):
        grade["saturation"] = 1.24
        rules.append("Vibrant saturation (1.24×)")
    elif any(k in low for k in ["desaturated", "muted", "faded color", "bleach"]):
        grade["saturation"] = 0.78
        rules.append("Muted cinematic saturation (0.78×)")

    if any(k in low for k in ["heavy vignette", "strong vignette", "dark edges", "cinema vignette"]):
        grade["vignette"] = 0.45
        rules.append("Cinema vignette set to 45%")
    elif any(k in low for k in ["no vignette", "remove vignette"]):
        grade["vignette"] = 0.0
        rules.append("Vignette removed")

    if any(k in low for k in ["fade in", "fade out", "smooth fade", "cinematic fade"]):
        grade["fade_in_sec"] = 0.6
        grade["fade_out_sec"] = 0.8
        rules.append("Smooth 0.6s fade-in & 0.8s fade-out enabled")

    if any(k in low for k in ["zoom in", "closer", "crop tight"]):
        grade["scale"] = 1.14
        rules.append("Zoomed in (1.14×)")
    elif any(k in low for k in ["reset zoom", "normal zoom"]):
        grade["scale"] = 1.0
        rules.append("Zoom reset to 1.00×")

    if any(k in low for k in ["flip horizontal", "mirror", "flip clip"]):
        grade["flip_h"] = True
        rules.append("Horizontal flip enabled")

    # 6. Caption style
    if any(k in low for k in ["shinkai comet", "liquid glow", "comet glow"]):
        overrides["caption_style"] = "shinkai_comet"
        rules.append("Captions: Shinkai Comet Liquid Glow")
    elif any(k in low for k in ["kinetic", "ae text", "word pop", "word-by-word", "oswald", "rgb text"]):
        overrides["caption_style"] = "ae_kinetic"
        rules.append("Captions: AE Kinetic Multi-Color Word Pop")
    elif any(k in low for k in ["pure white", "clean white", "lower lane", "dialogue caption", "minimal caption"]):
        overrides["caption_style"] = "clean_dialogue"
        rules.append("Captions: Pure White Lower-Lane Cinema")
    elif any(k in low for k in ["no caption", "without caption", "no text", "textless"]):
        overrides["caption_style"] = "none"
        rules.append("Captions disabled")

    # 7. Part badge
    m_part = re.search(r"part\s*(\d+)(?:\s*(?:of|/)\s*(\d+))?", low)
    if m_part:
        p = int(m_part.group(1))
        total = int(m_part.group(2)) if m_part.group(2) else None
        badge = f"— PART {p} OF {total} —" if total else f"— PART {p} —"
        overrides["part_badge"] = badge
        rules.append(f"Series badge: {badge}")
    elif "final part" in low:
        overrides["part_badge"] = "— FINAL PART —"
        rules.append("Series badge: — FINAL PART —")

    # 8. Toggles
    if any(k in low for k in ["seamless loop", "loop back", "infinite loop", "no outro"]):
        overrides["seamless_loop"] = True
        rules.append("Seamless loop-back ending enabled")
    if any(k in low for k in ["keep outro", "full outro", "logo outro"]):
        overrides["seamless_loop"] = False
        rules.append("Full animated circular knowedge outro enabled")

    if any(k in low for k in ["no shake", "zero shake", "steady", "no glitch", "clean"]):
        overrides["enable_shake"] = False
        overrides["enable_impact_frames"] = False
        rules.append("Zero shake / clean camera locked")
    if any(k in low for k in ["shake", "impact frame", "b&w flash", "sakuga flash", "phonk"]):
        overrides["enable_shake"] = True
        overrides["enable_impact_frames"] = True
        rules.append("Bass shake & B&W impact frames enabled")

    if any(k in low for k in ["twixtor", "velocity ramp", "slow mo", "slow-mo", "speed ramp"]):
        overrides["enable_velocity_ramp"] = True
        rules.append("Twixtor optical-flow velocity ramps enabled")

    if any(k in low for k in ["anime4k", "upscale", "4k clarity", "real-esrgan", "realesrgan", "sharpen"]):
        overrides["enable_anime4k"] = True
        rules.append("Anime4K / 4K clarity pass enabled")

    # 9. Framing
    if any(k in low for k in ["1:1", "square center", "smoked glass"]):
        overrides["framing"] = "square_1x1_smoked_glass"
        rules.append("Framing: Locked 1:1 over living smoked-glass")
    elif any(k in low for k in ["2.39", "anamorphic", "widescreen bar", "letterbox"]):
        overrides["framing"] = "widescreen_239"
        rules.append("Framing: 2.39:1 widescreen cinema bars")
    elif any(k in low for k in ["full bleed", "fullscreen", "full screen"]):
        overrides["framing"] = "full_bleed"
        rules.append("Framing: Full-bleed edge-to-edge")

    # 10. Music ducking dB
    m_duck = re.search(r"(-?\d{1,2})\s*db", low)
    if m_duck:
        db = -abs(int(m_duck.group(1)))
        if -30 <= db <= -3:
            overrides["music_duck_db"] = db
            rules.append(f"Music ducking locked to {db}dB")

    overrides["edit_grade"] = grade
    overrides["rules_applied"] = rules
    return overrides
