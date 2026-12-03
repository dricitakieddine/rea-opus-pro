"""Shared utilities for the analysis pipeline."""

from typing import Optional


def words_for_segment(seg: dict) -> list:
    """Return word-level timestamps for a segment.

    If faster-whisper returned word timestamps, use them.
    Otherwise, distribute the segment's words evenly across its
    duration so caption boundaries still exist.
    """
    seg_words = seg.get("words") or []
    if seg_words:
        return seg_words
    text = (seg.get("text") or "").strip()
    toks = text.split()
    if not toks:
        return []
    start = float(seg.get("start", 0))
    end = float(seg.get("end", start + 0.1))
    step = max(0.02, (end - start) / len(toks))
    return [
        {
            "word": tok,
            "start": round(start + k * step, 3),
            "end": round(start + (k + 1) * step, 3),
        }
        for k, tok in enumerate(toks)
    ]


def check_cancelled(db, project_id: int) -> bool:
    """Check if a project has been cancelled. Returns True if cancelled."""
    from .. import crud
    project = crud.get_project(db, project_id=project_id)
    if project and project.status == crud.models.ProjectStatus.CANCELLED:
        return True
    return False
