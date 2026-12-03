# REA-OPUS PRO - Reverse Engineer Anything Skill

## Overview

REA-OPUS PRO is a local-first AI video clipping platform that transforms long-form videos into short-form clips suitable for TikTok, Instagram Reels, YouTube Shorts, and other short-form platforms.

## Core Capabilities

### Video Upload & Analysis
- Upload long-form videos (MP4, MOV, MKV, WebM, etc.)
- Automatic metadata extraction (duration, resolution, FPS, codec)
- Audio extraction and transcription using faster-whisper (local, no API required)

### Scene & Clip Detection
- Scene change detection using PySceneDetect
- Scene boundary detection based on visual changes
- Speech pause detection for natural break points
- Transcript-based segment detection using speech pauses and sentence boundaries

### Clip Scoring (REVERSE ENGINEERING SKILL)
Each detected clip is scored across multiple dimensions:

**Clip Scoring Dimensions:**
- **Hook Strength (20%)**: First 3 seconds of the clip - strong opening, question, surprising statement, emotional hook
- **Content Completeness (20%)**: Complete sentences, complete thoughts, clean start/end boundaries
- **Speech Density (15%)**: Words per minute in optimal range (110-190 WPM)
- **AI Confidence (15%)**: fwhisper transcription confidence score
- **Visual Quality (15%)**: Scene stability, no excessive camera movement
- **Audio Quality (15%)**: Clear audio, minimal background noise
- **Length Appropriateness (15%)**: 15-90 seconds optimal for short-form

### Hook Detection
The system analyzes the first 3 seconds of each candidate clip for:
- Question openings ("What if...", "Have you ever...", "Did you know...")
- Strong declarative statements
- Emotional hooks
- Curiosity gaps
- Numbers and statistics
- Surprising facts or claims

### Clip Duration Optimization
Clips are evaluated at multiple durations:
- 15-30 seconds (TikTok/Reels optimal)
- 30-45 seconds (YouTube Shorts sweet spot)
- 45-60 seconds (Longer storytelling)
- 60-90 seconds (Extended content)

The system selects the duration that best preserves the complete thought while maintaining engagement.

### Duplicate Detection
The system automatically removes:
- Near-duplicate clips (same content, different start/end times by <50% overlap)
- Near-identical transcripts (>40% word overlap)
- Overlapping time ranges (>50% overlap)

### Smart Vertical Reframing
For 9:16 aspect ratio:
- Face detection using MediaPipe
- Face tracking across frames
- Smart cropping that keeps the subject centered
- Fallback to center crop if no face detected
- Smooth crop transitions between frames

### Dynamic Captions
- Word-level timestamps from faster-whisper
- Word-by-word caption display
- Dynamic caption styling (position, size, color)
- Burned-in captions (burned into video, not sidecar)
- Word-by-word highlighting (current word highlighted)

### SEO Generation
Each clip gets:
- SEO-optimized title (under 60 characters)
- Engaging description (under 160 characters)
- Relevant hashtags (3-5 tags)
- Keywords for search optimization
- Hook text for thumbnails/intros

## CLI Commands

```bash
# Analyze a video file
npx rea-agents analyze-javascript-application /path/to/video.mp4 --json

# Analyze with doctor (health check)
npx rea-agents doctor --json

# Get help
npx rea-agents --help
```

## API Endpoints

### POST /api/projects
Create a new project for video analysis.

### POST /api/projects/{id}/upload
Upload a video file for analysis.

### POST /api/projects/{id}/analyze
Start the analysis pipeline (upload → transcribe → detect → score → select).

### GET /api/projects/{id}/status
Check processing status and progress.

### GET /api/clips/project/{id}
List all detected clips for a project with scores and details.

### POST /api/clips/:id/render
Render a clip to MP4 with optional reframing and captions.

### GET /api/clips/:id/download
Download the rendered MP4 file.

### POST /api/clips/:id/seo
Generate SEO metadata (title, description, hashtags, keywords, hook).

## Output Format

Each clip produces:
1. **MP4 video** (9:16 aspect ratio, 1080x1920, H.264 + AAC)
2. **SRT captions** (burned into video and available as sidecar file)
3. **SEO metadata** (title, description, hashtags, keywords, hook)
4. **Evidence JSON** (complete analysis record with scores and reasons)

## Quality Gates

A clip is only recommended if it meets ALL quality gates:
- ✅ Complete thought (ends with punctuation)
- ✅ Strong hook (first 3 seconds hook the viewer)
- ✅ Standalone context (understandable without prior context)
- ✅ Clean ending (doesn't cut off mid-thought)
- ✅ Optimal duration (15-90 seconds)
- ✅ Good speech density (110-190 WPM)
- ✅ Clean audio (clear speech, minimal background noise)

## Example Output

```json
{
  "id": 1,
  "start_time": 246.91,
  "end_time": 285.82,
  "duration": 38.91,
  "score": 77.0,
  "score_reasons": "hook: strong opening statement; hook: concise opening; complete thought; clean sentence start; clean sentence end; good speech density; contains question; strong statement; optimal duration; standalone context; clean ending",
  "transcript_text": "Calling the House Un-American Activities Committee to order, Chairman J. Parnel Thomas of New Jersey opens an inquiry into possible communist penetration of the Hollywood film industry.",
  "seo": {
    "title": "McCarthy Hearings: Communist Hunt Begins",
    "description": "Chairman J. Parnel Thomas opens the House Un-American Activities Committee inquiry into communist penetration of Hollywood, launching one of the most controversial investigations in American history.",
    "hashtags": "#history #mccarthyism #coldwar #congress #historyshorts",
    "keywords": "hop, committee, thomas, communist, hollywood, inquiry, investigation, house un-american",
    "hook": "Calling the House Un-American Activities Committee to order"
  }
}
```
