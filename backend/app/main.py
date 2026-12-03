"""FastAPI application entry point."""

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .api import analyze, clips, download_url, projects, render, seo, status, upload
from .config import settings
from .database import create_db_and_tables
from .services import job_service
from .services import caption_service, clip_service, render_service, scene_service, seo_service, transcription_service, video_service

logging.basicConfig(level=logging.INFO if not settings.debug else logging.DEBUG)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan: initialize DB, register job handlers, start worker."""
    logger.info("Starting %s v%s", settings.app_name, settings.app_version)

    # Create database tables
    create_db_and_tables()
    logger.info("Database tables created")

    # Register job handlers
    job_service.register_handler(job_service.JobType.ANALYZE, _handle_analyze)
    job_service.register_handler(job_service.JobType.RENDER, _handle_render)
    job_service.register_handler(job_service.JobType.SEO, _handle_seo)
    logger.info("Job handlers registered")

    # Ensure storage directories exist
    Path(settings.uploads_path).mkdir(parents=True, exist_ok=True)
    Path(settings.projects_path).mkdir(parents=True, exist_ok=True)
    Path(settings.clips_path).mkdir(parents=True, exist_ok=True)
    logger.info("Storage directories ready")

    yield

    # Shutdown
    job_service.stop_worker()
    logger.info("Application shutdown complete")


def _handle_analyze(job: dict) -> None:
    """Handle an analysis job: run the full pipeline on a project."""
    from app.services.job_service import update_job_progress

    project_id = job["project_id"]
    job_id = job["id"]

    # Import here to avoid circular imports
    from app.database import SessionLocal

    db = SessionLocal()
    try:
        from app.services.video_service import extract_metadata
        from app.services.transcription_service import transcribe_video
        from app.services.scene_service import detect_scenes
        from app.services.clip_service import detect_and_rank_clips

        project = crud.get_project(db, project_id=project_id)
        if not project:
            raise ValueError(f"Project {project_id} not found")

        # Step 1: Extract metadata
        update_job_progress(job_id, 10, "extracting_metadata")
        crud.update_project_status(db, project_id, crud.models.ProjectStatus.EXTRACTING)
        metadata = extract_metadata(project.source_path, settings.ffprobe_path)
        crud.update_project_video_info(
            db, project_id,
            filename=project.source_filename or "",
            path=project.source_path,
            duration=metadata.get("duration"),
            fps=metadata.get("fps"),
            width=metadata.get("width"),
            height=metadata.get("height"),
            size_bytes=metadata.get("size_bytes"),
        )

        # Step 2: Transcribe
        update_job_progress(job_id, 30, "transcribing")
        crud.update_project_status(db, project_id, crud.models.ProjectStatus.TRANSCRIBING)
        transcription = transcribe_video(
            project.source_path,
            model_size=settings.whisper_model,
            device=settings.whisper_device,
            compute_type=settings.whisper_compute_type,
        )
        crud.update_project_transcript(
            db, project_id,
            language=transcription.get("language"),
            text=transcription.get("text"),
        )

        # Step 3: Detect scenes
        update_job_progress(job_id, 55, "detecting_scenes")
        crud.update_project_status(db, project_id, crud.models.ProjectStatus.ANALYZING)
        scenes = detect_scenes(project.source_path)

        # Step 4: Detect and rank clips
        update_job_progress(job_id, 70, "detecting_clips")
        crud.update_project_status(db, project_id, crud.models.ProjectStatus.DETECTING_CLIPS)
        clips = detect_and_rank_clips(
            db=db,
            project_id=project_id,
            scenes=scenes,
            transcript=transcription,
            min_duration=settings.min_clip_duration,
            max_duration=settings.max_clip_duration,
            score_threshold=settings.score_threshold,
            max_clips=settings.max_clips,
        )

        # Step 5: Rank
        update_job_progress(job_id, 85, "ranking")
        crud.update_project_status(db, project_id, crud.models.ProjectStatus.RANKING)
        # Clips are already ranked by score in detect_and_rank_clips

        # Step 6: Generate caption files for each clip
        update_job_progress(job_id, 90, "generating_captions")
        crud.update_project_status(db, project_id, crud.models.ProjectStatus.GENERATING)
        for clip in clips:
            clip_record = crud.get_clip(db, clip_id=clip["id"])
            if not clip_record or not clip_record.transcript_text:
                logger.warning(
                    f"Clip {clip['id']}: no transcript_text, skipping captions"
                )
                continue

            clip_start = clip["start_time"]
            clip_end = clip["end_time"]
            clip_duration = max(0.0, clip_end - clip_start)
            clip_segments = []

            def _words_for_segment(seg: dict) -> list:
                """Return word-level timestamps for a segment.

                If faster-whisper returned word timestamps, use them.
                Otherwise, distribute the segment's words evenly across its
                duration so caption boundaries still exist.
                """
                seg_words = seg.get("words") or []
                if seg_words:
                    return seg_words
                text = (seg.get("text") or "").strip()
                toks = text.split()
                if not toks:
                    return []
                start = float(seg.get("start", 0))
                end = float(seg.get("end", start + 0.1))
                step = max(0.02, (end - start) / len(toks))
                return [
                    {
                        "word": tok,
                        "start": round(start + k * step, 3),
                        "end": round(start + (k + 1) * step, 3),
                    }
                    for k, tok in enumerate(toks)
                ]

            total_transcript_words = sum(
                len(_words_for_segment(seg)) for seg in transcription.get("segments", [])
            )
            logger.info(
                f"Clip {clip['id']}: start={clip_start}, end={clip_end}, dur={clip_duration}, "
                f"num_segments={len(transcription.get('segments', []))}, "
                f"total_transcript_words={total_transcript_words}"
            )

            for seg in transcription.get("segments", []):
                seg_words = _words_for_segment(seg)
                cut_words = []
                seg_matched = 0
                seg_filtered = 0
                for w in seg_words:
                    w_start = w.get("start", 0)
                    w_end = w.get("end", 0)
                    if w_end <= clip_start + 0.02 or w_start >= clip_end - 0.02:
                        seg_filtered += 1
                        continue
                    retimed_w = dict(w)
                    retimed_w["start"] = round(max(0.0, w_start - clip_start), 3)
                    retimed_w["end"] = round(min(clip_duration, max(0.0, w_end - clip_start)), 3)
                    cut_words.append(retimed_w)
                    seg_matched += 1

                logger.info(
                    f"Clip {clip['id']}: seg {seg.get('start')}-{seg.get('end')}: "
                    f"{len(seg_words)} words, {seg_matched} matched, {seg_filtered} filtered"
                )

                if not cut_words:
                    continue

                clip_segments.append({
                    "start": cut_words[0]["start"],
                    "end": cut_words[-1]["end"],
                    "text": seg.get("text", ""),
                    "words": cut_words,
                })

            if clip_segments:
                caption_path = render_service.generate_caption_file(
                    clip_segments,
                    settings.clips_path,
                    clip["id"],
                    format="ass",
                    video_width=project.source_width,
                    video_height=project.source_height,
                )
                crud.update_clip_render_paths(
                    db, clip_id=clip["id"], srt_path=caption_path
                )
                logger.info(f"Clip {clip['id']}: caption saved to {caption_path}")
            else:
                logger.warning(f"Clip {clip['id']}: no caption segments generated")

        # Done
        update_job_progress(job_id, 100, "ready")
        crud.update_project_status(db, project_id, crud.models.ProjectStatus.READY)
    except Exception as exc:
        logger.exception("Analysis job failed for project %s: %s", project_id, exc)
        crud.update_project_status(
            db, project_id, crud.models.ProjectStatus.ERROR,
            error_message=str(exc),
        )
        raise
    finally:
        db.close()


def _handle_render(job: dict) -> None:
    """Handle a render job: render a clip to MP4."""
    from app.services.job_service import update_job_progress

    clip_id = job["clip_id"]
    payload = job.get("payload", {})
    job_id = job["id"]

    from app.database import SessionLocal

    db = SessionLocal()
    try:
        from app.services.render_service import render_clip

        clip = crud.get_clip(db, clip_id=clip_id)
        if not clip:
            raise ValueError(f"Clip {clip_id} not found")

        project = crud.get_project(db, clip.project_id)
        if not project:
            raise ValueError(f"Project {clip.project_id} not found")

        crud.update_clip_status(db, clip_id, crud.models.ClipStatus.GENERATING)

        output_path = render_clip(
            source_path=project.source_path,
            start_time=clip.start_time,
            end_time=clip.end_time,
            output_dir=settings.clips_path,
            aspect_ratio=payload.get("aspect_ratio", "9:16"),
            reframe_enabled=payload.get("reframe_enabled", True),
            burn_captions=payload.get("burn_captions", True),
            ffmpeg_path=settings.ffmpeg_path,
            srt_path=clip.srt_path,
            source_width=project.source_width,
            source_height=project.source_height,
        )

        crud.update_clip_render_paths(db, clip_id, rendered_path=output_path)
        crud.update_clip_status(db, clip_id, crud.models.ClipStatus.READY)

        update_job_progress(job_id, 100, "rendered")
    except Exception as exc:
        logger.exception("Render job failed for clip %s: %s", clip_id, exc)
        crud.update_clip_status(
            db, clip_id, crud.models.ClipStatus.ERROR,
            error_message=str(exc),
        )
        raise
    finally:
        db.close()


def _handle_seo(job: dict) -> None:
    """Handle an SEO generation job."""
    from app.services.job_service import update_job_progress

    clip_id = job["clip_id"]
    job_id = job["id"]

    from app.database import SessionLocal

    db = SessionLocal()
    try:
        from app.services.seo_service import generate_seo

        clip = crud.get_clip(db, clip_id=clip_id)
        if not clip:
            raise ValueError(f"Clip {clip_id} not found")

        if not clip.transcript_text:
            raise ValueError(f"No transcript available for clip {clip_id}")

        seo = generate_seo(
            transcript=clip.transcript_text,
            max_title_length=settings.seo_max_title_length,
            max_description_length=settings.seo_max_description_length,
            max_hashtags=settings.seo_max_hashtags,
            content_type=clip.content_type,
        )

        crud.update_clip_seo(
            db, clip_id,
            title=seo.get("title"),
            description=seo.get("description"),
            hashtags=seo.get("hashtags"),
            keywords=seo.get("keywords"),
            hook=seo.get("hook"),
        )

        update_job_progress(job_id, 100, "seo_generated")
    except Exception as exc:
        logger.exception("SEO job failed for clip %s: %s", clip_id, exc)
        raise
    finally:
        db.close()


from . import crud  # noqa: E402

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    lifespan=lifespan,
)

# CORS middleware for frontend development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173", "*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API routers
app.include_router(projects.router)
app.include_router(upload.router)
app.include_router(download_url.router)
app.include_router(analyze.router)
app.include_router(status.router)
app.include_router(clips.router)
app.include_router(render.router)
app.include_router(seo.router)

# Serve rendered clips for download
app.mount("/clips", StaticFiles(directory=settings.clips_path), name="clips")
app.mount("/uploads", StaticFiles(directory=settings.uploads_path), name="uploads")


@app.get("/health")
def health():
    return {"status": "ok", "app": settings.app_name, "version": settings.app_version}


@app.get("/")
def root():
    return {
        "app": settings.app_name,
        "version": settings.app_version,
        "docs": "/docs",
    }