"""SQLite database engine and session management."""

from __future__ import annotations

from pathlib import Path
from typing import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, declarative_base, sessionmaker

from .config import get_settings

Base = declarative_base()

_engine = None
_SessionLocal = None


def init_engine(db_url: str | None = None):
    """Initialize or reinitialize SQLAlchemy engine and session factory."""
    global _engine, _SessionLocal
    settings = get_settings()
    target_url = db_url or settings.database_url
    if target_url.startswith("sqlite:///") and target_url != "sqlite:///:memory:":
        db_file = Path(target_url.replace("sqlite:///", "", 1))
        db_file.parent.mkdir(parents=True, exist_ok=True)
    _engine = create_engine(
        target_url,
        connect_args={"check_same_thread": False} if target_url.startswith("sqlite") else {},
    )
    _SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=_engine)
    return _engine


def get_engine():
    """Return the active engine, initializing it if needed."""
    global _engine
    if _engine is None:
        return init_engine()
    return _engine


def create_tables() -> None:
    """Create all SQLite tables if they do not exist."""
    from . import models  # noqa: F401

    Base.metadata.create_all(bind=get_engine())


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a SQLAlchemy session."""
    global _SessionLocal
    if _SessionLocal is None:
        init_engine()
    db = _SessionLocal()
    try:
        yield db
    finally:
        db.close()
