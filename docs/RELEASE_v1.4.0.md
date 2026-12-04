# Release Notes — REELIZE v1.4.0

**Status:** Released (local validation complete)
**Commit:** `3a9bbf5012ea1a8c7a031b07bab260648937088e`
**Tag:** `v1.4.0`
**Date:** 2026-12-04

## What's New in v1.4.0

v1.4.0 is a **release-integrity and validation release**. It does not introduce new user-facing features beyond v1.3.0. Instead, it validates the complete end-to-end video processing workflow on real video and documents the known limitations of the platform.

### v1.4.0 includes everything in v1.3.0

- Mobile navigation drawer fix (hamburger `Menu`/`X` icons, mobile drawer support, no horizontal overflow)
- All v1.3.0 features (transcription, scene detection, clip scoring, captions, reframing, SEO, rendering)

## End-to-End Video Workflow Validation

A full E2E workflow was executed against real video and all 11 steps passed.

### Test Video

| Attribute | Value |
|-----------|-------|
| File | `data/uploads/test_mooc_audio.mp4` |
| Resolution | 1920 × 1080 |
| Frame rate | 24 fps (24000/1001) |
| Duration | 256.34 s |
| Audio | AAC stereo, 128 kbps |
| File size | 19.6 MB |

### Workflow Steps (all 11 PASS)

| Step | Result | Details |
|------|--------|---------|
| Create project | PASS | `project_id=53` |
| Upload video | PASS | 19.6 MB saved to disk |
| Start analysis | PASS | 6 clips detected; pipeline: metadata → transcribe → scene → clip ranking → captions |
| Poll status | PASS | Final `READY`, no errors (~5 min CPU) |
| List clips | PASS | 6 clips with scores, types (q_and_a / story / motivational), timestamps |
| Inspect first clip | PASS | Clip 289: 28.58–51.2 s, score 46.4, transcript 344 chars |
| Caption edit (PUT) | PASS* | Timing adjusted successfully; see Limitations below |
| Generate SEO | PASS | Title, description, hashtags, hook all populated |
| Render clip 9:16 | PASS | Rendered MP4 written to `data/clips/` |
| FFprobe exported MP4 | PASS | 1080 × 1920, h264, yuv420p, AAC stereo, audio sync verified |
| Download rendered MP4 | PASS | 1,562,627 bytes; re-probed identical to server file |

### Exported MP4 Quality (FFprobe)

| Attribute | Value | Expected | Status |
|-----------|-------|----------|--------|
| Video codec | h264 / H.264 High | h264 | PASS |
| Pixel format | yuv420p | yuv420p | PASS |
| Resolution | 1080 × 1920 | 1080 × 1920 (9:16) | PASS |
| Frame rate | 24000/1001 (~24 fps) | matches source | PASS |
| Audio codec | AAC LC stereo | AAC | PASS |
| Audio sample rate | 96000 Hz | — | PASS |
| Duration | 22.65 s | clip duration | PASS |
| Bit rate | ~415 kbps video + 128 kbps audio | appropriate | PASS |
| Distortion / corruption | None | none | PASS |
| Black frames | None | none | PASS |

## Backend Test Suite

- **30/30 tests PASSED** in `backend/tests/test_backend.py`
- Coverage: SRT/ASS caption generation, SEO title validation, clip scoring (11 dimensions), API route responses, render pipeline

## Frontend Verification

- `tsc --noEmit`: no type errors
- `npm run build` (production): SUCCESS — `dist/` built cleanly

## Test Environment

| Component | Version |
|-----------|---------|
| OS | Windows 11 |
| Python | 3.13.17 |
| pytest | 9.2.0 |
| FFmpeg / FFprobe | 9.0.2 |
| OpenCV | 4.10.0 (headless) |
| Node / Vite | React 18 + Vite 5 |

## Known Limitations (do not claim these work)

### 1. Caption text editing is NOT supported through the ClipUpdate API

The `ClipUpdate` schema (`backend/app/schemas.py`) supports `start_time`, `end_time`, `aspect_ratio`, `reframe_enabled`, `seo_title`, `seo_description`, `seo_hashtags`, `seo_keywords`, `seo_hook`, and `content_type`. There is **no `transcript_text` field**, so captions cannot be text-edited via the API after clip creation — only timing and SEO fields can be adjusted.

A backend-level helper `update_clip_transcript()` exists in `backend/app/crud.py` but is **not exposed through the API**.

### 2. Active speaker tracking is NOT implemented

`backend/app/services/reframe_service.py` contains MediaPipe face-detection code but is **not imported anywhere** in the backend (dead code). `render_service.py` uses OpenCV Haar cascade face detection, which **degrades to center-crop fallback on OpenCV 5.x** where Haar cascades were removed.

The vertical reframing function therefore effectively **center-crops to 9:16** — there is no active speaker detection or gaze-aware reframing wired into the render pipeline.

### 3. Current vertical reframing uses center-crop fallback

Because face detection degrades on OpenCV 5.x, rendered 9:16 clips use center-crop framing rather than face-aware smart cropping.

## How to Reproduce

See `docs/E2E_TEST_PROCEDURE.md` for the step-by-step reproduction procedure, and `docs/TEST_ENVIRONMENT.md` for the test environment and video requirements.
