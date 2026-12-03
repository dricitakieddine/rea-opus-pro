# Technical Plan: Local AI Video Clipping Platform

## Source of Truth

This plan is based on the REA investigation report of OpusClip (https://www.opus.pro/). All findings are classified as:

- **OBSERVED**: Verified via REA CDP browser inspection and network capture
- **INFERRED**: Deducted from evidence but not directly verified
- **UNKNOWN**: Cannot be determined from public inspection

## Architecture Decision

### Backend: Python FastAPI

**Reasoning:** The video processing stack (PySceneDetect, OpenCV, faster-whisper, FFmpeg) is Python-native. FastAPI provides async API endpoints with automatic OpenAPI docs, Pydantic validation, and easy background task integration.

### Frontend: React + TypeScript + Vite

**Reasoning:** Modern, type-safe, fast build tool. TypeScript ensures API contracts match between frontend and backend.

### Database: SQLite (with clean abstraction for PostgreSQL later)

**Reasoning:** Local-first MVP. Zero-config. SQLAlchemy ORM with repository/service boundaries allows swapping to PostgreSQL later.

### Storage: Local filesystem (with abstraction for S3-compatible later)

**Reasoning:** Local-first MVP. Storage interface defined so S3 can be swapped in.

### Video Processing: FFmpeg + PySceneDetect + OpenCV

**Reasoning:** All open-source, local, no paid API dependencies.

### Transcription: faster-whisper

**Reasoning:** Open-source, runs locally on CPU, CTranslate2 optimization for speed.

### Face/Speaker Tracking: MediaPipe + OpenCV

**Reasoning:** Open-source, runs locally, architecture designed for model swapping.

### Job Queue: Simple SQLite-based queue (with background worker)

**Reasoning:** No external dependencies (no Redis/RabbitMQ needed for MVP). Jobs stored in SQLite, polled by a background worker thread.

---

## Project Structure

```
REA OPUS PRO/
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py              # FastAPI app entry
│   │   ├── config.py            # Pydantic settings
│   │   ├── database.py          # SQLite engine + session
│   │   ├── models.py            # SQLAlchemy models
│   │   ├── schemas.py           # Pydantic request/response schemas
│   │   ├── crud.py              # Database CRUD operations
│   │   ├── api/
│   │   │   ├── __init__.py
│   │   │   ├── deps.py          # Dependency injection
│   │   │   ├── projects.py      # POST/GET /api/projects
│   │   │   ├── upload.py        # POST /api/projects/:id/upload
│   │   │   ├── analyze.py       # POST /api/projects/:id/analyze
│   │   │   ├── status.py        # GET /api/projects/:id/status
│   │   │   ├── clips.py         # GET/POST /api/clips/:id
│   │   │   ├── render.py        # POST /api/clips/:id/render
│   │   │   └── seo.py           # POST /api/clips/:id/seo
│   │   ├── services/
│   │   │   ├── video_service.py      # FFmpeg metadata extraction
│   │   │   ├── transcription_service.py  # faster-whisper
│   │   │   ├── scene_service.py      # PySceneDetect scene detection
│   │   │   ├── clip_service.py       # Clip detection + scoring + ranking
│   │   │   ├── reframe_service.py    # Smart vertical reframing (MediaPipe)
│   │   │   ├── caption_service.py    # Dynamic captions (SRT/ASS/burned-in)
│   │   │   ├── render_service.py     # FFmpeg clip rendering
│   │   │   ├── seo_service.py        # SEO title/description/hashtags
│   │   │   └── job_service.py        # Job state management
│   │   ├── worker/
│   │   │   ├── __init__.py
│   │   │   ├── job_queue.py          # SQLite-backed job queue
│   │   │   └── processor.py          # Background job processor loop
│   │   └── storage/
│   │       ├── __init__.py
│   │       └── local.py            # Local filesystem storage adapter
│   ├── tests/
│   ├── requirements.txt
│   └── .env
├── frontend/
│   ├── package.json
│   ├── tsconfig.json
│   ├── vite.config.ts
│   ├── index.html
│   └── src/
│       ├── main.tsx
│       ├── App.tsx
│       ├── components/
│       ├── pages/
│       │   ├── Dashboard.tsx
│       │   ├── Projects.tsx
│       │   ├── ProjectDetail.tsx
│       │   ├── ClipEditor.tsx
│       │   └── Settings.tsx
│       ├── services/
│       │   └── api.ts
│       ├── types/
│       └── styles/
├── data/
│   ├── uploads/          # User-uploaded source videos
│   ├── projects/         # Project metadata (JSON sidecars)
│   ├── clips/            # Rendered clip output
│   └── storage/          # SQLite database file
├── docker-compose.yml
└── README.md
```

---

## API Contracts

### Projects

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/projects` | Create a new project |
| GET | `/api/projects` | List all projects |
| GET | `/api/projects/:id` | Get project details |
| POST | `/api/projects/:id/upload` | Upload video file |
| POST | `/api/projects/:id/analyze` | Start analysis pipeline |
| GET | `/api/projects/:id/status` | Get processing status |
| GET | `/api/projects/:id/clips` | Get detected clips |

### Clips

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/clips/:id` | Get clip details |
| POST | `/api/clips/:id/render` | Render clip to MP4 |
| GET | `/api/clips/:id/download` | Download rendered MP4 |
| POST | `/api/clips/:id/seo` | Generate SEO title/description/hashtags |
| POST | `/api/clips/:id/trim` | Update trim in/out points |
| POST | `/api/clips/:id/reframe` | Update reframe settings |
| POST | `/api/clips/:id/captions` | Update caption settings |

---

## Processing States

```
QUEUED → EXTRACTING → TRANSCRIBING → ANALYZING → DETECTING_CLIPS → RANKING → GENERATING → READY
                                                    ↳ ERROR (at any step)
```

---

## Clip Detection & Scoring Pipeline (Independent Design)

**NOT OpusClip's proprietary algorithm. Independent design using observable content signals:**

For each scene segment detected by PySceneDetect:

1. **Transcript completeness** — Does the segment contain complete sentences?
2. **Sentence boundaries** — Does it start/end at sentence boundaries?
3. **Topic changes** — Is there a topic shift within the segment?
4. **Speech density** — Words per minute in the segment
5. **Question/answer patterns** — Contains Q&A dialogue?
6. **Strong statements** — Contains declarative/assertive language?
7. **Emotional language** — Contains sentiment-laden words?
8. **Narrative completeness** — Does it tell a complete mini-story?
9. **Silence at boundaries** — Silent frames at start/end (good cut points)?
10. **Clip duration** — Between 15-90 seconds (optimal for shorts)?
11. **Beginning/end quality** — Clean cut points?

**Output per candidate:**
```
Candidate #N
Score: 0-100
Reasons: [list of matching signals]
Start: timestamp
End: timestamp
Transcript: text
Confidence: low/medium/high
```

---

## Smart Reframe (Independent Design)

For 9:16 vertical format:

1. **Face detection** — MediaPipe face detection on sampled frames
2. **Subject tracking** — Track face position across frames
3. **Crop window** — 9:16 crop centered on tracked face
4. **Smoothing** — Smooth crop movement between frames (avoid jitter)
5. **Fallback** — Center crop when no face detected

---

## Captions (Independent Design)

1. **Word-level timestamps** — From faster-whisper output
2. **Segment grouping** — Group words into caption segments (max 2 lines, max 60 chars)
3. **SRT output** — Standard subtitle format
4. **ASS output** — Advanced styling (position, color, font)
5. **Burned-in** — FFmpeg with libass or drawtext filter

---

## SEO Generation (Independent Design)

Based on clip transcript:

1. **Title** — Hook + topic + benefit (under 60 chars)
2. **Description** — 2-3 sentences with context
3. **Hashtags** — 3-5 relevant tags from topic analysis
4. **Keywords** — 5-10 extracted key phrases
5. **Hook** — First 3 seconds hook suggestion

All generated locally using simple NLP (no external LLM required, but configurable).

---

## MVP Vertical Slice (Build Order)

1. **Week 1: Backend + Upload + Metadata** — FastAPI, SQLite, video upload, FFmpeg metadata extraction
2. **Week 2: Transcription** — faster-whisper integration, word-level timestamps
3. **Week 3: Scene Detection + Clip Scoring** — PySceneDetect, independent scoring pipeline
4. **Week 4: Clip Selection + Rendering** — FFmpeg clip extraction, MP4 output, download
5. **Week 5: Frontend** — React UI, project views, clip editor
6. **Week 6: Smart Reframe + Captions + SEO** — MediaPipe reframe, caption rendering, SEO generation
7. **Week 7: Testing + Polish** — Real video testing, error handling, UI refinements

---

## Quality Gates

- [ ] Upload is real (not simulated)
- [ ] Transcription uses faster-whisper (not fake)
- [ ] Clips are detected from real video analysis (not hard-coded)
- [ ] Rendering uses FFmpeg (not fake)
- [ ] Download returns actual MP4 file (not placeholder)
- [ ] Progress reflects real processing state (not fake)
- [ ] SEO output is generated from transcript (not hard-coded)
- [ ] All UI buttons trigger real API calls

---

## Configuration (.env)

```
# Application
APP_NAME=Local Clipper
APP_VERSION=0.1.0
DEBUG=true

# Database
DATABASE_URL=sqlite:///./data/storage/app.db

# Storage
STORAGE_PATH=./data

# Video
FFMPEG_PATH=ffmpeg
FFPROBE_PATH=ffprobe

# Transcription
WHISPER_MODEL=base
WHISPER_DEVICE=cpu

# Clip Detection
MIN_CLIP_DURATION=15
MAX_CLIP_DURATION=90
SCORE_THRESHOLD=40

# SEO
SEO_MAX_TITLE_LENGTH=60
SEO_MAX_DESCRIPTION_LENGTH=160
SEO_MAX_HASHTAGS=5
```

---

## Constraints (from REA report)

- No proprietary source code copied
- No OpusClip API endpoints used
- No OpusClip credentials or private data
- No circumvention of OpusClip's security controls
- All AI processing is local/open-source
- Unknown features from REA report are independently designed, not replicated