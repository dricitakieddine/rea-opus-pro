# REA-OPUS PRO

Local-first AI video clipping platform that automatically discovers high-retention moments in long videos and renders publishable 9:16 shorts with captions, reframing, and SEO metadata.

## Overview

REA-OPUS PRO takes long-form videos (lectures, talks, interviews, presentations) and automatically:

1. **Transcribes** audio using local faster-whisper (no external API required)
2. **Detects scenes** using PySceneDetect
3. **Identifies high-retention clips** using an 11-dimension scoring model with sentence-aligned boundaries
4. **Generates captions** with karaoke-style word highlighting, burned into the video
5. **Reframes to 9:16** with face-aware smart cropping
6. **Produces SEO metadata** (titles, descriptions, hashtags) validated for publishability
7. **Renders MP4s** at 1080×1920 H.264/AAC with loudness normalization

All processing is local — no mandatory paid APIs, no cloud dependencies.

## Architecture

```
backend/          Python FastAPI application
  app/
    main.py       Application entry point, job handlers
    config.py     Pydantic settings from .env
    database.py   SQLAlchemy connection and session
    models.py     SQLAlchemy models (Project, Clip)
    schemas.py    Pydantic API schemas
    crud.py       Database operations
    api/          FastAPI route handlers
    services/     Business logic services
      caption_service.py   ASS/SRT caption generation with karaoke
      clip_service.py      Clip detection + 11-dimension scoring
      job_service.py       SQLite-backed job queue
      reframe_service.py   MediaPipe-based face tracking
      render_service.py    FFmpeg clip rendering + captions
      scene_service.py     PySceneDetect scene detection
      seo_service.py       SEO metadata generation
      semantic_service.py  TF-IDF semantic analysis
      transcription_service.py  faster-whisper transcription
      video_service.py     FFprobe metadata extraction
frontend/         React + TypeScript + Vite application
  src/
    components/   Reusable UI components
    pages/        Application pages
    services/     API client
    types/        TypeScript type definitions
data/             Runtime storage (uploads, clips, database)
```

## Processing Pipeline

```
QUEUED → DOWNLOADING → EXTRACTING → TRANSCRIBING → ANALYZING →
DETECTING_CLIPS → RANKING → GENERATING → READY → COMPLETE
```

With `ERROR` and `CANCELLED` branches at any stage.

### Clip Detection (Phase 4.1)

- Reconstructs a word-level timeline from Whisper transcription
- Segments into real sentences using punctuation and meaningful silences
- Builds clip candidates as contiguous ranges of whole sentences
- Scores each candidate on 11 retention dimensions:
  - Hook strength (20%), Idea completeness (15%), Curiosity gap (10%),
  - Information density (10%), Story momentum (10%), Payoff strength (10%),
  - Standalone context (10%), Pacing (5%), Quotability (5%), Novelty (3%), Visual potential (2%)
- Applies hard quality gates (boundary confidence ≥0.6, idea ≥45, standalone ≥35, payoff ≥30)
- Removes duplicates via TF-IDF + temporal overlap
- Selects diverse clips by content type

### Caption Generation

- ASS format with karaoke word-by-word highlighting (`\k` tags)
- Large bold text (48pt at 1080p) with black outline and shadow
- Safe margins (110px from bottom) for mobile viewing
- Short phrases (2-4 words per line) for readability
- First caption starts at 0s, none extend past clip end

### Rendering

- Output: 1080×1920 H.264/AAC MP4 with `yuv420p` and `+faststart`
- Audio loudness normalization: `loudnorm=I=-14:LRA=11:TP=-1.5`
- Face-aware reframing with center-crop fallback
- Burned-in captions via FFmpeg libass

## Installation

### Prerequisites

- Python 3.10+
- Node.js 18+
- FFmpeg 9.0+ (in PATH or configured via `.env`)

### Backend

```bash
cd backend
pip install -r requirements.txt
cp .env.example .env  # or edit existing .env
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Then open `http://localhost:5173`.

## Configuration

Edit `backend/.env` for your environment:

| Setting | Default | Description |
|---------|---------|-------------|
| `APP_NAME` | `Local Clipper` | Application name |
| `APP_VERSION` | `0.1.0` | Version |
| `DEBUG` | `true` | Debug mode |
| `DATABASE_URL` | `sqlite:///./data/storage/app.db` | SQLite database path |
| `FFMPEG_PATH` | `ffmpeg` | FFmpeg executable path |
| `FFPROBE_PATH` | `ffprobe` | FFprobe executable path |
| `WHISPER_MODEL` | `small` | Whisper model size (tiny/base/small/medium) |
| `WHISPER_DEVICE` | `cpu` | Whisper device (cpu/cuda) |
| `MIN_CLIP_DURATION` | `12` | Minimum clip duration (seconds) |
| `MAX_CLIP_DURATION` | `90` | Maximum clip duration (seconds) |
| `SCORE_THRESHOLD` | `38` | Minimum score for clip candidates |
| `SEO_MAX_TITLE_LENGTH` | `60` | Max SEO title length |
| `SEO_MAX_HASHTAGS` | `5` | Max SEO hashtags |

## API Endpoints

### Projects
- `POST /api/projects/` — Create project
- `GET /api/projects/` — List projects
- `GET /api/projects/{id}` — Get project
- `PUT /api/projects/{id}` — Update project
- `DELETE /api/projects/{id}` — Delete project
- `POST /api/projects/{id}/cancel` — Cancel processing

### Upload
- `POST /api/projects/{id}/upload` — Upload video file
- `POST /api/projects/{id}/download-url` — Download video from URL

### Analysis
- `POST /api/projects/{id}/analyze` — Start analysis pipeline

### Status
- `GET /api/projects/{id}/status` — Get processing status

### Clips
- `GET /api/clips/project/{id}` — List clips for project
- `GET /api/clips/{id}` — Get clip
- `PUT /api/clips/{id}` — Update clip
- `DELETE /api/clips/{id}` — Delete clip

### Render
- `POST /api/clips/{id}/render` — Render clip to MP4
- `GET /api/clips/{id}/download` — Get download info

### SEO
- `POST /api/clips/{id}/seo` — Generate SEO metadata

## Quality Gates

All generated clips must pass:

| Criterion | Threshold |
|-----------|-----------|
| Start boundary confidence | ≥ 0.6 |
| End boundary confidence | ≥ 0.6 |
| Idea completeness | ≥ 45 |
| Standalone context | ≥ 35 |
| Payoff strength | ≥ 30 |
| Duration | 12–90 seconds |
| Substance ratio | ≥ 0.4 |
| Banter hits | < 3 |

## Output

All rendered clips are:
- 1080×1920 (9:16) MP4
- H.264 video, AAC audio
- Loudness-normalized (-14 LUFS integrated)
- Captions burned into video (no separate subtitle stream)
- First caption at 0s, none past clip end

## Limitations

- Transcription is CPU-only (no GPU acceleration by default)
- Face-aware reframing falls back to center crop when MediaPipe/OpenCV face detection is unavailable
- No large embedding models; duplicate detection uses TF-IDF lexical baseline
- SEO titles are validated strictly; boring-but-correct fallback titles are used when no transcript sentence qualifies
- Maximum source video duration: 24 hours
- Maximum file size: 2GB

## Testing

```bash
cd backend
python tests/test_backend.py
```

```bash
cd frontend
npm run build
```

## License

Internal project — no public license.

## Claims

REA-OPUS PRO automatically identifies high-retention moments in long videos and converts them into standalone short-form videos. No "viral" or guaranteed performance claims are made.
