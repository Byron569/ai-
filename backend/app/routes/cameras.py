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
async def start_camera_endpoint(camera_id: str, db: AsyncSession = Depends(get_db)):
    svc = CameraService(db)
    cam = await svc.update_camera(camera_id, {"enabled": True})
    if not cam:
        raise HTTPException(404, "Camera not found")
    return {"started": True, "status": "enabled"}


@router.post("/cameras/{camera_id}/stop")
async def stop_camera_endpoint(camera_id: str, db: AsyncSession = Depends(get_db)):
    svc = CameraService(db)
    cam = await svc.update_camera(camera_id, {"enabled": False})
    if not cam:
        raise HTTPException(404, "Camera not found")
    return {"stopped": True, "status": "disabled"}
