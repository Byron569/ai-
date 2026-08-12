# backend/app/services/face_service.py
import uuid
from sqlalchemy import select, func, delete
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ..models.identity import Identity, IdentityEmbedding


class FaceService:

    def __init__(self, db: AsyncSession):
        self.db = db

    async def list_identities(self, page: int = 1, page_size: int = 20, search: str = "") -> tuple[list[Identity], int]:
        q = select(Identity).options(selectinload(Identity.embeddings))
        if search:
            q = q.where(Identity.name.ilike(f"%{search}%"))
        count_q = select(func.count(Identity.id))
        if search:
            count_q = count_q.where(Identity.name.ilike(f"%{search}%"))
        total = (await self.db.execute(count_q)).scalar() or 0
        q = q.order_by(Identity.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
        result = await self.db.execute(q)
        return list(result.scalars().unique().all()), total

    async def get_identity(self, identity_id: uuid.UUID) -> Identity | None:
        q = select(Identity).options(selectinload(Identity.embeddings)).where(Identity.id == identity_id)
        return (await self.db.execute(q)).scalar_one_or_none()

    async def create_identity(self, name: str, embedding: list[float], quality_score: float = 0, source: str = "camera") -> Identity:
        ident = Identity(name=name)
        self.db.add(ident)
        await self.db.flush()
        emb = IdentityEmbedding(
            identity_id=ident.id,
            embedding=embedding,
            quality_score=quality_score,
            source=source,
        )
        self.db.add(emb)
        await self.db.commit()
        return ident

    async def update_identity(self, identity_id: uuid.UUID, data: dict) -> Identity | None:
        ident = await self.db.get(Identity, identity_id)
        if ident is None:
            return None
        for k, v in data.items():
            if v is not None and hasattr(ident, k):
                setattr(ident, k, v)
        await self.db.commit()
        await self.db.refresh(ident)
        return ident

    async def add_embedding(self, identity_id: uuid.UUID, embedding: list[float], source: str = "image") -> bool:
        ident = await self.db.get(Identity, identity_id)
        if ident is None:
            return False
        emb = IdentityEmbedding(
            identity_id=identity_id,
            embedding=embedding,
            source=source,
        )
        self.db.add(emb)
        await self.db.commit()
        return True

    async def delete_identity(self, identity_id: uuid.UUID) -> bool:
        q = delete(Identity).where(Identity.id == identity_id)
        result = await self.db.execute(q)
        await self.db.commit()
        return result.rowcount > 0

    async def search_by_embedding(self, query_embedding: list[float], threshold: float = 0.4) -> tuple[uuid.UUID | None, str | None, float]:
        """余弦距离检索。返回 (identity_id, name, similarity)。"""
        # Fetch all embeddings and compute cosine similarity manually
        q = (
            select(IdentityEmbedding.identity_id, Identity.name, IdentityEmbedding.embedding)
            .join(Identity, Identity.id == IdentityEmbedding.identity_id)
        )
        rows = (await self.db.execute(q)).all()
        if not rows:
            return None, None, 0.0

        import numpy as np
        q_vec = np.array(query_embedding)
        best_id, best_name, best_sim = None, None, 0.0
        for ident_id, name, emb in rows:
            emb_vec = np.array(emb)
            dot = float(np.dot(q_vec, emb_vec))
            norm = float(np.linalg.norm(q_vec) * np.linalg.norm(emb_vec))
            sim = dot / norm if norm > 0 else 0.0
            if sim > best_sim:
                best_sim = sim
                best_id = ident_id
                best_name = name
        if best_sim >= threshold and best_id is not None:
            return best_id, best_name, best_sim
        return None, None, 0.0
