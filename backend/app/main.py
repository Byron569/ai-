import sys
import os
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
    from .services.pipeline_manager import get_pipeline_manager
    mgr = get_pipeline_manager()
    mgr.set_event_loop(asyncio.get_running_loop())
    yield
    await mgr.shutdown()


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
