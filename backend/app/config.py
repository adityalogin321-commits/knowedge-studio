"""Configuration & path management for knowedge Studio backend."""
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent
STORAGE_DIR = Path(os.getenv("STORAGE_DIR", str(BASE_DIR / "storage"))).resolve()
UPLOADS_DIR = STORAGE_DIR / "uploads"
RENDERS_DIR = STORAGE_DIR / "renders"
THUMBNAILS_DIR = STORAGE_DIR / "thumbnails"
CACHE_DIR = STORAGE_DIR / "cache"
PROJECTS_DIR = STORAGE_DIR / "projects"

for d in (STORAGE_DIR, UPLOADS_DIR, RENDERS_DIR, THUMBNAILS_DIR, CACHE_DIR, PROJECTS_DIR):
    d.mkdir(parents=True, exist_ok=True)

FFMPEG_BIN = os.getenv("FFMPEG_BIN", "ffmpeg")
FFPROBE_BIN = os.getenv("FFPROBE_BIN", "ffprobe")
VIDEO_ENCODER = os.getenv("VIDEO_ENCODER", "libx264")
ANIME4K_BIN = os.getenv("ANIME4K_BIN", "")
REALESRGAN_BIN = os.getenv("REALESRGAN_BIN", "")

WHISPER_MODEL = os.getenv("WHISPER_MODEL", "base")
WHISPER_DEVICE = os.getenv("WHISPER_DEVICE", "cpu")
WHISPER_COMPUTE_TYPE = os.getenv("WHISPER_COMPUTE_TYPE", "int8")

MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "2048"))
CORS_ORIGINS = [
    o.strip()
    for o in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173,http://localhost:3000",
    ).split(",")
    if o.strip()
]

USER_AGENT = "knowedge-studio/1.0 (+https://www.youtube.com/@weknowedge)"

# Verified exact Sakugabooru tags
SAKUGABOORU_TAGS = {
    "attack on titan": "shingeki_no_kyojin_series",
    "shingeki no kyojin": "shingeki_no_kyojin_series",
    "aot": "shingeki_no_kyojin_series",
    "your name": "kimi_no_na_wa",
    "kimi no na wa": "kimi_no_na_wa",
    "suzume": "suzume_no_tojimari",
    "suzume no tojimari": "suzume_no_tojimari",
    "weathering with you": "weathering_with_you",
    "tenki no ko": "weathering_with_you",
    "a silent voice": "koe_no_katachi",
    "koe no katachi": "koe_no_katachi",
    "demon slayer": "kimetsu_no_yaiba_series",
    "kimetsu no yaiba": "kimetsu_no_yaiba_series",
    "jujutsu kaisen": "jujutsu_kaisen_series",
    "jjk": "jujutsu_kaisen_series",
    "solo leveling": "solo_leveling",
    "violet evergarden": "violet_evergarden_series",
    "naruto": "naruto",
    "one piece": "one_piece",
    "chainsaw man": "chainsaw_man_series",
    "cyberpunk edgerunners": "cyberpunk:_edgerunners_series",
    "edgerunners": "cyberpunk:_edgerunners_series",
    "gojo": "jujutsu_kaisen_series",
    "satoru gojo": "jujutsu_kaisen_series",
    "sukuna": "jujutsu_kaisen_series",
    "yuji": "jujutsu_kaisen_series",
    "toji": "jujutsu_kaisen_series",
    "levi": "shingeki_no_kyojin_series",
    "eren": "shingeki_no_kyojin_series",
    "mikasa": "shingeki_no_kyojin_series",
    "tanjiro": "kimetsu_no_yaiba_series",
    "zenitsu": "kimetsu_no_yaiba_series",
    "rengoku": "kimetsu_no_yaiba_series",
    "itachi": "naruto",
    "madara": "naruto",
    "sasuke": "naruto",
    "kakashi": "naruto",
    "luffy": "one_piece",
    "zoro": "one_piece",
    "sanji": "one_piece",
    "shanks": "one_piece",
    "jinwoo": "solo_leveling",
    "sung jinwoo": "solo_leveling",
    "denji": "chainsaw_man_series",
    "makima": "chainsaw_man_series",
    "goku": "dragon_ball_series",
    "vegeta": "dragon_ball_series",
    "dragon ball": "dragon_ball_series",
    "bleach": "bleach",
    "ichigo": "bleach",
    "aizen": "bleach",
    "vinland saga": "vinland_saga",
    "thorfinn": "vinland_saga",
    "frieren": "sousou_no_frieren",
    "blue lock": "blue_lock",
    "isagi": "blue_lock",
    "tokyo ghoul": "tokyo_ghoul",
    "kaneki": "tokyo_ghoul",
    "hunter x hunter": "hunter_x_hunter",
    "killua": "hunter_x_hunter",
    "gon": "hunter_x_hunter",
    "my hero academia": "boku_no_hero_academia_series",
    "mha": "boku_no_hero_academia_series",
    "deku": "boku_no_hero_academia_series",
    "bakugo": "boku_no_hero_academia_series",
    "mob psycho": "mob_psycho_100",
    "one punch man": "one-punch_man",
    "saitama": "one-punch_man",
    "dandadan": "dandadan",
    "death note": "death_note",
    "berserk": "berserk",
    "guts": "berserk",
    "code geass": "code_geass",
    "lelouch": "code_geass",
    "spy x family": "spy_x_family",
    "oshi no ko": "oshi_no_ko",
}

CHANNEL_MODES = {
    "long_story_flow": {
        "id": "long_story_flow",
        "format": "long",
        "aspect": "16:9",
        "width": 3840,
        "height": 2160,
        "fps": 60,
        "label": "Long-Form Story-Flow",
        "subtitle": "Full-song emotional AMV arc (1.6–3.2s silky cuts, Shinkai Comet Liquid Glow)",
        "cut_range": [1.6, 3.2],
        "framing": "full_bleed_16x9",
        "max_duration": 360.0,
        "target_duration": 180.0,
    },
    "long_high_impact": {
        "id": "long_high_impact",
        "format": "long",
        "aspect": "16:9",
        "width": 3840,
        "height": 2160,
        "fps": 60,
        "label": "Long-Form High-Impact Edit",
        "subtitle": "Peak-section velocity montage (0.45–1.0s beat-drop cuts, 2.39:1 cinema bars)",
        "cut_range": [0.45, 1.0],
        "framing": "widescreen_239",
        "max_duration": 75.0,
        "target_duration": 52.0,
    },
    "long_scene_dialogue": {
        "id": "long_scene_dialogue",
        "format": "long",
        "aspect": "16:9",
        "width": 3840,
        "height": 2160,
        "fps": 60,
        "label": "Long-Form Pure Scene-Dialogue",
        "subtitle": "Unbroken theatrical cuts (4.2–6.2s, crystal-clear dialogue + -13dB ducked BGM)",
        "cut_range": [4.2, 6.2],
        "framing": "full_bleed_16x9",
        "max_duration": 420.0,
        "target_duration": 180.0,
    },
    "shorts_story_flow": {
        "id": "shorts_story_flow",
        "format": "shorts",
        "aspect": "9:16",
        "width": 2160,
        "height": 3840,
        "fps": 60,
        "label": "Shorts Story-Flow",
        "subtitle": "Full-bleed 9:16 with 0.00s face hook & Shinkai Comet Liquid Glow captions",
        "cut_range": [0.85, 1.85],
        "framing": "full_bleed_9x16",
        "max_duration": 58.5,
        "target_duration": 28.0,
    },
    "shorts_velocity_drop": {
        "id": "shorts_velocity_drop",
        "format": "shorts",
        "aspect": "9:16",
        "width": 2160,
        "height": 3840,
        "fps": 60,
        "label": "Shorts Velocity-Drop (1:1)",
        "subtitle": "Locked 1:1 square over living smoked-glass backdrop, AE velocity-drop cuts",
        "cut_range": [0.25, 0.55],
        "framing": "square_1x1_smoked_glass",
        "max_duration": 58.5,
        "target_duration": 28.0,
    },
    "shorts_scene_dialogue": {
        "id": "shorts_scene_dialogue",
        "format": "shorts",
        "aspect": "9:16",
        "width": 2160,
        "height": 3840,
        "fps": 60,
        "label": "Shorts Pure Scene-Dialogue (1:1)",
        "subtitle": "Locked 1:1 smoked-glass cinema, original dialogue + optional — PART N — badge",
        "cut_range": [2.2, 5.2],
        "framing": "square_1x1_smoked_glass",
        "max_duration": 58.5,
        "target_duration": 46.0,
    },
}

CHANNEL_PRESETS = [
    {
        "id": "aot_churake",
        "anime": "Attack on Titan",
        "song": "Churake",
        "artist": "Vilen",
        "mode": "shorts_velocity_drop",
        "lut": "crimson_ember",
        "mood": "intense",
        "arc": "Eren's Freedom & Rumbling",
        "captionStyle": "ae_kinetic",
        "dialogueHint": "Hindi / Japanese",
        "tag": "shingeki_no_kyojin_series",
    },
    {
        "id": "silent_voice_dwas",
        "anime": "A Silent Voice",
        "song": "Die With A Smile",
        "artist": "Lady Gaga & Bruno Mars",
        "mode": "long_story_flow",
        "lut": "emotional_pastel_velvet",
        "mood": "emotional",
        "arc": "Shoya & Shoko Redemption",
        "captionStyle": "shinkai_comet",
        "dialogueHint": "Japanese / English",
        "tag": "koe_no_katachi",
    },
    {
        "id": "wwy_chandni",
        "anime": "Weathering With You",
        "song": "Chandni",
        "artist": "Sachet-Parampara",
        "mode": "shorts_story_flow",
        "lut": "shinkai_golden_sunset",
        "mood": "romantic",
        "arc": "Hodaka & Hina Rain Sky",
        "captionStyle": "shinkai_comet",
        "dialogueHint": "Hinglish",
        "tag": "weathering_with_you",
    },
    {
        "id": "suzume_another_love",
        "anime": "Suzume",
        "song": "Another Love",
        "artist": "Tom Odell",
        "mode": "long_story_flow",
        "lut": "midnight_moonlit_indigo",
        "mood": "melancholic",
        "arc": "Suzume & Souta Ever-After Doors",
        "captionStyle": "shinkai_comet",
        "dialogueHint": "Japanese / English",
        "tag": "suzume_no_tojimari",
    },
    {
        "id": "your_name_heat_waves",
        "anime": "Your Name",
        "song": "Heat Waves",
        "artist": "Glass Animals",
        "mode": "shorts_story_flow",
        "lut": "shinkai_golden_sunset",
        "mood": "nostalgic",
        "arc": "Taki & Mitsuha Kataware-doki",
        "captionStyle": "shinkai_comet",
        "dialogueHint": "English",
        "tag": "kimi_no_na_wa",
    },
    {
        "id": "demon_slayer_royalty",
        "anime": "Demon Slayer",
        "song": "Royalty",
        "artist": "Egzod & Maestro Chives (NCS)",
        "mode": "long_high_impact",
        "lut": "sakuga_teal_crimson_impact",
        "mood": "epic",
        "arc": "Zenitsu & Tanjiro Thunder Awakening",
        "captionStyle": "ae_kinetic",
        "dialogueHint": "Japanese",
        "tag": "kimetsu_no_yaiba_series",
    },
]
