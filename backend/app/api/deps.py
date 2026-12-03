"""API dependencies."""

from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from ..database import get_db, SessionLocal


# Re-export get_db for convenience
DBSession = Annotated[Session, Depends(get_db)]