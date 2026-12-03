"""CRUD operations for projects and clips."""

from typing import List, Optional

from sqlalchemy.orm import Session

from . import models, schemas


# --- Project CRUD ---

def create_project(db: Session, project_in: schemas.ProjectCreate) -> models.Project:
    db_project = models.Project(
        title=project_in.title,
        description=project_in.description,
        status=models.ProjectStatus.QUEUED,
    )
    db.add(db_project)
    db.commit()
    db.refresh(db_project)
    return db_project


def get_project(db: Session, project_id: int) -> Optional[models.Project]:
    return db.query(models.Project).filter(models.Project.id == project_id).first()


def list_projects(db: Session, skip: int = 0, limit: int = 100) -> List[models.Project]:
    return (
        db.query(models.Project)
        .order_by(models.Project.created_at.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )


def update_project(
    db: Session, project_id: int, project_in: schemas.ProjectUpdate
) -> Optional[models.Project]:
    db_project = get_project(db, project_id)
    if not db_project:
        return None
    update_data = project_in.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(db_project, field, value)
    db.commit()
    db.refresh(db_project)
    return db_project


def delete_project(db: Session, project_id: int) -> bool:
    db_project = get_project(db, project_id)
    if not db_project:
        return False
    db.delete(db_project)
    db.commit()
    return True


# --- Project Status CRUD ---

def update_project_status(
    db: Session,
    project_id: int,
    status: models.ProjectStatus,
    error_message: Optional[str] = None,
) -> Optional[models.Project]:
    db_project = get_project(db, project_id)
    if not db_project:
        return None
    db_project.status = status
    if error_message is not None:
        db_project.error_message = error_message
    if status == models.ProjectStatus.READY:
        from datetime import datetime

        db_project.completed_at = datetime.utcnow()
    db.commit()
    db.refresh(db_project)
    return db_project


def update_project_video_info(
    db: Session,
    project_id: int,
    *,
    filename: str,
    path: str,
    duration: Optional[float] = None,
    fps: Optional[float] = None,
    width: Optional[int] = None,
    height: Optional[int] = None,
    size_bytes: Optional[int] = None,
) -> Optional[models.Project]:
    db_project = get_project(db, project_id)
    if not db_project:
        return None
    db_project.source_filename = filename
    db_project.source_path = path
    if duration is not None:
        db_project.source_duration = duration
    if fps is not None:
        db_project.source_fps = fps
    if width is not None:
        db_project.source_width = width
    if height is not None:
        db_project.source_height = height
    if size_bytes is not None:
        db_project.source_size_bytes = size_bytes
    db.commit()
    db.refresh(db_project)
    return db_project


def update_project_transcript(
    db: Session,
    project_id: int,
    *,
    language: Optional[str] = None,
    text: Optional[str] = None,
) -> Optional[models.Project]:
    db_project = get_project(db, project_id)
    if not db_project:
        return None
    if language is not None:
        db_project.transcript_language = language
    if text is not None:
        db_project.transcript_text = text
    db.commit()
    db.refresh(db_project)
    return db_project


# --- Clip CRUD ---

def create_clip(db: Session, clip_in: schemas.ClipCreate) -> models.Clip:
    duration = clip_in.end_time - clip_in.start_time
    db_clip = models.Clip(
        project_id=clip_in.project_id,
        start_time=clip_in.start_time,
        end_time=clip_in.end_time,
        duration=duration,
        score=0.0,
        aspect_ratio=clip_in.aspect_ratio,
        reframe_enabled=clip_in.reframe_enabled,
        status=models.ClipStatus.PENDING,
    )
    db.add(db_clip)
    db.commit()
    db.refresh(db_clip)
    return db_clip


def get_clip(db: Session, clip_id: int) -> Optional[models.Clip]:
    return db.query(models.Clip).filter(models.Clip.id == clip_id).first()


def list_clips_for_project(
    db: Session, project_id: int
) -> List[models.Clip]:
    return (
        db.query(models.Clip)
        .filter(models.Clip.project_id == project_id)
        .order_by(models.Clip.start_time.asc())
        .all()
    )


def update_clip(
    db: Session, clip_id: int, clip_in: schemas.ClipUpdate
) -> Optional[models.Clip]:
    db_clip = get_clip(db, clip_id)
    if not db_clip:
        return None
    update_data = clip_in.model_dump(exclude_unset=True)
    if "start_time" in update_data or "end_time" in update_data:
        start = update_data.get("start_time", db_clip.start_time)
        end = update_data.get("end_time", db_clip.end_time)
        update_data["duration"] = end - start
    for field, value in update_data.items():
        setattr(db_clip, field, value)
    db.commit()
    db.refresh(db_clip)
    return db_clip


def update_clip_score(
    db: Session,
    clip_id: int,
    score: float,
    reasons: Optional[str] = None,
    score_vector: Optional[str] = None,
) -> Optional[models.Clip]:
    db_clip = get_clip(db, clip_id)
    if not db_clip:
        return None
    db_clip.score = score
    if reasons is not None:
        db_clip.score_reasons = reasons
    if score_vector is not None:
        db_clip.score_vector = score_vector
    db.commit()
    db.refresh(db_clip)
    return db_clip


def update_clip_transcript(
    db: Session,
    clip_id: int,
    transcript_text: Optional[str] = None,
) -> Optional[models.Clip]:
    db_clip = get_clip(db, clip_id)
    if not db_clip:
        return None
    if transcript_text is not None:
        db_clip.transcript_text = transcript_text
    db.commit()
    db.refresh(db_clip)
    return db_clip


def update_clip_status(
    db: Session,
    clip_id: int,
    status: models.ClipStatus,
    error_message: Optional[str] = None,
) -> Optional[models.Clip]:
    db_clip = get_clip(db, clip_id)
    if not db_clip:
        return None
    db_clip.status = status
    if error_message is not None:
        db_clip.error_message = error_message
    if status == models.ClipStatus.READY:
        from datetime import datetime

        db_clip.rendered_at = datetime.utcnow()
    db.commit()
    db.refresh(db_clip)
    return db_clip


def update_clip_render_paths(
    db: Session,
    clip_id: int,
    *,
    rendered_path: Optional[str] = None,
    srt_path: Optional[str] = None,
) -> Optional[models.Clip]:
    db_clip = get_clip(db, clip_id)
    if not db_clip:
        return None
    if rendered_path is not None:
        db_clip.rendered_path = rendered_path
    if srt_path is not None:
        db_clip.srt_path = srt_path
    db.commit()
    db.refresh(db_clip)
    return db_clip


def update_clip_seo(
    db: Session,
    clip_id: int,
    *,
    title: Optional[str] = None,
    description: Optional[str] = None,
    hashtags: Optional[str] = None,
    keywords: Optional[str] = None,
    hook: Optional[str] = None,
) -> Optional[models.Clip]:
    db_clip = get_clip(db, clip_id)
    if not db_clip:
        return None
    if title is not None:
        db_clip.seo_title = title
    if description is not None:
        db_clip.seo_description = description
    if hashtags is not None:
        db_clip.seo_hashtags = hashtags
    if keywords is not None:
        db_clip.seo_keywords = keywords
    if hook is not None:
        db_clip.seo_hook = hook
    db.commit()
    db.refresh(db_clip)
    return db_clip


def update_clip_content_type(
    db: Session,
    clip_id: int,
    content_type: Optional[str] = None,
) -> Optional[models.Clip]:
    db_clip = get_clip(db, clip_id)
    if not db_clip:
        return None
    if content_type is not None:
        db_clip.content_type = content_type
    db.commit()
    db.refresh(db_clip)
    return db_clip


def delete_clip(db: Session, clip_id: int) -> bool:
    db_clip = get_clip(db, clip_id)
    if not db_clip:
        return False
    db.delete(db_clip)
    db.commit()
    return True