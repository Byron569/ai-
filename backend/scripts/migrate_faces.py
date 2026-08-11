"""一次性脚本: 将 Pickle 格式 FaceDB 迁移到 PostgreSQL + pgvector。"""
import asyncio
import os
import sys
import pickle

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from app.config import get_settings
from app.models.identity import Identity, IdentityEmbedding

settings = get_settings()


async def migrate(pickle_path: str):
    engine = create_async_engine(settings.database_url)
    maker = async_sessionmaker(engine)

    with open(pickle_path, "rb") as f:
        content = f.read()
    if b"\n" in content:
        _, payload = content.split(b"\n", 1)
    else:
        payload = content
    records = pickle.loads(payload)

    async with maker() as session:
        count = 0
        for rec in records:
            name = rec["name"]
            emb = rec["embedding"]
            emb_list = emb.ravel().astype(float).tolist()

            ident = Identity(name=name)
            session.add(ident)
            await session.flush()
            emb_row = IdentityEmbedding(identity_id=ident.id, embedding=emb_list)
            session.add(emb_row)
            count += 1
            print(f"  Migrated: {name}")

        await session.commit()
        print(f"\nDone. {count} records migrated to PostgreSQL.")

    await engine.dispose()


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("pickle_path", default="face_db/identities.pkl")
    args = parser.parse_args()
    asyncio.run(migrate(args.pickle_path))
