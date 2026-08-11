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
    status: str = "stopped"
    fps: float | None = None
    detections: int | None = None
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
