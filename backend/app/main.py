import sys
import os

if __name__ == "__main__":
    import uvicorn
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
    sys.exit(0)

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

_project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, _project_root)

from .config import get_settings
from .routes import cameras, faces, events, recognition, system
from .routes import ws

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    import asyncio
    import logging
    from .services.pipeline_manager import get_pipeline_manager
    mgr = get_pipeline_manager()
    mgr.set_event_loop(asyncio.get_running_loop())

    # Start cleanup scheduler
    from apscheduler.schedulers.asyncio import AsyncIOScheduler
    from apscheduler.triggers.cron import CronTrigger
    scheduler = AsyncIOScheduler()
    scheduler.add_job(
        _cleanup_old_events,
        CronTrigger(hour=3, minute=0),
        kwargs={"retention_days": settings.event_retention_days},
    )
    scheduler.start()
    app.state.scheduler = scheduler

    yield

    # Shutdown
    sched = getattr(app.state, "scheduler", None)
    if sched:
        sched.shutdown(wait=False)
    await mgr.shutdown()


async def _cleanup_old_events(retention_days: int = 30):
    _logger = logging.getLogger(__name__)
    from .deps import AsyncSessionLocal
    from .services.event_service import EventService
    async with AsyncSessionLocal() as db:
        svc = EventService(db)
        deleted = await svc.cleanup_old_events(retention_days)
        if deleted > 0:
            _logger.info(f"Cleaned up {deleted} old events")


app = FastAPI(
    title="AI Monitor API",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(cameras.router, prefix="/api")
app.include_router(faces.router, prefix="/api")
app.include_router(events.router, prefix="/api")
app.include_router(recognition.router, prefix="/api")
app.include_router(system.router, prefix="/api")
app.include_router(ws.router)


@app.get("/api/health")
async def health():
    return {"status": "ok"}
