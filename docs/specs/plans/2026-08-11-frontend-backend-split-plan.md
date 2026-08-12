# 前后端拆分实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 将 ai-monitor 从纯 Python OpenCV 单机应用拆分为 FastAPI 后端 + React 前端，PostgreSQL + pgvector 替代 Pickle，WebSocket 推送视频流。

**Architecture:** FastAPI 单进程直接 `import` 现有 `core/` + `plugins/` 推理代码，PipelineManager 管理 CameraPipeline 线程生命周期。EventBridge 异步桥接推理事件 → DB 持久化 + WebSocket 广播。前端 React + Ant Design 5，Canvas 渲染 WebSocket 推送的 JPEG 帧。

**Tech Stack:** Python 3.12 + FastAPI + SQLAlchemy 2.0 (async) + asyncpg + Alembic + pgvector | React 18 + Vite + Ant Design 5 + TanStack React Query

---

## 文件结构总览

```
backend/
  app/
    __init__.py
    main.py                # FastAPI app + lifespan
    config.py              # pydantic-settings Settings
    deps.py                # get_db, get_pipeline_mgr
    routes/
      __init__.py
      cameras.py
      events.py
      faces.py
      recognition.py
      system.py
      ws.py
    models/
      __init__.py
      base.py              # declarative Base
      identity.py          # Identity, IdentityEmbedding
      event.py             # RecognitionLog, Event
      camera.py            # Camera
    schemas/
      __init__.py
      face.py
      event.py
      camera.py
      system.py
    services/
      __init__.py
      pipeline_manager.py
      face_service.py
      event_service.py
      camera_service.py
    middleware/
      __init__.py
      event_bridge.py
  migrations/
    env.py
    versions/
  pyproject.toml
  requirements.txt

frontend/
  src/
    main.tsx
    App.tsx
    api/
      client.ts            # axios instance
      cameras.ts
      faces.ts
      events.ts
      system.ts
    hooks/
      useWebSocket.ts
      useCameraStream.ts
    pages/
      MonitorPage.tsx
      FaceLibraryPage.tsx
      EventLogPage.tsx
      SettingsPage.tsx
    components/
      AppLayout.tsx
      VideoGrid.tsx
      VideoPlayer.tsx
      AlertBanner.tsx
      EventTimeline.tsx
      FaceRegisterModal.tsx
      SystemStats.tsx
  index.html
  package.json
  vite.config.ts
  tsconfig.json
```

---

## Phase 1: 后端骨架

### Task 1.1: 创建 backend 目录 + 依赖配置

**Files:** Create `backend/pyproject.toml`, `backend/requirements.txt`

- [ ] **Step 1: 创建目录结构**

```powershell
New-Item -ItemType Directory -Force -Path backend/app/routes, backend/app/models, backend/app/schemas, backend/app/services, backend/app/middleware, backend/migrations/versions
```

- [ ] **Step 2: 写 pyproject.toml**

```toml
# backend/pyproject.toml
[project]
name = "ai-monitor-backend"
version = "0.1.0"
requires-python = ">=3.12"
dependencies = [
    "fastapi>=0.115",
    "uvicorn[standard]>=0.30",
    "sqlalchemy[asyncio]>=2.0",
    "asyncpg>=0.29",
    "pgvector>=0.3",
    "alembic>=1.13",
    "pydantic-settings>=2.5",
    "psutil>=5.9",
    "apscheduler>=3.10",
    "python-multipart>=0.0.9",
]

[project.optional-dependencies]
dev = ["pytest>=8", "pytest-asyncio>=0.24", "httpx>=0.28"]
```

- [ ] **Step 3: 写 requirements.txt (精确版本锁定)**

```
fastapi==0.115.11
uvicorn[standard]==0.30.6
sqlalchemy[asyncio]==2.0.36
asyncpg==0.29.0
pgvector==0.3.6
alembic==1.13.3
pydantic-settings==2.5.2
psutil==5.9.8
apscheduler==3.10.4
python-multipart==0.0.9
```

- [ ] **Step 4: 创建空 __init__.py**

```powershell
New-Item -ItemType File -Force -Path backend/app/__init__.py, backend/app/routes/__init__.py, backend/app/models/__init__.py, backend/app/schemas/__init__.py, backend/app/services/__init__.py, backend/app/middleware/__init__.py
```

- [ ] **Step 5: Commit**

```bash
git add backend/
git commit -m "chore: scaffold backend directory and dependencies"
```

---

### Task 1.2: 写 config.py

**Files:** Create `backend/app/config.py`

- [ ] **Step 1: 写 Settings 类**

```python
# backend/app/config.py
from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    # Database
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/ai_monitor"

    # App
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    debug: bool = False

    # Paths (relative to project root)
    project_root: str = "."
    models_dir: str = "models"
    configs_dir: str = "configs"

    # Video stream
    stream_max_height: int = 480          # 缩放到 480p
    stream_jpeg_quality: int = 70

    # Cleanup
    event_retention_days: int = 30        # 事件保留天数

    class Config:
        env_file = ".env"
        env_prefix = "AIM_"


@lru_cache
def get_settings() -> Settings:
    return Settings()
```

- [ ] **Step 2: Commit**

```bash
git add backend/app/config.py
git commit -m "feat: add backend config with pydantic-settings"
```

---

### Task 1.3: 写 SQLAlchemy ORM 模型

**Files:** Create `backend/app/models/base.py`, `identity.py`, `event.py`, `camera.py`

- [ ] **Step 1: 写 base.py — 声明式基类**

```python
# backend/app/models/base.py
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass
```

- [ ] **Step 2: 写 identity.py — Identity + IdentityEmbedding**

```python
# backend/app/models/identity.py
import uuid
from datetime import datetime, timezone
from sqlalchemy import String, Float, DateTime, ForeignKey, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship
from pgvector.sqlalchemy import Vector

from .base import Base


class Identity(Base):
    __tablename__ = "identities"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid, primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    avatar_path: Mapped[str | None] = mapped_column(String(512))
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    embeddings: Mapped[list["IdentityEmbedding"]] = relationship(
        back_populates="identity", cascade="all, delete-orphan"
    )


class IdentityEmbedding(Base):
    __tablename__ = "identity_embeddings"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid, primary_key=True, default=uuid.uuid4
    )
    identity_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("identities.id", ondelete="CASCADE"), nullable=False
    )
    embedding = mapped_column(Vector(512), nullable=False)
    quality_score: Mapped[float] = mapped_column(Float, default=0)
    source: Mapped[str] = mapped_column(String(32), default="camera")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    identity: Mapped["Identity"] = relationship(back_populates="embeddings")
```

- [ ] **Step 3: 写 event.py — RecognitionLog + Event**

```python
# backend/app/models/event.py
import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    String, Float, DateTime, ForeignKey, Integer, Boolean, Text, Uuid,
    Enum as SAEnum,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base

import enum


class EventType(str, enum.Enum):
    recognition = "recognition"
    fall_detected = "fall_detected"
    fall_potential = "fall_potential"
    fall_recovered = "fall_recovered"
    intrusion = "intrusion"
    loitering = "loitering"


class RecognitionLog(Base):
    __tablename__ = "recognition_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    camera_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    identity_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("identities.id", ondelete="SET NULL"), nullable=True
    )
    track_id: Mapped[int] = mapped_column(Integer, nullable=False)
    similarity: Mapped[float] = mapped_column(Float, nullable=False)
    latency_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    snapshot_path: Mapped[str | None] = mapped_column(String(512))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True
    )


class Event(Base):
    __tablename__ = "events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_type: Mapped[EventType] = mapped_column(
        SAEnum(EventType, name="event_type", create_type=True), nullable=False, index=True
    )
    camera_id: Mapped[str] = mapped_column(String(64), nullable=False)
    track_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    identity_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("identities.id", ondelete="SET NULL"), nullable=True
    )
    confidence: Mapped[float] = mapped_column(Float, default=0)
    payload: Mapped[dict] = mapped_column(JSONB, default=dict)
    snapshot_path: Mapped[str | None] = mapped_column(String(512))
    acknowledged: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True
    )
```

- [ ] **Step 4: 写 camera.py — Camera**

```python
# backend/app/models/camera.py
from datetime import datetime, timezone
from sqlalchemy import String, Integer, Boolean, DateTime
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class Camera(Base):
    __tablename__ = "cameras"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(128), default="")
    source: Mapped[str] = mapped_column(String(256), nullable=False)
    width: Mapped[int] = mapped_column(Integer, default=640)
    height: Mapped[int] = mapped_column(Integer, default=480)
    profile: Mapped[str] = mapped_column(String(32), default="desktop")
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    config_extra: Mapped[dict] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
```

- [ ] **Step 5: Commit**

```bash
git add backend/app/models/
git commit -m "feat: add SQLAlchemy ORM models (Identity, Event, Camera)"
```

---

### Task 1.4: 配置 Alembic + 生成初始迁移

**Files:** Create `backend/migrations/env.py`, `backend/alembic.ini`

- [ ] **Step 1: 写 alembic.ini**

```ini
# backend/alembic.ini
[alembic]
script_location = migrations
sqlalchemy.url = postgresql+asyncpg://postgres:postgres@localhost:5432/ai_monitor

[loggers]
keys = root,sqlalchemy,alembic

[handlers]
keys = console

[formatters]
keys = generic

[logger_root]
level = WARN
handlers = console

[logger_sqlalchemy]
level = WARN
handlers =
qualname = sqlalchemy.engine

[logger_alembic]
level = INFO
handlers =
qualname = alembic

[handler_console]
class = StreamHandler
args = (sys.stderr,)
level = NOTSET
formatter = generic

[formatter_generic]
format = %(levelname)-5.5s [%(name)s] %(message)s
datefmt = %H:%M:%S
```

- [ ] **Step 2: 写 env.py — 异步 migration 环境**

```python
# backend/migrations/env.py
import asyncio
from logging.config import fileConfig

from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

from alembic import context

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

import sys
sys.path.insert(0, ".")
from app.models.base import Base
from app.models.identity import Identity, IdentityEmbedding  # noqa: F401
from app.models.event import RecognitionLog, Event  # noqa: F401
from app.models.camera import Camera  # noqa: F401

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(url=url, target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await connectable.dispose()


def run_migrations_online() -> None:
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
```

- [ ] **Step 3: 创建初始迁移**

```powershell
cd backend
pip install -r requirements.txt
alembic revision --autogenerate -m "initial_schema"
```

- [ ] **Step 4: Commit**

```bash
git add backend/migrations/ backend/alembic.ini
git commit -m "feat: add Alembic migrations with initial schema"
```

---

### Task 1.5: 写 Pydantic schemas

**Files:** Create `backend/app/schemas/face.py`, `event.py`, `camera.py`, `system.py`

- [ ] **Step 1: face.py**

```python
# backend/app/schemas/face.py
import uuid
from datetime import datetime
from pydantic import BaseModel, Field


class IdentityOut(BaseModel):
    id: uuid.UUID
    name: str
    avatar_path: str | None = None
    notes: str = ""
    embedding_count: int = 0
    created_at: datetime

    model_config = {"from_attributes": True}


class IdentityListOut(BaseModel):
    items: list[IdentityOut]
    total: int


class FaceCreateIn(BaseModel):
    name: str = Field(..., min_length=1, max_length=128)
    notes: str = ""


class FaceSearchOut(BaseModel):
    identity_id: uuid.UUID | None = None
    name: str | None = None
    similarity: float


class FaceDeleteOut(BaseModel):
    deleted: bool
```

- [ ] **Step 2: event.py**

```python
# backend/app/schemas/event.py
from datetime import datetime
from pydantic import BaseModel


class EventOut(BaseModel):
    id: int
    event_type: str
    camera_id: str
    track_id: int | None = None
    identity_name: str | None = None
    confidence: float = 0
    payload: dict = {}
    snapshot_path: str | None = None
    acknowledged: bool = False
    created_at: datetime

    model_config = {"from_attributes": True}


class EventListOut(BaseModel):
    items: list[EventOut]
    total: int


class RecognitionLogOut(BaseModel):
    id: int
    camera_id: str
    identity_name: str | None = None
    track_id: int
    similarity: float
    latency_ms: float | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class RecognitionLogListOut(BaseModel):
    items: list[RecognitionLogOut]
    total: int
```

- [ ] **Step 3: camera.py**

```python
# backend/app/schemas/camera.py
from datetime import datetime
from pydantic import BaseModel, Field


class CameraOut(BaseModel):
    id: str
    name: str
    source: str
    width: int
    height: int
    profile: str
    enabled: bool
    status: str = "stopped"        # running | stopped | error
    fps: float | None = None       # runtime only
    detections: int | None = None  # runtime only
    uptime_seconds: int | None = None

    model_config = {"from_attributes": True}


class CameraListOut(BaseModel):
    items: list[CameraOut]


class CameraUpdateIn(BaseModel):
    name: str | None = None
    width: int | None = None
    height: int | None = None
    profile: str | None = None
    enabled: bool | None = None
    config_extra: dict | None = None


class CameraCreateIn(BaseModel):
    id: str = Field(..., min_length=1, max_length=64)
    name: str = ""
    source: str = Field(..., min_length=1)
    width: int = 640
    height: int = 480
    profile: str = "desktop"
```

- [ ] **Step 4: system.py**

```python
# backend/app/schemas/system.py
from pydantic import BaseModel


class SystemStatusOut(BaseModel):
    cpu_percent: float
    memory_percent: float
    gpu_name: str | None = None
    gpu_utilization: float | None = None
    gpu_memory_percent: float | None = None
    camera_count: int
    active_camera_count: int
```

- [ ] **Step 5: Commit**

```bash
git add backend/app/schemas/
git commit -m "feat: add Pydantic request/response schemas"
```

---

### Task 1.6: 写 FastAPI 入口

**Files:** Create `backend/app/main.py`, `backend/app/deps.py`

- [ ] **Step 1: deps.py — 依赖注入**

```python
# backend/app/deps.py
from typing import AsyncGenerator
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from .config import get_settings

settings = get_settings()

engine = create_async_engine(
    settings.database_url,
    echo=settings.debug,
    pool_size=5,
    max_overflow=10,
)

AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        yield session
```

- [ ] **Step 2: main.py — FastAPI app + lifespan**

```python
# backend/app/main.py
import sys
import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# Ensure project root on path so core/ imports work
_project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, _project_root)

from .config import get_settings
from .routes import cameras, faces, events, recognition, system, ws

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: nothing needed beyond DB which is lazily connected
    yield
    # Shutdown: stop all pipelines
    from .services.pipeline_manager import get_pipeline_manager
    mgr = get_pipeline_manager()
    await mgr.shutdown()


app = FastAPI(
    title="AI Monitor API",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # tighten in production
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
```

- [ ] **Step 3: Commit**

```bash
git add backend/app/main.py backend/app/deps.py
git commit -m "feat: add FastAPI app entry point with lifespan and CORS"
```

---

## Phase 2: 服务层 + 路由

### Task 2.1: 写 PipelineManager

**Files:** Create `backend/app/services/pipeline_manager.py`

- [ ] **Step 1: 写 PipelineManager 类**

这是最核心的服务——管理每路摄像头的 CameraPipeline 线程生命周期，持有 WebSocket 连接池。

```python
# backend/app/services/pipeline_manager.py
import asyncio
import logging
import time
import threading
from collections import defaultdict
from typing import Any

import cv2
import numpy as np

from fastapi import WebSocket

logger = logging.getLogger(__name__)

# ── global singleton ────────────────────────────────────────────
_pipeline_manager: "PipelineManager | None" = None


def get_pipeline_manager() -> "PipelineManager":
    global _pipeline_manager
    if _pipeline_manager is None:
        _pipeline_manager = PipelineManager()
    return _pipeline_manager


class PipelineManager:
    """
    管理所有 CameraPipeline 线程和 WebSocket 连接。

    每个摄像头:
      - 一个 CameraPipeline 线程（复用 core/ 推理）
      - 一组 WebSocket 连接（多个前端可同时观看）
      - 帧 + 检测结果 + 事件 通过 WS 广播
    """

    def __init__(self):
        self._pipelines: dict[str, Any] = {}               # camera_id → CameraPipeline
        self._ws_connections: dict[str, set[WebSocket]] = defaultdict(set)
        self._lock = threading.Lock()

    # ── WS connection management ──────────────────────────────

    def register_ws(self, camera_id: str, ws: WebSocket) -> None:
        with self._lock:
            self._ws_connections[camera_id].add(ws)

    def unregister_ws(self, camera_id: str, ws: WebSocket) -> None:
        with self._lock:
            self._ws_connections[camera_id].discard(ws)

    async def broadcast_frame(self, camera_id: str, jpeg_bytes: bytes, detections: list, frame_id: int) -> None:
        """向所有订阅该摄像头的 WS 客户端广播一帧。"""
        import base64
        import json
        ws_set = self._ws_connections.get(camera_id, set()).copy()
        if not ws_set:
            return
        b64 = base64.b64encode(jpeg_bytes).decode("ascii")
        msg = json.dumps({
            "type": "frame",
            "data": b64,
            "timestamp": time.time(),
            "frame_id": frame_id,
        })
        dead: list[WebSocket] = []
        for ws in ws_set:
            try:
                await ws.send_text(msg)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.unregister_ws(camera_id, ws)

        # Send detections separately (as JSON)
        if detections:
            det_msg = json.dumps({
                "type": "detections",
                "frame_id": frame_id,
                "persons": detections,
            })
            for ws in ws_set:
                if ws not in dead:
                    try:
                        await ws.send_text(det_msg)
                    except Exception:
                        pass

    async def broadcast_event(self, camera_id: str, event_data: dict) -> None:
        """向所有订阅者广播一个实时事件。"""
        import json
        ws_set = self._ws_connections.get(camera_id, set()).copy()
        if not ws_set:
            return
        msg = json.dumps({"type": "event", **event_data})
        dead = []
        for ws in ws_set:
            try:
                await ws.send_text(msg)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.unregister_ws(camera_id, ws)

    # ── Pipeline lifecycle ──────────────────────────────────

    async def start_camera(self, camera_id: str, source, config: dict) -> bool:
        """
        启动一个摄像头 Pipeline 线程。
        config 来自 cameras 表的行 + YAML profile。
        """
        if camera_id in self._pipelines:
            logger.warning(f"Camera {camera_id} already running")
            return False

        from core.detectors import SCRFDDetector
        from core.recognition import FaceRecognizer
        from core.scheduler import RecognitionScheduler
        from core.workers import RecognitionWorker
        from core.person import PersonManager
        from core.frame_scheduler import FrameScheduler
        from utils.motion_gate import MotionGate
        from database import FaceDatabase

        detector_cfg = config.get("detector", {})
        recog_cfg = config.get("recognition", {})

        detector = SCRFDDetector(
            model_name=detector_cfg.get("model_name", "buffalo_s"),
            input_size=detector_cfg.get("input_size", 640),
            device="cuda" if config.get("runtime", {}).get("use_gpu", True) else "cpu",
        )
        tracker = self._build_tracker(config)
        recognizer = FaceRecognizer(device=recog_cfg.get("device"))
        database = FaceDatabase()
        db_path = config.get("database", {}).get("path", "face_db/identities.pkl")
        database.load(db_path)

        recog_scheduler = RecognitionScheduler(
            cooldown=recog_cfg.get("recognition_cooldown", 300),
            recognized_cooldown=recog_cfg.get("recognized_cooldown", 600),
        )
        worker = RecognitionWorker(recognizer=recognizer, database=database)
        person_manager = PersonManager(max_age=1.0)
        motion_gate = MotionGate(threshold=config.get("motion", {}).get("threshold", 2.0))
        frame_scheduler = FrameScheduler(
            detection_interval=detector_cfg.get("detection_interval", 2),
        )

        from core.camera_pipeline import CameraPipeline
        pipeline = CameraPipeline(
            camera_id=camera_id,
            source=source,
            detector=detector,
            tracker=tracker,
            person_manager=person_manager,
            recog_scheduler=recog_scheduler,
            worker=worker,
            quality_filter=None,
            motion_gate=motion_gate,
            frame_scheduler=frame_scheduler,
            render=False,           # no cv2.imshow
            database=database,
            worker_ref=worker,       # for start/stop
        )

        with self._lock:
            self._pipelines[camera_id] = pipeline

        worker.start()
        pipeline.start()
        logger.info(f"Camera {camera_id} started")
        return True

    async def stop_camera(self, camera_id: str) -> bool:
        pipeline = self._pipelines.pop(camera_id, None)
        if pipeline is None:
            return False
        # Pipeline is a Thread, we need to stop it gracefully.
        # CameraPipeline has internal _running flag.
        pipeline._running = False
        pipeline.join(timeout=5)
        logger.info(f"Camera {camera_id} stopped")
        return True

    def get_status(self, camera_id: str) -> dict | None:
        pipeline = self._pipelines.get(camera_id)
        if pipeline is None:
            return None
        return {
            "status": "running" if (pipeline.is_alive() if hasattr(pipeline, "is_alive") else True) else "stopped",
            "fps": None,       # filled by route from metrics
            "detections": None,
            "uptime_seconds": 0,
        }

    def list_cameras(self) -> list[str]:
        return list(self._pipelines.keys())

    async def shutdown(self) -> None:
        for cid in list(self._pipelines.keys()):
            await self.stop_camera(cid)

    # ── helpers ──────────────────────────────────────────────

    def _build_tracker(self, config: dict):
        cfg = config.get("tracking", {})
        t = cfg.get("type", "iou").lower()
        if t in ("bytetrack", "byte_track"):
            from core.tracking import MultiObjectTracker
            return MultiObjectTracker(track_thresh=0.5, track_buffer=30, match_thresh=0.8, frame_rate=30)
        from core.tracking import LightweightIoUTracker
        return LightweightIoUTracker(iou_threshold=0.3, max_lost=15, min_hits=2)

    # ── JPEG encoding ────────────────────────────────────────

    def encode_frame(self, frame: np.ndarray, max_height: int = 480) -> bytes:
        """缩放帧并编码为 JPEG。"""
        h, w = frame.shape[:2]
        if h > max_height:
            scale = max_height / h
            frame = cv2.resize(frame, (int(w * scale), int(h * scale)))
        ret, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 70])
        if ret:
            return buf.tobytes()
        return b""
```

- [ ] **Step 2: Commit**

```bash
git add backend/app/services/pipeline_manager.py
git commit -m "feat: add PipelineManager for camera lifecycle and WS broadcasting"
```

---

### Task 2.2: 写 face_service（pgvector 检索）

**Files:** Create `backend/app/services/face_service.py`

- [ ] **Step 1: 写 face_service**

```python
# backend/app/services/face_service.py
import uuid
from sqlalchemy import select, func, delete
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ..models.identity import Identity, IdentityEmbedding


class FaceService:

    def __init__(self, db: AsyncSession):
        self.db = db

    async def list_identities(self, page: int = 1, page_size: int = 20, search: str = "") -> tuple[list[Identity], int]:
        q = select(Identity).options(selectinload(Identity.embeddings))
        if search:
            q = q.where(Identity.name.ilike(f"%{search}%"))
        # count
        count_q = select(func.count(Identity.id))
        if search:
            count_q = count_q.where(Identity.name.ilike(f"%{search}%"))
        total = (await self.db.execute(count_q)).scalar() or 0
        # page
        q = q.order_by(Identity.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
        result = await self.db.execute(q)
        return list(result.scalars().unique().all()), total

    async def get_identity(self, identity_id: uuid.UUID) -> Identity | None:
        q = select(Identity).options(selectinload(Identity.embeddings)).where(Identity.id == identity_id)
        return (await self.db.execute(q)).scalar_one_or_none()

    async def create_identity(self, name: str, embedding: list[float], quality_score: float = 0, source: str = "camera") -> Identity:
        ident = Identity(name=name)
        self.db.add(ident)
        await self.db.flush()
        emb = IdentityEmbedding(
            identity_id=ident.id,
            embedding=embedding,
            quality_score=quality_score,
            source=source,
        )
        self.db.add(emb)
        await self.db.commit()
        return ident

    async def delete_identity(self, identity_id: uuid.UUID) -> bool:
        q = delete(Identity).where(Identity.id == identity_id)
        result = await self.db.execute(q)
        await self.db.commit()
        return result.rowcount > 0

    async def search_by_embedding(self, query_embedding: list[float], threshold: float = 0.4) -> tuple[uuid.UUID | None, str | None, float]:
        """pgvector 余弦距离检索。返回 (identity_id, name, similarity)。"""
        q = (
            select(
                IdentityEmbedding.identity_id,
                Identity.name,
                (1 - IdentityEmbedding.embedding.cosine_distance(query_embedding)).label("similarity"),
            )
            .join(Identity, Identity.id == IdentityEmbedding.identity_id)
            .where((1 - IdentityEmbedding.embedding.cosine_distance(query_embedding)) >= threshold)
            .order_by(IdentityEmbedding.embedding.cosine_distance(query_embedding))
            .limit(1)
        )
        row = (await self.db.execute(q)).first()
        if row is None:
            return None, None, 0.0
        return row.identity_id, row.name, float(row.similarity)
```

- [ ] **Step 2: Commit**

```bash
git add backend/app/services/face_service.py
git commit -m "feat: add FaceService with pgvector cosine search"
```

---

### Task 2.3: 写 event_service + camera_service

**Files:** Create `backend/app/services/event_service.py`, `camera_service.py`

- [ ] **Step 1: event_service.py**

```python
# backend/app/services/event_service.py
from datetime import datetime, timezone
from sqlalchemy import select, func, update, delete
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.event import Event, EventType, RecognitionLog
from ..models.identity import Identity


class EventService:

    def __init__(self, db: AsyncSession):
        self.db = db

    async def list_events(
        self, page: int = 1, page_size: int = 20,
        event_type: str | None = None,
        camera_id: str | None = None,
        acknowledged: bool | None = None,
        start: datetime | None = None,
        end: datetime | None = None,
    ) -> tuple[list[dict], int]:
        q = select(Event)
        if event_type:
            q = q.where(Event.event_type == event_type)
        if camera_id:
            q = q.where(Event.camera_id == camera_id)
        if acknowledged is not None:
            q = q.where(Event.acknowledged == acknowledged)
        if start:
            q = q.where(Event.created_at >= start)
        if end:
            q = q.where(Event.created_at <= end)

        count_q = select(func.count(Event.id)).select_from(q.subquery())
        total = (await self.db.execute(count_q)).scalar() or 0

        q = q.order_by(Event.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
        rows = (await self.db.execute(q)).scalars().all()

        # decorate with identity name
        items = []
        for ev in rows:
            name = None
            if ev.identity_id:
                ident = await self.db.get(Identity, ev.identity_id)
                name = ident.name if ident else None
            items.append({
                "id": ev.id, "event_type": ev.event_type.value, "camera_id": ev.camera_id,
                "track_id": ev.track_id, "identity_name": name,
                "confidence": ev.confidence, "payload": ev.payload,
                "snapshot_path": ev.snapshot_path, "acknowledged": ev.acknowledged,
                "created_at": ev.created_at,
            })
        return items, total

    async def create_event(self, event_type: str, camera_id: str, track_id: int | None = None,
                           identity_id: str | None = None, confidence: float = 0,
                           payload: dict | None = None) -> Event:
        ev = Event(
            event_type=EventType(event_type),
            camera_id=camera_id,
            track_id=track_id,
            identity_id=identity_id,
            confidence=confidence,
            payload=payload or {},
        )
        self.db.add(ev)
        await self.db.commit()
        return ev

    async def acknowledge_event(self, event_id: int) -> bool:
        q = update(Event).where(Event.id == event_id).values(
            acknowledged=True, acknowledged_at=datetime.now(timezone.utc)
        )
        result = await self.db.execute(q)
        await self.db.commit()
        return result.rowcount > 0

    async def create_recognition_log(self, camera_id: str, identity_id: str | None,
                                     track_id: int, similarity: float, latency_ms: float | None = None) -> None:
        log = RecognitionLog(
            camera_id=camera_id, identity_id=identity_id,
            track_id=track_id, similarity=similarity, latency_ms=latency_ms,
        )
        self.db.add(log)
        await self.db.commit()

    async def list_recognition_logs(self, page: int = 1, page_size: int = 20,
                                    camera_id: str | None = None,
                                    identity_id: str | None = None,
                                    start: datetime | None = None,
                                    end: datetime | None = None) -> tuple[list[dict], int]:
        q = select(RecognitionLog)
        if camera_id:
            q = q.where(RecognitionLog.camera_id == camera_id)
        if identity_id:
            q = q.where(RecognitionLog.identity_id == identity_id)
        if start:
            q = q.where(RecognitionLog.created_at >= start)
        if end:
            q = q.where(RecognitionLog.created_at <= end)

        count_q = select(func.count(RecognitionLog.id)).select_from(q.subquery())
        total = (await self.db.execute(count_q)).scalar() or 0

        q = q.order_by(RecognitionLog.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
        rows = (await self.db.execute(q)).scalars().all()

        items = []
        for r in rows:
            name = None
            if r.identity_id:
                ident = await self.db.get(Identity, r.identity_id)
                name = ident.name if ident else None
            items.append({
                "id": r.id, "camera_id": r.camera_id, "identity_name": name,
                "track_id": r.track_id, "similarity": r.similarity,
                "latency_ms": r.latency_ms, "created_at": r.created_at,
            })
        return items, total

    async def cleanup_old_events(self, retention_days: int = 30) -> int:
        cutoff = datetime.now(timezone.utc).replace(
            day=datetime.now(timezone.utc).day - retention_days
        )
        r1 = await self.db.execute(delete(Event).where(Event.created_at < cutoff))
        r2 = await self.db.execute(delete(RecognitionLog).where(RecognitionLog.created_at < cutoff))
        await self.db.commit()
        return (r1.rowcount or 0) + (r2.rowcount or 0)
```

- [ ] **Step 2: camera_service.py**

```python
# backend/app/services/camera_service.py
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.camera import Camera


class CameraService:

    def __init__(self, db: AsyncSession):
        self.db = db

    async def list_cameras(self) -> list[Camera]:
        q = select(Camera).order_by(Camera.id)
        return list((await self.db.execute(q)).scalars().all())

    async def get_camera(self, camera_id: str) -> Camera | None:
        return await self.db.get(Camera, camera_id)

    async def create_camera(self, data: dict) -> Camera:
        cam = Camera(**data)
        self.db.add(cam)
        await self.db.commit()
        await self.db.refresh(cam)
        return cam

    async def update_camera(self, camera_id: str, data: dict) -> Camera | None:
        cam = await self.db.get(Camera, camera_id)
        if cam is None:
            return None
        for k, v in data.items():
            if v is not None:
                setattr(cam, k, v)
        await self.db.commit()
        await self.db.refresh(cam)
        return cam
```

- [ ] **Step 3: Commit**

```bash
git add backend/app/services/event_service.py backend/app/services/camera_service.py
git commit -m "feat: add EventService and CameraService"
```

---

### Task 2.4: 写 API 路由（cameras, faces, events, recognition, system）

**Files:** Create all route files under `backend/app/routes/`

由于这些路由文件较多且结构相似，这里列出每个的关键代码。

- [ ] **Step 1: cameras.py**

```python
# backend/app/routes/cameras.py
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from ..deps import get_db
from ..schemas.camera import CameraOut, CameraListOut, CameraUpdateIn, CameraCreateIn
from ..services.camera_service import CameraService
from ..services.pipeline_manager import get_pipeline_manager

router = APIRouter(tags=["cameras"])


@router.get("/cameras", response_model=CameraListOut)
async def list_cameras(db: AsyncSession = Depends(get_db)):
    svc = CameraService(db)
    cameras = await svc.list_cameras()
    mgr = get_pipeline_manager()
    items = []
    for c in cameras:
        status = mgr.get_status(c.id)
        items.append(CameraOut(
            id=c.id, name=c.name, source=c.source, width=c.width, height=c.height,
            profile=c.profile, enabled=c.enabled,
            status=status["status"] if status else "stopped",
            fps=status.get("fps") if status else None,
            detections=status.get("detections") if status else None,
            uptime_seconds=status.get("uptime_seconds") if status else None,
        ))
    return CameraListOut(items=items)


@router.get("/cameras/{camera_id}", response_model=CameraOut)
async def get_camera(camera_id: str, db: AsyncSession = Depends(get_db)):
    svc = CameraService(db)
    cam = await svc.get_camera(camera_id)
    if not cam:
        raise HTTPException(404, "Camera not found")
    return CameraOut(
        id=cam.id, name=cam.name, source=cam.source, width=cam.width, height=cam.height,
        profile=cam.profile, enabled=cam.enabled, status="unknown",
    )


@router.post("/cameras", response_model=CameraOut, status_code=201)
async def create_camera(body: CameraCreateIn, db: AsyncSession = Depends(get_db)):
    svc = CameraService(db)
    existing = await svc.get_camera(body.id)
    if existing:
        raise HTTPException(409, "Camera already exists")
    cam = await svc.create_camera(body.model_dump())
    return CameraOut(
        id=cam.id, name=cam.name, source=cam.source, width=cam.width, height=cam.height,
        profile=cam.profile, enabled=cam.enabled, status="stopped",
    )


@router.put("/cameras/{camera_id}", response_model=CameraOut)
async def update_camera(camera_id: str, body: CameraUpdateIn, db: AsyncSession = Depends(get_db)):
    svc = CameraService(db)
    cam = await svc.update_camera(camera_id, body.model_dump(exclude_none=True))
    if not cam:
        raise HTTPException(404, "Camera not found")
    return CameraOut(
        id=cam.id, name=cam.name, source=cam.source, width=cam.width, height=cam.height,
        profile=cam.profile, enabled=cam.enabled, status="unknown",
    )


@router.post("/cameras/{camera_id}/start")
async def start_camera(camera_id: str, db: AsyncSession = Depends(get_db)):
    svc = CameraService(db)
    cam = await svc.get_camera(camera_id)
    if not cam:
        raise HTTPException(404, "Camera not found")
    mgr = get_pipeline_manager()
    ok = await mgr.start_camera(camera_id, cam.source, {"runtime": {"use_gpu": True}})
    return {"started": ok}


@router.post("/cameras/{camera_id}/stop")
async def stop_camera(camera_id: str):
    mgr = get_pipeline_manager()
    ok = await mgr.stop_camera(camera_id)
    return {"stopped": ok}
```

- [ ] **Step 2: faces.py**

```python
# backend/app/routes/faces.py
import uuid
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from sqlalchemy.ext.asyncio import AsyncSession

from ..deps import get_db
from ..schemas.face import IdentityOut, IdentityListOut, FaceCreateIn, FaceSearchOut
from ..services.face_service import FaceService

router = APIRouter(tags=["faces"])


@router.get("/faces", response_model=IdentityListOut)
async def list_faces(page: int = 1, page_size: int = 20, search: str = "", db: AsyncSession = Depends(get_db)):
    svc = FaceService(db)
    idents, total = await svc.list_identities(page, page_size, search)
    items = [IdentityOut(
        id=i.id, name=i.name, avatar_path=i.avatar_path, notes=i.notes,
        embedding_count=len(i.embeddings), created_at=i.created_at,
    ) for i in idents]
    return IdentityListOut(items=items, total=total)


@router.get("/faces/{face_id}", response_model=IdentityOut)
async def get_face(face_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    svc = FaceService(db)
    ident = await svc.get_identity(face_id)
    if not ident:
        raise HTTPException(404, "Identity not found")
    return IdentityOut(
        id=ident.id, name=ident.name, avatar_path=ident.avatar_path, notes=ident.notes,
        embedding_count=len(ident.embeddings), created_at=ident.created_at,
    )


@router.post("/faces", status_code=201)
async def create_face(
    name: str = Form(...),
    notes: str = Form(""),
    image: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    # Extract embedding from uploaded image using ArcFace
    import cv2, numpy as np
    from core.recognition import FaceRecognizer
    from core.detectors import SCRFDDetector

    img_bytes = await image.read()
    np_arr = np.frombuffer(img_bytes, np.uint8)
    img = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
    if img is None:
        raise HTTPException(400, "Invalid image")

    detector = SCRFDDetector(model_name="buffalo_s", input_size=640, device="cpu")
    recognizer = FaceRecognizer(device="cpu")
    bboxes, landmarks = detector.detect(img)
    if len(bboxes) == 0:
        raise HTTPException(400, "No face detected in image")

    # Take the largest face
    largest = max(bboxes, key=lambda b: b[2] * b[3])
    embedding = recognizer.extract(img, largest, landmarks[0] if len(landmarks) > 0 else None)
    if embedding is None:
        raise HTTPException(400, "Failed to extract face embedding")

    svc = FaceService(db)
    ident = await svc.create_identity(name, embedding.tolist(), source="image")
    return {"id": str(ident.id), "name": ident.name}


@router.delete("/faces/{face_id}")
async def delete_face(face_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    svc = FaceService(db)
    ok = await svc.delete_identity(face_id)
    if not ok:
        raise HTTPException(404, "Identity not found")
    return {"deleted": True}


@router.post("/faces/search", response_model=FaceSearchOut)
async def search_faces(image: UploadFile = File(...), db: AsyncSession = Depends(get_db)):
    import cv2, numpy as np
    from core.recognition import FaceRecognizer
    from core.detectors import SCRFDDetector

    img_bytes = await image.read()
    np_arr = np.frombuffer(img_bytes, np.uint8)
    img = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
    if img is None:
        raise HTTPException(400, "Invalid image")

    detector = SCRFDDetector(model_name="buffalo_s", input_size=640, device="cpu")
    recognizer = FaceRecognizer(device="cpu")
    bboxes, landmarks = detector.detect(img)
    if len(bboxes) == 0:
        raise HTTPException(400, "No face detected")

    largest = max(bboxes, key=lambda b: b[2] * b[3])
    embedding = recognizer.extract(img, largest, landmarks[0] if len(landmarks) > 0 else None)
    if embedding is None:
        raise HTTPException(400, "Failed to extract embedding")

    svc = FaceService(db)
    identity_id, name, similarity = await svc.search_by_embedding(embedding.tolist())
    return FaceSearchOut(identity_id=identity_id, name=name, similarity=similarity)
```

- [ ] **Step 3: events.py**

```python
# backend/app/routes/events.py
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from ..deps import get_db
from ..schemas.event import EventOut, EventListOut
from ..services.event_service import EventService

router = APIRouter(tags=["events"])


@router.get("/events", response_model=EventListOut)
async def list_events(
    page: int = 1, page_size: int = 20,
    type: str | None = Query(None, alias="event_type"),
    camera_id: str | None = None,
    acknowledged: bool | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
    db: AsyncSession = Depends(get_db),
):
    svc = EventService(db)
    items, total = await svc.list_events(page, page_size, type, camera_id, acknowledged, start, end)
    return EventListOut(items=[EventOut(**it) for it in items], total=total)


@router.get("/events/{event_id}", response_model=EventOut)
async def get_event(event_id: int, db: AsyncSession = Depends(get_db)):
    from sqlalchemy import select
    from ..models.event import Event, EventType
    from ..models.identity import Identity

    ev = await db.get(Event, event_id)
    if not ev:
        raise HTTPException(404, "Event not found")
    name = None
    if ev.identity_id:
        ident = await db.get(Identity, ev.identity_id)
        name = ident.name if ident else None
    return EventOut(
        id=ev.id, event_type=ev.event_type.value, camera_id=ev.camera_id,
        track_id=ev.track_id, identity_name=name,
        confidence=ev.confidence, payload=ev.payload,
        snapshot_path=ev.snapshot_path, acknowledged=ev.acknowledged,
        created_at=ev.created_at,
    )


@router.post("/events/{event_id}/acknowledge")
async def acknowledge_event(event_id: int, db: AsyncSession = Depends(get_db)):
    svc = EventService(db)
    ok = await svc.acknowledge_event(event_id)
    if not ok:
        raise HTTPException(404, "Event not found")
    return {"acknowledged": True}
```

- [ ] **Step 4: recognition.py**

```python
# backend/app/routes/recognition.py
from datetime import datetime
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from ..deps import get_db
from ..schemas.event import RecognitionLogOut, RecognitionLogListOut
from ..services.event_service import EventService

router = APIRouter(tags=["recognition"])


@router.get("/recognition-logs", response_model=RecognitionLogListOut)
async def list_recognition_logs(
    page: int = 1, page_size: int = 20,
    camera_id: str | None = None,
    identity_id: str | None = Query(None),
    start: datetime | None = None,
    end: datetime | None = None,
    db: AsyncSession = Depends(get_db),
):
    svc = EventService(db)
    items, total = await svc.list_recognition_logs(page, page_size, camera_id, identity_id, start, end)
    return RecognitionLogListOut(
        items=[RecognitionLogOut(**it) for it in items], total=total
    )
```

- [ ] **Step 5: system.py**

```python
# backend/app/routes/system.py
import psutil
from fastapi import APIRouter
from ..schemas.system import SystemStatusOut
from ..services.pipeline_manager import get_pipeline_manager

router = APIRouter(tags=["system"])


@router.get("/system/status", response_model=SystemStatusOut)
async def system_status():
    mgr = get_pipeline_manager()
    all_ids = mgr.list_cameras()
    active = [cid for cid in all_ids if mgr.get_status(cid) is not None]

    # Try to get GPU info
    gpu_name = None
    gpu_util = None
    gpu_mem = None
    try:
        import subprocess, re
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=name,utilization.gpu,memory.used,memory.total",
             "--format=csv,noheader,nounits"], timeout=5
        ).decode()
        parts = [x.strip() for x in out.split(",")]
        if len(parts) >= 4:
            gpu_name = parts[0]
            gpu_util = float(parts[1])
            mem_used = float(parts[2])
            mem_total = float(parts[3])
            gpu_mem = (mem_used / mem_total) * 100 if mem_total > 0 else 0
    except Exception:
        pass

    return SystemStatusOut(
        cpu_percent=psutil.cpu_percent(interval=0.5),
        memory_percent=psutil.virtual_memory().percent,
        gpu_name=gpu_name,
        gpu_utilization=gpu_util,
        gpu_memory_percent=gpu_mem,
        camera_count=len(all_ids),
        active_camera_count=len(active),
    )
```

- [ ] **Step 6: Commit**

```bash
git add backend/app/routes/
git commit -m "feat: add REST API routes (cameras, faces, events, recognition, system)"
```

---

## Phase 3: WebSocket 视频流

### Task 3.1: 写 WebSocket 端点 + 帧推送

**Files:** Create `backend/app/routes/ws.py`

- [ ] **Step 1: ws.py — WebSocket 视频流端点**

```python
# backend/app/routes/ws.py
import asyncio
import logging
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from ..services.pipeline_manager import get_pipeline_manager

logger = logging.getLogger(__name__)
router = APIRouter()


@router.websocket("/ws/cameras/{camera_id}")
async def camera_stream(websocket: WebSocket, camera_id: str):
    await websocket.accept()
    mgr = get_pipeline_manager()
    mgr.register_ws(camera_id, websocket)
    logger.info(f"WS client connected to {camera_id}")
    try:
        while True:
            # Keep connection alive; handle incoming messages (e.g. snapshot request)
            try:
                data = await asyncio.wait_for(websocket.receive_text(), timeout=30)
                # Future: parse client commands
                logger.debug(f"WS message from {camera_id}: {data[:100]}")
            except asyncio.TimeoutError:
                # Send ping to keep alive
                try:
                    await websocket.send_text('{"type":"ping"}')
                except Exception:
                    break
    except WebSocketDisconnect:
        logger.info(f"WS client disconnected from {camera_id}")
    except Exception:
        logger.exception(f"WS error for {camera_id}")
    finally:
        mgr.unregister_ws(camera_id, websocket)
```

- [ ] **Step 2: 修改 PipelineManager — 集成帧编码 + 广播到 WS**

PipelineManager 需要一个新的方法供 CameraPipeline 调用，在每帧处理完成后将编码后的帧推送到 WebSocket。需要在 `PipelineManager` 中新增：

```python
# Add to PipelineManager class:
async def push_frame(self, camera_id: str, frame: "np.ndarray", persons: list, frame_id: int) -> None:
    """
    Called by CameraPipeline after each frame is processed.
    Encodes frame to JPEG and broadcasts via WebSocket.
    """
    jpeg = self.encode_frame(frame, max_height=480)
    await self.broadcast_frame(camera_id, jpeg, persons, frame_id)
```

- [ ] **Step 3: 修改 CameraPipeline — 每帧回调 PipelineManager**

CameraPipeline 需要接收一个回调 `on_frame_ready`。在 `start_camera()` 中注入：

```python
# In PipelineManager.start_camera(), after creating CameraPipeline:
pipeline._on_frame_ready = lambda frame, persons, fid: asyncio.run(
    self.push_frame(camera_id, frame, persons, fid)
)
```

但由于 CameraPipeline 在独立线程中运行，而 `asyncio.run()` 不能在线程中使用。需要改用 `asyncio.run_coroutine_threadsafe`，需要一个运行中的 event loop。

更新方案：PipelineManager 启动时持有 event loop 引用：

```python
# PipelineManager.__init__ 添加:
import asyncio
self._loop: asyncio.AbstractEventLoop | None = None

def set_event_loop(self, loop: asyncio.AbstractEventLoop) -> None:
    self._loop = loop

async def push_frame(self, camera_id: str, frame, persons: list, frame_id: int) -> None:
    jpeg = self.encode_frame(frame, max_height=480)
    await self.broadcast_frame(camera_id, jpeg, persons, frame_id)

# In start_camera():
pipeline._on_frame_ready = lambda frame, persons, fid: (
    self._loop and self._loop.call_soon_threadsafe(
        lambda: asyncio.ensure_future(self.push_frame(camera_id, frame, persons, fid))
    )
)
```

并在 `backend/app/main.py` 的 lifespan startup 中设置：

```python
@asynccontextmanager
async def lifespan(app: FastAPI):
    import asyncio
    from .services.pipeline_manager import get_pipeline_manager
    mgr = get_pipeline_manager()
    mgr.set_event_loop(asyncio.get_running_loop())
    yield
    await mgr.shutdown()
```

- [ ] **Step 4: Commit**

```bash
git add backend/app/routes/ws.py backend/app/services/pipeline_manager.py backend/app/main.py
git commit -m "feat: add WebSocket video stream endpoint with thread-safe frame push"
```

---

## Phase 4: 前端

### Task 4.1: 脚手架 React + Vite 项目

**Files:** Create `package.json`, `vite.config.ts`, `tsconfig.json`, `index.html`, `src/main.tsx`, `src/App.tsx`

- [ ] **Step 1: package.json**

```json
{
  "name": "ai-monitor-frontend",
  "private": true,
  "version": "0.1.0",
  "type": "module",
  "scripts": {
    "dev": "vite",
    "build": "tsc -b && vite build",
    "preview": "vite preview"
  },
  "dependencies": {
    "react": "^18.3",
    "react-dom": "^18.3",
    "react-router-dom": "^6.28",
    "antd": "^5.22",
    "@ant-design/icons": "^5.5",
    "@tanstack/react-query": "^5.62",
    "axios": "^1.7"
  },
  "devDependencies": {
    "@types/react": "^18.3",
    "@types/react-dom": "^18.3",
    "@vitejs/plugin-react": "^4.3",
    "typescript": "~5.6",
    "vite": "^6.0"
  }
}
```

- [ ] **Step 2: vite.config.ts**

```typescript
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  server: {
    port: 3000,
    proxy: {
      '/api': 'http://localhost:8000',
      '/ws': { target: 'ws://localhost:8000', ws: true },
    },
  },
});
```

- [ ] **Step 3: index.html**

```html
<!DOCTYPE html>
<html lang="zh-CN">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>AI Monitor</title>
  </head>
  <body>
    <div id="root"></div>
    <script type="module" src="/src/main.tsx"></script>
  </body>
</html>
```

- [ ] **Step 4: main.tsx + App.tsx (占位)**

```tsx
// src/main.tsx
import React from 'react';
import ReactDOM from 'react-dom/client';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { BrowserRouter } from 'react-router-dom';
import App from './App';

const queryClient = new QueryClient();

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <App />
      </BrowserRouter>
    </QueryClientProvider>
  </React.StrictMode>
);
```

```tsx
// src/App.tsx
import { Routes, Route, Navigate } from 'react-router-dom';
import AppLayout from './components/AppLayout';
import MonitorPage from './pages/MonitorPage';
import FaceLibraryPage from './pages/FaceLibraryPage';
import EventLogPage from './pages/EventLogPage';
import SettingsPage from './pages/SettingsPage';

export default function App() {
  return (
    <Routes>
      <Route element={<AppLayout />}>
        <Route path="/" element={<Navigate to="/monitor" replace />} />
        <Route path="/monitor" element={<MonitorPage />} />
        <Route path="/faces" element={<FaceLibraryPage />} />
        <Route path="/events" element={<EventLogPage />} />
        <Route path="/settings" element={<SettingsPage />} />
      </Route>
    </Routes>
  );
}
```

- [ ] **Step 5: Commit**

```bash
git add frontend/
git commit -m "feat: scaffold React + Vite + Ant Design frontend"
```

---

### Task 4.2: 写 API 客户端 + WebSocket hook

**Files:** Create `src/api/client.ts`, `cameras.ts`, `faces.ts`, `events.ts`, `system.ts`, `src/hooks/useWebSocket.ts`

- [ ] **Step 1: client.ts — axios 实例**

```typescript
// src/api/client.ts
import axios from 'axios';

const client = axios.create({
  baseURL: '/api',
  timeout: 10000,
});

export default client;
```

- [ ] **Step 2: cameras.ts**

```typescript
// src/api/cameras.ts
import client from './client';

export interface CameraInfo {
  id: string;
  name: string;
  source: string;
  width: number;
  height: number;
  profile: string;
  enabled: boolean;
  status: string;
  fps: number | null;
  detections: number | null;
  uptime_seconds: number | null;
}

export const fetchCameras = () => client.get<{ items: CameraInfo[] }>('/cameras');
export const startCamera = (id: string) => client.post(`/cameras/${id}/start`);
export const stopCamera = (id: string) => client.post(`/cameras/${id}/stop`);
```

- [ ] **Step 3: faces.ts**

```typescript
// src/api/faces.ts
import client from './client';

export interface Identity {
  id: string;
  name: string;
  avatar_path: string | null;
  notes: string;
  embedding_count: number;
  created_at: string;
}

export const fetchFaces = (page: number, search: string) =>
  client.get<{ items: Identity[]; total: number }>('/faces', { params: { page, search } });
export const deleteFace = (id: string) => client.delete(`/faces/${id}`);
export const createFace = (formData: FormData) =>
  client.post('/faces', formData, { headers: { 'Content-Type': 'multipart/form-data' } });
```

- [ ] **Step 4: events.ts**

```typescript
// src/api/events.ts
import client from './client';

export interface EventItem {
  id: number;
  event_type: string;
  camera_id: string;
  track_id: number | null;
  identity_name: string | null;
  confidence: number;
  payload: Record<string, unknown>;
  snapshot_path: string | null;
  acknowledged: boolean;
  created_at: string;
}

export const fetchEvents = (params: Record<string, unknown>) =>
  client.get<{ items: EventItem[]; total: number }>('/events', { params });
export const acknowledgeEvent = (id: number) => client.post(`/events/${id}/acknowledge`);
```

- [ ] **Step 5: system.ts**

```typescript
// src/api/system.ts
import client from './client';

export interface SystemStatus {
  cpu_percent: number;
  memory_percent: number;
  gpu_name: string | null;
  gpu_utilization: number | null;
  gpu_memory_percent: number | null;
  camera_count: number;
  active_camera_count: number;
}

export const fetchSystemStatus = () => client.get<SystemStatus>('/system/status');
```

- [ ] **Step 6: useWebSocket.ts**

```typescript
// src/hooks/useWebSocket.ts
import { useEffect, useRef, useCallback } from 'react';

type MessageHandler = (data: any) => void;

export function useWebSocket(cameraId: string | null, onMessage: MessageHandler) {
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimer = useRef<ReturnType<typeof setTimeout>>();

  const connect = useCallback(() => {
    if (!cameraId) return;
    const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
    const ws = new WebSocket(`${protocol}//${location.host}/ws/cameras/${cameraId}`);
    wsRef.current = ws;

    ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        if (data.type === 'ping') return;
        onMessage(data);
      } catch { /* ignore malformed */ }
    };

    ws.onclose = () => {
      reconnectTimer.current = setTimeout(connect, 2000);
    };
  }, [cameraId, onMessage]);

  const disconnect = useCallback(() => {
    if (reconnectTimer.current) clearTimeout(reconnectTimer.current);
    wsRef.current?.close();
    wsRef.current = null;
  }, []);

  useEffect(() => {
    connect();
    return disconnect;
  }, [connect, disconnect]);

  return { disconnect };
}
```

- [ ] **Step 7: Commit**

```bash
git add frontend/src/api/ frontend/src/hooks/
git commit -m "feat: add API client layer and WebSocket hook"
```

---

### Task 4.3: 写核心组件（VideoPlayer, VideoGrid, AppLayout）

**Files:** Create `src/components/AppLayout.tsx`, `VideoGrid.tsx`, `VideoPlayer.tsx`, `AlertBanner.tsx`

- [ ] **Step 1: AppLayout.tsx — 侧边栏布局**

```tsx
// src/components/AppLayout.tsx
import { Outlet, useNavigate, useLocation } from 'react-router-dom';
import { Layout, Menu } from 'antd';
import {
  VideoCameraOutlined,
  UserOutlined,
  FileTextOutlined,
  SettingOutlined,
} from '@ant-design/icons';

const { Sider, Content } = Layout;

const menuItems = [
  { key: '/monitor', icon: <VideoCameraOutlined />, label: '实时监控' },
  { key: '/faces', icon: <UserOutlined />, label: '人脸库' },
  { key: '/events', icon: <FileTextOutlined />, label: '事件记录' },
  { key: '/settings', icon: <SettingOutlined />, label: '系统设置' },
];

export default function AppLayout() {
  const navigate = useNavigate();
  const location = useLocation();

  return (
    <Layout style={{ minHeight: '100vh' }}>
      <Sider theme="dark" width={200}>
        <div style={{ color: '#fff', textAlign: 'center', padding: 16, fontSize: 18, fontWeight: 'bold' }}>
          AI Monitor
        </div>
        <Menu
          theme="dark"
          mode="inline"
          selectedKeys={[location.pathname]}
          items={menuItems}
          onClick={({ key }) => navigate(key)}
        />
      </Sider>
      <Layout>
        <Content style={{ padding: 24, background: '#f5f5f5' }}>
          <Outlet />
        </Content>
      </Layout>
    </Layout>
  );
}
```

- [ ] **Step 2: VideoPlayer.tsx — 单路视频播放器（Canvas 渲染）**

```tsx
// src/components/VideoPlayer.tsx
import { useRef, useEffect, useCallback } from 'react';
import { Card } from 'antd';

interface Detection {
  track_id: number;
  bbox: number[];
  identity: string;
  confidence: number;
}

interface VideoPlayerProps {
  cameraId: string;
  title: string;
  onWebSocketMessage: (data: any) => void;
}

export default function VideoPlayer({ cameraId, title, onWebSocketMessage }: VideoPlayerProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const ctxRef = useRef<CanvasRenderingContext2D | null>(null);
  const imgRef = useRef<HTMLImageElement>(new Image());
  const detectionsRef = useRef<Detection[]>([]);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (canvas) {
      ctxRef.current = canvas.getContext('2d');
    }
    const img = imgRef.current;
    img.onload = () => {
      const ctx = ctxRef.current;
      const c = canvas;
      if (!ctx || !c) return;
      c.width = img.width;
      c.height = img.height;
      ctx.drawImage(img, 0, 0);
      // Draw detections overlay
      for (const d of detectionsRef.current) {
        const [x, y, w, h] = d.bbox;
        const isIdentified = d.identity !== 'Unknown';
        ctx.strokeStyle = isIdentified ? '#52c41a' : '#faad14';
        ctx.lineWidth = 2;
        ctx.strokeRect(x, y, w, h);
        ctx.fillStyle = isIdentified ? '#52c41a' : '#faad14';
        ctx.font = '14px sans-serif';
        const label = `${d.identity} ${(d.confidence * 100).toFixed(0)}%`;
        ctx.fillText(label, x, y - 4);
      }
    };
  }, []);

  const handleMessage = useCallback((data: any) => {
    if (data.type === 'frame') {
      imgRef.current.src = `data:image/jpeg;base64,${data.data}`;
    } else if (data.type === 'detections') {
      detectionsRef.current = data.persons || [];
    }
    onWebSocketMessage(data);
  }, [onWebSocketMessage]);

  // Expose handler to parent via a hack — parent uses a ref or callback prop
  (VideoPlayer as any).__handler = handleMessage;

  return (
    <Card title={title} size="small" style={{ height: '100%' }}>
      <canvas
        ref={canvasRef}
        style={{ width: '100%', background: '#000' }}
      />
    </Card>
  );
}
```

- [ ] **Step 3: VideoGrid.tsx — 多路视频网格**

```tsx
// src/components/VideoGrid.tsx
import { useState, useCallback, useRef, useEffect } from 'react';
import { Row, Col, Select } from 'antd';
import VideoPlayer from './VideoPlayer';
import { useWebSocket } from '../hooks/useWebSocket';
import { fetchCameras, CameraInfo } from '../api/cameras';

export default function VideoGrid() {
  const [cameras, setCameras] = useState<CameraInfo[]>([]);
  const playerRefs = useRef<Map<string, (data: any) => void>>(new Map());

  useEffect(() => {
    fetchCameras().then(res => setCameras(res.data.items));
    const interval = setInterval(() => {
      fetchCameras().then(res => setCameras(res.data.items));
    }, 5000);
    return () => clearInterval(interval);
  }, []);

  const runningCameras = cameras.filter(c => c.status === 'running');

  if (runningCameras.length === 0) {
    return <div style={{ textAlign: 'center', padding: 80, color: '#999' }}>暂无运行中的摄像头，请在系统设置中启动</div>;
  }

  return (
    <Row gutter={[12, 12]}>
      {runningCameras.map(cam => (
        <Col key={cam.id} span={runningCameras.length <= 1 ? 24 : runningCameras.length <= 4 ? 12 : 8}>
          <CameraStreamWrapper cameraId={cam.id} title={cam.name || cam.id} />
        </Col>
      ))}
    </Row>
  );
}

function CameraStreamWrapper({ cameraId, title }: { cameraId: string; title: string }) {
  const handleMessage = useCallback((data: any) => {
    // Handle events for AlertBanner, etc.
  }, []);

  useWebSocket(cameraId, handleMessage);

  // Note: this simplified version re-creates VideoPlayer; a production version
  // would keep the VideoPlayer mounted and feed frames through a shared store.
  // For the initial implementation, VideoPlayer is used inside VideoGridCell.
  return <VideoPlayer cameraId={cameraId} title={title} onWebSocketMessage={handleMessage} />;
}
```

- [ ] **Step 4: Commit**

```bash
git add frontend/src/components/
git commit -m "feat: add AppLayout, VideoPlayer, VideoGrid components"
```

---

### Task 4.4: 写四个页面

**Files:** Create all page files

由于篇幅限制，这里给出每个页面的核心代码结构。完整实现按此结构扩展。

- [ ] **Step 1: MonitorPage.tsx**

```tsx
// src/pages/MonitorPage.tsx
import VideoGrid from '../components/VideoGrid';
import AlertBanner from '../components/AlertBanner';

export default function MonitorPage() {
  return (
    <div>
      <AlertBanner />
      <VideoGrid />
    </div>
  );
}
```

- [ ] **Step 2: FaceLibraryPage.tsx** — 使用 Ant Design Table + Modal

```tsx
// src/pages/FaceLibraryPage.tsx
import { useState } from 'react';
import { Table, Button, Input, Space, Modal, message } from 'antd';
import { PlusOutlined, DeleteOutlined, SearchOutlined } from '@ant-design/icons';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { fetchFaces, deleteFace, Identity } from '../api/faces';
import FaceRegisterModal from '../components/FaceRegisterModal';

export default function FaceLibraryPage() {
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState('');
  const [registerOpen, setRegisterOpen] = useState(false);
  const queryClient = useQueryClient();

  const { data, isLoading } = useQuery({
    queryKey: ['faces', page, search],
    queryFn: () => fetchFaces(page, search),
  });

  const deleteMutation = useMutation({
    mutationFn: deleteFace,
    onSuccess: () => {
      message.success('已删除');
      queryClient.invalidateQueries({ queryKey: ['faces'] });
    },
  });

  const columns = [
    { title: '姓名', dataIndex: 'name', key: 'name' },
    { title: '特征数', dataIndex: 'embedding_count', key: 'embedding_count' },
    { title: '注册时间', dataIndex: 'created_at', key: 'created_at',
      render: (v: string) => new Date(v).toLocaleString() },
    { title: '操作', key: 'actions',
      render: (_: unknown, record: Identity) => (
        <Button
          danger
          icon={<DeleteOutlined />}
          size="small"
          onClick={() => {
            Modal.confirm({
              title: '确认删除',
              content: `确定删除 "${record.name}" 吗？`,
              onOk: () => deleteMutation.mutate(record.id),
            });
          }}
        />
      ),
    },
  ];

  return (
    <div>
      <Space style={{ marginBottom: 16 }}>
        <Input
          placeholder="搜索姓名"
          prefix={<SearchOutlined />}
          value={search}
          onChange={e => { setSearch(e.target.value); setPage(1); }}
          allowClear
        />
        <Button type="primary" icon={<PlusOutlined />} onClick={() => setRegisterOpen(true)}>
          注册新人脸
        </Button>
      </Space>
      <Table
        rowKey="id"
        columns={columns}
        dataSource={data?.data.items || []}
        loading={isLoading}
        pagination={{
          current: page,
          total: data?.data.total || 0,
          onChange: setPage,
        }}
      />
      <FaceRegisterModal open={registerOpen} onClose={() => setRegisterOpen(false)} />
    </div>
  );
}
```

- [ ] **Step 3: EventLogPage.tsx** — 表格 + 筛选

```tsx
// src/pages/EventLogPage.tsx
import { useState } from 'react';
import { Table, Tag, Select, DatePicker, Button, Space, message } from 'antd';
import { CheckCircleOutlined } from '@ant-design/icons';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { fetchEvents, acknowledgeEvent, EventItem } from '../api/events';
import dayjs from 'dayjs';

const eventColors: Record<string, string> = {
  fall_detected: 'red',
  fall_potential: 'orange',
  recognition: 'blue',
  loitering: 'purple',
};

export default function EventLogPage() {
  const [page, setPage] = useState(1);
  const [typeFilter, setTypeFilter] = useState<string | undefined>();
  const [ackFilter, setAckFilter] = useState<boolean | undefined>(false);
  const queryClient = useQueryClient();

  const { data, isLoading } = useQuery({
    queryKey: ['events', page, typeFilter, ackFilter],
    queryFn: () => fetchEvents({ page, event_type: typeFilter, acknowledged: ackFilter }),
  });

  const ackMutation = useMutation({
    mutationFn: acknowledgeEvent,
    onSuccess: () => {
      message.success('已确认');
      queryClient.invalidateQueries({ queryKey: ['events'] });
    },
  });

  const columns = [
    { title: '时间', dataIndex: 'created_at', key: 'created_at',
      render: (v: string) => dayjs(v).format('MM-DD HH:mm:ss') },
    { title: '类型', dataIndex: 'event_type', key: 'event_type',
      render: (v: string) => <Tag color={eventColors[v] || 'default'}>{v}</Tag> },
    { title: '摄像头', dataIndex: 'camera_id', key: 'camera_id' },
    { title: '人员', dataIndex: 'identity_name', key: 'identity_name' },
    { title: '置信度', dataIndex: 'confidence', key: 'confidence',
      render: (v: number) => v > 0 ? `${(v * 100).toFixed(0)}%` : '-' },
    { title: '状态', dataIndex: 'acknowledged', key: 'acknowledged',
      render: (v: boolean) => v ? <Tag color="green">已确认</Tag> : <Tag color="red">未确认</Tag> },
    { title: '操作', key: 'actions',
      render: (_: unknown, record: EventItem) =>
        !record.acknowledged && (
          <Button size="small" icon={<CheckCircleOutlined />}
            onClick={() => ackMutation.mutate(record.id)}>确认</Button>
        ),
    },
  ];

  return (
    <div>
      <Space style={{ marginBottom: 16 }}>
        <Select placeholder="事件类型" allowClear style={{ width: 150 }}
          value={typeFilter} onChange={setTypeFilter}
          options={[
            { value: 'fall_detected', label: '摔倒检测' },
            { value: 'recognition', label: '人脸识别' },
            { value: 'loitering', label: '徘徊' },
          ]}
        />
        <Select placeholder="确认状态" style={{ width: 120 }}
          value={ackFilter} onChange={setAckFilter}
          options={[
            { value: false, label: '未确认' },
            { value: true, label: '已确认' },
          ]}
        />
      </Space>
      <Table
        rowKey="id"
        columns={columns}
        dataSource={data?.data.items || []}
        loading={isLoading}
        pagination={{ current: page, total: data?.data.total || 0, onChange: setPage }}
      />
    </div>
  );
}
```

- [ ] **Step 4: SettingsPage.tsx** — 摄像头管理 + 系统状态

```tsx
// src/pages/SettingsPage.tsx
import { Card, Row, Col, Statistic, Button } from 'antd';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { fetchSystemStatus } from '../api/system';
import { fetchCameras, startCamera, stopCamera, CameraInfo } from '../api/cameras';

export default function SettingsPage() {
  const queryClient = useQueryClient();
  const { data: status } = useQuery({
    queryKey: ['systemStatus'],
    queryFn: () => fetchSystemStatus().then(r => r.data),
    refetchInterval: 5000,
  });

  const { data: cameras } = useQuery({
    queryKey: ['cameras'],
    queryFn: () => fetchCameras().then(r => r.data.items),
  });

  const startMutation = useMutation({
    mutationFn: startCamera,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['cameras'] }),
  });
  const stopMutation = useMutation({
    mutationFn: stopCamera,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['cameras'] }),
  });

  return (
    <div>
      <Row gutter={16} style={{ marginBottom: 24 }}>
        <Col span={6}><Card><Statistic title="CPU" value={status?.cpu_percent ?? 0} suffix="%" precision={1} /></Card></Col>
        <Col span={6}><Card><Statistic title="RAM" value={status?.memory_percent ?? 0} suffix="%" precision={1} /></Card></Col>
        <Col span={6}><Card><Statistic title="GPU" value={status?.gpu_utilization ?? '-'} suffix={status?.gpu_utilization != null ? '%' : ''} /></Card></Col>
        <Col span={6}><Card><Statistic title="活跃摄像头" value={`${status?.active_camera_count ?? 0}/${status?.camera_count ?? 0}`} /></Card></Col>
      </Row>

      <Card title="摄像头管理">
        {(cameras || []).map((cam: CameraInfo) => (
          <Row key={cam.id} style={{ marginBottom: 12, alignItems: 'center' }}>
            <Col span={8}>{cam.name || cam.id} ({cam.source})</Col>
            <Col span={4}>{cam.width}x{cam.height}</Col>
            <Col span={4}><span style={{ color: cam.status === 'running' ? '#52c41a' : '#999' }}>{cam.status}</span></Col>
            <Col span={8}>
              {cam.status === 'running' ? (
                <Button danger onClick={() => stopMutation.mutate(cam.id)}>停止</Button>
              ) : (
                <Button type="primary" onClick={() => startMutation.mutate(cam.id)}>启动</Button>
              )}
            </Col>
          </Row>
        ))}
      </Card>
    </div>
  );
}
```

- [ ] **Step 5: Commit**

```bash
git add frontend/src/pages/
git commit -m "feat: add all four pages (Monitor, FaceLibrary, EventLog, Settings)"
```

---

## Phase 5: 迁移 + 清理

### Task 5.1: Pickle → PostgreSQL 迁移脚本

**Files:** Create `backend/scripts/migrate_faces.py`

```python
# backend/scripts/migrate_faces.py
"""一次性脚本: 将 Pickle 格式 FaceDB 迁移到 PostgreSQL + pgvector。"""
import asyncio
import os
import sys
import pickle

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from app.config import get_settings
from app.models.identity import Identity, IdentityEmbedding

settings = get_settings()


async def migrate(pickle_path: str):
    engine = create_async_engine(settings.database_url)
    maker = async_sessionmaker(engine)

    # Load pickle
    with open(pickle_path, "rb") as f:
        content = f.read()
    # Handle HMAC if present
    if b"\n" in content:
        _, payload = content.split(b"\n", 1)
    else:
        payload = content
    records = pickle.loads(payload)

    async with maker() as session:
        count = 0
        for rec in records:
            name = rec["name"]
            emb = rec["embedding"]
            emb_list = emb.ravel().astype(float).tolist()

            ident = Identity(name=name)
            session.add(ident)
            await session.flush()
            emb_row = IdentityEmbedding(identity_id=ident.id, embedding=emb_list)
            session.add(emb_row)
            count += 1
            print(f"  Migrated: {name}")

        await session.commit()
        print(f"\nDone. {count} records migrated to PostgreSQL.")

    await engine.dispose()


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("pickle_path", default="face_db/identities.pkl")
    args = parser.parse_args()
    asyncio.run(migrate(args.pickle_path))
```

- [ ] **Step 1: Commit**

```bash
git add backend/scripts/
git commit -m "feat: add Pickle to PostgreSQL migration script"
```

---

### Task 5.2: 30 天自动清理任务

**Files:** Modify `backend/app/main.py`

在 lifespan startup 中注册 APScheduler：

```python
# Add to lifespan startup:
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

scheduler = AsyncIOScheduler()
scheduler.add_job(
    cleanup_old_events,
    CronTrigger(hour=3, minute=0),  # 每天凌晨 3 点
    kwargs={"retention_days": settings.event_retention_days},
)
scheduler.start()
app.state.scheduler = scheduler

async def cleanup_old_events(retention_days: int = 30):
    """清理过期事件和识别记录。"""
    from .deps import AsyncSessionLocal
    from .services.event_service import EventService
    async with AsyncSessionLocal() as db:
        svc = EventService(db)
        deleted = await svc.cleanup_old_events(retention_days)
        if deleted > 0:
            logging.getLogger(__name__).info(f"Cleaned up {deleted} old events")
```

并在 shutdown 中关闭：

```python
# Add to lifespan shutdown:
scheduler = getattr(app.state, "scheduler", None)
if scheduler:
    scheduler.shutdown(wait=False)
```

- [ ] **Step 1: Commit**

```bash
git add backend/app/main.py
git commit -m "feat: add 30-day auto-cleanup via APScheduler"
```

---

### Task 5.3: 集成验证

- [ ] **Step 1: 启动 PostgreSQL 并创建数据库**

```powershell
createdb ai_monitor
psql -d ai_monitor -c "CREATE EXTENSION IF NOT EXISTS vector;"
```

- [ ] **Step 2: 运行 Alembic 迁移**

```powershell
cd backend
alembic upgrade head
```

- [ ] **Step 3: 启动后端**

```powershell
cd backend
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

- [ ] **Step 4: 验证 API**

```powershell
curl http://localhost:8000/api/health
# → {"status":"ok"}

curl http://localhost:8000/api/system/status
# → {"cpu_percent":..., ...}
```

- [ ] **Step 5: 启动前端**

```powershell
cd frontend
npm install
npm run dev
```

- [ ] **Step 6: 浏览器打开 http://localhost:3000，确认四个页面正常加载**

---

## 实施检查清单

| Phase | 完成 |
|-------|------|
| Phase 1: 后端骨架 | ☐ |
| Phase 2: 服务层 + 路由 | ☐ |
| Phase 3: WebSocket 视频流 | ☐ |
| Phase 4: 前端 | ☐ |
| Phase 5: 迁移 + 清理 | ☐ |
