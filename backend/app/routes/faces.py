# backend/app/routes/faces.py
import uuid
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from sqlalchemy.ext.asyncio import AsyncSession

from ..deps import get_db
from ..schemas.face import IdentityOut, IdentityListOut, FaceCreateIn, FaceSearchOut, FaceUpdateIn
from ..services.face_service import FaceService

router = APIRouter(tags=["faces"])


@router.get("/faces", response_model=IdentityListOut)
async def list_faces(page: int = 1, page_size: int = 20, search: str = "", db: AsyncSession = Depends(get_db)):
    svc = FaceService(db)
    idents, total = await svc.list_identities(page, page_size, search)
    items = [IdentityOut(
        id=i.id, name=i.name, avatar_path=i.avatar_path, notes=i.notes,
        embedding_count=len(i.embeddings), created_at=i.created_at,
    ) for i in idents]
    return IdentityListOut(items=items, total=total)


@router.get("/faces/{face_id}", response_model=IdentityOut)
async def get_face(face_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    svc = FaceService(db)
    ident = await svc.get_identity(face_id)
    if not ident:
        raise HTTPException(404, "Identity not found")
    return IdentityOut(
        id=ident.id, name=ident.name, avatar_path=ident.avatar_path, notes=ident.notes,
        embedding_count=len(ident.embeddings), created_at=ident.created_at,
    )


@router.post("/faces", status_code=201)
async def create_face(
    name: str = Form(...),
    notes: str = Form(""),
    image: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    import cv2, numpy as np
    from core.recognition import FaceRecognizer
    from core.detectors import SCRFDDetector

    img_bytes = await image.read()
    np_arr = np.frombuffer(img_bytes, np.uint8)
    img = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
    if img is None:
        raise HTTPException(400, "Invalid image")

    detector = SCRFDDetector(model_name="buffalo_s", input_size=640, device="cpu")
    recognizer = FaceRecognizer(device="cpu")
    try:
        faces = detector.detect(img)
    except Exception as e:
        raise HTTPException(400, f"Face detection failed: {e}")
    if not faces:
        raise HTTPException(400, "No face detected in image")

    # 取最大脸
    largest = max(faces, key=lambda f: (f[2]-f[0]) * (f[3]-f[1]))
    x1, y1, x2, y2 = int(largest[0]), int(largest[1]), int(largest[2]), int(largest[3])
    face_crop = img[y1:y2, x1:x2]
    embedding = recognizer.get_embedding(face_crop)
    if embedding is None:
        raise HTTPException(400, "Failed to extract face embedding")

    svc = FaceService(db)
    ident = await svc.create_identity(name, embedding.tolist(), source="image")
    return {"id": str(ident.id), "name": ident.name}


@router.put("/faces/{face_id}")
async def update_face(face_id: uuid.UUID, body: FaceUpdateIn, db: AsyncSession = Depends(get_db)):
    svc = FaceService(db)
    ident = await svc.update_identity(face_id, body.model_dump(exclude_none=True))
    if not ident:
        raise HTTPException(404, "Identity not found")
    return {"id": str(ident.id), "name": ident.name, "notes": ident.notes}


@router.post("/faces/{face_id}/embeddings", status_code=201)
async def add_face_embedding(
    face_id: uuid.UUID,
    image: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    import cv2, numpy as np
    from core.recognition import FaceRecognizer
    from core.detectors import SCRFDDetector

    img_bytes = await image.read()
    np_arr = np.frombuffer(img_bytes, np.uint8)
    img = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
    if img is None:
        raise HTTPException(400, "Invalid image")

    detector = SCRFDDetector(model_name="buffalo_s", input_size=640, device="cpu")
    recognizer = FaceRecognizer(device="cpu")
    try:
        faces = detector.detect(img)
    except Exception as e:
        raise HTTPException(400, f"Face detection failed: {e}")
    if not faces:
        raise HTTPException(400, "No face detected in image")

    largest = max(faces, key=lambda f: (f[2]-f[0]) * (f[3]-f[1]))
    x1, y1, x2, y2 = int(largest[0]), int(largest[1]), int(largest[2]), int(largest[3])
    face_crop = img[y1:y2, x1:x2]
    embedding = recognizer.get_embedding(face_crop)
    if embedding is None:
        raise HTTPException(400, "Failed to extract face embedding")

    svc = FaceService(db)
    ok = await svc.add_embedding(face_id, embedding.tolist(), source="image")
    if not ok:
        raise HTTPException(404, "Identity not found")
    return {"added": True, "identity_id": str(face_id)}


@router.delete("/faces/{face_id}")
async def delete_face(face_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    svc = FaceService(db)
    ok = await svc.delete_identity(face_id)
    if not ok:
        raise HTTPException(404, "Identity not found")
    return {"deleted": True}


@router.post("/faces/search", response_model=FaceSearchOut)
async def search_faces(image: UploadFile = File(...), db: AsyncSession = Depends(get_db)):
    import cv2, numpy as np
    from core.recognition import FaceRecognizer
    from core.detectors import SCRFDDetector

    img_bytes = await image.read()
    np_arr = np.frombuffer(img_bytes, np.uint8)
    img = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
    if img is None:
        raise HTTPException(400, "Invalid image")

    detector = SCRFDDetector(model_name="buffalo_s", input_size=640, device="cpu")
    recognizer = FaceRecognizer(device="cpu")
    try:
        faces = detector.detect(img)
    except Exception as e:
        raise HTTPException(400, f"Face detection failed: {e}")
    if not faces:
        raise HTTPException(400, "No face detected")

    # 取最大脸
    largest = max(faces, key=lambda f: (f[2]-f[0]) * (f[3]-f[1]))
    x1, y1, x2, y2 = int(largest[0]), int(largest[1]), int(largest[2]), int(largest[3])
    face_crop = img[y1:y2, x1:x2]
    embedding = recognizer.get_embedding(face_crop)
    if embedding is None:
        raise HTTPException(400, "Failed to extract embedding")

    svc = FaceService(db)
    identity_id, name, similarity = await svc.search_by_embedding(embedding.tolist())
    return FaceSearchOut(identity_id=identity_id, name=name, similarity=similarity)
