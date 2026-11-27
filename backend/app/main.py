"""FastAPI entrypoint serving API routes and built React SPA on port 3000."""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .config import get_settings
from .database import create_tables, get_engine, init_engine
from .routes import router
from .scheduler import evaluate_reminders
from sqlalchemy.orm import Session

FRONTEND_DIST = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
SCHEDULER_INTERVAL_SECONDS = 15
logger = logging.getLogger(__name__)


def run_scheduler_tick(now: datetime | None = None) -> None:
    """Advance dose reminders independently of HTTP requests."""
    with Session(get_engine()) as db:
        evaluate_reminders(db, now=now)


async def _scheduler_loop() -> None:
    while True:
        try:
            await asyncio.to_thread(run_scheduler_tick)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Background reminder scheduler tick failed")
        await asyncio.sleep(SCHEDULER_INTERVAL_SECONDS)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_engine()
    create_tables()
    scheduler_task = asyncio.create_task(_scheduler_loop(), name="khayal-reminder-scheduler")
    try:
        yield
    finally:
        scheduler_task.cancel()
        await asyncio.gather(scheduler_task, return_exceptions=True)


def create_app() -> FastAPI:
    app = FastAPI(title="Khayal — Voice Medicine Companion", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(router)

    if FRONTEND_DIST.exists():
        assets_dir = FRONTEND_DIST / "assets"
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        @app.get("/{full_path:path}")
        def serve_spa(full_path: str):
            if full_path.startswith("api/"):
                raise HTTPException(status_code=404, detail="Not found")
            candidate = FRONTEND_DIST / full_path
            if full_path and candidate.is_file():
                return FileResponse(str(candidate))
            return FileResponse(str(FRONTEND_DIST / "index.html"))

    return app


app = create_app()

if __name__ == "__main__":
    import uvicorn

    settings = get_settings()
    uvicorn.run("backend.app.main:app", host="0.0.0.0", port=settings.port, reload=False)
