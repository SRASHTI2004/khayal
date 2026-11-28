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

    engine = get_engine()
    Base.metadata.create_all(bind=engine)
    # Older SQLite files recorded the medicine name in the outbox, without its ID.
    with engine.begin() as conn:
        columns = conn.exec_driver_sql("PRAGMA table_info(family_outbox)").all()
        if "refill_medicine_id" not in {column[1] for column in columns}:
            conn.exec_driver_sql("ALTER TABLE family_outbox ADD COLUMN refill_medicine_id INTEGER")
            conn.exec_driver_sql("""
                UPDATE family_outbox SET refill_medicine_id = (
                    SELECT MIN(m.id) FROM medicines m WHERE m.name = family_outbox.medicine_name
                    AND instr(family_outbox.message, trim(m.name || ' ' || m.strength) || ' has only ') > 0
                ) WHERE alert_type = 'refill' AND id IN (
                    SELECT MIN(f.id) FROM family_outbox f JOIN medicines m
                    ON m.name = f.medicine_name
                    AND instr(f.message, trim(m.name || ' ' || m.strength) || ' has only ') > 0
                    WHERE f.alert_type = 'refill' GROUP BY m.id
                )
            """)
            conn.exec_driver_sql("CREATE UNIQUE INDEX uq_refill_medicine ON family_outbox(refill_medicine_id)")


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
