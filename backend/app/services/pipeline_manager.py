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
        self._loop: asyncio.AbstractEventLoop | None = None

    def set_event_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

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
        """启动一个摄像头 Pipeline 线程。config 来自 cameras 表 + YAML profile。"""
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
            render=False,
            database=database,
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
        pipeline._running = False
        pipeline.join(timeout=5)
        logger.info(f"Camera {camera_id} stopped")
        return True

    def get_status(self, camera_id: str) -> dict | None:
        pipeline = self._pipelines.get(camera_id)
        if pipeline is None:
            return None
        alive = pipeline.is_alive() if hasattr(pipeline, "is_alive") else True
        return {
            "status": "running" if alive else "stopped",
            "fps": None,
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

    # ── Thread-safe frame push ───────────────────────────────

    async def push_frame(self, camera_id: str, frame, persons: list, frame_id: int) -> None:
        """Called by CameraPipeline after each frame is processed via thread-safe callback."""
        jpeg = self.encode_frame(frame, max_height=480)
        await self.broadcast_frame(camera_id, jpeg, persons, frame_id)
