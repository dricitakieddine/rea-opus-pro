"""SQLAlchemy database models."""

import enum
from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, Enum, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


class ProjectStatus(str, enum.Enum):
    QUEUED = "QUEUED"
    DOWNLOADING = "DOWNLOADING"
    EXTRACTING = "EXTRACTING"
    TRANSCRIBING = "TRANSCRIBING"
    ANALYZING = "ANALYZING"
    DETECTING_CLIPS = "DETECTING_CLIPS"
    RANKING = "RANKING"
    GENERATING = "GENERATING"
    READY = "READY"
    COMPLETE = "COMPLETE"
    CANCELLED = "CANCELLED"
    ERROR = "ERROR"


class ClipStatus(str, enum.Enum):
    PENDING = "PENDING"
    GENERATING = "GENERATING"
    READY = "READY"
    ERROR = "ERROR"


class AspectRatio(str, enum.Enum):
    RATIO_9_16 = "9:16"
    RATIO_1_1 = "1:1"
    RATIO_16_9 = "16:9"


class Project(Base):
    """A video processing project containing one source video and multiple clips."""

    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[ProjectStatus] = mapped_column(
        Enum(ProjectStatus), default=ProjectStatus.QUEUED, nullable=False
    )
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Source video info
    source_filename: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    source_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    source_duration: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    source_fps: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    source_width: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    source_height: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    source_size_bytes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # Transcription
    transcript_language: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)
    transcript_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )
    updated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=True
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    # Relationships
    clips: Mapped[list["Clip"]] = relationship(
        "Clip", back_populates="project", cascade="all, delete-orphan"
    )


class Clip(Base):
    """A detected or user-selected clip from a project's source video."""

    __tablename__ = "clips"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id"), nullable=False, index=True
    )

    # Clip timing
    start_time: Mapped[float] = mapped_column(Float, nullable=False)
    end_time: Mapped[float] = mapped_column(Float, nullable=False)
    duration: Mapped[float] = mapped_column(Float, nullable=False)

    # Scoring
    score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    score_reasons: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Transcript for this clip
    transcript_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Status
    status: Mapped[ClipStatus] = mapped_column(
        Enum(ClipStatus), default=ClipStatus.PENDING, nullable=False
    )
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Output paths
    rendered_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    srt_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    # Reframe settings
    aspect_ratio: Mapped[AspectRatio] = mapped_column(
        Enum(AspectRatio), default=AspectRatio.RATIO_9_16, nullable=False
    )
    reframe_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # SEO
    seo_title: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    seo_description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    seo_hashtags: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    seo_keywords: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    seo_hook: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Content classification
    content_type: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    score_vector: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )
    updated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=True
    )
    rendered_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    # Relationships
    project: Mapped["Project"] = relationship("Project", back_populates="clips")