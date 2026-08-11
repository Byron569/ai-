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
