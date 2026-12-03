"""Clip rendering API route."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import crud
from ..services import job_service
from ..database import get_db

router = APIRouter(prefix="/api/clips", tags=["render"])


@router.post("/{clip_id}/render")
def render_clip(
    clip_id: int,
    aspect_ratio: str = "9:16",
    reframe_enabled: bool = True,
    burn_captions: bool = True,
    db: Session = Depends(get_db),
):
    """Render a clip to MP4 with optional reframing and captions."""
    clip = crud.get_clip(db, clip_id=clip_id)
    if not clip:
        raise HTTPException(status_code=404, detail="Clip not found")

    # Enqueue render job
    job_service.enqueue_render(
        clip_id=clip_id,
        aspect_ratio=aspect_ratio,
        reframe_enabled=reframe_enabled,
        burn_captions=burn_captions,
    )

    return {
        "clip_id": clip_id,
        "status": "GENERATING",
        "message": "Clip rendering started",
    }


@router.get("/{clip_id}/download")
def download_clip(
    clip_id: int,
    db: Session = Depends(get_db),
):
    """Get download info for a rendered clip."""
    clip = crud.get_clip(db, clip_id=clip_id)
    if not clip:
        raise HTTPException(status_code=404, detail="Clip not found")

    if clip.status != "READY" or not clip.rendered_path:
        raise HTTPException(
            status_code=400,
            detail="Clip not yet rendered",
        )

    import os
    from pathlib import Path

    path = Path(clip.rendered_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Rendered file not found")

    return {
        "clip_id": clip_id,
        "filename": path.name,
        "path": str(path),
        "size_bytes": path.stat().st_size,
    }