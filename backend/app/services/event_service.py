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
