# 前后端拆分架构设计

> 日期: 2026-08-11 | 状态: 设计确认完毕，等待用户审核

## 1. 背景与目标

当前 ai-monitor v1.1.0 是纯 Python 单机应用，使用 OpenCV 的 `cv2.imshow()` 作为显示界面。需将其拆分为传统前后端架构：

- 后端 FastAPI 直接 `import` 复用现有 `core/` + `plugins/` 推理代码
- 人脸底库从 Pickle 迁移到 PostgreSQL + pgvector
- 前端 React 通过 WebSocket 接收视频流和事件推送
- 单机部署（一台服务器同时运行前后端 + 推理）

## 2. 技术选型

| 层 | 技术 | 原因 |
|----|------|------|
| 后端 | Python FastAPI | 原生 async，直接复用全部推理代码 |
| 数据库 | PostgreSQL + pgvector | 向量检索替代 Pickle 线性扫描 |
| ORM | SQLAlchemy 2.0 + asyncpg | 异步驱动 |
| 迁移 | Alembic | 版本化数据库变更 |
| 前端 | React 18 + Vite | Dashboard 类应用首选 |
| UI 组件 | Ant Design 5 | 管理后台生态成熟，Table/Form/Modal 开箱即用 |
| 视频流 | WebSocket → JPEG → Canvas | 低延迟，实现简单 |
| 状态管理 | React Query (TanStack) | 服务端状态缓存 |

## 3. 整体架构

```
┌──────────────────────────────────────────────────────────┐
│  浏览器 (React)                                           │
│  ├── 实时监控页 (多路视频 + 告警弹窗)                      │
│  ├── 人脸库管理 (注册/删除/搜索)                          │
│  ├── 事件记录 (识别记录/摔倒告警/行为日志)                 │
│  └── 系统设置 (摄像头/模型/参数)                          │
└──────────┬──────────────┬────────────────────────────────┘
           │ HTTP REST     │ WebSocket (JPEG帧推送 + 事件推送)
           ▼               ▼
┌──────────────────────────────────────────────────────────┐
│  FastAPI 后端 (单进程)                                    │
│                                                          │
│  ┌─────────────────┐  ┌──────────────────────────────┐   │
│  │ REST API 层      │  │ WebSocket 管理层              │   │
│  └────────┬────────┘  └──────────────┬───────────────┘   │
│           │                          │                    │
│  ┌────────▼──────────────────────────▼───────────────┐   │
│  │           Pipeline Manager                        │   │
│  │  管理 CameraPipeline 生命周期，每个摄像头一个线程   │   │
│  │  ┌──────────┐  ┌──────────┐  ┌──────────┐         │   │
│  │  │ Cam-0 线  │  │ Cam-1 线  │  │ Cam-N 线  │         │   │
│  │  │ 程       │  │ 程       │  │ 程       │         │   │
│  │  │ SCRFD    │  │ SCRFD    │  │ SCRFD    │         │   │
│  │  │ Tracker  │  │ Tracker  │  │ Tracker  │         │   │
│  │  │ Recog    │  │ Recog    │  │ Recog    │         │   │
│  │  └────┬─────┘  └────┬─────┘  └────┬─────┘         │   │
│  │       │ 事件 → DB   │             │                │   │
│  │       │ 帧 → WS     │             │                │   │
│  └───────┼─────────────┼─────────────┼────────────────┘   │
│          │             │             │                    │
│  ┌───────▼─────────────▼─────────────▼────────────────┐   │
│  │              PostgreSQL + pgvector                  │   │
│  └────────────────────────────────────────────────────┘   │
└──────────────────────────────────────────────────────────┘
```

## 4. 目录结构

重构后在项目根目录下新增 `backend/` 和 `frontend/`，现有 `core/`、`plugins/`、`models/`、`configs/` 原地不动：

```
ai-monitor-1.1.0/
├── core/                    # 不改动 — 推理引擎
├── plugins/                 # 不改动 — 视觉任务插件
├── models/                  # 不改动 — ONNX 模型
├── configs/                 # 不改动 — YAML 配置
├── utils/                   # 不改动 — 工具库
├── tests/                   # 不改动 — 测试
│
├── backend/                 # ★ 新增
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py                  # FastAPI 入口 + 生命周期
│   │   ├── config.py                # 后端配置 (DB URL, 端口等)
│   │   ├── deps.py                  # 依赖注入 (get_db, get_pipeline_mgr)
│   │   │
│   │   ├── routes/                  # API 路由
│   │   │   ├── cameras.py
│   │   │   ├── events.py
│   │   │   ├── faces.py
│   │   │   ├── recognition.py
│   │   │   ├── system.py
│   │   │   └── ws.py                # WebSocket 端点
│   │   │
│   │   ├── models/                  # SQLAlchemy ORM
│   │   │   ├── identity.py
│   │   │   ├── event.py
│   │   │   └── camera.py
│   │   │
│   │   ├── schemas/                 # Pydantic
│   │   │   ├── face.py
│   │   │   ├── event.py
│   │   │   └── camera.py
│   │   │
│   │   ├── services/                # 业务逻辑
│   │   │   ├── face_service.py
│   │   │   ├── event_service.py
│   │   │   ├── camera_service.py
│   │   │   └── pipeline_manager.py  # ★ Pipeline 生命周期管理
│   │   │
│   │   └── middleware/
│   │       └── event_bridge.py      # EventSystem → DB 异步桥接
│   │
│   ├── migrations/                  # Alembic
│   ├── pyproject.toml
│   └── requirements.txt
│
├── frontend/                # ★ 新增
│   ├── src/
│   │   ├── App.tsx
│   │   ├── main.tsx
│   │   ├── api/                     # Axios 封装 + WebSocket hooks
│   │   ├── pages/
│   │   │   ├── MonitorPage.tsx
│   │   │   ├── FaceLibraryPage.tsx
│   │   │   ├── EventLogPage.tsx
│   │   │   └── SettingsPage.tsx
│   │   ├── components/
│   │   │   ├── VideoGrid.tsx
│   │   │   ├── VideoPlayer.tsx
│   │   │   ├── AlertBanner.tsx
│   │   │   ├── EventTimeline.tsx
│   │   │   ├── FaceRegister.tsx
│   │   │   └── SystemStats.tsx
│   │   └── hooks/
│   │       ├── useWebSocket.ts
│   │       └── useCameraStream.ts
│   ├── package.json
│   ├── vite.config.ts
│   └── index.html
│
├── database/                # 保留 (过渡期兼容, 后续废弃)
├── registry/                # 保留
├── register_face.py         # 保留
└── main.py                  # 保留 (纯推理模式仍可用)
```

**核心原则: `core/` 和 `plugins/` 零改动，后端作为新的消费者 `import` 使用。**

## 5. REST API 设计

### 5.1 摄像头管理 `/api/cameras`

| 方法 | 路径 | 说明 |
|------|------|------|
| `GET` | `/api/cameras` | 列出所有摄像头及运行状态 |
| `GET` | `/api/cameras/{id}` | 单个摄像头详情 |
| `POST` | `/api/cameras/{id}/start` | 启动 Pipeline |
| `POST` | `/api/cameras/{id}/stop` | 停止 Pipeline |
| `PUT` | `/api/cameras/{id}` | 修改配置 |

### 5.2 人脸库 `/api/faces`

| 方法 | 路径 | 说明 |
|------|------|------|
| `GET` | `/api/faces` | 人脸列表 (分页+搜索) |
| `POST` | `/api/faces` | 注册新人脸 (上传图片) |
| `GET` | `/api/faces/{id}` | 单个人脸详情 |
| `DELETE` | `/api/faces/{id}` | 删除 |
| `POST` | `/api/faces/search` | 以图搜人 |

### 5.3 识别记录 `/api/recognition-logs`

| 方法 | 路径 | 说明 |
|------|------|------|
| `GET` | `/api/recognition-logs` | 分页查询，支持 `?camera_id=&identity_id=&start=&end=` |

### 5.4 事件/告警 `/api/events`

| 方法 | 路径 | 说明 |
|------|------|------|
| `GET` | `/api/events` | 事件列表 (分页+筛选) |
| `GET` | `/api/events/{id}` | 事件详情 |
| `POST` | `/api/events/{id}/acknowledge` | 确认告警 |

事件类型枚举: `recognition` | `fall_detected` | `fall_potential` | `fall_recovered` | `intrusion` | `loitering`

### 5.5 系统状态 `/api/system`

| 方法 | 路径 | 说明 |
|------|------|------|
| `GET` | `/api/system/status` | GPU/CPU/内存/各摄像头FPS |
| `GET` | `/api/system/config` | 当前完整配置 |
| `PUT` | `/api/system/config` | 运行时热更新 |

### 5.6 WebSocket `/ws/cameras/{camera_id}`

双向通道:

**服务端 → 客户端:**
```json
{ "type": "frame", "data": "<base64 JPEG>", "timestamp": 1712345678.123, "frame_id": 12345 }
{ "type": "detections", "frame_id": 12345, "persons": [...] }
{ "type": "event", "event_type": "fall_detected", "track_id": 5, "confidence": 0.87 }
```

**客户端 → 服务端 (预留):**
```json
{ "type": "snapshot" }
```

## 6. 数据库 Schema (PostgreSQL + pgvector)

### 6.1 `identities` — 人脸底库
```sql
CREATE TABLE identities (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name          VARCHAR(128) NOT NULL,
    avatar_path   VARCHAR(512),
    notes         TEXT DEFAULT '',
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

### 6.2 `identity_embeddings` — 人脸向量
```sql
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE identity_embeddings (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    identity_id   UUID NOT NULL REFERENCES identities(id) ON DELETE CASCADE,
    embedding     vector(512) NOT NULL,
    quality_score REAL DEFAULT 0,
    source        VARCHAR(32) DEFAULT 'camera',
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_embeddings_ivf ON identity_embeddings
  USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);
```

检索方式:
```sql
SELECT i.name, e.embedding <=> $query_vec AS distance
FROM identity_embeddings e
JOIN identities i ON i.id = e.identity_id
ORDER BY e.embedding <=> $query_vec
LIMIT 1;
```

### 6.3 `recognition_logs` — 识别记录
```sql
CREATE TABLE recognition_logs (
    id            BIGSERIAL PRIMARY KEY,
    camera_id     VARCHAR(64) NOT NULL,
    identity_id   UUID REFERENCES identities(id) ON DELETE SET NULL,
    track_id      INTEGER NOT NULL,
    similarity    REAL NOT NULL,
    latency_ms    REAL,
    snapshot_path VARCHAR(512),
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_recog_logs_ts ON recognition_logs (created_at DESC);
```

### 6.4 `events` — 事件/告警
```sql
CREATE TYPE event_type AS ENUM (
    'recognition', 'fall_detected', 'fall_potential',
    'fall_recovered', 'intrusion', 'loitering'
);

CREATE TABLE events (
    id            BIGSERIAL PRIMARY KEY,
    event_type    event_type NOT NULL,
    camera_id     VARCHAR(64) NOT NULL,
    track_id      INTEGER,
    identity_id   UUID REFERENCES identities(id) ON DELETE SET NULL,
    confidence    REAL DEFAULT 0,
    payload       JSONB DEFAULT '{}',
    snapshot_path VARCHAR(512),
    acknowledged  BOOLEAN NOT NULL DEFAULT false,
    acknowledged_at TIMESTAMPTZ,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_events_ts ON events (created_at DESC);
CREATE INDEX idx_events_type ON events (event_type, created_at DESC);
```

### 6.5 `cameras` — 摄像头配置
```sql
CREATE TABLE cameras (
    id            VARCHAR(64) PRIMARY KEY,
    name          VARCHAR(128) NOT NULL DEFAULT '',
    source        VARCHAR(256) NOT NULL,
    width         INTEGER NOT NULL DEFAULT 640,
    height        INTEGER NOT NULL DEFAULT 480,
    profile       VARCHAR(32) NOT NULL DEFAULT 'desktop',
    enabled       BOOLEAN NOT NULL DEFAULT true,
    config_extra  JSONB DEFAULT '{}',
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

### 6.6 ER 关系

```
identities ──1:N── identity_embeddings
identities ──1:N── recognition_logs
identities ──1:N── events (可选)
cameras    ──1:N── recognition_logs
cameras    ──1:N── events
```

## 7. 前端页面设计

### 7.1 布局

```
┌───────────┬─────────────────────────────────────────────┐
│ Sidebar   │                                             │
│ 📷 实时监控 │              主内容区                       │
│ 👤 人脸库   │                                             │
│ 📋 事件记录 │                                             │
│ ⚙️ 系统设置 │                                             │
└───────────┴─────────────────────────────────────────────┘
```

### 7.2 各页面功能

**实时监控页 (首页)**
- 多路视频网格 (1/2/4/6/9 宫格可切换)
- Canvas 渲染 JPEG 帧 + 叠加检测框/人名/骨架线
- 顶部告警横幅 (摔倒等紧急事件闪烁)
- 右侧事件 feed (最近 N 条实时滚动)

**人脸库管理**
- 卡片列表 (头像、姓名、embedding数量、注册时间)
- 搜索/筛选
- 注册: 上传图片 → 后端 ArcFace 提取 → 保存
- 删除确认

**事件记录**
- 表格 + 时间线视图切换
- 筛选: 类型、摄像头、时间、已确认
- 展开详情 (抓拍图、相似度、bbox位置)
- 批量确认

**系统设置**
- 摄像头: 添加/编辑/启用禁用
- 推理参数: 检测间隔、识别阈值、冷却时间
- Profile 切换 (edge_minimal / balanced / desktop)
- 系统状态卡片: GPU利用率、FPS仪表盘

### 7.3 视频流 Canvas 渲染管线

后端发送前缩放到 480p (max_height=480)，单帧 JPEG ~20KB，30fps 带宽 ~600KB/s。

```
WebSocket frame → decode JPEG → Canvas drawImage
WebSocket detections → Canvas 叠加层:
  · 人脸框 (绿=已识别, 黄=未识别)
  · 名字标签 + 置信度
  · 姿态骨架线 (摔倒检测)
  · 行为标注 (MOVING/STATIONARY)
requestAnimationFrame 循环驱动
```

## 8. 数据流设计 (Pipeline → DB → WS)

```
Camera → MotionGate → FrameScheduler → SCRFD → Tracker → PersonManager
    ↓                                       ↓
    ├─ RecognitionWorker → FaceDB.search()  ├─ FallDetectionWorker → evaluate_fall()
    │       ↓                               │       ↓
    │  identify() + cache_embedding()       │  last_results 缓存
    │       ↓                               │       ↓
    │  ┌────┴────────────┐                  │  FallDetectionTask.run() → VisionEvents
    │  │ EventBridge     │ ←────────────────┘
    │  │ (异步 DB 写入)   │
    │  └────┬────────────┘
    │       │
    │  ┌────▼────────────┐
    │  │ WebSocket 广播   │
    │  │ (帧 + 检测结果    │
    │  │  + 实时事件)     │
    │  └─────────────────┘
    │       ↓
    │  前端 Canvas 渲染
```

关键组件:

**EventBridge** (`backend/app/middleware/event_bridge.py`):
- 监听 Pipeline 产出的 VisionEvent
- 异步写入 PostgreSQL (events 表 + recognition_logs 表)
- 同时广播到 WebSocket (仅事件，不阻塞 DB 写入)

**PipelineManager** (`backend/app/services/pipeline_manager.py`):
- 替代 main.py 的组装逻辑
- `start_camera(id, config)` → 创建 CameraPipeline 线程
- `stop_camera(id)` → 优雅停止
- `get_status(id)` → 返回 FPS/检测数/uptime
- 持有全局 WebSocket 连接池，负责帧+事件推送

## 9. 实现策略

### 9.1 分阶段实施

| 阶段 | 内容 | 交付物 |
|------|------|--------|
| Phase 1 | 后端骨架: FastAPI + DB + Alembic 迁移 | API 可访问, DB 建表 |
| Phase 2 | PipelineManager: 集成现有 core/ 推理 | 摄像头启动/停止可用 |
| Phase 3 | WebSocket 视频流 + 事件推送 | 前端可接收实时画面 |
| Phase 4 | 前端页面: 监控页 + 人脸库 + 事件记录 | 完整可用的 Web UI |
| Phase 5 | 人脸注册迁移: Pickle → PostgreSQL | 旧数据导入, CLI 可选 |

### 9.2 `core/` 零改动原则

- `Pipeline.run()` 内部的 `cv2.imshow()` 调用需要跳过 → 通过 `no_render=True` 参数控制
- `Renderer` 类改为可选的 JPEG 编码输出 → 在 `PipelineManager` 层做 post-processing
- PersonManager / FaceDatabase / EventSystem 接口不变，EventBridge 在外部监听

### 9.3 向后兼容

- `main.py` 保持不变，纯推理模式仍可直接运行
- `register_face.py` CLI 工具保留可用
- Pickle 格式 FaceDB 保留，提供一次性导入脚本迁移到 PostgreSQL

## 10. 已确认决策

- UI 组件库: **Ant Design 5**
- 视频帧发送策略: **后端缩放到 480p (max_height=480) 后发送**，JPEG ~20KB/frame
- 历史数据清理: **30 天自动清理** recognition_logs 和 events（通过 APScheduler 定时任务，每天凌晨执行）
