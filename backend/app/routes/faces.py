# backend/app/routes/faces.py
import uuid
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from sqlalchemy.ext.asyncio import AsyncSession

from ..deps import get_db
from ..schemas.face import IdentityOut, IdentityListOut, FaceCreateIn, FaceSearchOut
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
        bboxes, landmarks = detector.detect(img)
    except Exception as e:
        raise HTTPException(400, f"Face detection failed: {e}")
    if not bboxes or len(bboxes) == 0:
        raise HTTPException(400, "No face detected in image")

    largest = max(bboxes, key=lambda b: b[2] * b[3])
    embedding = recognizer.extract(img, largest, landmarks[0] if len(landmarks) > 0 else None)
    if embedding is None:
        raise HTTPException(400, "Failed to extract face embedding")

    svc = FaceService(db)
    ident = await svc.create_identity(name, embedding.tolist(), source="image")
    return {"id": str(ident.id), "name": ident.name}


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
        bboxes, landmarks = detector.detect(img)
    except Exception as e:
        raise HTTPException(400, f"Face detection failed: {e}")
    if not bboxes or len(bboxes) == 0:
        raise HTTPException(400, "No face detected")

    largest = max(bboxes, key=lambda b: b[2] * b[3])
    embedding = recognizer.extract(img, largest, landmarks[0] if len(landmarks) > 0 else None)
    if embedding is None:
        raise HTTPException(400, "Failed to extract embedding")

    svc = FaceService(db)
    identity_id, name, similarity = await svc.search_by_embedding(embedding.tolist())
    return FaceSearchOut(identity_id=identity_id, name=name, similarity=similarity)
