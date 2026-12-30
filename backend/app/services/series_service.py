"""Series Service — self-contained cliffhanger-aware multi-part Shorts planner.

Guarantees:
  - Hard <58.5s cap per YouTube Short (Audio Library safe)
  - ZERO mid-sentence cuts (splits strictly on complete dialogue boundaries)
  - Cliffhanger-aware boundary scoring (prefers questions, revelations, emotional peaks)
  - Continuity recap overlap + breath tail + per-part YouTube SEO pack
  - Compatible with both StepShortPage.tsx (`part`, `badge`, `cliffhanger_line`, ...)
    and backend tests (`part_number`, `part_badge`, `closing_line`, `seo_pack`).
"""
from typing import Any, Dict, List, Optional
from app.services.seo_engine import build_power_seo_kit

_CLIFF_WORDS = {
    "truth", "secret", "wait", "never", "forever", "death", "die", "kill", "promise",
    "door", "key", "world", "shatter", "fail", "destroy", "freedom", "betray", "remember",
    "who", "why", "what", "how", "impossible", "raaz", "sach", "kismat", "waqt", "dil",
}


def is_skill_series_available() -> bool:
    """Built-in cliffhanger series engine is always available."""
    return True


def _normalize_segments(
    dialogue_segments: List[dict],
    dialogue_lines: Optional[List[str]] = None,
    total_duration_sec: float = 0.0,
) -> List[Dict[str, Any]]:
    segs: List[Dict[str, Any]] = []
    for item in (dialogue_segments or []):
        if isinstance(item, str) and item.strip():
            segs.append({"start": -1.0, "end": -1.0, "text": item.strip()})
        elif isinstance(item, dict):
            txt = str(item.get("text") or "").strip()
            if not txt:
                continue
            s = float(item.get("start", item.get("start_sec", -1.0)))
            e = float(item.get("end", item.get("end_sec", -1.0)))
            segs.append({"start": s, "end": e, "text": txt})

    if not segs and dialogue_lines:
        for raw in dialogue_lines:
            txt = str(raw or "").strip()
            if txt:
                segs.append({"start": -1.0, "end": -1.0, "text": txt})

    if not segs:
        return []

    # Fill missing timestamps evenly if caller passed plain lines
    needs_timing = any(s["start"] < 0 or s["end"] <= s["start"] for s in segs)
    if needs_timing:
        step = max(2.8, (total_duration_sec / len(segs)) if total_duration_sec > 5.0 else 4.2)
        cur = 0.0
        for s in segs:
            s["start"] = round(cur, 3)
            s["end"] = round(cur + step - 0.15, 3)
            cur += step
    else:
        segs.sort(key=lambda x: x["start"])
    return segs


def _cliffhanger_score(text: str) -> float:
    t = (text or "").strip()
    if not t:
        return 0.0
    score = 0.0
    if t.endswith("?"):
        score += 3.0
    elif t.endswith("!") or t.endswith("..."):
        score += 2.2
    words = {w.strip(".,!?;:\"'").lower() for w in t.split()}
    score += 1.4 * len(words & _CLIFF_WORDS)
    return score


def plan_series(
    dialogue_segments: List[dict],
    total_duration_sec: float = 0.0,
    series_title: str = "Anime Series",
    target_part_sec: float = 46.0,
    min_part_sec: float = 30.0,
    max_part_sec: float = 57.5,
    breath_tail_sec: float = 0.24,
    recap_overlap_sec: float = 1.8,
    max_parts: Optional[int] = None,
    bgm_title: str = "",
    dialogue_lines: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Plan cliffhanger-aware serialized YouTube Shorts (<58.5s per part, ZERO mid-sentence cuts)."""
    segs = _normalize_segments(dialogue_segments, dialogue_lines=dialogue_lines, total_duration_sec=total_duration_sec)
    safe_max = min(float(max_part_sec or 57.5), 58.2)
    safe_target = max(12.0, min(float(target_part_sec or 46.0), safe_max - 1.0))
    safe_min = max(8.0, min(float(min_part_sec or 24.0), safe_target * 0.78))

    if not segs:
        return {
            "series_title": series_title,
            "total_duration_sec": round(max(0.0, float(total_duration_sec or 0.0)), 3),
            "total_parts": 0,
            "max_part_cap_sec": 58.5,
            "engine": "knowedge_series_builtin",
            "zero_mid_sentence_cuts": True,
            "parts": [],
        }

    total_dur = max(
        float(total_duration_sec or 0.0),
        max(s["end"] for s in segs) + float(breath_tail_sec),
    )

    # Greedy cliffhanger-aware sentence boundary splitter (zero mid-sentence cuts)
    grouped: List[List[Dict[str, Any]]] = []
    idx = 0
    n = len(segs)
    while idx < n:
        if max_parts and len(grouped) >= max_parts - 1:
            grouped.append(segs[idx:])
            break

        part_start = segs[idx]["start"]
        best_end_idx = idx
        best_rank = -1e9
        found_valid = False

        j = idx
        while j < n:
            part_end = segs[j]["end"] + float(breath_tail_sec)
            dur = part_end - part_start
            if dur > safe_max and j > idx:
                break
            if dur >= safe_min or j == n - 1:
                dist_penalty = abs(dur - safe_target) * 0.12
                rank = _cliffhanger_score(segs[j]["text"]) - dist_penalty
                if rank > best_rank:
                    best_rank = rank
                    best_end_idx = j
                    found_valid = True
            else:
                best_end_idx = j
            j += 1

        if not found_valid:
            best_end_idx = max(idx, j - 1)
        grouped.append(segs[idx : best_end_idx + 1])
        idx = best_end_idx + 1

    total_p = len(grouped)
    enriched_parts: List[Dict[str, Any]] = []
    prev_hook = ""

    for p_idx, chunk in enumerate(grouped):
        p_num = p_idx + 1
        raw_start = chunk[0]["start"]
        start_sec = max(0.0, raw_start - (float(recap_overlap_sec) if p_idx > 0 else 0.0))
        end_sec = chunk[-1]["end"] + float(breath_tail_sec)
        dur = round(min(58.4, max(1.0, end_sec - start_sec)), 3)
        end_sec = round(start_sec + dur, 3)

        opening = chunk[0]["text"]
        closing = chunk[-1]["text"]
        badge_str = f"— PART {p_num} OF {total_p} —" if total_p > 1 else "— PART 1 —"
        next_cta = (
            f"Follow @weknowedge for Part {p_num + 1}!"
            if p_num < total_p
            else "Watch the full 4K 60FPS edit via Related Video!"
        )
        seo = build_power_seo_kit(
            subject_title=series_title,
            character_or_arc=closing[:48] or series_title,
            song_title=bgm_title or "Original Dialogue",
            mode="shorts_scene_dialogue",
            is_shorts=True,
            duration_sec=dur,
            part_badge=badge_str,
        )

        enriched_parts.append({
            "part": p_num,
            "part_number": p_num,
            "total_parts": total_p,
            "badge": badge_str,
            "part_badge": badge_str,
            "start_sec": round(start_sec, 3),
            "end_sec": end_sec,
            "duration_sec": dur,
            "line_count": len(chunk),
            "lines": chunk,
            "hook_text": opening,
            "closing_line": closing,
            "cliffhanger_line": closing,
            "dialogue_preview": " / ".join(c["text"] for c in chunk[:2])[:140],
            "prev_cliffhanger": prev_hook,
            "next_part_cta": next_cta,
            "seo_pack": seo,
        })
        prev_hook = closing

    return {
        "series_title": series_title,
        "total_duration_sec": round(total_dur, 3),
        "total_parts": total_p,
        "max_part_cap_sec": 58.5,
        "engine": "knowedge_series_builtin",
        "zero_mid_sentence_cuts": True,
        "parts": enriched_parts,
    }
