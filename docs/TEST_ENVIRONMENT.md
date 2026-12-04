# Test Environment & Video Requirements — REELIZE v1.4.0

## Validated Test Environment

| Component | Version | Notes |
|-----------|---------|-------|
| OS | Windows 11 | |
| Python | 3.13.17 | Installed via winget (`Python.Python.3.13`) |
| pytest | 9.2.0 | Backend test runner |
| FFmpeg / FFprobe | 9.0.2 | Gyan FFmpeg full build |
| OpenCV | 4.10.0 (headless) | Face detection degrades to center-crop fallback |
| MediaPipe | 1.2.2 | Present but `reframe_service.py` is not imported (dead code) |
| faster-whisper | 1.1.1 | Local transcription, CPU |
| PySceneDetect | 0.7.1 | Scene boundary detection |
| Node / Vite | React 18 + Vite 5 | Frontend build toolchain |
| TypeScript | 5.6.3 | Frontend type checking |

## Test Video Requirements

The validated primary test video is:

| Attribute | Value |
|-----------|-------|
| File | `data/uploads/test_mooc_audio.mp4` |
| Container | MP4 |
| Video codec | h264 / H.264 |
| Resolution | 1920 × 1080 |
| Frame rate | 24 fps (24000/1001) |
| Duration | 256.34 s |
| Audio codec | AAC stereo |
| Audio sample rate | 44100 Hz |
| Audio bitrate | 128 kbps |
| File size | ~19.6 MB |

### General video requirements for E2E testing

- **Container:** MP4, MOV, AVI, MKV, WebM, or M4V
- **Resolution:** ≥ 720p recommended (1080p used in validation)
- **Duration:** ≥ 120 s to exercise scene detection and clip ranking
- **Audio:** Required — transcription depends on an audio track
- **Codecs:** H.264 video + AAC audio preferred for broadest compatibility

## Backend Test Suite

- File: `backend/tests/test_backend.py`
- Count: 30 tests
- Coverage: SRT/ASS caption generation, SEO title validation, clip scoring (11 dimensions), API route responses, render pipeline
- Result (validated): 30/30 PASSED

## Frontend Verification

- `tsc --noEmit`: must produce no type errors
- `npm run build`: must succeed and emit `dist/`

## Where Results Are Stored

- Uploaded videos: `data/uploads/`
- Rendered clips + captions: `data/clips/`
- SQLite database: `data/` (runtime storage, not in git)

## Known Limitations Documented in This Release

1. Caption text editing is NOT supported through the `ClipUpdate` API (no `transcript_text` field).
2. Active speaker tracking is NOT implemented (`reframe_service.py` is dead code).
3. Vertical reframing uses center-crop fallback (face detection degrades on OpenCV 5.x).
