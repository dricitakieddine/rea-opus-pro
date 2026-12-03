"""Processing status API route."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import crud
from ..database import get_db

router = APIRouter(prefix="/api/projects", tags=["status"])


@router.get("/{project_id}/status")
def get_processing_status(
    project_id: int,
    db: Session = Depends(get_db),
):
    """Get the current processing status of a project."""
    project = crud.get_project(db, project_id=project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    clip_count = len(project.clips) if project.clips else 0

    # Map status to progress percentage
    progress_map = {
        "QUEUED": 5,
        "EXTRACTING": 15,
        "TRANSCRIBING": 35,
        "ANALYZING": 50,
        "DETECTING_CLIPS": 65,
        "RANKING": 75,
        "GENERATING": 90,
        "READY": 100,
        "ERROR": 0,
    }

    current_step = project.status
    if project.status == "ERROR":
        current_step = f"ERROR: {project.error_message or 'Unknown error'}"

    return {
        "project_id": project_id,
        "status": project.status,
        "progress": progress_map.get(project.status, 0),
        "current_step": current_step,
        "error_message": project.error_message,
        "clip_count": clip_count,
    }