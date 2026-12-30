"""Top 20 Curated Anime × Song Topics & 5-Line Pre-Render Blueprint Preview Service.

Strictly ANIME ONLY (zero live-action movies), covering English viral hits,
Hindi/Hinglish hits, Japanese OSTs, and 0%-claim NCS/NEFFEX anthems across
emotional, action, and dialogue categories.
"""
from typing import Any, Dict, List, Optional

from app.config import CHANNEL_MODES
from app.services.trends_service import get_trend

TOP_20_ANIME_TOPICS: List[Dict[str, Any]] = [
    {
        "rank": 1,
        "id": "aot_churake",
        "anime": "Attack on Titan",
        "arc": "Eren's Freedom & Rumbling",
        "song": "Churake",
        "artist": "Vilen",
        "language": "Hindi / Hinglish",
        "category": "action",
        "mode": "shorts_velocity_drop",
        "lut": "crimson_ember",
        "caption_style": "ae_kinetic",
        "mood": "intense",
        "hook_note": "0.00s Eren eye lock snapping into Rumbling titan drop",
    },
    {
        "rank": 2,
        "id": "your_name_heat_waves",
        "anime": "Your Name",
        "arc": "Taki & Mitsuha Kataware-doki",
        "song": "Heat Waves",
        "artist": "Glass Animals",
        "language": "English",
        "category": "emotional",
        "mode": "shorts_story_flow",
        "lut": "shinkai_golden_sunset",
        "caption_style": "shinkai_comet",
        "mood": "nostalgic",
        "hook_note": "Twilight crater reunion timed to chorus swell",
    },
    {
        "rank": 3,
        "id": "suzume_another_love",
        "anime": "Suzume",
        "arc": "Suzume & Souta Ever-After Doors",
        "song": "Another Love",
        "artist": "Tom Odell",
        "language": "English",
        "category": "emotional",
        "mode": "long_story_flow",
        "lut": "midnight_moonlit_indigo",
        "caption_style": "shinkai_comet",
        "mood": "melancholic",
        "hook_note": "Full-song emotional door-closing arc in 4K60",
    },
    {
        "rank": 4,
        "id": "wwy_chandni",
        "anime": "Weathering With You",
        "arc": "Hodaka & Hina Rain Sky",
        "song": "Chandni",
        "artist": "Sachet-Parampara",
        "language": "Hindi / Hinglish",
        "category": "emotional",
        "mode": "shorts_story_flow",
        "lut": "shinkai_golden_sunset",
        "caption_style": "shinkai_comet",
        "mood": "romantic",
        "hook_note": "Sunbeam breaking through Tokyo rain clouds",
    },
    {
        "rank": 5,
        "id": "demon_slayer_royalty",
        "anime": "Demon Slayer",
        "arc": "Zenitsu & Tanjiro Thunder Awakening",
        "song": "Royalty",
        "artist": "Egzod & Maestro Chives (NCS)",
        "language": "English (NCS)",
        "category": "action",
        "mode": "long_high_impact",
        "lut": "sakuga_teal_crimson_impact",
        "caption_style": "ae_kinetic",
        "mood": "epic",
        "hook_note": "0%-claim NCS beat drop locked to Hinokami slash",
    },
    {
        "rank": 6,
        "id": "silent_voice_dwas",
        "anime": "A Silent Voice",
        "arc": "Shoya & Shoko Redemption",
        "song": "Die With A Smile",
        "artist": "Lady Gaga & Bruno Mars",
        "language": "English",
        "category": "emotional",
        "mode": "long_story_flow",
        "lut": "emotional_pastel_velvet",
        "caption_style": "shinkai_comet",
        "mood": "emotional",
        "hook_note": "Crosses falling off faces as bridge lights bloom",
    },
    {
        "rank": 7,
        "id": "jjk_gojo_destiny",
        "anime": "Jujutsu Kaisen",
        "arc": "Gojo Honored One Awakening",
        "song": "Destiny",
        "artist": "NEFFEX",
        "language": "English (NCS)",
        "category": "action",
        "mode": "shorts_velocity_drop",
        "lut": "midnight_moonlit_indigo",
        "caption_style": "ae_kinetic",
        "mood": "epic",
        "hook_note": "0%-claim NEFFEX drop into Hollow Purple impact",
    },
    {
        "rank": 8,
        "id": "solo_leveling_heroes_tonight",
        "anime": "Solo Leveling",
        "arc": "Jinwoo Arise Shadow Awakening",
        "song": "Heroes Tonight",
        "artist": "Janji (NCS)",
        "language": "English (NCS)",
        "category": "action",
        "mode": "shorts_velocity_drop",
        "lut": "midnight_moonlit_indigo",
        "caption_style": "ae_kinetic",
        "mood": "intense",
        "hook_note": "Blue system glow erupting on Arise monologue",
    },
    {
        "rank": 9,
        "id": "naruto_itachi_dialogue",
        "anime": "Naruto Shippuden",
        "arc": "Itachi's Final Truth to Sasuke",
        "song": "Samidare (Slowed)",
        "artist": "Yasuharu Takanashi",
        "language": "Japanese",
        "category": "dialogue",
        "mode": "shorts_scene_dialogue",
        "lut": "emotional_pastel_velvet",
        "caption_style": "clean_dialogue",
        "mood": "melancholic",
        "hook_note": "Crystal-clear final line with -13dB rain BGM",
    },
    {
        "rank": 10,
        "id": "violet_evergarden_letter",
        "anime": "Violet Evergarden",
        "arc": "Episode 10 Mother's Letters",
        "song": "Sincerely",
        "artist": "TRUE",
        "language": "Japanese",
        "category": "emotional",
        "mode": "long_story_flow",
        "lut": "daylight_film_emerald",
        "caption_style": "shinkai_comet",
        "mood": "emotional",
        "hook_note": "Delicate letter montage with luminous bokeh",
    },
    {
        "rank": 11,
        "id": "chainsaw_man_mortals",
        "anime": "Chainsaw Man",
        "arc": "Denji & Aki Tokyo Devil Hunt",
        "song": "Mortals",
        "artist": "Warriyo (NCS)",
        "language": "English (NCS)",
        "category": "action",
        "mode": "long_high_impact",
        "lut": "sakuga_teal_crimson_impact",
        "caption_style": "ae_kinetic",
        "mood": "intense",
        "hook_note": "2.39:1 cinema bars + whip cuts on synth lead",
    },
    {
        "rank": 12,
        "id": "edgerunners_stay_at_house",
        "anime": "Cyberpunk: Edgerunners",
        "arc": "David & Lucy Moon Promise",
        "song": "I Really Want to Stay at Your House",
        "artist": "Rosa Walton",
        "language": "English",
        "category": "emotional",
        "mode": "shorts_story_flow",
        "lut": "midnight_moonlit_indigo",
        "caption_style": "shinkai_comet",
        "mood": "heartbreaking",
        "hook_note": "Neon visor reflection cutting to lunar horizon",
    },
    {
        "rank": 13,
        "id": "one_piece_nothing_happened",
        "anime": "One Piece",
        "arc": "Zoro — Nothing Happened",
        "song": "Unstoppable (Hinglish Mix)",
        "artist": "Sia / Edit Audio",
        "language": "English",
        "category": "dialogue",
        "mode": "shorts_scene_dialogue",
        "lut": "crimson_ember",
        "caption_style": "clean_dialogue",
        "mood": "epic",
        "hook_note": "Dramatic breath pause before the iconic line",
    },
    {
        "rank": 14,
        "id": "aot_erwin_charge",
        "anime": "Attack on Titan",
        "arc": "Erwin Smith — My Soldiers Rage!",
        "song": "Vogel im Käfig",
        "artist": "Hiroyuki Sawano",
        "language": "Japanese",
        "category": "dialogue",
        "mode": "long_scene_dialogue",
        "lut": "epic_teal_orange_imax",
        "caption_style": "clean_dialogue",
        "mood": "epic",
        "hook_note": "Unbroken theatrical speech crescendo in 4K60",
    },
    {
        "rank": 15,
        "id": "your_name_raataan_lambiyan",
        "anime": "Your Name",
        "arc": "Taki & Mitsuha Longing",
        "song": "Raataan Lambiyan (Lo-Fi)",
        "artist": "Jubin Nautiyal",
        "language": "Hindi / Hinglish",
        "category": "emotional",
        "mode": "shorts_story_flow",
        "lut": "shinkai_golden_sunset",
        "caption_style": "shinkai_comet",
        "mood": "romantic",
        "hook_note": "Hinglish comet-glow lyrics over falling meteors",
    },
    {
        "rank": 16,
        "id": "vinland_saga_no_enemies",
        "anime": "Vinland Saga",
        "arc": "Thorfinn — I Have No Enemies",
        "song": "Apocalypse",
        "artist": "Cigarettes After Sex",
        "language": "English",
        "category": "dialogue",
        "mode": "shorts_scene_dialogue",
        "lut": "daylight_film_emerald",
        "caption_style": "clean_dialogue",
        "mood": "calm",
        "hook_note": "Serene wheatfield dialogue in 1:1 smoked glass",
    },
    {
        "rank": 17,
        "id": "bleach_ichigo_fight_back",
        "anime": "Bleach: TYBW",
        "arc": "Ichigo True Bankai Return",
        "song": "Fight Back",
        "artist": "NEFFEX",
        "language": "English (NCS)",
        "category": "action",
        "mode": "shorts_velocity_drop",
        "lut": "sakuga_teal_crimson_impact",
        "caption_style": "ae_kinetic",
        "mood": "intense",
        "hook_note": "High-contrast black-white flash on beat drop",
    },
    {
        "rank": 18,
        "id": "frieren_memory_ost",
        "anime": "Frieren: Beyond Journey's End",
        "arc": "Himmel's Blue-Moon Weed Promise",
        "song": "Anytime Anywhere",
        "artist": "milet",
        "language": "Japanese",
        "category": "emotional",
        "mode": "long_story_flow",
        "lut": "emotional_pastel_velvet",
        "caption_style": "shinkai_comet",
        "mood": "nostalgic",
        "hook_note": "Gentle 2.4s dissolves through memory flashbacks",
    },
    {
        "rank": 19,
        "id": "demon_slayer_kesariya",
        "anime": "Demon Slayer",
        "arc": "Nezuko & Tanjiro Sunrise Bond",
        "song": "Kesariya (Slowed + Reverb)",
        "artist": "Arijit Singh",
        "language": "Hindi / Hinglish",
        "category": "emotional",
        "mode": "shorts_story_flow",
        "lut": "shinkai_golden_sunset",
        "caption_style": "shinkai_comet",
        "mood": "emotional",
        "hook_note": "Warm golden sunrise halo synced to Hindi hook",
    },
    {
        "rank": 20,
        "id": "death_note_light_monologue",
        "anime": "Death Note",
        "arc": "L vs Light Rain Rooftop",
        "song": "L's Theme (Lo-Fi Edit)",
        "artist": "Yoshihisa Hirano",
        "language": "Japanese",
        "category": "dialogue",
        "mode": "shorts_scene_dialogue",
        "lut": "midnight_moonlit_indigo",
        "caption_style": "clean_dialogue",
        "mood": "suspense",
        "hook_note": "Crisp rain rooftop dialogue + — PART 1 — badge",
    },
]


def list_top20_topics(
    category: Optional[str] = None,
    language: Optional[str] = None,
) -> List[Dict[str, Any]]:
    items = list(TOP_20_ANIME_TOPICS)
    if category and category.strip().lower() not in ("all", ""):
        cat = category.strip().lower()
        items = [t for t in items if t["category"].lower() == cat]
    if language and language.strip().lower() not in ("all", ""):
        lang = language.strip().lower()
        items = [t for t in items if lang in t["language"].lower()]
    return items


def build_5line_blueprint_preview(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Return the exact crisp 5-line Pre-Render Blueprint Preview."""
    mode_id = str(payload.get("mode") or "long_story_flow")
    mode_cfg = CHANNEL_MODES.get(mode_id, CHANNEL_MODES["long_story_flow"])
    trend_id = payload.get("trend_id")
    trend = get_trend(trend_id) if trend_id else None

    lut = str(payload.get("lut") or (trend.get("color_look") if trend else "shinkai_golden_sunset"))
    caption_style = str(payload.get("caption_style") or "shinkai_comet")
    bpm = payload.get("bpm") or 120
    anime = str(payload.get("anime") or payload.get("anime_title") or "Selected Anime")
    song = str(payload.get("song") or payload.get("song_title") or "Soundtrack")
    duck_db = payload.get("music_duck_db", -13)
    seamless = bool(payload.get("seamless_loop", False))
    part_badge = payload.get("part_badge")

    cut_range = trend.get("cut_cadence_sec") if trend else mode_cfg.get("cut_range", [1.0, 2.5])
    framing = mode_cfg.get("framing", "full_bleed_16x9")
    is_shorts = mode_cfg.get("format") == "shorts"

    if trend:
        vfx_desc = ", ".join(trend.get("vfx", [])[:3]) or "optical bloom & clean velocity"
        style_vfx = f"{trend['name']} · VFX: {vfx_desc} · Anime4K sharpness"
    else:
        style_vfx = f"{mode_cfg['label']} ({anime} × {song}) · Silky xfade transitions + Anime4K clarity"

    pacing_cuts = (
        f"{cut_range[0]:.2f}–{cut_range[1]:.2f}s beat-synced cuts at ~{bpm} BPM "
        f"({'<58.5s Shorts lock' if is_shorts else 'Full-arc Long-Form 4K60'})"
    )

    if framing == "square_1x1_smoked_glass":
        camera_depth = "Locked 1:1 square hero frame centered over living translucent smoked-glass backdrop"
    elif framing == "widescreen_239":
        camera_depth = "2.39:1 anamorphic cinema bars with subtle center-subject push-in depth"
    else:
        camera_depth = f"Full-bleed {mode_cfg['aspect']} theatrical framing with clean BT.709 scaling & circular outro"

    if "dialogue" in mode_id:
        audio_dialogue = f"0dB crystal-clear official dialogue lead + {duck_db}dB ducked BGM (-14 LUFS, 48kHz 320k AAC)"
    elif seamless:
        audio_dialogue = "Seamless loop audio bed mastered at -14 LUFS (48kHz 320k AAC, outro skipped)"
    else:
        audio_dialogue = f"Music-led mix mastered at -14 LUFS (48kHz 320k AAC) with breathing circular channel outro"

    badge_note = f" · Badge: {part_badge}" if part_badge else ""
    color_captions = f"LUT: {lut} · Captions: {caption_style}{badge_note} · Exact BT.709 color tags"

    lines = [
        {"label": "Style & VFX", "value": style_vfx},
        {"label": "Pacing & Cuts", "value": pacing_cuts},
        {"label": "Camera & Depth", "value": camera_depth},
        {"label": "Audio & Dialogue", "value": audio_dialogue},
        {"label": "Color & Captions", "value": color_captions},
    ]

    return {
        "style_vfx": style_vfx,
        "pacing_cuts": pacing_cuts,
        "camera_depth": camera_depth,
        "audio_dialogue": audio_dialogue,
        "color_captions": color_captions,
        "lines": lines,
    }
