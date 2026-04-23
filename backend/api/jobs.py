"""Job management API"""
import json
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from fastapi.background import BackgroundTasks

from core.database import get_db
from core.models import Job, JobStatus, Dataset
from core.config import settings
from core.ws_manager import ws_manager
from services.pipeline_runner import start_job_background

router = APIRouter()


@router.post("/jobs")
async def create_job(
    dataset_id: str,
    phase: str = "1-2",
    db: AsyncSession = Depends(get_db),
    background_tasks: BackgroundTasks = None,
):
    """
    Create a pipeline job.
    pool_name is derived from Dataset.pool_name automatically.
    phase: "1" | "1-2" (default) | "3" | "4"
    """
    result = await db.execute(select(Dataset).where(Dataset.id == dataset_id))
    dataset = result.scalar_one_or_none()
    if not dataset:
        raise HTTPException(404, "Dataset not found")
    if not dataset.pool_name:
        raise HTTPException(400, "Dataset has no pool_name, please upload first")

    pool_name = dataset.pool_name

    # Check if this pool already has a running job
    running = await db.execute(
        select(Job).where(
            Job.pool_name == pool_name,
            Job.status == JobStatus.RUNNING.value,
        )
    )
    if running.scalar_one_or_none():
        raise HTTPException(409, "该池已有任务在运行中")

    job = Job(
        dataset_id=dataset_id,
        pool_name=pool_name,
        phase=phase,
        status=JobStatus.PENDING.value,
    )
    db.add(job)
    await db.commit()
    await db.refresh(job)

    background_tasks.add_task(start_job_background, job.id, settings.DATABASE_URL)

    return _job_to_dict(job)


@router.get("/jobs")
async def list_jobs(
    status: Optional[str] = Query(None),
    pool_name: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """List jobs with optional status/pool_name filter"""
    query = select(Job)
    count_query = select(func.count(Job.id))

    if status:
        query = query.where(Job.status == status)
        count_query = count_query.where(Job.status == status)
    if pool_name:
        query = query.where(Job.pool_name == pool_name)
        count_query = count_query.where(Job.pool_name == pool_name)

    total = await db.scalar(count_query) or 0

    query = query.order_by(Job.created_at.desc())
    query = query.offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(query)
    jobs = result.scalars().all()

    return {
        "items": [_job_to_dict(j) for j in jobs],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.get("/jobs/{job_id}")
async def get_job(job_id: str, db: AsyncSession = Depends(get_db)):
    """Get job details"""
    result = await db.execute(select(Job).where(Job.id == job_id))
    job = result.scalar_one_or_none()
    if not job:
        raise HTTPException(404, "Job not found")
    return _job_to_dict(job)


@router.delete("/jobs/{job_id}")
async def cancel_job(job_id: str, db: AsyncSession = Depends(get_db)):
    """Cancel a pending or running job"""
    result = await db.execute(select(Job).where(Job.id == job_id))
    job = result.scalar_one_or_none()
    if not job:
        raise HTTPException(404, "Job not found")
    if job.status not in [JobStatus.PENDING.value, JobStatus.RUNNING.value]:
        raise HTTPException(400, "任务已结束，无法取消")

    job.status = JobStatus.CANCELLED.value
    job.completed_at = datetime.utcnow()
    await db.commit()
    return {"message": "Cancelled"}


@router.websocket("/jobs/{job_id}/stream")
async def job_stream(websocket: WebSocket, job_id: str):
    """WebSocket real-time progress stream"""
    await ws_manager.connect(websocket, job_id)
    try:
        await ws_manager.broadcast(job_id, {"type": "subscribed", "job_id": job_id})
        while True:
            data = await websocket.receive_text()
            msg = json.loads(data)
            if msg.get("action") == "ping":
                await ws_manager.send_ping(websocket)
    except WebSocketDisconnect:
        await ws_manager.disconnect(websocket, job_id)


def _job_to_dict(j: Job) -> dict:
    return {
        "id": j.id,
        "dataset_id": j.dataset_id,
        "pool_name": j.pool_name,
        "phase": j.phase,
        "status": j.status,
        "progress": j.progress,
        "error_message": j.error_message,
        "result_summary": j.result_summary,
        "created_at": j.created_at.isoformat() if j.created_at else None,
        "started_at": j.started_at.isoformat() if j.started_at else None,
        "completed_at": j.completed_at.isoformat() if j.completed_at else None,
    }
