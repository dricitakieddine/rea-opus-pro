"""Analysis pipeline trigger API route."""

import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import crud
from ..config import settings
from ..database import get_db

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/projects", tags=["analyze"])


@router.post("/{project_id}/analyze")
def start_analysis(
    project_id: int,
    db: Session = Depends(get_db),
):
    """Start the analysis pipeline for a project (runs synchronously)."""
    project = crud.get_project(db, project_id=project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    if not project.source_path:
        raise HTTPException(
            status_code=400,
            detail="No video file uploaded for this project",
        )

    if project.status not in (
        crud.models.ProjectStatus.QUEUED,
        crud.models.ProjectStatus.ERROR,
        crud.models.ProjectStatus.CANCELLED,
    ):
        raise HTTPException(
            status_code=400,
            detail=f"Project already in {project.status} state",
        )

    # Run the pipeline synchronously
    try:
        from ..services.video_service import extract_metadata
        from ..services.transcription_service import transcribe_video
        from ..services.scene_service import detect_scenes
        from ..services.clip_service import detect_and_rank_clips

        # Step 1: Extract metadata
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
        crud.update_project_status(db, project_id, crud.models.ProjectStatus.ANALYZING)
        scenes = detect_scenes(project.source_path)

        # Step 4: Detect and rank clips
        crud.update_project_status(db, project_id, crud.models.ProjectStatus.DETECTING_CLIPS)
        clips = detect_and_rank_clips(
            db=db,
            project_id=project_id,
            scenes=scenes,
            transcript=transcription,
            min_duration=settings.min_clip_duration,
            max_duration=settings.max_clip_duration,
            score_threshold=settings.score_threshold,
        )

        # Step 5: Generate captions for each clip
        crud.update_project_status(db, project_id, crud.models.ProjectStatus.GENERATING)
        from app.services import render_service
        from app.services import scene_service as _scenes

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

        for clip in clips:
            clip_record = crud.get_clip(db, clip_id=clip["id"])
            if not clip_record or not clip_record.transcript_text:
                continue

            clip_start = clip["start_time"]
            clip_end = clip["end_time"]
            clip_duration = max(0.0, clip_end - clip_start)
            clip_segments = []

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
                logger.info(f"Clip {clip['id']}: generating caption from {len(clip_segments)} segments")
                try:
                    caption_path = render_service.generate_caption_file(
                        clip_segments,
                        settings.clips_path,
                        clip["id"],
                        format="ass",
                        video_width=project.source_width,
                        video_height=project.source_height,
                    )
                    crud.update_clip_render_paths(db, clip_id=clip["id"], srt_path=caption_path)
                    logger.info(f"Clip {clip['id']}: caption saved to {caption_path}")
                except Exception as caption_exc:
                    logger.exception(
                        f"Clip {clip['id']}: caption generation failed: {caption_exc}"
                    )
            else:
                logger.warning(f"Clip {clip['id']}: no caption segments generated")

        # Step 6: Ready
        crud.update_project_status(db, project_id, crud.models.ProjectStatus.READY)

        return {
            "project_id": project_id,
            "status": "READY",
            "message": "Analysis complete",
            "clip_count": len(clips),
        }

    except Exception as exc:
        logger.exception("Analysis failed for project %s: %s", project_id, exc)
        crud.update_project_status(
            db, project_id, crud.models.ProjectStatus.ERROR,
            error_message=str(exc),
        )
        raise HTTPException(status_code=500, detail=str(exc))