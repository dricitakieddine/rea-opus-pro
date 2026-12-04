# End-to-End Test Procedure — REELIZE v1.4.0

Reproduces the validated upload-to-export video workflow against real video.

## Prerequisites

- Python 3.13+ with `backend/requirements.txt` installed
- FFmpeg 9.0+ and FFprobe on PATH (`ffprobe` executable)
- Backend running: `uvicorn app.main:app` from `backend/`
- Frontend running: `npm run dev` from `frontend/` (optional — API-level E2E does not require it)
- A test MP4 with audio, 1920×1080, ≥ 256 s duration (see `docs/TEST_ENVIRONMENT.md`)

## Step-by-Step

### 1. Start the backend

```powershell
cd backend
$env:PYTHONPATH="."
uvicorn app.main:app --reload
```

Confirm health: `GET http://127.0.0.1:8000/` returns `200 OK`.

### 2. Create a project

```http
POST /api/projects
{
  "title": "E2E Test Project",
  "description": "Reelize v1.4.0 E2E validation"
}
```

Record the returned `project_id`.

### 3. Upload a video

```http
POST /api/uploads
Content-Type: multipart/form-data

file: <path to test_mooc_audio.mp4>
project_id: <project_id>
```

Confirm the file is saved under `data/uploads/`.

### 4. Start analysis

```http
POST /api/analyze
{
  "project_id": <project_id>
}
```

### 5. Poll status until READY

```http
GET /api/status/{project_id}
```

Poll until `status == READY`. Expect pipeline stages: `EXTRACTING → TRANSCRIBING → ANALYZING → DETECTING_CLIPS → READY`.

### 6. List clips and inspect the first clip

```http
GET /api/clips/project/{project_id}
```

Confirm ≥ 1 clip is returned with `start_time`, `end_time`, `score`, `transcript_text`, and `content_type`.

Inspect the first clip:

```http
GET /api/clips/{clip_id}
```

### 7. Edit clip timing (PUT)

```http
PUT /api/clips/{clip_id}
{
  "start_time": <adjusted_start>,
  "end_time": <adjusted_end>
}
```

Confirm `200 OK` and updated timing/duration.

> **Limitation:** `transcript_text` cannot be edited via `ClipUpdate` — the schema has no `transcript_text` field. Timing and SEO fields only.

### 8. Generate SEO

```http
POST /api/clips/{clip_id}/seo
```

Confirm `seo_title`, `seo_description`, `seo_hashtags`, and `seo_hook` are populated.

### 9. Render the clip to 9:16

```http
POST /api/clips/{clip_id}/render
{
  "aspect_ratio": "9:16",
  "reframe_enabled": true,
  "burn_captions": true
}
```

Poll render status until `READY`. Record `rendered_path`.

### 10. Verify exported MP4 quality with FFprobe

```powershell
ffprobe -v quiet -print_format json -show_streams -select_streams v:0 "<rendered_path>"
ffprobe -v quiet -print_format json -show_streams -select_streams a:0 "<rendered_path>"
```

Expected:
- Video: `h264`, `yuv420p`, `1080 × 1920`, ~24 fps
- Audio: `aac`, stereo
- No corruption, no black frames, audio sync OK

### 11. Download and re-probe the exported MP4

```http
GET /clips/<basename_of_rendered_path>
```

Save locally and re-run `ffprobe`. Confirm the downloaded copy matches the server file (same dimensions, codec, duration).

## Success Criteria

- All 11 steps complete without error
- Exported MP4 is 1080 × 1920 (9:16), h264, yuv420p, AAC stereo
- Downloaded copy re-probes identical to server file
- Backend test suite: 30/30 pass
- Frontend `tsc --noEmit` clean and `npm run build` succeeds

## Regression Test Script

A lightweight Python regression script covering the upload-to-export workflow is available as `backend/tests/test_e2e_regression.py` (where practical — requires a running backend and a test video). See that file for the script and its skip conditions.
