"""Viral Edit Trends Service — loads the 10 pre-trained knowedge edit trends."""
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import json

from app.config import BASE_DIR

_SKILL_TRENDS_PATH = BASE_DIR.parent / "skill_bundle" / "references" / "viral_edit_trends_library.json"
_ASSET_TRENDS_PATH = BASE_DIR / "app" / "assets" / "viral_edit_trends_library.json"

_TRENDS_CACHE: Optional[Dict[str, dict]] = None

# Silky FFmpeg xfade transitions mapped per trend/mode archetype
XFADE_POOLS: Dict[str, List[str]] = {
    "eye_match_cut_trend": ["circleopen", "smoothleft", "fade", "dissolve"],
    "velocity_twixtor_drop": ["slideleft", "slideright", "smoothleft", "circleopen"],
    "flow_seamless_match_cut": ["smoothleft", "dissolve", "fade", "slideright"],
    "phonk_aggressive_aura": ["slideleft", "circleopen", "slideright", "fade"],
    "text_behind_character_3d": ["fade", "dissolve", "smoothleft"],
    "manga_panel_split_trend": ["circleopen", "slideleft", "dissolve"],
    "silhouette_glow_reveal": ["fade", "circleopen", "dissolve"],
    "sad_dialogue_rain_cinema": ["dissolve", "fade"],
    "character_evolution_timeline": ["circleopen", "smoothleft", "dissolve", "fade"],
    "aesthetic_shinkai_montage": ["dissolve", "fade", "smoothleft"],
    # Mode defaults
    "long_story_flow": ["dissolve", "fade", "smoothleft"],
    "long_high_impact": ["slideleft", "slideright", "circleopen", "smoothleft"],
    "long_scene_dialogue": ["dissolve", "fade"],
    "shorts_story_flow": ["smoothleft", "dissolve", "fade"],
    "shorts_velocity_drop": ["slideleft", "slideright", "circleopen", "smoothleft"],
    "shorts_scene_dialogue": ["dissolve", "fade"],
}


def get_trends_file_path() -> Optional[Path]:
    if _SKILL_TRENDS_PATH.exists():
        return _SKILL_TRENDS_PATH
    if _ASSET_TRENDS_PATH.exists():
        return _ASSET_TRENDS_PATH
    return None


def load_trends(force_reload: bool = False) -> Dict[str, dict]:
    """Load the viral edit trends library from skill_bundle (or bundled assets fallback)."""
    global _TRENDS_CACHE
    if _TRENDS_CACHE is not None and not force_reload:
        return _TRENDS_CACHE

    path = get_trends_file_path()
    if not path:
        _TRENDS_CACHE = {}
        return _TRENDS_CACHE

    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            normalized: Dict[str, dict] = {}
            for tid, cfg in raw.items():
                if isinstance(cfg, dict):
                    entry = dict(cfg)
                    entry["id"] = tid
                    normalized[tid] = entry
            _TRENDS_CACHE = normalized
            return _TRENDS_CACHE
    except Exception:
        pass

    _TRENDS_CACHE = {}
    return _TRENDS_CACHE


def list_trends() -> List[dict]:
    """Return all viral edit trends as an ordered list."""
    return list(load_trends().values())


def get_trend(trend_id: Optional[str]) -> Optional[dict]:
    if not trend_id:
        return None
    return load_trends().get(trend_id.strip())


def find_matching_trend(query: str) -> Optional[Tuple[str, dict]]:
    q = (query or "").strip().lower()
    if not q:
        return None
    for tid, cfg in load_trends().items():
        if tid in q or str(cfg.get("name", "")).lower() in q:
            return tid, cfg
        for alias in cfg.get("aliases", []):
            if alias and alias.lower() in q:
                return tid, cfg
    return None


def map_trend_to_xfade(trend_id: Optional[str], mode: str = "long_story_flow") -> List[str]:
    """Return silky FFmpeg xfade transition sequence for the chosen trend or mode."""
    if trend_id and trend_id in XFADE_POOLS:
        return list(XFADE_POOLS[trend_id])
    return list(XFADE_POOLS.get(mode, ["dissolve", "fade", "smoothleft"]))
