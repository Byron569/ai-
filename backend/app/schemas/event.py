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
