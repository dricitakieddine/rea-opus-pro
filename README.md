# Reelize

**Reelize** — An open-source AI-powered video clipping application that analyzes long videos, identifies engaging moments, and generates vertical short-form videos with synchronized captions.

**Status:** v1.1.0 — Premium local-first video clipping platform

---

## Overview

Reelize takes long-form videos (lectures, talks, interviews, presentations) and automatically:

1. **Transcribes** audio using local faster-whisper — no external API required
2. **Detects scenes** using PySceneDetect
3. **Identifies high-retention clips** using an 11-dimension scoring model with sentence-aligned boundaries
4. **Generates captions** with karaoke-style word highlighting, burned into the video
5. **Reframes to 9:16** with face-aware smart cropping
6. **Produces SEO metadata** (titles, descriptions, hashtags) validated for publishability
7. **Renders MP4s** at 1080×1920 H.264/AAC with loudness normalization

All processing is local — no mandatory paid APIs, no cloud dependencies, no account required.

---

## Brand Identity

| Element | Specification |
|---------|--------------|
| **Name** | Reelize |
| **Tagline** | Long videos. Short stories. |
| **Primary Color** | Muted Gold (`#d4af37`) |
| **Background** | Warm Deep Neutral (`#0a0a0b`) |
| **Typography** | Inter, system sans-serif |
| **Logo** | Geometric frame + cut + play triangle |

---

## Features

| Category | Capability |
|----------|-----------|
| **Transcription** | Local faster-whisper with word-level timestamps |
| **Scene Detection** | PySceneDetect for shot boundary detection |
| **Clip Scoring** | 11 retention dimensions (hook, idea completeness, curiosity, information density, story momentum, payoff, standalone context, pacing, quotability, novelty, visual potential) |
| **Quality Gates** | Hard thresholds on boundary confidence, idea completeness, standalone context, payoff strength, duration (12–90s), substance ratio, banter hits |
| **Deduplication** | TF-IDF semantic similarity + temporal overlap removal |
| **Captions** | Karaoke ASS format with `\k` word-level highlighting, gold accent, black outline/shadow, safe margins |
| **Reframing** | Face-aware 9:16 vertical crop with center-crop fallback |
| **Rendering** | 1080×1920 H.264/AAC MP4, loudnorm=-14 LUFS, yuv420p, faststart |
| **SEO** | Publishable titles, descriptions, hashtags from curated topic lexicon (no transcript bigrams) |
| **Cancellation** | Cooperative cancellation at every pipeline stage; `CANCELLED` project status |
| **Error Handling** | Every failure produces an error state; partial files cleaned up on download/upload/render failure |
| **Input** | File upload (MP4, MOV, AVI, MKV, WebM, M4V) or URL download (yt-dlp) |

---

## Architecture

```
backend/          Python FastAPI application
  app/
    main.py       Application entry point, job handlers, lifespan
    config.py     Pydantic settings from .env
    database.py   SQLAlchemy engine, session, table creation
    models.py     SQLAlchemy models (Project, Clip, enums)
    schemas.py    Pydantic API request/response schemas
    crud.py       Database CRUD operations
    api/          FastAPI route handlers
      analyze.py  Synchronous analysis pipeline with cancellation checks
      projects.py Project CRUD + cancel endpoint
      upload.py   Video file upload with UUID filenames
      download_url.py yt-dlp URL download with cleanup
      clips.py    Clip CRUD
      render.py   Clip render trigger
      seo.py      SEO generation trigger
      status.py   Processing status
    services/     Business logic services
      caption_service.py   SRT/ASS caption generation (karaoke styling)
      clip_service.py      Clip detection, 11-dim scoring, TF-IDF dedup
      job_service.py       SQLite-backed in-memory job queue + worker
      pipeline_utils.py    Shared words_for_segment / check_cancelled
      reframe_service.py   OpenCV face detection + center-crop fallback
      render_service.py    FFmpeg clip rendering + loudnorm + caption burn
      scene_service.py     PySceneDetect scene detection
      seo_service.py       SEO title/description/hashtag generation
      semantic_service.py  TF-IDF vectorizer + cosine similarity
      transcription_service.py faster-whisper transcription
      video_service.py     FFprobe metadata extraction
    storage/      Local filesystem storage adapter
    worker/       Background job processor loop
frontend/         React + TypeScript + Vite application
  src/
    components/   Reusable UI components (UploadZone, ClipCard, Timeline, etc.)
    pages/        Dashboard, Projects, ProjectDetail, ClipEditor, Settings
    services/     API client (api.ts)
    types/        TypeScript type definitions
    brand.ts      Brand identity and design tokens
    assets/       Logo, favicon, brand assets
data/             Runtime storage (uploads, clips, SQLite database) — not in git
```

### Processing Pipeline

```
QUEUED → DOWNLOADING → EXTRACTING → TRANSCRIBING → ANALYZING →
DETECTING_CLIPS → RANKING → GENERATING → READY → COMPLETE
```

With `ERROR` and `CANCELLED` branches available at any stage.

---

## Technology Stack

| Layer | Technology |
|-------|-----------|
| Backend | Python 3.10+, FastAPI, SQLAlchemy, SQLite, Pydantic Settings |
| Transcription | faster-whisper (CTranslate2, CPU by default) |
| Scene Detection | PySceneDetect |
| Video Processing | FFmpeg 9.0+, FFprobe, OpenCV (face detection fallback) |
| Frontend | React 18, TypeScript, Vite, Tailwind CSS, Framer Motion, Lucide React |
| Downloads | yt-dlp |
| Dedup | TF-IDF (custom implementation, no heavy dependencies) |
| Animations | Framer Motion (page transitions, staggered entries, hover states) |

---

## Installation (Windows)

### Prerequisites

- **Python 3.10+** — https://python.org
- **Node.js 18+** — https://nodejs.org
- **FFmpeg 9.0+** — https://ffmpeg.org (or via winget: `winget install Gyan.FFmpeg`)

Add FFmpeg to your system PATH, or configure the path in `backend/.env`.

### Backend

```bash
cd backend
pip install -r requirements.txt
cp .env.example .env  # or edit existing .env
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

The backend will be available at `http://127.0.0.1:8000` with interactive API docs at `http://127.0.0.1:8000/docs`.

### Frontend

```bash
cd frontend
npm install
npm run dev
```

The frontend will be available at `http://localhost:5173` and proxies `/api` to the backend.

### Verify Installation

```bash
# Backend health
curl http://127.0.0.1:8000/health

# Backend tests
cd backend
python tests/test_backend.py

# Frontend type check
cd frontend
npx tsc --noEmit

# Frontend production build
npm run build
```

---

## Configuration

Copy `backend/.env.example` to `backend/.env` and adjust as needed:

| Setting | Default | Description |
|---------|---------|-------------|
| `APP_NAME` | `Reelize` | Application name |
| `APP_VERSION` | `1.1.0` | Application version |
| `DEBUG` | `true` | Debug mode (enables verbose logging) |
| `DATABASE_URL` | `sqlite:///./data/storage/app.db` | SQLite database path |
| `STORAGE_PATH` | `./data` | Base storage directory |
| `UPLOADS_PATH` | `./data/uploads` | Uploaded source videos |
| `PROJECTS_PATH` | `./data/projects` | Project metadata sidecars |
| `CLIPS_PATH` | `./data/clips` | Rendered clip output |
| `FFMPEG_PATH` | `ffmpeg` | FFmpeg executable path |
| `FFPROBE_PATH` | `ffprobe` | FFprobe executable path |
| `WHISPER_MODEL` | `small` | Whisper model size (tiny/base/small/medium) |
| `WHISPER_DEVICE` | `cpu` | Whisper device (cpu/cuda) |
| `WHISPER_COMPUTE_TYPE` | `int8` | Whisper compute type |
| `MIN_CLIP_DURATION` | `12` | Minimum clip duration (seconds) |
| `MAX_CLIP_DURATION` | `90` | Maximum clip duration (seconds) |
| `SCORE_THRESHOLD` | `38` | Minimum clip score |
| `MAX_CLIPS` | `10` | Maximum number of clips per project |
| `SEO_MAX_TITLE_LENGTH` | `60` | Max SEO title length |
| `SEO_MAX_DESCRIPTION_LENGTH` | `160` | Max SEO description length |
| `SEO_MAX_HASHTAGS` | `5` | Max SEO hashtags |
| `REFRAME_MIN_FACE_CONFIDENCE` | `0.5` | Minimum face detection confidence |

No API keys or secrets are required — all processing runs locally.

---

## How to Use

1. **Start the backend** — `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000` from `backend/`
2. **Start the frontend** — `npm run dev` from `frontend/`
3. **Open the app** — `http://localhost:5173`
4. **Import a video** — Upload a file (MP4, MOV, etc.) or paste a URL (YouTube, etc.)
5. **Analyze** — Click "Analyze video" to run the full pipeline (transcription → scene detection → clip scoring → captions)
6. **Review clips** — See detected clips with scores, content types, and durations
7. **Render** — Render individual clips to 1080×1920 MP4 with burned-in captions
8. **Export SEO** — Generate titles, descriptions, and hashtags for each clip
9. **Download** — Download rendered MP4 files

---

## Testing

### Backend Tests

```bash
cd backend
python tests/test_backend.py
```

30 tests covering: caption generation (SRT/ASS/karaoke/empty words/special characters), SEO title validation, clip scoring dimensions, quality gates, word timeline distribution, FFmpeg availability, render output validation, and more.

**Expected result:** 30 passed, 0 failed.

### Frontend Checks

```bash
cd frontend
npx tsc --noEmit      # TypeScript type check — must produce no output
npm run build         # Production build — must succeed
```

### Real Video Validation

Tested with a 1080p MIT OpenCourseWare source (256s):
- 6 clips detected and rendered
- All verified as H.264/AAC/1080×1920 via ffprobe
- All captions burned in (no separate subtitle stream)
- Caption sync verified (first at 0s, last ≤ clip duration)
- Scores: 41.5–65.8 (meaningful spread)
- Content types: q_and_a, story, motivational

Also tested URL download with a short 320×240 clip — download succeeded, correctly produced 0 clips for sub-minimum-duration source.

---

## Troubleshooting

| Issue | Solution |
|-------|-----------|
| `FFmpeg not found` | Install FFmpeg and add to PATH, or set `FFMPEG_PATH` in `.env` |
| `ModuleNotFoundError: fastapi` | Run `pip install -r backend/requirements.txt` |
| `npm install fails` | Delete `frontend/node_modules` and `package-lock.json`, retry |
| `Port 8000 already in use` | Another instance is running; stop it or change the port |
| `No clips detected` | Source may be too short (<12s) or transcript may not contain qualifying sentences |
| `Captions not burning` | Verify the .ass file exists in `data/clips/` and FFmpeg has libass support |
| `Job stuck in QUEUED` | The job worker is in-memory; restart the backend to reset |

---

## Known Limitations

- **Transcription is CPU-only** — no GPU acceleration by default. Set `WHISPER_DEVICE=cuda` if you have a compatible GPU.
- **Face-aware reframing falls back to center crop** — MediaPipe is not installed; OpenCV Haar cascades are used with graceful degradation.
- **No large embedding models** — duplicate detection uses a TF-IDF lexical baseline, not semantic embeddings.
- **SEO titles are validated strictly** — boring-but-correct fallback titles are used when no transcript sentence qualifies as publishable.
- **In-memory job queue** — backend restart loses queued jobs. Documented MVP limitation.
- **SQLite database** — single-writer limitation acceptable for local-first desktop use.
- **No user authentication** — local-first app designed for personal use.
- **Maximum source video duration: 24 hours**
- **Maximum file size: 2GB**

---

## Security and Privacy

- **No secrets in code** — no API keys, tokens, or credentials are committed.
- **`.env` is gitignored** — never commit your local `.env` file. Use `.env.example` as a template.
- **Local processing only** — no video, transcript, or clip data is sent to external services (except yt-dlp for URL downloads, which contacts the video host directly).
- **SQLite database is local** — `data/storage/app.db` is gitignored and contains only your local data.
- **All subprocess calls use argument arrays** — no `shell=True`, eliminating shell injection risk.
- **URL validation** — only `http://` and `https://` schemes are accepted.
- **UUID-based filenames** — uploaded and downloaded files use random UUIDs to prevent path traversal.
- **Partial file cleanup** — incomplete downloads, uploads, and renders are deleted on failure.

---

## Contributing

Contributions are welcome. Please:

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/your-feature`)
3. Make your changes
4. Run the test suite (`python tests/test_backend.py` and `npx tsc --noEmit`)
5. Commit with a clear message
6. Push and open a pull request

### Code Standards

- Python: follow PEP 8, use type hints where practical
- TypeScript: strict mode, no `any` casts, no `console.log` in production code
- All error paths must produce a useful error message or log
- No silent error swallowing

---

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE) for details.

---

## Disclaimer

Reelize is provided "as is" without warranty of any kind. No performance, virality, or engagement claims are made. Users are responsible for complying with applicable copyright and terms of service when downloading and processing videos.