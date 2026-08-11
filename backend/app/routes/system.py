# backend/app/routes/system.py
import psutil
from fastapi import APIRouter
from ..schemas.system import SystemStatusOut
from ..services.pipeline_manager import get_pipeline_manager

router = APIRouter(tags=["system"])


@router.get("/system/status", response_model=SystemStatusOut)
async def system_status():
    mgr = get_pipeline_manager()
    all_ids = mgr.list_cameras()
    active = [cid for cid in all_ids if mgr.get_status(cid) is not None]

    gpu_name = None
    gpu_util = None
    gpu_mem = None
    try:
        import subprocess
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=name,utilization.gpu,memory.used,memory.total",
             "--format=csv,noheader,nounits"], timeout=5
        ).decode()
        parts = [x.strip() for x in out.split(",")]
        if len(parts) >= 4:
            gpu_name = parts[0]
            gpu_util = float(parts[1])
            mem_used = float(parts[2])
            mem_total = float(parts[3])
            gpu_mem = (mem_used / mem_total) * 100 if mem_total > 0 else 0
    except Exception:
        pass

    return SystemStatusOut(
        cpu_percent=psutil.cpu_percent(interval=0.5),
        memory_percent=psutil.virtual_memory().percent,
        gpu_name=gpu_name,
        gpu_utilization=gpu_util,
        gpu_memory_percent=gpu_mem,
        camera_count=len(all_ids),
        active_camera_count=len(active),
    )
