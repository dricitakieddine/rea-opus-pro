"""Video URL download API route using yt-dlp."""

import logging
import os
import uuid
from pathlib import Path

import yt_dlp
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from .. import crud
from ..config import settings
from ..database import get_db

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/projects", tags=["download-url"])

# Max download size: 2GB
MAX_DOWNLOAD_SIZE_MB = 2000

# Max video duration: 24 hours
MAX_DURATION_SECONDS = 86400


def _is_valid_url(url: str) -> bool:
    """Basic URL validation."""
    url = url.strip()
    return url.startswith("http://") or url.startswith("https://")


@router.post("/{project_id}/download-url", status_code=status.HTTP_201_CREATED)
def download_url_video(
    project_id: int,
    url_data: dict,
    db: Session = Depends(get_db),
):
    """Download a video from a URL (YouTube, etc.) using yt-dlp.

    Request body: { "url": "https://youtu.be/..." }

    Downloads the video to the uploads directory and updates the project
    with video metadata so the existing analysis pipeline can process it.
    """
    # Verify project exists
    project = crud.get_project(db, project_id=project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    url = (url_data.get("url") or "").strip()
    if not _is_valid_url(url):
        raise HTTPException(
            status_code=400,
            detail="Invalid URL. Must start with http:// or https://",
        )

    # Ensure upload directory exists
    upload_dir = Path(settings.uploads_path)
    upload_dir.mkdir(parents=True, exist_ok=True)

    # Generate unique filename
    unique_name = f"{uuid.uuid4().hex}.mp4"
    file_path = upload_dir / unique_name

    # yt-dlp options
    ydl_opts = {
        "format": "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
        "outtmpl": str(file_path),
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            # First extract info to get metadata
            info = ydl.extract_info(url, download=False)

            # Check duration
            duration = info.get("duration")
            if duration and duration > MAX_DURATION_SECONDS:
                raise HTTPException(
                    status_code=400,
                    detail=f"Video too long ({duration}s). Maximum {MAX_DURATION_SECONDS}s ({MAX_DURATION_SECONDS // 3600} hours).",
                )

            # Download
            ydl.download([url])

    except HTTPException:
        # Clean up partial download on HTTP error (e.g., duration too long)
        if file_path.exists():
            try:
                file_path.unlink()
            except OSError:
                pass
        raise
    except Exception as exc:
        # Clean up partial download on any error
        if file_path.exists():
            try:
                file_path.unlink()
            except OSError:
                pass
        logger.error("yt-dlp download failed for project %d: %s", project_id, exc)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to download video: {str(exc)}",
        ) from exc

    # Verify file was created
    if not file_path.exists():
        raise HTTPException(
            status_code=500,
            detail="Download completed but file was not found",
        )

    # Get file size
    file_size = file_path.stat().st_size

    # Extract metadata from the downloaded file using ffprobe
    from ..services.video_service import extract_metadata

    try:
        metadata = extract_metadata(str(file_path), settings.ffprobe_path)
    except Exception as exc:
        logger.warning(
            "ffprobe metadata extraction failed for %s: %s", file_path, exc
        )
        metadata = {}

    # Get filename from yt-dlp info
    downloaded_filename = info.get("title", "video")
    # Sanitize filename
    safe_filename = "".join(
        c for c in downloaded_filename if c.isalnum() or c in (" ", ".", "-", "_")
    ).strip()
    if not safe_filename:
        safe_filename = "video"

    # Update project with video info
    crud.update_project_video_info(
        db=db,
        project_id=project_id,
        filename=f"{safe_filename}.mp4",
        path=str(file_path),
        duration=metadata.get("duration") or info.get("duration"),
        fps=metadata.get("fps") or info.get("fps"),
        width=metadata.get("width") or info.get("width"),
        height=metadata.get("height") or info.get("height"),
        size_bytes=file_size,
    )

    return {
        "project_id": project_id,
        "filename": f"{safe_filename}.mp4",
        "saved_as": unique_name,
        "path": str(file_path),
        "size_bytes": file_size,
        "duration": metadata.get("duration") or info.get("duration"),
        "width": metadata.get("width") or info.get("width"),
        "height": metadata.get("height") or info.get("height"),
    }
