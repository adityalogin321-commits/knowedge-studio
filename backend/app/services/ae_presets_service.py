"""After Effects Pro VFX Presets & Self-Learning Reference Trend Store."""
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Any

from app.config import STORAGE_DIR

LEARNED_TRENDS_PATH = STORAGE_DIR / "learned_trends.json"

AE_PRO_PRESETS: List[Dict[str, Any]] = [
    {
        "id": "s_blurmocurves_whip",
        "name": "S_BlurMoCurves Whip-Zoom",
        "category": "Camera & Speed Graph",
        "badge": "AE PRO",
        "description": "Cubic-bezier rush-in / pull-out zoom curve with Motion Tile border reflection and directional shutter blur.",
        "cut_range": [0.30, 0.58],
        "xfade_pool": ["smoothleft", "smoothright", "slideleft", "slideright"],
        "lut_hint": "sakuga_teal_crimson_impact",
        "params": {"bezier_in": [0.08, 0.95, 0.12, 1.0], "bezier_out": [0.85, 0.0, 0.95, 0.2], "shutter_deg": 180},
    },
    {
        "id": "twixtor_velocity_ramp",
        "name": "Twixtor Optical Velocity Ramp",
        "category": "Time Remapping",
        "badge": "60FPS",
        "description": "Fast 2.8x entry rush snapping into silky 0.35x optical-flow slow-mo hero hold, then whip-out on the next beat.",
        "cut_range": [0.45, 0.95],
        "xfade_pool": ["fade", "dissolve", "smoothleft"],
        "lut_hint": "midnight_moonlit_indigo",
        "params": {"peak_speed": 2.8, "hold_speed": 0.35, "optical_flow": True},
    },
    {
        "id": "sakuga_impact_flash",
        "name": "Sakuga B&W Impact Frame",
        "category": "Beat-Drop Punch",
        "badge": "PHONK",
        "description": "High-contrast 2-frame monochrome inverted impact flash fired strictly on heavy sub-bass drops.",
        "cut_range": [0.22, 0.44],
        "xfade_pool": ["circleopen", "fade", "smoothup"],
        "lut_hint": "crimson_ember",
        "params": {"impact_frames": 2, "bass_shake_px": 14, "glow_pop": 0.42},
    },
    {
        "id": "radial_rgb_prism",
        "name": "Radial RGB Prism Burst",
        "category": "Optical Shader",
        "badge": "PRISM",
        "description": "Subtle cyan/crimson chromatic edge split bursting radially outward from the subject on chorus hits.",
        "cut_range": [0.35, 0.72],
        "xfade_pool": ["circleopen", "smoothleft", "fade"],
        "lut_hint": "sakuga_teal_crimson_impact",
        "params": {"rgb_shift_px": 6, "decay_ms": 210},
    },
    {
        "id": "anamorphic_flare_sweep",
        "name": "Anamorphic Streak Flare",
        "category": "Cinema Optics",
        "badge": "SHINKAI",
        "description": "Horizontal cinema highlight flare sweeping across cuts with zero black dip and warm Pro-Mist halation.",
        "cut_range": [1.40, 2.80],
        "xfade_pool": ["fade", "dissolve", "smoothright"],
        "lut_hint": "shinkai_golden_sunset",
        "params": {"flare_strength": 0.28, "promist": 0.24, "drift": True},
    },
    {
        "id": "living_smoked_glass_1x1",
        "name": "Living Smoked-Glass 1:1",
        "category": "Shorts Framing",
        "badge": "SHORTS",
        "description": "Centered razor-sharp 1:1 square over softly moving full-bleed smoked-glass 9:16 backdrop — zero dead black bars.",
        "cut_range": [0.40, 1.25],
        "xfade_pool": ["fade", "smoothleft", "dissolve"],
        "lut_hint": "emotional_pastel_velvet",
        "params": {"framing": "square_1x1_smoked_glass", "backdrop_blur": 28, "backdrop_dim": -0.22},
    },
]


def list_ae_presets() -> List[Dict[str, Any]]:
    return AE_PRO_PRESETS


def _slug(value: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "_", (value or "ref").lower()).strip("_")
    return s[:48] or "ref"


def list_learned_trends() -> List[Dict[str, Any]]:
    if not LEARNED_TRENDS_PATH.exists():
        return []
    try:
        data = json.loads(LEARNED_TRENDS_PATH.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def save_learned_trend(analysis: Dict[str, Any]) -> Dict[str, Any]:
    """Persist analyzed YouTube reference DNA so the studio learns across sessions."""
    title = (analysis.get("title") or "Reference Edit").strip()
    url = (analysis.get("url") or "").strip()
    bp = analysis.get("director_blueprint") or {}
    entry = {
        "id": f"learned_{_slug(title)}",
        "url": url,
        "title": title,
        "channel": bp.get("channel") or analysis.get("author") or "Creator",
        "archetype": analysis.get("archetype") or bp.get("archetype") or "aesthetic_shinkai_montage",
        "recommended_mode": analysis.get("recommended_mode") or bp.get("recommended_mode") or "long_story_flow",
        "recommended_lut": analysis.get("recommended_lut") or bp.get("recommended_lut") or "shinkai_golden_sunset",
        "cut_cadence": analysis.get("cut_cadence") or bp.get("cut_cadence") or "1.6–3.0s",
        "estimated_bpm": analysis.get("estimated_bpm") or bp.get("estimated_bpm") or 110,
        "dominant_colors": analysis.get("dominant_colors") or bp.get("dominant_colors") or [],
        "learned_at": datetime.now(timezone.utc).isoformat(),
    }
    items = [it for it in list_learned_trends() if it.get("url") != url and it.get("id") != entry["id"]]
    items.insert(0, entry)
    LEARNED_TRENDS_PATH.parent.mkdir(parents=True, exist_ok=True)
    LEARNED_TRENDS_PATH.write_text(json.dumps(items[:30], indent=2, ensure_ascii=False), encoding="utf-8")
    return entry


def build_nano_banana_prompts(
    anime_title: str,
    song_title: str = "",
    aspect: str = "16:9",
    mood: str = "emotional",
) -> List[Dict[str, str]]:
    """Build 5 channel-style Nano Banana 3 art-direction prompts (uses knowedge_thumbnail_agent if available)."""
    anime = (anime_title or "Suzume").strip()
    song = (song_title or "Another Love").strip()
    ratio = "9:16 vertical" if aspect == "9:16" else "16:9 widescreen"

    # Try the official bundled skill script first
    try:
        import importlib.util
        script_path = Path(__file__).resolve().parent.parent.parent.parent / "skill_bundle" / "scripts" / "knowedge_thumbnail_agent.py"
        if script_path.exists():
            spec = importlib.util.spec_from_file_location("knowedge_thumbnail_agent", str(script_path))
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            fn = getattr(mod, "build_5_nano_banana_3_prompts", None)
            if callable(fn):
                raw_prompts = fn(
                    subject_title=anime,
                    character_or_arc=anime,
                    song_title=song,
                    mood=mood,
                    is_shorts=(aspect == "9:16"),
                    version="v2",
                    allow_hindi=False,
                )
                if isinstance(raw_prompts, list) and len(raw_prompts) >= 5:
                    out = []
                    for i, p in enumerate(raw_prompts[:5]):
                        if isinstance(p, dict):
                            out.append({
                                "id": str(p.get("id") or f"nano_{i+1}"),
                                "style": str(p.get("title") or p.get("archetype") or f"Style #{i+1}"),
                                "prompt": str(p.get("prompt") or p),
                            })
                        else:
                            out.append({"id": f"nano_{i+1}", "style": f"Archetype #{i+1}", "prompt": str(p)})
                    return out
    except Exception:
        pass

    # Clean faithful v2 fallback prompts matching @weknowedge style (zero living public-figure names, zero corner logos)
    hero = anime.upper().split(":")[0].strip()[:18]
    sub = song.upper().strip()[:26]
    templates = [
        (
            "frosted_3d_depth",
            "Type 1 — Optical Liquid Frosted-Glass 3D Depth",
            f"Theatrical 2D Japanese anime feature-film poster ({ratio}), inspired by {anime}, mood: {mood}. "
            f"Waist-up iconic official anime character on the left-center third with crisp cel-shaded lineart, expressive luminous eyes, soft rim lighting. "
            f"Behind the character's head spans the giant edge-to-edge English display word \"{hero}\" sculpted from translucent frosted liquid crystal glass "
            f"(26% refractive fill, subtle ice-white bevel, soft shadow occlusion behind hair). Lower right minimalist wide-tracked subtitle \"{sub}\". "
            f"Calm twilight color harmony, zero corner logos, zero watermarks, zero glassmorphism UI pills, ultra-crisp 4K anime illustration.",
        ),
        (
            "golden_calligraphy",
            "Type 2 — Twilight Horizon & Liquid-Gold Serif",
            f"Panoramic {ratio} anime cinema poster for {anime}. Sweeping sunset cumulus clouds, glowing comet trail across twilight indigo-to-amber sky, "
            f"character turning back with soft wind-swept hair. Brushed champagne-gold italic serif \"{hero}\" woven partially behind the hair silhouette "
            f"with drifting starlight flecks and minimal subtitle \"{sub}\". Velvety filmic S-curve, zero logos, zero plastic AI skin, authentic 2D cel art.",
        ),
        (
            "didone_editorial",
            "Type 3 — Ethereal Double-Exposure & Didone Serif",
            f"Ultra-intimate {ratio} fine-art anime portrait from {anime}. Glistening close-up eyes with catchlight reflections; lower silhouette dissolves softly "
            f"into translucent twilight sky memories and drifting petals. High-fashion thin-hairline Didone serif title \"{hero}\" and delicate spaced subtitle \"{sub}\". "
            f"Emotional pastel velvet grading, balanced highlights, zero corner badges, zero watermarks, razor-sharp 4K cel linework.",
        ),
        (
            "kintsugi_impact",
            "Type 4 — Awakened Sakuga & Kintsugi Metallic",
            f"High-intensity {ratio} anime key-visual inspired by {anime}. Dynamic low-angle midnight-indigo storm lighting, glowing eye radiance, subtle energy arcs "
            f"and foreground rain streaks. Chiseled dark-silver 3D display letters \"{hero}\" fractured with glowing molten-gold and crimson kintsugi veins behind the subject, "
            f"with crisp subtitle \"{sub}\". Balanced cinema contrast, zero AI logos, zero watermarks, authentic studio anime shading.",
        ),
        (
            "eclipse_halo",
            "Type 5 — Celestial Eclipse Halo & Editorial",
            f"Full-bleed {ratio} luxury anime festival poster for {anime}. Massive luminous golden eclipse ring halo centered behind the character's head casting "
            f"diagonal volumetric mist rays across deep midnight obsidian-indigo clouds, foreground bokeh motes, zero boxes or borders. Asymmetrical ivory editorial "
            f"title \"{hero}\" paired with \"{sub}\". Calm velvety theatrical grading, zero corner logos, ultra-clean 4K anime illustration.",
        ),
    ]
    return [{"id": tid, "style": style, "prompt": prompt} for tid, style, prompt in templates]
