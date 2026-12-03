"""Video upload API route."""

import os
import shutil
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from .. import crud
from ..config import settings
from ..database import get_db

router = APIRouter(prefix="/api/projects", tags=["upload"])

# Allowed video extensions
ALLOWED_EXTENSIONS = {".mp4", ".mov", ".avi", ".mkv", ".webm", ".m4v"}
MAX_FILE_SIZE_MB = 2000  # 2GB max


def _is_allowed_video(filename: str) -> bool:
    return Path(filename).suffix.lower() in ALLOWED_EXTENSIONS


@router.post("/{project_id}/upload", status_code=status.HTTP_201_CREATED)
def upload_video(
    project_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    """Upload a source video file for a project."""
    # Verify project exists
    project = crud.get_project(db, project_id=project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    # Validate file type
    if not _is_allowed_video(file.filename or ""):
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}",
        )

    # Ensure upload directory exists
    upload_dir = Path(settings.uploads_path)
    upload_dir.mkdir(parents=True, exist_ok=True)

    # Generate unique filename
    file_ext = Path(file.filename or "").suffix.lower()
    unique_name = f"{uuid.uuid4().hex}{file_ext}"
    file_path = upload_dir / unique_name

    # Write file to disk
    try:
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except Exception as exc:
        # Clean up partial upload
        if file_path.exists():
            try:
                file_path.unlink()
            except OSError:
                pass
        raise HTTPException(
            status_code=500,
            detail=f"Failed to save uploaded file: {str(exc)}",
        ) from exc

    # Get file size
    file_size = file_path.stat().st_size

    # Update project with video info
    crud.update_project_video_info(
        db=db,
        project_id=project_id,
        filename=file.filename or "",
        path=str(file_path),
        size_bytes=file_size,
    )

    return {
        "project_id": project_id,
        "filename": file.filename,
        "saved_as": unique_name,
        "path": str(file_path),
        "size_bytes": file_size,
    }