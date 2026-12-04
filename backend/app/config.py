"""Application configuration using Pydantic Settings.

Paths are resolved relative to the project root (parent of the backend directory)
so the application works regardless of the current working directory.
"""

import os
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings

# Project root is the parent of the backend directory
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


def _resolve_path(value: str) -> str:
    """Resolve a path value: if relative, anchor to project root."""
    p = Path(value)
    if not p.is_absolute():
        p = PROJECT_ROOT / p
    return str(p)


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env file."""

    # Application
    app_name: str = Field(default="Reelize", description="Application name")
    app_version: str = Field(default="1.1.0", description="Application version")
    debug: bool = Field(default=True, description="Debug mode")

    # Database
    database_url: str = Field(
        default="sqlite:///./data/storage/app.db",
        description="SQLAlchemy database URL",
    )

    # Storage paths (resolved relative to project root)
    storage_path: str = Field(
        default="./data",
        description="Base storage directory",
    )
    uploads_path: str = Field(default="./data/uploads", description="Upload directory")
    projects_path: str = Field(default="./data/projects", description="Projects directory")
    clips_path: str = Field(default="./data/clips", description="Clips output directory")

    # FFmpeg
    ffmpeg_path: str = Field(default="ffmpeg", description="FFmpeg executable path")
    ffprobe_path: str = Field(default="ffprobe", description="FFprobe executable path")

    # Transcription (faster-whisper)
    whisper_model: str = Field(default="small", description="Whisper model size")
    whisper_device: str = Field(default="cpu", description="Whisper device (cpu/cuda)")
    whisper_compute_type: str = Field(
        default="int8", description="Whisper compute type (int8/float16/float32)"
    )

    # Clip detection
    min_clip_duration: float = Field(default=12.0, description="Minimum clip duration in seconds")
    max_clip_duration: float = Field(default=90.0, description="Maximum clip duration in seconds")
    score_threshold: float = Field(default=35.0, description="Minimum score for clip candidates")
    max_clips: int = Field(default=10, description="Maximum number of clips to return")

    # SEO
    seo_max_title_length: int = Field(default=60, description="Max SEO title length")
    seo_max_description_length: int = Field(default=160, description="Max SEO description length")
    seo_max_hashtags: int = Field(default=5, description="Max SEO hashtags")

    # Face tracking
    reframe_min_face_confidence: float = Field(
        default=0.5, description="Minimum face detection confidence"
    )

    def model_post_init(self, __context) -> None:
        """Resolve relative paths after model initialization."""
        object.__setattr__(self, "database_url", self._resolve_db_url())
        object.__setattr__(self, "storage_path", _resolve_path(self.storage_path))
        object.__setattr__(self, "uploads_path", _resolve_path(self.uploads_path))
        object.__setattr__(self, "projects_path", _resolve_path(self.projects_path))
        object.__setattr__(self, "clips_path", _resolve_path(self.clips_path))

    def _resolve_db_url(self) -> str:
        """Resolve the database URL path if it's relative."""
        if "sqlite:///./" in self.database_url:
            return self.database_url.replace(
                "sqlite:///./", f"sqlite:///{PROJECT_ROOT}/"
            )
        return self.database_url

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()
