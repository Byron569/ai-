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
