"""End-to-end pytest suite for knowedge Studio FastAPI Media Engine."""
import json
import subprocess
import time
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def _generate_sample_media(tmp_path: Path):
    video = tmp_path / "sample.mp4"
    audio = tmp_path / "sample.wav"
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "lavfi", "-i", "testsrc=duration=2.5:size=640x360:rate=30",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", str(video),
        ],
        check=True,
    )
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=2.5",
            "-ar", "48000", "-ac", "2", str(audio),
        ],
        check=True,
    )
    return str(video), str(audio)


def test_health():
    r = client.get("/api/health")
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "ok"
    assert data["brand"] == "knowedge"
    assert data["ffmpeg_available"] is True
    assert data["modes_count"] == 6
    assert data["skill_bundle_loaded"] is True
    assert data["trends_count"] == 10
    assert data["real_logo_available"] is True


def test_presets_and_luts():
    r = client.get("/api/presets")
    assert r.status_code == 200
    data = r.json()
    assert len(data["modes"]) == 6
    assert len(data["presets"]) == 6
    assert len(data["luts"]) >= 6


def test_director_parser():
    r = client.post("/api/director/parse", json={
        "instructions": "Use Hinglish captions, fast 0.45-0.9s cuts, shinkai sunset LUT, Part 2 of 3, -15dB ducking, anime4k",
        "mode": "shorts_scene_dialogue",
    })
    assert r.status_code == 200
    data = r.json()
    assert data["language"] == "hi-roman"
    assert data["lut"] == "shinkai_golden_sunset"
    assert data["part_badge"] == "— PART 2 OF 3 —"
    assert data["music_duck_db"] == -15
    assert data["enable_anime4k"] is True


def test_search_clips():
    r = client.get("/api/search/clips?q=suzume&limit=6")
    assert r.status_code == 200
    data = r.json()
    assert data["sakugabooru_tag"] == "suzume_no_tojimari"
    assert isinstance(data["clips"], list)


def test_search_music():
    r = client.get("/api/search/music?q=lofi&limit=6")
    assert r.status_code == 200
    data = r.json()
    assert isinstance(data["tracks"], list)


def test_lyrics_sync_and_ass():
    r = client.post("/api/lyrics/sync", json={
        "manual_lyrics": "[00:00.20]Hold my hand tonight\n[00:01.40]Under the fading light",
        "language": "en",
        "nudge_ms": 50,
    })
    assert r.status_code == 200
    data = r.json()
    assert data["source"] == "manual_lrc"
    assert data["count"] == 2
    assert data["lines"][0]["start"] == pytest.approx(0.25, abs=0.02)
    assert "Dialogue:" in data["ass_preview"]


def test_seo_and_thumbnails():
    seo = client.post("/api/seo/generate", json={
        "anime_title": "Suzume",
        "character_or_arc": "Suzume & Souta",
        "song_title": "Another Love",
        "artist_name": "Tom Odell",
        "mode": "shorts_velocity_drop",
        "duration_sec": 28.0,
    })
    assert seo.status_code == 200
    sd = seo.json()
    assert len(sd["titles"]) == 3
    assert sd["tags_char_count"] <= 500
    assert "Add Sound" in sd["shorts_sync_card"]

    th = client.post("/api/thumbnails/generate", json={
        "anime_title": "Suzume",
        "song_title": "Another Love",
        "aspect": "16:9",
        "resolution": "1080p",
    })
    assert th.status_code == 200
    td = th.json()
    assert td["count"] == 5
    assert all(t["zero_logo"] for t in td["thumbnails"])


def test_render_end_to_end_60fps_sync(tmp_path: Path):
    video, audio = _generate_sample_media(tmp_path)
    r = client.post("/api/render", json={
        "mode": "shorts_velocity_drop",
        "clip_paths": [video],
        "audio_path": audio,
        "lyrics": [{"start": 0.2, "end": 1.8, "text": "Stay with me tonight", "main_word": "tonight"}],
        "lut": "shinkai_golden_sunset",
        "caption_style": "shinkai_comet",
        "part_badge": "— PART 1 —",
        "target_duration_sec": 2.0,
        "quality": "720p",
        "enable_anime4k": True,
    })
    assert r.status_code == 200, r.text
    res = r.json()
    assert res["status"] == "completed"
    assert res["video"]["fps"] == "60/1"
    assert res["video"]["codec"] == "h264"
    assert res["audio"]["codec"] == "aac"
    assert res["av_sync_delta_ms"] < 120.0


def test_trends_library():
    r = client.get("/api/trends")
    assert r.status_code == 200
    data = r.json()
    assert data["count"] == 10
    assert len(data["trends"]) == 10
    ids = {t["id"] for t in data["trends"]}
    assert "eye_match_cut_trend" in ids
    assert "velocity_twixtor_drop" in ids


def test_series_plan_cliffhanger():
    segments = [
        {"start": 0.0, "end": 18.0, "text": "Wait, why did the door open by itself?"},
        {"start": 18.5, "end": 37.0, "text": "Nobody was supposed to know the key existed."},
        {"start": 37.5, "end": 53.0, "text": "And then he turned around and saw the truth."},
        {"start": 53.8, "end": 74.0, "text": "This changes everything we knew about the city."},
        {"start": 74.5, "end": 94.0, "text": "If we fail now, the sky will shatter completely."},
    ]
    r = client.post("/api/series/plan", json={
        "series_title": "Suzume Test Series",
        "dialogue_segments": segments,
        "total_duration_sec": 95.0,
        "target_part_sec": 46.0,
        "min_part_sec": 30.0,
        "max_part_sec": 57.5,
        "bgm_title": "Another Love",
    })
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["total_parts"] >= 2
    assert data["zero_mid_sentence_cuts"] is True
    for part in data["parts"]:
        assert part["duration_sec"] < 58.5
        assert "PART" in part["part_badge"]
        assert "seo_pack" in part and part["seo_pack"]


def test_lyrics_download_ass():
    lines = [
        {"start": 0.2, "end": 1.6, "text": "Hold my hand tonight", "main_word": "tonight"},
        {"start": 1.8, "end": 3.0, "text": "Under the fading light", "main_word": "light"},
    ]
    r = client.get(
        "/api/lyrics/download-ass",
        params={
            "lines_json": json.dumps(lines),
            "style": "shinkai_comet",
            "width": 1920,
            "height": 1080,
            "part_badge": "— PART 1 —",
            "duration_sec": 4.0,
            "filename": "qa_test_captions.ass",
        },
    )
    assert r.status_code == 200
    assert "attachment" in r.headers.get("content-disposition", "")
    assert "qa_test_captions.ass" in r.headers.get("content-disposition", "")
    body = r.text
    assert "[Script Info]" in body
    assert "Dialogue:" in body
    assert "tonight" in body


def test_thumbnails_from_video(tmp_path: Path):
    video, _ = _generate_sample_media(tmp_path)
    r = client.post("/api/thumbnails/from-video", json={
        "anime_title": "Suzume",
        "song_title": "Another Love",
        "aspect": "16:9",
        "resolution": "1080p",
        "video_path": video,
    })
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["count"] == 5
    assert len(data["thumbnails"]) == 5
    assert all(t["zero_logo"] is True for t in data["thumbnails"])
    assert data.get("hero_frame_path") and Path(data["hero_frame_path"]).exists()


def test_async_multicut_render_with_logo_outro(tmp_path: Path):
    clip1 = tmp_path / "cut1.mp4"
    clip2 = tmp_path / "cut2.mp4"
    audio = tmp_path / "music.wav"
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "lavfi", "-i", "testsrc=duration=2.5:size=640x360:rate=30",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", str(clip1),
        ],
        check=True,
    )
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "lavfi", "-i", "testsrc2=duration=2.5:size=640x360:rate=30",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", str(clip2),
        ],
        check=True,
    )
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=4.5",
            "-ar", "48000", "-ac", "2", str(audio),
        ],
        check=True,
    )

    start_resp = client.post("/api/render/start", json={
        "mode": "shorts_velocity_drop",
        "trend_id": "eye_match_cut_trend",
        "timeline_cuts": [
            {"clip_path": str(clip1), "start_sec": 0.0, "duration_sec": 2.0, "transition": "fade"},
            {"clip_path": str(clip2), "start_sec": 0.0, "duration_sec": 2.0, "transition": "circleopen"},
        ],
        "audio_path": str(audio),
        "lyrics": [{"start": 0.3, "end": 2.4, "text": "Stay with me tonight", "main_word": "tonight"}],
        "lut": "shinkai_golden_sunset",
        "caption_style": "shinkai_comet",
        "target_duration_sec": 3.5,
        "quality": "720p",
        "enable_anime4k": False,
        "seamless_loop": False,
        "include_logo_outro": True,
    })
    assert start_resp.status_code == 200, start_resp.text
    job_id = start_resp.json()["job_id"]

    final = None
    deadline = time.time() + 120.0
    while time.time() < deadline:
        poll = client.get(f"/api/render/{job_id}")
        assert poll.status_code == 200, poll.text
        body = poll.json()
        if body["status"] in ("completed", "failed"):
            final = body
            break
        time.sleep(0.5)

    assert final is not None, "Async render timed out"
    assert final["status"] == "completed", final
    assert final["progress"] == 100
    assert final["multicut"] is True
    assert final["logo_outro_applied"] is True
    assert final["video"]["fps"] == "60/1"
    assert final["video"]["color_space"] == "bt709"
    assert final["integrity"]["ok"] is True
    assert final["av_sync_delta_ms"] < 120.0

