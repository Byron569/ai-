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
            try:
                data = await asyncio.wait_for(websocket.receive_text(), timeout=30)
                logger.debug(f"WS message from {camera_id}: {data[:100]}")
            except asyncio.TimeoutError:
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
