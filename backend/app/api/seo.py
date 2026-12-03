"""SEO generation API route."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import crud
from ..services import job_service
from ..database import get_db

router = APIRouter(prefix="/api/clips", tags=["seo"])


@router.post("/{clip_id}/seo")
def generate_seo(
    clip_id: int,
    platform: str = "youtube_shorts",
    db: Session = Depends(get_db),
):
    """Generate SEO title, description, hashtags for a clip."""
    clip = crud.get_clip(db, clip_id=clip_id)
    if not clip:
        raise HTTPException(status_code=404, detail="Clip not found")

    if not clip.transcript_text:
        raise HTTPException(
            status_code=400,
            detail="No transcript available for this clip",
        )

    # Enqueue SEO generation job
    job_service.enqueue_seo(clip_id=clip_id)

    return {
        "clip_id": clip_id,
        "status": "processing",
        "message": "SEO generation started",
        "platform": platform,
    }