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
    from ..models.event import Event as EventModel
    from ..models.identity import Identity

    ev = await db.get(EventModel, event_id)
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
