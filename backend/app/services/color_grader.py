"""knowedge Adaptive Per-Scene & Per-Frame Cinema Color Grading Engine.

Adapted directly from knowedge-channel-skill's knowedge_color_grader.py with
7 curated theatrical LUTs, YCrCb skin-tone-protected vibrance, and fast 1/4-res
Optical Black Pro-Mist / 35mm Halation highlight bloom.
"""
from typing import Dict, Tuple, List
import cv2
import numpy as np

CINEMA_LOOK_PRESETS: Dict[str, dict] = {
    "natural_original": {
        "id": "natural_original",
        "label": "Original / True Color (No Filter)",
        "stock": "Untouched Native Source",
        "shadow_bgr": (0.0, 0.0, 0.0),
        "mid_bgr": (0.0, 0.0, 0.0),
        "high_bgr": (0.0, 0.0, 0.0),
        "s_curve": 0.0,
        "shadow_lift": 0.0,
        "vibrance": 1.0,
        "promist_strength": 0.0,
        "promist_tint_bgr": (255, 255, 255),
        "promist_thresh": 255,
        "swatches": ["#18181b", "#71717a", "#f4f4f5"],
    },
    "shinkai_golden_sunset": {
        "id": "shinkai_golden_sunset",
        "label": "Shinkai Twilight Gold",
        "stock": "CoMix Wave / Kodak 2383",
        "shadow_bgr": (14.0, -3.0, 5.0),
        "mid_bgr": (-2.0, 4.0, 9.0),
        "high_bgr": (-8.0, 7.0, 18.0),
        "s_curve": 0.22,
        "shadow_lift": 4.0,
        "vibrance": 1.22,
        "promist_strength": 0.24,
        "promist_tint_bgr": (175, 225, 255),
        "promist_thresh": 190,
        "swatches": ["#241838", "#9c5b4a", "#e5b85b"],
    },
    "midnight_moonlit_indigo": {
        "id": "midnight_moonlit_indigo",
        "label": "Midnight Moonlit Indigo",
        "stock": "Kodak Vision3 500T",
        "shadow_bgr": (12.0, 5.0, -5.0),
        "mid_bgr": (4.0, 2.0, -1.0),
        "high_bgr": (-2.0, 4.0, 10.0),
        "s_curve": 0.20,
        "shadow_lift": 5.0,
        "vibrance": 1.18,
        "promist_strength": 0.20,
        "promist_tint_bgr": (235, 245, 255),
        "promist_thresh": 195,
        "swatches": ["#0f1830", "#3a5a8c", "#d6e6ff"],
    },
    "sakuga_teal_crimson_impact": {
        "id": "sakuga_teal_crimson_impact",
        "label": "Sakuga Teal-Crimson Impact",
        "stock": "Ufotable / MAPPA IMAX",
        "shadow_bgr": (15.0, 7.0, -8.0),
        "mid_bgr": (3.0, 0.0, 3.0),
        "high_bgr": (-6.0, 4.0, 16.0),
        "s_curve": 0.28,
        "shadow_lift": 2.0,
        "vibrance": 1.24,
        "promist_strength": 0.22,
        "promist_tint_bgr": (205, 225, 255),
        "promist_thresh": 192,
        "swatches": ["#0b252c", "#2d6a75", "#e85d3f"],
    },
    "emotional_pastel_velvet": {
        "id": "emotional_pastel_velvet",
        "label": "Emotional Pastel Velvet",
        "stock": "Kodak 2383 + Black Pro-Mist",
        "shadow_bgr": (10.0, 1.0, 5.0),
        "mid_bgr": (-1.0, 3.0, 6.0),
        "high_bgr": (-4.0, 5.0, 11.0),
        "s_curve": 0.16,
        "shadow_lift": 6.0,
        "vibrance": 1.14,
        "promist_strength": 0.25,
        "promist_tint_bgr": (215, 232, 255),
        "promist_thresh": 196,
        "swatches": ["#2d2438", "#c895a8", "#f7e3d4"],
    },
    "daylight_film_emerald": {
        "id": "daylight_film_emerald",
        "label": "Daylight Film Emerald",
        "stock": "Fuji Eterna 250D",
        "shadow_bgr": (9.0, 6.0, -4.0),
        "mid_bgr": (2.0, 4.0, 1.0),
        "high_bgr": (-4.0, 5.0, 9.0),
        "s_curve": 0.18,
        "shadow_lift": 3.0,
        "vibrance": 1.20,
        "promist_strength": 0.16,
        "promist_tint_bgr": (215, 242, 255),
        "promist_thresh": 208,
        "swatches": ["#122b26", "#38b28b", "#cfe8e0"],
    },
    "epic_teal_orange_imax": {
        "id": "epic_teal_orange_imax",
        "label": "Epic IMAX Teal & Gold",
        "stock": "DaVinci Theatrical Grade",
        "shadow_bgr": (14.0, 6.0, -7.0),
        "mid_bgr": (-2.0, 3.0, 7.0),
        "high_bgr": (-5.0, 6.0, 12.0),
        "s_curve": 0.22,
        "shadow_lift": 4.0,
        "vibrance": 1.20,
        "promist_strength": 0.18,
        "promist_tint_bgr": (205, 235, 255),
        "promist_thresh": 200,
        "swatches": ["#112733", "#4b7b8c", "#e5a94e"],
    },
    "crimson_ember": {
        "id": "crimson_ember",
        "label": "Crimson Ember Dark",
        "stock": "AOT / Dark Phonk Grade",
        "shadow_bgr": (4.0, -2.0, 9.0),
        "mid_bgr": (-4.0, -1.0, 11.0),
        "high_bgr": (-9.0, 3.0, 20.0),
        "s_curve": 0.30,
        "shadow_lift": 2.0,
        "vibrance": 1.22,
        "promist_strength": 0.24,
        "promist_tint_bgr": (140, 170, 255),
        "promist_thresh": 182,
        "swatches": ["#1a0e10", "#8b2622", "#e85d3f"],
    },
}

_GRADE_LUT_CACHE: Dict[tuple, np.ndarray] = {}


def list_luts() -> List[dict]:
    return [
        {
            "id": v["id"],
            "label": v["label"],
            "stock": v["stock"],
            "swatches": v["swatches"],
            "promist_strength": v["promist_strength"],
        }
        for v in CINEMA_LOOK_PRESETS.values()
    ]


def analyze_frame_color_telemetry(frame_bgr: np.ndarray) -> dict:
    small = cv2.resize(frame_bgr, (192, 108), interpolation=cv2.INTER_AREA)
    ycrcb = cv2.cvtColor(small, cv2.COLOR_BGR2YCrCb)
    hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
    lab = cv2.cvtColor(small, cv2.COLOR_BGR2LAB)

    y = ycrcb[:, :, 0].astype(np.float32)
    cr = ycrcb[:, :, 1]
    cb = ycrcb[:, :, 2]

    luma_mean = float(y.mean())
    p5, p95 = float(np.percentile(y, 5)), float(np.percentile(y, 95))
    contrast_span = max(1.0, p95 - p5)
    dark_pct = float((y < 52.0).mean())
    bright_pct = float((y > 205.0).mean())
    sat_mean = float(hsv[:, :, 1].mean()) / 255.0
    warm_bias = float(lab[:, :, 2].mean()) - 128.0
    magenta_bias = float(lab[:, :, 1].mean()) - 128.0
    skin_mask = (cr >= 132) & (cr <= 174) & (cb >= 76) & (cb <= 128) & (y >= 60)
    skin_pct = float(skin_mask.mean())

    if luma_mean < 92.0 and warm_bias < 6.0:
        look = "midnight_moonlit_indigo" if dark_pct >= 0.30 else "sakuga_teal_crimson_impact"
    elif warm_bias >= 11.0 and (luma_mean < 165.0 or magenta_bias > 2.5):
        look = "shinkai_golden_sunset"
    elif skin_pct >= 0.22 and contrast_span < 185.0:
        look = "emotional_pastel_velvet"
    elif luma_mean >= 145.0 and warm_bias < 10.0:
        look = "daylight_film_emerald"
    elif contrast_span >= 190.0 and sat_mean >= 0.34:
        look = "sakuga_teal_crimson_impact"
    else:
        look = "epic_teal_orange_imax"

    # Extract 3 dominant hex colors
    pixels = small.reshape(-1, 3)
    step = max(1, len(pixels) // 600)
    sample = pixels[::step].astype(np.float32)
    dominant_hex = []
    if len(sample) >= 3:
        criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 10, 1.0)
        _, _, centers = cv2.kmeans(sample, 3, None, criteria, 3, cv2.KMEANS_PP_CENTERS)
        for c in centers:
            b, g, r = [int(np.clip(v, 0, 255)) for v in c]
            dominant_hex.append(f"#{r:02x}{g:02x}{b:02x}")

    return {
        "look": look,
        "look_label": CINEMA_LOOK_PRESETS[look]["label"],
        "luma_mean": round(luma_mean, 2),
        "contrast_span": round(contrast_span, 2),
        "dark_pct": round(dark_pct, 3),
        "bright_pct": round(bright_pct, 3),
        "sat_mean": round(sat_mean, 3),
        "warm_bias": round(warm_bias, 2),
        "skin_pct": round(skin_pct, 3),
        "dominant_colors": dominant_hex,
    }


def _build_3way_filmic_lut(look_name: str, exposure_delta: float = 0.0, s_curve_boost: float = 0.0) -> np.ndarray:
    key = (look_name, round(exposure_delta, 2), round(s_curve_boost, 2))
    if key in _GRADE_LUT_CACHE:
        return _GRADE_LUT_CACHE[key]

    cfg = CINEMA_LOOK_PRESETS.get(look_name, CINEMA_LOOK_PRESETS["epic_teal_orange_imax"])
    x = np.linspace(0.0, 1.0, 256, dtype=np.float32)
    x_exp = np.clip(x + exposure_delta, 0.0, 1.0)
    sc = max(0.0, min(0.38, float(cfg["s_curve"]) + s_curve_boost))
    base = x_exp - sc * 0.16 * np.sin(2.0 * np.pi * x_exp)
    lift = float(cfg["shadow_lift"]) / 255.0
    base = lift + base * (1.0 - lift * 0.85)

    w_sh = np.clip(1.0 - x * 2.2, 0.0, 1.0) ** 1.6
    w_hi = np.clip((x - 0.52) * 2.1, 0.0, 1.0) ** 1.6
    w_mi = np.clip(1.0 - w_sh - w_hi, 0.0, 1.0)

    chans = []
    for c in range(3):
        shift = (w_sh * cfg["shadow_bgr"][c] + w_mi * cfg["mid_bgr"][c] + w_hi * cfg["high_bgr"][c]) / 255.0
        chans.append(np.clip((base + shift) * 255.0, 0.0, 255.0).astype(np.uint8))

    lut = np.stack(chans, axis=1).reshape(1, 256, 3)
    _GRADE_LUT_CACHE[key] = lut
    return lut


def apply_optical_promist_halation(
    frame_bgr: np.ndarray,
    strength: float = 0.20,
    thresh: int = 196,
    tint_bgr: Tuple[int, int, int] = (225, 240, 255),
) -> np.ndarray:
    if strength <= 0.01:
        return frame_bgr
    h, w = frame_bgr.shape[:2]
    sw, sh = max(64, w // 4), max(64, h // 4)
    small = cv2.resize(frame_bgr, (sw, sh), interpolation=cv2.INTER_AREA)
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    _, hi_mask = cv2.threshold(gray, int(thresh), 255, cv2.THRESH_TOZERO)
    glow_src = small.astype(np.float32) * (hi_mask.astype(np.float32) / 255.0)[:, :, None]
    g1 = cv2.GaussianBlur(glow_src, (0, 0), sigmaX=max(3.0, sw * 0.014))
    g2 = cv2.GaussianBlur(glow_src, (0, 0), sigmaX=max(9.0, sw * 0.042))
    tint = np.array(tint_bgr, dtype=np.float32).reshape(1, 1, 3) / 255.0
    bloom_s = np.clip((g1 * 0.65 + g2 * 0.45) * tint * (strength * 1.45), 0.0, 255.0).astype(np.uint8)
    bloom_full = cv2.resize(bloom_s, (w, h), interpolation=cv2.INTER_LINEAR)
    inv_a = cv2.bitwise_not(frame_bgr)
    inv_b = cv2.bitwise_not(bloom_full)
    return cv2.bitwise_not(cv2.multiply(inv_a, inv_b, scale=1.0 / 255.0))


def _fast_exposure_telemetry(frame_bgr: np.ndarray, look: str) -> dict:
    """Ultra-fast luma/contrast telemetry without cv2.kmeans when look is already forced."""
    small = cv2.resize(frame_bgr, (128, 72), interpolation=cv2.INTER_AREA)
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY).astype(np.float32)
    luma_mean = float(gray.mean())
    p5, p95 = float(np.percentile(gray, 5)), float(np.percentile(gray, 95))
    return {
        "look": look,
        "look_label": CINEMA_LOOK_PRESETS[look]["label"],
        "luma_mean": round(luma_mean, 2),
        "contrast_span": round(max(1.0, p95 - p5), 2),
        "dominant_colors": [],
    }


def apply_adaptive_cinema_grade(
    frame_bgr: np.ndarray,
    forced_look: str = "",
    intensity: float = 1.0,
    enable_promist: bool = True,
) -> Tuple[np.ndarray, dict]:
    if forced_look and forced_look in CINEMA_LOOK_PRESETS:
        look = forced_look
        telem = _fast_exposure_telemetry(frame_bgr, look)
    else:
        telem = analyze_frame_color_telemetry(frame_bgr)
        look = telem["look"]
    cfg = CINEMA_LOOK_PRESETS[look]

    exp_delta = 0.035 if telem["luma_mean"] < 55.0 else (-0.025 if telem["luma_mean"] > 195.0 else 0.0)
    sc_boost = 0.05 if telem["contrast_span"] < 145.0 else 0.0

    lut3 = _build_3way_filmic_lut(look, exposure_delta=exp_delta, s_curve_boost=sc_boost)
    graded = cv2.LUT(frame_bgr, lut3)

    vib = float(cfg["vibrance"])
    if vib > 1.01:
        yc = cv2.cvtColor(graded, cv2.COLOR_BGR2YCrCb)
        cr = yc[:, :, 1].astype(np.float32)
        cb = yc[:, :, 2].astype(np.float32)
        skin = ((cr >= 132) & (cr <= 174) & (cb >= 76) & (cb <= 128)).astype(np.float32)
        eff_vib = vib * (1.0 - skin) + min(1.05, vib) * skin
        yc[:, :, 1] = np.clip((cr - 128.0) * eff_vib + 128.0, 0, 255).astype(np.uint8)
        yc[:, :, 2] = np.clip((cb - 128.0) * eff_vib + 128.0, 0, 255).astype(np.uint8)
        graded = cv2.cvtColor(yc, cv2.COLOR_YCrCb2BGR)

    if enable_promist:
        graded = apply_optical_promist_halation(
            graded,
            strength=float(cfg["promist_strength"]) * float(intensity),
            thresh=int(cfg["promist_thresh"]),
            tint_bgr=cfg["promist_tint_bgr"],
        )

    if intensity < 0.99:
        graded = cv2.addWeighted(frame_bgr, 1.0 - intensity, graded, intensity, 0)

    telem["applied_look"] = look
    telem["applied_label"] = cfg["label"]
    return graded, telem
