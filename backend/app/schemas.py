"""Pydantic schemas for API request/response validation."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field

from .models import AspectRatio, ClipStatus, ProjectStatus


# --- Project Schemas ---

class ProjectCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = Field(default=None)


class ProjectUpdate(BaseModel):
    title: Optional[str] = Field(default=None, max_length=255)
    description: Optional[str] = Field(default=None)


class ProjectResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: Optional[str]
    status: ProjectStatus
    error_message: Optional[str]
    source_filename: Optional[str]
    source_duration: Optional[float]
    source_fps: Optional[float]
    source_width: Optional[int]
    source_height: Optional[int]
    source_size_bytes: Optional[int]
    transcript_language: Optional[str]
    transcript_text: Optional[str]
    created_at: datetime
    updated_at: Optional[datetime]
    completed_at: Optional[datetime]
    clip_count: int = 0


class ProjectList(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    status: ProjectStatus
    error_message: Optional[str]
    source_filename: Optional[str]
    source_duration: Optional[float]
    created_at: datetime
    clip_count: int = 0


# --- Clip Schemas ---

class ClipResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    start_time: float
    end_time: float
    duration: float
    score: float
    score_reasons: Optional[str]
    score_vector: Optional[str]
    content_type: Optional[str]
    transcript_text: Optional[str]
    status: ClipStatus
    error_message: Optional[str]
    rendered_path: Optional[str]
    srt_path: Optional[str]
    aspect_ratio: AspectRatio
    reframe_enabled: bool
    seo_title: Optional[str]
    seo_description: Optional[str]
    seo_hashtags: Optional[str]
    seo_keywords: Optional[str]
    seo_hook: Optional[str]
    created_at: datetime
    rendered_at: Optional[datetime]


class ClipCreate(BaseModel):
    project_id: int
    start_time: float = Field(..., ge=0)
    end_time: float = Field(..., gt=0)
    aspect_ratio: AspectRatio = AspectRatio.RATIO_9_16
    reframe_enabled: bool = True


class ClipUpdate(BaseModel):
    start_time: Optional[float] = Field(default=None, ge=0)
    end_time: Optional[float] = Field(default=None, gt=0)
    aspect_ratio: Optional[AspectRatio] = None
    reframe_enabled: Optional[bool] = None
    seo_title: Optional[str] = Field(default=None, max_length=200)
    seo_description: Optional[str] = None
    seo_hashtags: Optional[str] = None
    seo_keywords: Optional[str] = None
    seo_hook: Optional[str] = None
    content_type: Optional[str] = Field(default=None, max_length=30)


# --- Analysis ---

class AnalyzeRequest(BaseModel):
    project_id: int


class AnalyzeResponse(BaseModel):
    project_id: int
    status: str
    message: str


# --- Render ---

class RenderRequest(BaseModel):
    clip_id: int
    aspect_ratio: AspectRatio = AspectRatio.RATIO_9_16
    reframe_enabled: bool = True
    burn_captions: bool = True


class RenderResponse(BaseModel):
    clip_id: int
    status: str
    message: str


# --- SEO ---

class SEOGenerateRequest(BaseModel):
    clip_id: int


class SEOGenerateResponse(BaseModel):
    clip_id: int
    seo_title: Optional[str]
    seo_description: Optional[str]
    seo_hashtags: Optional[str]
    seo_keywords: Optional[str]
    seo_hook: Optional[str]


# --- Status ---

class ProcessingStatus(BaseModel):
    project_id: int
    status: str
    progress: float = Field(ge=0, le=100)
    current_step: Optional[str]
    error_message: Optional[str]
    clip_count: int = 0