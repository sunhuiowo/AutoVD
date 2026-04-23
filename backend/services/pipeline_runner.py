"""Pipeline runner - wraps data_pool pipeline for FastAPI"""
import asyncio
import sys
import shutil
from datetime import datetime
from pathlib import Path
from typing import Optional

PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy import select

from core.models import Job, JobStatus, Dataset, DatasetStatus
from core.ws_manager import ws_manager
from core.config import settings


class PipelineRunner:
    """Pipeline executor"""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def run_job(self, job_id: str):
        """Execute a specific job"""
        result = await self.db.execute(select(Job).where(Job.id == job_id))
        job = result.scalar_one_or_none()
        if not job:
            return

        # Load dataset
        ds_result = await self.db.execute(select(Dataset).where(Dataset.id == job.dataset_id))
        dataset = ds_result.scalar_one_or_none()

        job.status = JobStatus.RUNNING.value
        job.started_at = datetime.utcnow()
        if dataset:
            dataset.status = DatasetStatus.PROCESSING.value
        await self.db.commit()

        try:
            await self._run_pipeline(job, dataset)
            job.status = JobStatus.COMPLETED.value
            job.progress = 100
            await self._broadcast(job_id, {"type": "completed", "job_id": job_id, "result": job.result_summary})
        except Exception as e:
            job.status = JobStatus.FAILED.value
            job.error_message = str(e)
            await self._broadcast(job_id, {"type": "failed", "job_id": job_id, "error": str(e)})
        finally:
            job.completed_at = datetime.utcnow()
            await self.db.commit()

    async def _run_pipeline(self, job: Job, dataset: Optional[Dataset]):
        """Run pipeline phases based on job.phase"""
        from pipeline.pipeline import PoolPipeline

        pool_root = settings.DATA_ROOT / job.pool_name
        pool_root.mkdir(parents=True, exist_ok=True)

        pipeline = PoolPipeline(pool_name=job.pool_name, config={}, logger=None)

        # Check if data already exists in unified/ (uploaded with auto_convert=True)
        unified_exists = (pool_root / "unified" / dataset.name).exists() if dataset else False

        # Stage uploaded data into pool's raw_datasets/ only if not already in unified/
        if dataset and job.phase in ("1", "1-2", "all") and not unified_exists:
            raw_dst = pool_root / "raw_datasets" / dataset.name
            if not raw_dst.exists():
                src_path = Path(dataset.raw_path)
                if src_path.exists():
                    shutil.copytree(src_path, raw_dst)

        phase = job.phase

        # Phase 1: 格式转换
        if phase in ("1", "1-2", "all"):
            await self._broadcast(job.id, {"type": "progress", "job_id": job.id, "progress": 10, "phase": "1", "message": "Phase 1: 格式标准化"})
            pipeline.run_phase1()
            await self._broadcast(job.id, {"type": "phase_complete", "job_id": job.id, "phase": "1"})

        # Phase 2: 质量过滤
        if phase in ("2", "1-2", "all"):
            await self._broadcast(job.id, {"type": "progress", "job_id": job.id, "progress": 40, "phase": "2", "message": "Phase 2: 质量过滤"})
            pipeline.run_phase2()
            await self._broadcast(job.id, {"type": "phase_complete", "job_id": job.id, "phase": "2"})
            if dataset:
                dataset.status = DatasetStatus.FILTERED.value
                await self.db.commit()

        # Phase 3: 类别注册 + 拆分
        if phase == "3":
            await self._broadcast(job.id, {"type": "progress", "job_id": job.id, "progress": 60, "phase": "3", "message": "Phase 3: 类别映射与拆分"})
            pipeline.run_phase3()
            await self._broadcast(job.id, {"type": "phase_complete", "job_id": job.id, "phase": "3"})

        # Phase 4: 输出 final
        if phase == "4":
            await self._broadcast(job.id, {"type": "progress", "job_id": job.id, "progress": 80, "phase": "4", "message": "Phase 4: 输出"})
            pipeline.run_phase4()
            await self._broadcast(job.id, {"type": "phase_complete", "job_id": job.id, "phase": "4"})
            if dataset:
                dataset.status = DatasetStatus.FINAL.value
                await self.db.commit()

        if phase == "all":
            if dataset:
                dataset.status = DatasetStatus.FINAL.value
                await self.db.commit()

    async def _broadcast(self, job_id: str, message: dict):
        await ws_manager.broadcast(job_id, message)


async def start_job_background(job_id: str, db_url: str):
    """Background task entry point (independent session)"""
    engine = create_async_engine(db_url)
    async_session_maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with async_session_maker() as session:
        runner = PipelineRunner(session)
        await runner.run_job(job_id)
