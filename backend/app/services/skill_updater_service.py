"""Skill File Upload & Learning Service for knowedge Studio.

Allows users to upload an updated `SKILL.md` or `knowedge-channel-skill.zip`
right inside the website. Parses and summarizes sections, modes, LUTs, fonts,
duration locks, caption rules, and SEO rules so the studio remembers and learns
every update the user makes.
"""
import io
import json
import re
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from app.config import STORAGE_DIR

CUSTOM_SKILL_DIR = STORAGE_DIR / "custom_skill"
SKILL_STATE_PATH = CUSTOM_SKILL_DIR / "learned_skill.json"


def _parse_skill_markdown(md_text: str, filename: str) -> Dict[str, Any]:
    text = md_text or ""
    low = text.lower()

    headings = [m.group(1).strip() for m in re.finditer(r"^#{1,3}\s+(.+)$", text, re.M)]
    fonts_found = sorted({
        f for f in [
            "Cinzel-Bold", "CormorantGaramond-BoldItalic", "PlayfairDisplay-BoldItalic",
            "Syne-Bold", "BebasNeue-Regular", "Anton-Regular", "DancingScript-Bold",
            "Fraunces-Italic", "Oswald-Bold",
        ]
        if f.lower().replace("-", "") in low.replace("-", "").replace(" ", "")
    })
    modes_found = sorted({
        m for m in [
            "storyflow", "anime_edits", "scene_dialogue", "ae_velocity_drop",
            "clean_aesthetic_flow", "extreme_ae_velocity", "emotional_dialogue_story",
        ]
        if m in low
    })
    luts_found = sorted({
        lut for lut in [
            "shinkai_twilight", "sakura_pastel_dream", "deep_ocean_cyan",
            "warm_kodak_2383", "violet_rain_melancholy", "crimson_ember",
            "midnight_moonlit_indigo", "emotional_pastel_velvet",
        ]
        if lut in low
    })

    # Detect Shorts max cap & thumbnail version
    shorts_cap = 58.5 if "58.5" in text else (60.0 if "<60s" in low else 58.5)
    thumb_ver = "v2" if 'version="v2"' in low or "version 2" in low else ("v1" if "version 1" in low else "v2")

    # Key rule highlights
    highlights: List[str] = []
    if "shinkai comet liquid glow" in low:
        highlights.append("Locked Shinkai Comet Liquid Glow caption style")
    if "zero-logo" in low or "zero logo" in low:
        highlights.append("Strict Zero-Logo 4K thumbnail rule active")
    if "nano banana 3" in low:
        highlights.append("5 Nano Banana 3 thumbnail archetypes detected")
    if "1:1" in text and "smoked-glass" in low:
        highlights.append("Shorts Option 2 & 3 locked 1:1 smoked-glass framing")
    if "-14 lufs" in low:
        highlights.append("Broadcast -14 LUFS audio mastering detected")
    if "4k" in low and "60fps" in low:
        highlights.append("True Native 4K UHD 60fps clarity lock active")
    if "seo" in low or "tags" in low:
        highlights.append("Full YouTube SEO kit rules detected")

    return {
        "filename": filename,
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "chars": len(text),
        "sections_count": len(headings),
        "top_sections": headings[:16],
        "fonts_detected": fonts_found,
        "modes_detected": modes_found,
        "luts_detected": luts_found,
        "shorts_cap_sec": shorts_cap,
        "thumbnail_version": thumb_ver,
        "highlights": highlights,
    }


def ingest_skill_upload(file_bytes: bytes, filename: str) -> Dict[str, Any]:
    """Accept a `.md` or `.zip` knowedge skill file, extract SKILL.md, learn rules, and persist."""
    CUSTOM_SKILL_DIR.mkdir(parents=True, exist_ok=True)
    name = (filename or "SKILL.md").strip()
    md_text = ""

    if name.lower().endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(file_bytes), "r") as zf:
            skill_candidates = [n for n in zf.namelist() if n.lower().endswith("skill.md")]
            if not skill_candidates:
                md_candidates = [n for n in zf.namelist() if n.lower().endswith(".md")]
                if not md_candidates:
                    raise ValueError("ZIP file does not contain a SKILL.md or markdown file.")
                chosen = md_candidates[0]
            else:
                chosen = skill_candidates[0]
            md_text = zf.read(chosen).decode("utf-8", errors="ignore")
            (CUSTOM_SKILL_DIR / "SKILL.md").write_text(md_text, encoding="utf-8")
            name = f"{name} → {chosen}"
    else:
        md_text = file_bytes.decode("utf-8", errors="ignore")
        (CUSTOM_SKILL_DIR / "SKILL.md").write_text(md_text, encoding="utf-8")

    summary = _parse_skill_markdown(md_text, name)
    SKILL_STATE_PATH.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    return summary


def get_learned_skill_status() -> Dict[str, Any]:
    if not SKILL_STATE_PATH.exists():
        return {"loaded": False, "skill": None}
    try:
        data = json.loads(SKILL_STATE_PATH.read_text(encoding="utf-8"))
        return {"loaded": True, "skill": data}
    except Exception:
        return {"loaded": False, "skill": None}
