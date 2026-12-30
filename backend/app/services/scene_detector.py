"""PySceneDetect (AdaptiveDetector) + OpenCV Smart Cut Ranker & dHash Deduplication."""
from pathlib import Path
from typing import List, Dict, Any
import cv2
import numpy as np


def _compute_dhash(frame_bgr: np.ndarray, hash_size: int = 8) -> int:
    gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
    resized = cv2.resize(gray, (hash_size + 1, hash_size), interpolation=cv2.INTER_AREA)
    diff = resized[:, 1:] > resized[:, :-1]
    val = 0
    for b in diff.flatten():
        val = (val << 1) | int(b)
    return val


def _hamming_distance(a: int, b: int) -> int:
    return bin(a ^ b).count("1")


def _score_cut(cap: cv2.VideoCapture, fps: float, start_sec: float, end_sec: float) -> Dict[str, Any]:
    mid_t = (start_sec + end_sec) * 0.5
    cap.set(cv2.CAP_PROP_POS_FRAMES, int(mid_t * fps))
    ok, frame = cap.read()
    if not ok or frame is None:
        return {"score": 0.0, "sharpness": 0.0, "motion": 0.0, "color_harmony": 0.0, "face_bonus": 0.0, "dhash": 0}

    small = cv2.resize(frame, (320, 180), interpolation=cv2.INTER_AREA)
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    sharpness = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
    color_harmony = float(hsv[:, :, 1].mean()) / 255.0

    # Motion estimate against a frame +0.18s later
    cap.set(cv2.CAP_PROP_POS_FRAMES, int(min(end_sec - 0.05, mid_t + 0.18) * fps))
    ok2, frame2 = cap.read()
    motion = 0.0
    if ok2 and frame2 is not None:
        g2 = cv2.cvtColor(cv2.resize(frame2, (320, 180)), cv2.COLOR_BGR2GRAY)
        motion = float(np.mean(cv2.absdiff(gray, g2)))

    # Anime/skin presence proxy (Haar optional)
    ycrcb = cv2.cvtColor(small, cv2.COLOR_BGR2YCrCb)
    skin_pct = float(((ycrcb[:, :, 1] >= 132) & (ycrcb[:, :, 1] <= 174) & (ycrcb[:, :, 2] >= 76) & (ycrcb[:, :, 2] <= 128)).mean())
    face_bonus = min(1.0, skin_pct * 3.2)

    dhash = _compute_dhash(small)

    norm_sharp = min(1.0, sharpness / 450.0)
    norm_motion = min(1.0, motion / 32.0)
    total_score = round((norm_sharp * 0.35 + norm_motion * 0.25 + color_harmony * 0.20 + face_bonus * 0.20) * 100.0, 1)

    return {
        "score": total_score,
        "sharpness": round(sharpness, 1),
        "motion": round(motion, 2),
        "color_harmony": round(color_harmony, 3),
        "face_bonus": round(face_bonus, 3),
        "dhash": dhash,
    }


def extract_and_rank_scenes(video_path: str, max_cuts: int = 24, min_scene_sec: float = 0.45) -> Dict[str, Any]:
    path = Path(video_path)
    if not path.exists():
        return {"error": "File not found", "scenes": []}

    cap = cv2.VideoCapture(str(path))
    fps = cap.get(cv2.CAP_PROP_FPS) or 24.0
    frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    duration = frame_count / fps if fps > 0 else 0.0
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
    cap.release()

    boundaries = []
    detector_used = "uniform_fallback"
    try:
        from scenedetect import open_video, SceneManager
        from scenedetect.detectors import AdaptiveDetector

        video = open_video(str(path))
        manager = SceneManager()
        manager.add_detector(AdaptiveDetector(adaptive_threshold=2.6, min_scene_len=int(max(8, min_scene_sec * fps))))
        manager.detect_scenes(video)
        scene_list = manager.get_scene_list()
        if scene_list:
            detector_used = "pyscenedetect_adaptive"
            for start, end in scene_list:
                s_t, e_t = start.get_seconds(), end.get_seconds()
                if e_t - s_t >= min_scene_sec:
                    boundaries.append((s_t, e_t))
    except Exception:
        pass

    if not boundaries and duration > 0:
        step = max(min_scene_sec, min(2.4, duration / max(1, min(12, int(duration / 1.5)))))
        t = 0.0
        while t < duration - 0.15:
            e = min(duration, t + step)
            if e - t >= 0.35:
                boundaries.append((t, e))
            t = e

    # Score & perceptual dHash deduplication
    ranked = []
    seen_hashes: List[int] = []
    score_cap = cv2.VideoCapture(str(path))
    score_fps = score_cap.get(cv2.CAP_PROP_FPS) or fps or 24.0
    try:
        for idx, (s_t, e_t) in enumerate(boundaries):
            metrics = _score_cut(score_cap, score_fps, s_t, e_t)
            h = metrics.pop("dhash")
            if any(_hamming_distance(h, prev) <= 6 for prev in seen_hashes):
                continue
            seen_hashes.append(h)
            ranked.append({
                "id": f"cut_{idx+1}",
                "start_sec": round(s_t, 3),
                "end_sec": round(e_t, 3),
                "duration_sec": round(e_t - s_t, 3),
                "dhash_hex": f"{h:016x}",
                **metrics,
            })

    finally:
        score_cap.release()
    ranked.sort(key=lambda x: x["score"], reverse=True)
    return {
        "file": path.name,
        "detector": detector_used,
        "duration_sec": round(duration, 2),
        "fps": round(fps, 2),
        "resolution": f"{width}x{height}",
        "total_detected": len(boundaries),
        "unique_kept": len(ranked[:max_cuts]),
        "scenes": ranked[:max_cuts],
    }
