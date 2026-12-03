"""Project API routes."""

from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import crud, schemas
from ..database import get_db

router = APIRouter(prefix="/api/projects", tags=["projects"])


@router.post("", response_model=schemas.ProjectResponse, status_code=201)
def create_project(
    project_in: schemas.ProjectCreate,
    db: Session = Depends(get_db),
):
    """Create a new video processing project."""
    return crud.create_project(db=db, project_in=project_in)


@router.get("", response_model=List[schemas.ProjectList])
def list_projects(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
):
    """List all projects, most recent first."""
    projects = crud.list_projects(db=db, skip=skip, limit=limit)
    # Add clip count for each project
    result = []
    for p in projects:
        clip_count = len(p.clips) if p.clips else 0
        result.append(
            schemas.ProjectList(
                id=p.id,
                title=p.title,
                status=p.status,
                error_message=p.error_message,
                source_filename=p.source_filename,
                source_duration=p.source_duration,
                created_at=p.created_at,
                clip_count=clip_count,
            )
        )
    return result


@router.get("/{project_id}", response_model=schemas.ProjectResponse)
def get_project(
    project_id: int,
    db: Session = Depends(get_db),
):
    """Get a single project by ID."""
    project = crud.get_project(db, project_id=project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    clip_count = len(project.clips) if project.clips else 0
    return schemas.ProjectResponse(
        id=project.id,
        title=project.title,
        description=project.description,
        status=project.status,
        error_message=project.error_message,
        source_filename=project.source_filename,
        source_duration=project.source_duration,
        source_fps=project.source_fps,
        source_width=project.source_width,
        source_height=project.source_height,
        source_size_bytes=project.source_size_bytes,
        transcript_language=project.transcript_language,
        transcript_text=project.transcript_text,
        created_at=project.created_at,
        updated_at=project.updated_at,
        completed_at=project.completed_at,
        clip_count=clip_count,
    )


@router.put("/{project_id}", response_model=schemas.ProjectResponse)
def update_project(
    project_id: int,
    project_in: schemas.ProjectUpdate,
    db: Session = Depends(get_db),
):
    """Update a project's title or description."""
    project = crud.update_project(db=db, project_id=project_id, project_in=project_in)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


@router.delete("/{project_id}", status_code=204)
def delete_project(
    project_id: int,
    db: Session = Depends(get_db),
):
    """Delete a project and all its clips."""
    success = crud.delete_project(db=db, project_id=project_id)
    if not success:
        raise HTTPException(status_code=404, detail="Project not found")
    return None


@router.post("/{project_id}/cancel", response_model=schemas.ProjectResponse)
def cancel_project(
    project_id: int,
    db: Session = Depends(get_db),
):
    """Cancel a project's processing. Sets status to CANCELLED."""
    project = crud.get_project(db, project_id=project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    if project.status in (
        crud.models.ProjectStatus.READY,
        crud.models.ProjectStatus.COMPLETE,
        crud.models.ProjectStatus.CANCELLED,
        crud.models.ProjectStatus.ERROR,
    ):
        raise HTTPException(
            status_code=400,
            detail=f"Cannot cancel project in {project.status} state",
        )

    crud.update_project_status(
        db,
        project_id,
        crud.models.ProjectStatus.CANCELLED,
        error_message="Cancelled by user",
    )
    return crud.get_project(db, project_id=project_id)