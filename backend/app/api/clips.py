"""Clip API routes."""

from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import crud, schemas
from ..database import get_db

router = APIRouter(prefix="/api/clips", tags=["clips"])


@router.get("/{clip_id}", response_model=schemas.ClipResponse)
def get_clip(
    clip_id: int,
    db: Session = Depends(get_db),
):
    """Get a single clip by ID."""
    clip = crud.get_clip(db, clip_id=clip_id)
    if not clip:
        raise HTTPException(status_code=404, detail="Clip not found")
    return clip


@router.get("/project/{project_id}", response_model=List[schemas.ClipResponse])
def list_clips(
    project_id: int,
    db: Session = Depends(get_db),
):
    """List all clips for a project, ordered by start time."""
    # Verify project exists
    project = crud.get_project(db, project_id=project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return crud.list_clips_for_project(db=db, project_id=project_id)


@router.put("/{clip_id}", response_model=schemas.ClipResponse)
def update_clip(
    clip_id: int,
    clip_in: schemas.ClipUpdate,
    db: Session = Depends(get_db),
):
    """Update clip timing, aspect ratio, reframe, or SEO fields."""
    clip = crud.update_clip(db=db, clip_id=clip_id, clip_in=clip_in)
    if not clip:
        raise HTTPException(status_code=404, detail="Clip not found")
    return clip


@router.delete("/{clip_id}", status_code=204)
def delete_clip(
    clip_id: int,
    db: Session = Depends(get_db),
):
    """Delete a clip."""
    success = crud.delete_clip(db=db, clip_id=clip_id)
    if not success:
        raise HTTPException(status_code=404, detail="Clip not found")
    return None