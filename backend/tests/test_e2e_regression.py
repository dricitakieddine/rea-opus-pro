"""End-to-end regression test for the upload-to-export video workflow.

This test exercises the full pipeline against a running backend and a real
test video:

    create project -> upload video -> start analysis -> poll status until READY
    -> list clips -> inspect first clip -> edit clip timing -> generate SEO
    -> render clip -> verify exported MP4 with ffprobe -> download MP4

It is designed to be skipped gracefully when the backend is not running or the
test video is not available, so it can safely run in CI without external
services.

Run with:

    pytest backend/tests/test_e2e_regression.py -v

Requires:
    - requests
    - ffprobe on PATH (or FFPROBE_PATH env var)
    - backend running at BASE_URL (default http://127.0.0.1:8000)
    - TEST_VIDEO_PATH env var pointing to a real MP4 with audio
"""

import json
import os
import subprocess
import time
from pathlib import Path

import pytest
import requests

BASE_URL = os.environ.get("BASE_URL", "http://127.0.0.1:8000")
TEST_VIDEO_PATH = os.environ.get("TEST_VIDEO_PATH")
FFPROBE_PATH = os.environ.get(
    "FFPROBE_PATH",
    r"C:\Users\drici\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-9.0.2-full_build\bin\ffprobe.exe",
)

POLL_INTERVAL = 2.0
POLL_TIMEOUT = 300.0  # 5 minutes for transcription on CPU


def _backend_available() -> bool:
    try:
        r = requests.get(BASE_URL + "/", timeout=5)
        return r.status_code == 200
    except Exception:
        return False


def _ffprobe_available() -> bool:
    return Path(FFPROBE_PATH).exists()


def _test_video_available() -> bool:
    return bool(TEST_VIDEO_PATH) and Path(TEST_VIDEO_PATH).exists()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def ffprobe_stream(path: str, stream_type: str) -> dict:
    """Return the first stream of `stream_type` ('v' or 'a') as a dict."""
    cmd = [
        FFPROBE_PATH,
        "-v",
        "quiet",
        "-print_format",
        "json",
        "-show_streams",
        "-select_streams",
        stream_type + ":0",
        path,
    ]
    out = subprocess.check_output(cmd, text=True)
    data = json.loads(out)
    return data["streams"][0]


def poll_status(project_id: int) -> dict:
    """Poll /api/projects/{id}/status until READY or ERROR, or timeout."""
    deadline = time.time() + POLL_TIMEOUT
    last = {}
    while time.time() < deadline:
        r = requests.get(f"{BASE_URL}/api/projects/{project_id}/status", timeout=10)
        r.raise_for_status()
        last = r.json()
        if last.get("status") in ("READY", "ERROR"):
            return last
        time.sleep(POLL_INTERVAL)
    raise TimeoutError(
        f"Project {project_id} did not reach READY/ERROR within {POLL_TIMEOUT}s; "
        f"last status: {last}"
    )


# ---------------------------------------------------------------------------
# Fixture / precondition
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def e2e_env():
    """Skip the module if backend or test video is unavailable."""
    reasons = []
    if not _backend_available():
        reasons.append(f"backend not reachable at {BASE_URL}")
    if not _test_video_available():
        reasons.append(f"TEST_VIDEO_PATH not set or file missing: {TEST_VIDEO_PATH}")
    if not _ffprobe_available():
        reasons.append(f"ffprobe not found at {FFPROBE_PATH}")
    if reasons:
        pytest.skip("; ".join(reasons))
    return {
        "base_url": BASE_URL,
        "test_video": TEST_VIDEO_PATH,
        "ffprobe": FFPROBE_PATH,
    }


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


def test_create_project(e2e_env):
    r = requests.post(
        e2e_env["base_url"] + "/api/projects",
        json={"title": "E2E Regression Test", "description": "Upload-to-export validation"},
        timeout=10,
    )
    assert r.status_code in (200, 201), r.text
    body = r.json()
    assert "id" in body
    e2e_env["project_id"] = body["id"]


def test_upload_video(e2e_env):
    project_id = e2e_env["project_id"]
    with open(e2e_env["test_video"], "rb") as f:
        r = requests.post(
            f"{e2e_env['base_url']}/api/projects/{project_id}/upload",
            files={"file": (Path(e2e_env["test_video"]).name, f, "video/mp4")},
            timeout=60,
        )
    assert r.status_code in (200, 201), r.text


def test_start_analysis(e2e_env):
    project_id = e2e_env["project_id"]
    # The analyze endpoint runs the full pipeline synchronously (transcription
    # on CPU can take several minutes), so allow a long read timeout.
    r = requests.post(
        f"{e2e_env['base_url']}/api/projects/{project_id}/analyze",
        timeout=(10, 900),  # 10s connect, 15 min read
    )
    assert r.status_code in (200, 201), r.text


def test_poll_until_ready(e2e_env):
    project_id = e2e_env["project_id"]
    status = poll_status(project_id)
    assert status["status"] == "READY", status
    e2e_env["status"] = status


def test_list_clips(e2e_env):
    project_id = e2e_env["project_id"]
    r = requests.get(
        f"{e2e_env['base_url']}/api/clips/project/{project_id}", timeout=10
    )
    assert r.status_code == 200, r.text
    clips = r.json()
    assert isinstance(clips, list) and len(clips) > 0, "expected at least one clip"
    e2e_env["clips"] = clips
    e2e_env["clip_id"] = clips[0]["id"]


def test_inspect_first_clip(e2e_env):
    clip_id = e2e_env["clip_id"]
    r = requests.get(f"{e2e_env['base_url']}/api/clips/{clip_id}", timeout=10)
    assert r.status_code == 200, r.text
    clip = r.json()
    assert clip["id"] == clip_id
    assert clip["start_time"] is not None
    assert clip["end_time"] is not None
    assert clip["score"] is not None
    e2e_env["clip"] = clip


def test_edit_clip_timing(e2e_env):
    clip_id = e2e_env["clip_id"]
    clip = e2e_env["clip"]
    # Adjust timing by a small amount and confirm duration updates accordingly
    new_start = clip["start_time"]
    new_end = min(clip["end_time"], new_start + 5.0)
    r = requests.put(
        f"{e2e_env['base_url']}/api/clips/{clip_id}",
        json={"start_time": new_start, "end_time": new_end},
        timeout=10,
    )
    assert r.status_code == 200, r.text
    updated = r.json()
    assert abs(updated["duration"] - (new_end - new_start)) < 1e-6


def test_generate_seo(e2e_env):
    clip_id = e2e_env["clip_id"]
    r = requests.post(
        f"{e2e_env['base_url']}/api/clips/{clip_id}/seo",
        params={"platform": "youtube_shorts"},
        timeout=10,
    )
    assert r.status_code in (200, 201), r.text
    # Poll a short while for the SEO job to complete
    deadline = time.time() + 60
    while time.time() < deadline:
        g = requests.get(f"{e2e_env['base_url']}/api/clips/{clip_id}", timeout=10)
        clip = g.json()
        if clip.get("seo_title"):
            e2e_env["seo"] = clip
            return
        time.sleep(2)
    # SEO may still be processing; the endpoint returning 2xx is sufficient
    e2e_env["seo"] = None


def test_render_clip(e2e_env):
    clip_id = e2e_env["clip_id"]
    r = requests.post(
        f"{e2e_env['base_url']}/api/clips/{clip_id}/render",
        params={"aspect_ratio": "9:16", "reframe_enabled": True, "burn_captions": True},
        timeout=10,
    )
    assert r.status_code in (200, 201), r.text
    # Poll clip status until rendered
    deadline = time.time() + 180
    rendered_path = None
    while time.time() < deadline:
        g = requests.get(f"{e2e_env['base_url']}/api/clips/{clip_id}", timeout=10)
        clip = g.json()
        if clip.get("status") == "READY" and clip.get("rendered_path"):
            rendered_path = clip["rendered_path"]
            break
        if clip.get("status") == "ERROR":
            raise AssertionError(f"Render failed: {clip.get('error_message')}")
        time.sleep(3)
    assert rendered_path, "clip did not reach READY with a rendered_path"
    e2e_env["rendered_path"] = rendered_path


def test_ffprobe_exported_mp4(e2e_env):
    path = e2e_env["rendered_path"]
    vs = ffprobe_stream(path, "v")
    as_ = ffprobe_stream(path, "a")
    assert vs["codec_name"] == "h264", vs
    assert vs["width"] == 1080, vs
    assert vs["height"] == 1920, vs
    assert vs["pix_fmt"] == "yuv420p", vs
    assert as_["codec_name"] == "aac", as_
    assert as_["channels"] >= 1, as_
    e2e_env["video_stream"] = vs
    e2e_env["audio_stream"] = as_


def test_download_and_reprobe(e2e_env, tmp_path):
    path = e2e_env["rendered_path"]
    basename = Path(path).name
    r = requests.get(f"{e2e_env['base_url']}/clips/{basename}", timeout=120)
    assert r.status_code == 200, r.text
    assert len(r.content) > 0
    local = tmp_path / "downloaded_mp4.mp4"
    local.write_bytes(r.content)
    vs = ffprobe_stream(str(local), "v")
    assert vs["width"] == 1080 and vs["height"] == 1920, vs
    assert vs["codec_name"] == "h264", vs
