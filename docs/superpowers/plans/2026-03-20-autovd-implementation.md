# AutoVD Implementation Plan

> **For agentic workers:** REQUIRED: Use superpowers:subagent-driven-development (if subagents available) or superpowers:executing-plans to implement this plan. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 构建完整的 AutoVD 前后端分离系统——FastAPI 后端（REST API + WebSocket）+ React 前端（数据集管理 + Pipeline 任务 + 分布报告）

**Architecture:** 后端以 FastAPI 为框架，复用现有 data_pool_system pipeline 逻辑，通过 BackgroundTasks 执行任务，WebSocket 推送实时进度。前端 React + Vite + TypeScript + shadcn/ui，Zustand 状态管理，Axios + React Query 数据获取。

**Tech Stack:** FastAPI, SQLAlchemy, SQLite, WebSocket, React 18, Vite, TypeScript, shadcn/ui, Tailwind CSS, Zustand, Axios, TanStack Query, Recharts

---

## Chunk 1: 后端骨架与基础设施

**目标:** 建立 backend/ 目录结构，配置 FastAPI、数据库连接、系统配置

**文件:**
- Create: `backend/main.py`
- Create: `backend/core/config.py`
- Create: `backend/core/database.py`
- Create: `backend/core/models.py`
- Create: `backend/core/ws_manager.py`
- Create: `backend/requirements.txt`

- [ ] **Step 1: 创建 backend 目录结构和 requirements.txt**

```
backend/
├── main.py
├── core/
│   ├── __init__.py
│   ├── config.py
│   ├── database.py
│   ├── models.py
│   └── ws_manager.py
├── api/
│   └── __init__.py
└── services/
    └── __init__.py
```

```txt
# backend/requirements.txt
fastapi>=0.110.0
uvicorn[standard]>=0.27.0
sqlalchemy>=2.0.25
aiosqlite>=0.19.0
python-multipart>=0.0.9
pydantic>=2.6.0
pydantic-settings>=2.2.0
websockets>=12.0
```

- [ ] **Step 2: 创建 core/config.py — 系统配置**

```python
"""系统配置"""
from pathlib import Path
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    PROJECT_NAME: str = "AutoVD"
    VERSION: str = "1.0.0"
    API_PREFIX: str = "/api"

    # 数据目录
    DATA_ROOT: Path = Path("./data_pool")
    UPLOAD_DIR: Path = Path("./uploads")

    # 数据库
    DATABASE_URL: str = "sqlite+aiosqlite:///./autovd.db"

    # 并发
    MAX_CONCURRENT_JOBS: int = 2

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()
```

- [ ] **Step 3: 创建 core/database.py — SQLAlchemy 配置**

```python
"""数据库配置"""
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase

from .config import settings


class Base(DeclarativeBase):
    pass


engine = create_async_engine(settings.DATABASE_URL, echo=False)
async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def get_db():
    async with async_session() as session:
        yield session


async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
```

- [ ] **Step 4: 创建 core/models.py — 数据模型**

```python
"""数据库模型"""
import uuid
from datetime import datetime
from enum import Enum
from sqlalchemy import String, Integer, DateTime, Text, ForeignKey, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.sqlite import TEXT

from .database import Base


class DatasetStatus(str, Enum):
    RAW = "raw"
    UNIFIED = "unified"
    FILTERED = "filtered"
    SPLIT = "split"
    FINAL = "final"


class JobStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class Dataset(Base):
    __tablename__ = "datasets"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    pool_type: Mapped[str] = mapped_column(String(50), nullable=False)  # fire/hardhat/vest
    source_format: Mapped[str] = mapped_column(String(20), nullable=False)  # coco/voc/yolo/labelme
    raw_path: Mapped[str] = mapped_column(String(500), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default=DatasetStatus.RAW.value)
    image_count: Mapped[int] = mapped_column(Integer, default=0)
    class_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    jobs: Mapped[list["Job"]] = relationship("Job", back_populates="dataset", cascade="all, delete-orphan")


class Job(Base):
    __tablename__ = "jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    dataset_id: Mapped[str] = mapped_column(String(36), ForeignKey("datasets.id"), nullable=False)
    pool_name: Mapped[str] = mapped_column(String(50), nullable=False)
    phase: Mapped[str] = mapped_column(String(10), default="all")  # 1/2/3/4/all
    status: Mapped[str] = mapped_column(String(20), default=JobStatus.PENDING.value)
    progress: Mapped[int] = mapped_column(Integer, default=0)
    error_message: Mapped[str] = mapped_column(Text, nullable=True)
    result_summary: Mapped[dict] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    started_at: Mapped[datetime] = nullable=True)
    completed_at: Mapped[datetime] = nullable=True)

    dataset: Mapped["Dataset"] = relationship("Dataset", back_populates="jobs")
```

- [ ] **Step 5: 创建 core/ws_manager.py — WebSocket 连接管理器**

```python
"""WebSocket 连接管理器"""
import asyncio
import json
from typing import Dict, Set
from fastapi import WebSocket


class WSManager:
    """单例 WebSocket 管理器"""

    def __init__(self):
        # job_id -> set of websocket connections
        self._connections: Dict[str, Set[WebSocket]] = {}
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket, job_id: str):
        await websocket.accept()
        async with self._lock:
            if job_id not in self._connections:
                self._connections[job_id] = set()
            self._connections[job_id].add(websocket)

    async def disconnect(self, websocket: WebSocket, job_id: str):
        async with self._lock:
            if job_id in self._connections:
                self._connections[job_id].discard(websocket)
                if not self._connections[job_id]:
                    del self._connections[job_id]

    async def broadcast(self, job_id: str, message: dict):
        """向所有订阅该 job 的连接广播消息"""
        message_str = json.dumps(message)
        async with self._lock:
            if job_id not in self._connections:
                return
            dead = set()
            for ws in self._connections[job_id]:
                try:
                    await ws.send_text(message_str)
                except Exception:
                    dead.add(ws)
            for ws in dead:
                self._connections[job_id].discard(ws)

    async def send_ping(self, websocket: WebSocket):
        try:
            await websocket.send_text(json.dumps({"type": "ping"}))
        except Exception:
            pass


ws_manager = WSManager()
```

- [ ] **Step 6: 创建 backend/main.py — FastAPI 入口**

```python
"""AutoVD 后端入口"""
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from core.config import settings
from core.database import init_db
from core.ws_manager import ws_manager


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
async def health():
    return {"status": "ok", "version": settings.VERSION}


from api import datasets, jobs, pools, upload  # noqa

app.include_router(datasets.router, prefix=settings.API_PREFIX)
app.include_router(jobs.router, prefix=settings.API_PREFIX)
app.include_router(pools.router, prefix=settings.API_PREFIX)
app.include_router(upload.router, prefix=settings.API_PREFIX)
```

- [ ] **Step 7: 创建 backend/api/__init__.py 和空路由文件**

```python
# backend/api/__init__.py
```

```python
# backend/api/datasets.py
# backend/api/jobs.py
# backend/api/pools.py
# backend/api/upload.py
```

```python
# backend/services/__init__.py
```

- [ ] **Step 8: 运行测试验证 backend 骨架启动正常**

```bash
cd /Users/frontis/Downloads/data_pool_system
source .venv/bin/activate
cd backend
pip install fastapi uvicorn sqlalchemy aiosqlite python-multipart pydantic pydantic-settings websockets -q
python -c "from main import app; print('Backend OK')"
```

Expected: `Backend OK`

---

## Chunk 2: 数据集 CRUD API

**目标:** 实现数据集的列表、上传、详情、删除 API

**文件:**
- Create: `backend/api/datasets.py`
- Create: `backend/services/file_manager.py`

- [ ] **Step 1: 创建 services/file_manager.py — 文件管理服务**

```python
"""文件管理服务"""
import shutil
import zipfile
from pathlib import Path
from typing import Optional
from fastapi import UploadFile

from core.config import settings


class FileManager:
    """文件上传和处理管理器"""

    @staticmethod
    async def save_upload(upload_file: UploadFile, dest_dir: Path) -> Path:
        dest_dir.mkdir(parents=True, exist_ok=True)
        file_path = dest_dir / upload_file.filename
        with open(file_path, "wb") as f:
            shutil.copyfileobj(upload_file.file, f)
        return file_path

    @staticmethod
    async def extract_archive(archive_path: Path, dest_dir: Path) -> Path:
        """解压 zip/tar 到目标目录"""
        dest_dir.mkdir(parents=True, exist_ok=True)
        if archive_path.suffix == ".zip":
            with zipfile.ZipFile(archive_path, "r") as z:
                z.extractall(dest_dir)
        # 其他格式类似处理
        return dest_dir

    @staticmethod
    def delete_path(path: Path) -> bool:
        """删除文件或目录"""
        try:
            if path.is_dir():
                shutil.rmtree(path)
            elif path.is_file():
                path.unlink()
            return True
        except Exception:
            return False


file_manager = FileManager()
```

- [ ] **Step 2: 创建 api/datasets.py — 数据集 CRUD**

```python
"""数据集管理 API"""
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete
from sqlalchemy.orm import selectinload

from core.database import get_db
from core.models import Dataset, Job, DatasetStatus
from services.file_manager import file_manager

router = APIRouter()


@router.get("/datasets")
async def list_datasets(
    pool_type: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """数据集列表（分页、过滤）"""
    query = select(Dataset)
    if pool_type:
        query = query.where(Dataset.pool_type == pool_type)
    if status:
        query = query.where(Dataset.status == status)

    total = await db.scalar(select(Dataset.id).where(query.whereclause))
    query = query.offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(query)
    datasets = result.scalars().all()

    return {
        "items": [_dataset_to_dict(d) for d in datasets],
        "total": total or 0,
        "page": page,
        "page_size": page_size,
    }


@router.post("/datasets/upload")
async def upload_dataset(
    name: str,
    pool_type: str,
    file: UploadFile,
    db: AsyncSession = Depends(get_db),
):
    """上传原始数据集"""
    # 保存文件
    upload_dir = settings.UPLOAD_DIR / pool_type / name
    file_path = await file_manager.save_upload(file, upload_dir)

    # 自动检测格式
    from src.ingest.converter import detect_format
    fmt = detect_format(upload_dir)
    if fmt == "unknown":
        raise HTTPException(400, "无法识别数据集格式")

    # 创建数据集记录
    dataset = Dataset(
        name=name,
        pool_type=pool_type,
        source_format=fmt,
        raw_path=str(upload_dir),
        status=DatasetStatus.RAW.value,
    )
    db.add(dataset)
    await db.commit()
    await db.refresh(dataset)

    return _dataset_to_dict(dataset)


@router.get("/datasets/{dataset_id}")
async def get_dataset(dataset_id: str, db: AsyncSession = Depends(get_db)):
    """获取数据集详情"""
    result = await db.execute(
        select(Dataset).where(Dataset.id == dataset_id).options(selectinload(Dataset.jobs))
    )
    dataset = result.scalar_one_or_none()
    if not dataset:
        raise HTTPException(404, "Dataset not found")
    return _dataset_to_dict(dataset)


@router.delete("/datasets/{dataset_id}")
async def delete_dataset(dataset_id: str, db: AsyncSession = Depends(get_db)):
    """删除数据集及关联文件"""
    result = await db.execute(select(Dataset).where(Dataset.id == dataset_id))
    dataset = result.scalar_one_or_none()
    if not dataset:
        raise HTTPException(404, "Dataset not found")

    # 删除文件
    file_manager.delete_path(Path(dataset.raw_path))

    # 删除记录
    await db.execute(delete(Job).where(Job.dataset_id == dataset_id))
    await db.execute(delete(Dataset).where(Dataset.id == dataset_id))
    await db.commit()

    return {"message": "Deleted"}


@router.get("/datasets/{dataset_id}/preview")
async def preview_dataset(dataset_id: str, db: AsyncSession = Depends(get_db)):
    """预览数据集（前9张图片+标注）"""
    result = await db.execute(select(Dataset).where(Dataset.id == dataset_id))
    dataset = result.scalar_one_or_none()
    if not dataset:
        raise HTTPException(404, "Dataset not found")

    # 获取图片列表
    from src.utils.fileio import list_images
    img_dir = Path(dataset.raw_path)
    images = list_images(img_dir)[:9]

    previews = []
    for img in images:
        # 生成标注预览
        from src.ingest.converter import detect_format, CONVERTER_MAP
        converter_cls = CONVERTER_MAP.get(dataset.source_format)
        if converter_cls:
            annotations, _ = converter_cls.load(img_dir.parent)
            ann = next((a for a in annotations if str(a.image_path) == str(img)), None)
            bboxes = [b for b in ann.bboxes] if ann else []
        else:
            bboxes = []
        previews.append({
            "image": str(img),
            "bboxes": [{"cx": b.cx, "cy": b.cy, "w": b.w, "h": b.h, "class_id": b.class_id} for b in bboxes],
        })

    return {"images": previews}


def _dataset_to_dict(d: Dataset) -> dict:
    return {
        "id": d.id,
        "name": d.name,
        "pool_type": d.pool_type,
        "source_format": d.source_format,
        "raw_path": d.raw_path,
        "status": d.status,
        "image_count": d.image_count,
        "class_count": d.class_count,
        "created_at": d.created_at.isoformat() if d.created_at else None,
        "updated_at": d.updated_at.isoformat() if d.updated_at else None,
    }
```

- [ ] **Step 3: 运行测试**

```bash
cd backend
python -c "from api.datasets import router; print('datasets API OK')"
```

---

## Chunk 3: 任务管理 API + WebSocket

**目标:** 实现任务的创建、查询、取消，以及 WebSocket 实时进度

**文件:**
- Modify: `backend/core/models.py` (补全 nullable 语法)
- Create: `backend/api/jobs.py`
- Create: `backend/services/pipeline_runner.py`

- [ ] **Step 1: 修复 models.py nullable 语法错误**

```python
    # 修正: nullable=True 用 Optional
    from typing import Optional
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
```

- [ ] **Step 2: 创建 services/pipeline_runner.py — Pipeline 执行器**

```python
"""Pipeline 执行器 - 封装 data_pool pipeline 供 FastAPI 调用"""
import asyncio
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional

# 将项目根目录加入 path 以便导入 src
PROJECT_ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update

from core.models import Job, JobStatus, Dataset, DatasetStatus
from core.ws_manager import ws_manager
from core.config import settings


class PipelineRunner:
    """Pipeline 执行器"""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def run_job(self, job_id: str):
        """执行指定任务"""
        # 加载 Job
        result = await self.db.execute(select(Job).where(Job.id == job_id))
        job = result.scalar_one_or_none()
        if not job:
            return

        # 更新状态为 running
        job.status = JobStatus.RUNNING.value
        job.started_at = datetime.utcnow()
        await self.db.commit()

        try:
            await self._run_pipeline(job)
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

    async def _run_pipeline(self, job: Job):
        """执行实际 pipeline"""
        from src.pipeline import PoolPipeline

        pool_root = settings.DATA_ROOT / f"pool_{job.pool_name}"
        pool_root.mkdir(parents=True, exist_ok=True)

        # 复用现有 pipeline
        pipeline = PoolPipeline(pool_name=job.pool_name, config={}, logger=None)

        phase = job.phase
        if phase == "all":
            await self._broadcast(job_id, {"type": "progress", "job_id": job.id, "progress": 10, "phase": "1", "message": "Phase 1: 数据接入"})
            pipeline.run_phase1()
            await self._broadcast(job_id, {"type": "phase_complete", "job_id": job.id, "phase": "1"})

            await self._broadcast(job_id, {"type": "progress", "job_id": job.id, "progress": 40, "phase": "2", "message": "Phase 2: 质量过滤"})
            pipeline.run_phase2()
            await self._broadcast(job_id, {"type": "phase_complete", "job_id": job.id, "phase": "2"})

            await self._broadcast(job_id, {"type": "progress", "job_id": job.id, "progress": 70, "phase": "3", "message": "Phase 3: 类别映射"})
            pipeline.run_phase3()
            await self._broadcast(job_id, {"type": "phase_complete", "job_id": job.id, "phase": "3"})

            await self._broadcast(job_id, {"type": "progress", "job_id": job.id, "progress": 90, "phase": "4", "message": "Phase 4: 输出"})
            pipeline.run_phase4()
        else:
            if phase == "1":
                pipeline.run_phase1()
            elif phase == "2":
                pipeline.run_phase2()
            elif phase == "3":
                pipeline.run_phase3()
            elif phase == "4":
                pipeline.run_phase4()

        # 更新 dataset 状态
        dataset_result = await self.db.execute(select(Dataset).where(Dataset.id == job.dataset_id))
        dataset = dataset_result.scalar_one_or_none()
        if dataset:
            phase_to_status = {"1": DatasetStatus.UNIFIED, "2": DatasetStatus.FILTERED, "3": DatasetStatus.SPLIT, "4": DatasetStatus.FINAL}
            if phase == "all":
                dataset.status = DatasetStatus.FINAL.value
            elif phase in phase_to_status:
                dataset.status = phase_to_status[phase].value
            await self.db.commit()

    async def _broadcast(self, job_id: str, message: dict):
        await ws_manager.broadcast(job_id, message)


async def start_job_background(job_id: str, db_url: str):
    """后台任务入口（独立 session）"""
    from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker

    engine = create_async_engine(db_url)
    async_session_maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with async_session_maker() as session:
        runner = PipelineRunner(session)
        await runner.run_job(job_id)
```

- [ ] **Step 3: 创建 api/jobs.py — 任务 API**

```python
"""任务管理 API"""
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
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
    pool_name: str,
    phase: str = "all",
    db: AsyncSession = Depends(get_db),
    background_tasks: BackgroundTasks = None,
):
    """创建 Pipeline 任务"""
    # 校验 dataset 存在
    result = await db.execute(select(Dataset).where(Dataset.id == dataset_id))
    dataset = result.scalar_one_or_none()
    if not dataset:
        raise HTTPException(404, "Dataset not found")

    # 检查该 pool 是否有正在运行的任务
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

    # 后台启动执行
    background_tasks.add_task(start_job_background, job.id, settings.DATABASE_URL)

    return _job_to_dict(job)


@router.get("/jobs")
async def list_jobs(
    status: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """任务列表"""
    query = select(Job)
    if status:
        query = query.where(Job.status == status)
    query = query.order_by(Job.created_at.desc())
    query = query.offset((page - 1) * page_size).limit(page_size)

    result = await db.execute(query)
    jobs = result.scalars().all()
    total = await db.scalar(select(Job.id).where(query.whereclause))

    return {
        "items": [_job_to_dict(j) for j in jobs],
        "total": total or 0,
        "page": page,
        "page_size": page_size,
    }


@router.get("/jobs/{job_id}")
async def get_job(job_id: str, db: AsyncSession = Depends(get_db)):
    """获取任务详情"""
    result = await db.execute(select(Job).where(Job.id == job_id))
    job = result.scalar_one_or_none()
    if not job:
        raise HTTPException(404, "Job not found")
    return _job_to_dict(job)


@router.delete("/jobs/{job_id}")
async def cancel_job(job_id: str, db: AsyncSession = Depends(get_db)):
    """取消任务"""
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
    """WebSocket 实时进度流"""
    await ws_manager.connect(websocket, job_id)
    await ws_manager.broadcast(job_id, {"type": "subscribed", "job_id": job_id})
    try:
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
```

- [ ] **Step 4: 创建 api/pools.py — 池管理 API**

```python
"""类别池 API"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from core.database import get_db
from core.config import settings

router = APIRouter()


@router.get("/pools")
async def list_pools():
    """所有类别池列表"""
    pool_types = ["fire", "hardhat", "vest"]
    pools = []
    for name in pool_types:
        pool_dir = settings.DATA_ROOT / f"pool_{name}"
        final_dir = pool_dir / "dataset_final"
        has_final = final_dir.exists()
        pools.append({
            "name": name,
            "has_data": has_final,
            "path": str(pool_dir),
        })
    return {"pools": pools}


@router.get("/pools/{name}")
async def get_pool(name: str):
    """单池详情"""
    pool_dir = settings.DATA_ROOT / f"pool_{name}"
    if not pool_dir.exists():
        raise HTTPException(404, "Pool not found")
    return {"name": name, "path": str(pool_dir)}


@router.get("/pools/{name}/distribution")
async def get_distribution(name: str):
    """分布报告数据"""
    report_path = settings.DATA_ROOT / f"pool_{name}/dataset_final/distribution_report.html"
    if not report_path.exists():
        raise HTTPException(404, "Report not found, please run pipeline first")
    return {"report_url": f"/files/{name}/distribution_report.html"}


@router.post("/pools/merge")
async def merge_pools(pool_names: list[str], db: AsyncSession = Depends(get_db)):
    """跨池合并"""
    from src.merge.merger import DatasetMerger
    from core.models import Job, JobStatus

    merger = DatasetMerger(config={"data_root": str(settings.DATA_ROOT)}, logger=None)
    merge_dir = merger.merge(pool_names)
    return {"message": "Merge completed", "output_dir": str(merge_dir)}
```

- [ ] **Step 5: 创建 api/upload.py**

```python
"""文件上传 API"""
from fastapi import APIRouter, UploadFile, File, Form
from core.config import settings
from services.file_manager import file_manager

router = APIRouter()


@router.post("/upload")
async def upload_file(
    pool_type: str = Form(...),
    name: str = Form(...),
    file: UploadFile = File(...),
):
    """上传数据集文件"""
    upload_dir = settings.UPLOAD_DIR / pool_type / name
    file_path = await file_manager.save_upload(file, upload_dir)
    return {"filename": file.filename, "path": str(file_path)}
```

---

## Chunk 4: 前端骨架

**目标:** 建立 React + Vite + TypeScript + Tailwind + shadcn/ui 前端项目

**文件:**
- Create: `frontend/` 完整项目结构
- Create: `frontend/src/api/client.ts`
- Create: `frontend/src/types/index.ts`
- Create: `frontend/src/stores/appStore.ts`
- Create: `frontend/src/hooks/useWebSocket.ts`
- Create: `frontend/src/hooks/useJob.ts`

- [ ] **Step 1: 初始化 Vite React TypeScript 项目**

```bash
cd /Users/frontis/Downloads/data_pool_system
npm create vite@latest frontend -- --template react-ts
cd frontend
npm install
npm install -D tailwindcss@latest postcss autoprefixer
npx tailwindcss init -p
npm install react-router-dom @tanstack/react-query axios zustand lucide-react
npm install recharts
```

- [ ] **Step 2: 配置 Tailwind**

```js
// tailwind.config.js
/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        primary: { DEFAULT: '#2563EB', 600: '#1D4ED8', 700: '#1E40AF' },
        accent: { DEFAULT: '#F97316' },
      },
      fontFamily: {
        sans: ['Fira Sans', 'system-ui', 'sans-serif'],
        mono: ['Fira Code', 'monospace'],
      },
    },
  },
  plugins: [],
}
```

- [ ] **Step 3: 配置 API 客户端**

```typescript
// src/api/client.ts
import axios from 'axios';

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000/api';

const client = axios.create({
  baseURL: API_BASE,
  timeout: 30000,
});

client.interceptors.response.use(
  (response) => response,
  (error) => {
    console.error('API Error:', error);
    return Promise.reject(error);
  }
);

export default client;

// API methods
export const api = {
  // Datasets
  listDatasets: (params?: { pool_type?: string; status?: string; page?: number }) =>
    client.get('/datasets', { params }),
  uploadDataset: (formData: FormData) =>
    client.post('/datasets/upload', formData, { headers: { 'Content-Type': 'multipart/form-data' } }),
  getDataset: (id: string) => client.get(`/datasets/${id}`),
  deleteDataset: (id: string) => client.delete(`/datasets/${id}`),
  previewDataset: (id: string) => client.get(`/datasets/${id}/preview`),

  // Jobs
  createJob: (datasetId: string, poolName: string, phase: string) =>
    client.post('/jobs', null, { params: { dataset_id: datasetId, pool_name: poolName, phase } }),
  listJobs: (params?: { status?: string; page?: number }) => client.get('/jobs', { params }),
  getJob: (id: string) => client.get(`/jobs/${id}`),
  cancelJob: (id: string) => client.delete(`/jobs/${id}`),

  // Pools
  listPools: () => client.get('/pools'),
  getPool: (name: string) => client.get(`/pools/${name}`),
  getDistribution: (name: string) => client.get(`/pools/${name}/distribution`),
  mergePools: (poolNames: string[]) => client.post('/pools/merge', null, { params: { pool_names: poolNames } }),

  // Health
  health: () => client.get('/health'),
};
```

- [ ] **Step 4: 创建 TypeScript 类型**

```typescript
// src/types/index.ts
export interface Dataset {
  id: string;
  name: string;
  pool_type: string;
  source_format: string;
  raw_path: string;
  status: 'raw' | 'unified' | 'filtered' | 'split' | 'final';
  image_count: number;
  class_count: number;
  created_at: string;
  updated_at: string;
}

export interface Job {
  id: string;
  dataset_id: string;
  pool_name: string;
  phase: string;
  status: 'pending' | 'running' | 'completed' | 'failed' | 'cancelled';
  progress: number;
  error_message?: string;
  result_summary?: Record<string, any>;
  created_at: string;
  started_at?: string;
  completed_at?: string;
}

export interface Pool {
  name: string;
  has_data: boolean;
  path: string;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export type WSMessage =
  | { type: 'progress'; job_id: string; progress: number; phase: string; message: string }
  | { type: 'phase_complete'; job_id: string; phase: string; summary?: any }
  | { type: 'completed'; job_id: string; result?: any }
  | { type: 'failed'; job_id: string; error: string }
  | { type: 'ping' }
  | { type: 'subscribed'; job_id: string };
```

- [ ] **Step 5: 创建 Zustand Store**

```typescript
// src/stores/appStore.ts
import { create } from 'zustand';
import { Dataset, Job, Pool } from '../types';

interface AppState {
  datasets: Dataset[];
  jobs: Job[];
  pools: Pool[];
  currentDataset: Dataset | null;
  currentJob: Job | null;

  setDatasets: (datasets: Dataset[]) => void;
  setJobs: (jobs: Job[]) => void;
  setPools: (pools: Pool[]) => void;
  setCurrentDataset: (dataset: Dataset | null) => void;
  setCurrentJob: (job: Job | null) => void;
  updateJob: (job: Job) => void;
}

export const useAppStore = create<AppState>((set) => ({
  datasets: [],
  jobs: [],
  pools: [],
  currentDataset: null,
  currentJob: null,

  setDatasets: (datasets) => set({ datasets }),
  setJobs: (jobs) => set({ jobs }),
  setPools: (pools) => set({ pools }),
  setCurrentDataset: (dataset) => set({ currentDataset: dataset }),
  setCurrentJob: (job) => set({ currentJob: job }),
  updateJob: (job) =>
    set((state) => ({
      jobs: state.jobs.map((j) => (j.id === job.id ? job : j)),
      currentJob: state.currentJob?.id === job.id ? job : state.currentJob,
    })),
}));
```

- [ ] **Step 6: 创建 useWebSocket Hook**

```typescript
// src/hooks/useWebSocket.ts
import { useEffect, useRef, useCallback } from 'react';
import { WSMessage } from '../types';
import { useAppStore } from '../stores/appStore';

const WS_URL = import.meta.env.VITE_WS_URL || 'ws://localhost:8000/api';

export function useWebSocket(jobId: string | null, onMessage?: (msg: WSMessage) => void) {
  const wsRef = useRef<WebSocket | null>(null);
  const updateJob = useAppStore((s) => s.updateJob);

  const connect = useCallback(() => {
    if (!jobId) return;
    const ws = new WebSocket(`${WS_URL}/jobs/${jobId}/stream`);
    wsRef.current = ws;

    ws.onopen = () => {
      console.log('WS connected');
    };

    ws.onmessage = (event) => {
      const msg: WSMessage = JSON.parse(event.data);
      if (msg.type === 'progress' || msg.type === 'completed' || msg.type === 'failed') {
        // 同步更新 store
        fetch(`/api/jobs/${jobId}`).then((r) => r.json()).then((job) => {
          updateJob(job);
        });
      }
      onMessage?.(msg);
    };

    ws.onclose = () => {
      console.log('WS disconnected');
    };

    return () => ws.close();
  }, [jobId]);

  useEffect(() => {
    const cleanup = connect();
    return () => cleanup;
  }, [connect]);

  return wsRef.current;
}
```

---

## Chunk 5: 前端页面实现

**目标:** 实现所有前端页面组件

**文件:**
- Create: `frontend/src/pages/Dashboard.tsx`
- Create: `frontend/src/pages/DatasetList.tsx`
- Create: `frontend/src/pages/DatasetDetail.tsx`
- Create: `frontend/src/pages/JobList.tsx`
- Create: `frontend/src/pages/JobDetail.tsx`
- Create: `frontend/src/pages/PoolList.tsx`
- Create: `frontend/src/components/ProgressCard.tsx`
- Create: `frontend/src/components/JobProgress.tsx`
- Create: `frontend/src/components/Navbar.tsx`
- Modify: `frontend/src/App.tsx` (路由配置)
- Modify: `frontend/src/main.tsx`

- [ ] **Step 1: 创建 Navbar 组件**

```tsx
// src/components/Navbar.tsx
import { Link, useLocation } from 'react-router-dom';
import { Database, Layers, ListTodo, Settings } from 'lucide-react';

const navItems = [
  { to: '/', icon: Database, label: '数据集' },
  { to: '/jobs', icon: ListTodo, label: '任务' },
  { to: '/pools', icon: Layers, label: '类别池' },
];

export function Navbar() {
  const location = useLocation();
  return (
    <nav className="h-14 bg-white border-b border-slate-200 flex items-center px-6 gap-6">
      <div className="font-semibold text-lg text-primary">AutoVD</div>
      {navItems.map(({ to, icon: Icon, label }) => (
        <Link
          key={to}
          to={to}
          className={`flex items-center gap-2 text-sm font-medium transition-colors ${
            location.pathname === to ? 'text-primary' : 'text-slate-600 hover:text-slate-900'
          }`}
        >
          <Icon className="w-4 h-4" />
          {label}
        </Link>
      ))}
    </nav>
  );
}
```

- [ ] **Step 2: 创建 Dashboard 页面**

```tsx
// src/pages/Dashboard.tsx
import { useQuery } from '@tanstack/react-query';
import { api } from '../api/client';
import { Activity, Database, ListTodo, CheckCircle } from 'lucide-react';

export function Dashboard() {
  const { data: datasets } = useQuery({ queryKey: ['datasets'], queryFn: () => api.listDatasets() });
  const { data: jobs } = useQuery({ queryKey: ['jobs'], queryFn: () => api.listJobs() });
  const { data: pools } = useQuery({ queryKey: ['pools'], queryFn: () => api.listPools() });

  const stats = [
    { label: '数据集', value: datasets?.data?.total ?? 0, icon: Database, color: 'text-blue-600' },
    { label: '进行中任务', value: jobs?.data?.items?.filter((j: any) => j.status === 'running').length ?? 0, icon: Activity, color: 'text-orange-500' },
    { label: '已完成任务', value: jobs?.data?.items?.filter((j: any) => j.status === 'completed').length ?? 0, icon: CheckCircle, color: 'text-green-600' },
    { label: '类别池', value: pools?.data?.pools?.length ?? 0, icon: ListTodo, color: 'text-purple-600' },
  ];

  return (
    <div className="p-6 space-y-6">
      <h1 className="text-2xl font-bold text-slate-900">概览</h1>
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        {stats.map(({ label, value, icon: Icon, color }) => (
          <div key={label} className="bg-white rounded-lg border border-slate-200 p-5 flex items-center gap-4">
            <div className={`${color}`}><Icon className="w-8 h-8" /></div>
            <div>
              <div className="text-2xl font-bold">{value}</div>
              <div className="text-sm text-slate-500">{label}</div>
            </div>
          </div>
        ))}
      </div>
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <RecentDatasets />
        <RecentJobs />
      </div>
    </div>
  );
}

function RecentDatasets() {
  const { data } = useQuery({ queryKey: ['datasets'], queryFn: () => api.listDatasets() });
  const items = data?.data?.items?.slice(0, 5) ?? [];
  return (
    <div className="bg-white rounded-lg border border-slate-200 p-5">
      <h2 className="font-semibold mb-4">最近数据集</h2>
      {items.length === 0 ? <p className="text-sm text-slate-400">暂无数据集</p> : (
        <div className="space-y-3">
          {items.map((ds: any) => (
            <div key={ds.id} className="flex justify-between items-center text-sm">
              <span className="font-medium">{ds.name}</span>
              <span className="text-slate-500">{ds.pool_type} · {ds.source_format}</span>
              <span className="px-2 py-0.5 rounded-full text-xs bg-slate-100">{ds.status}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function RecentJobs() {
  const { data } = useQuery({ queryKey: ['jobs'], queryFn: () => api.listJobs() });
  const items = data?.data?.items?.slice(0, 5) ?? [];
  return (
    <div className="bg-white rounded-lg border border-slate-200 p-5">
      <h2 className="font-semibold mb-4">最近任务</h2>
      {items.length === 0 ? <p className="text-sm text-slate-400">暂无任务</p> : (
        <div className="space-y-3">
          {items.map((job: any) => (
            <div key={job.id} className="flex justify-between items-center text-sm">
              <span className="font-medium">{job.pool_name} · Phase {job.phase}</span>
              <span className={`px-2 py-0.5 rounded-full text-xs ${
                job.status === 'completed' ? 'bg-green-100 text-green-700' :
                job.status === 'running' ? 'bg-orange-100 text-orange-700' :
                'bg-slate-100 text-slate-700'
              }`}>{job.status}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
```

- [ ] **Step 3: 创建 DatasetList 页面**

```tsx
// src/pages/DatasetList.tsx
import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { api } from '../api/client';
import { Upload, Trash2, Eye } from 'lucide-react';
import { Link } from 'react-router-dom';

export function DatasetList() {
  const [filter, setFilter] = useState({ pool_type: '', status: '' });
  const { data, isLoading } = useQuery({
    queryKey: ['datasets', filter],
    queryFn: () => api.listDatasets(filter),
  });
  const queryClient = useQueryClient();
  const deleteMutation = useMutation({
    mutationFn: (id: string) => api.deleteDataset(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['datasets'] }),
  });

  return (
    <div className="p-6 space-y-4">
      <div className="flex justify-between items-center">
        <h1 className="text-2xl font-bold">数据集</h1>
        <Link to="/datasets/new" className="flex items-center gap-2 px-4 py-2 bg-primary text-white rounded-lg text-sm font-medium hover:bg-primary-600">
          <Upload className="w-4 h-4" /> 上传数据集
        </Link>
      </div>
      <div className="flex gap-4">
        <select className="border rounded px-3 py-1.5 text-sm" value={filter.pool_type} onChange={(e) => setFilter({ ...filter, pool_type: e.target.value })}>
          <option value="">全部类型</option>
          <option value="fire">Fire</option>
          <option value="hardhat">Hardhat</option>
          <option value="vest">Vest</option>
        </select>
        <select className="border rounded px-3 py-1.5 text-sm" value={filter.status} onChange={(e) => setFilter({ ...filter, status: e.target.value })}>
          <option value="">全部状态</option>
          <option value="raw">Raw</option>
          <option value="unified">Unified</option>
          <option value="filtered">Filtered</option>
          <option value="split">Split</option>
          <option value="final">Final</option>
        </select>
      </div>
      {isLoading ? <p className="text-slate-400">加载中...</p> : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {data?.data?.items?.map((ds: any) => (
            <div key={ds.id} className="bg-white rounded-lg border border-slate-200 p-4 space-y-3">
              <div className="flex justify-between">
                <div className="font-semibold">{ds.name}</div>
                <span className="text-xs px-2 py-0.5 rounded bg-slate-100">{ds.source_format}</span>
              </div>
              <div className="flex gap-4 text-sm text-slate-500">
                <span>{ds.pool_type}</span>
                <span>{ds.image_count} 张图</span>
                <span>{ds.class_count} 类</span>
              </div>
              <div className="flex gap-2">
                <Link to={`/datasets/${ds.id}`} className="flex items-center gap-1 text-sm text-primary hover:underline">
                  <Eye className="w-3 h-3" /> 查看
                </Link>
                <button onClick={() => deleteMutation.mutate(ds.id)} className="flex items-center gap-1 text-sm text-red-500 hover:underline">
                  <Trash2 className="w-3 h-3" /> 删除
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
```

- [ ] **Step 4: 创建 JobList 和 JobDetail 页面（含实时进度）**

```tsx
// src/pages/JobList.tsx
import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { api } from '../api/client';
import { Link } from 'react-router-dom';
import { Activity, CheckCircle, XCircle, Clock } from 'lucide-react';

const statusConfig = {
  pending: { icon: Clock, color: 'bg-slate-100 text-slate-700', label: '等待' },
  running: { icon: Activity, color: 'bg-orange-100 text-orange-700', label: '运行中' },
  completed: { icon: CheckCircle, color: 'bg-green-100 text-green-700', label: '完成' },
  failed: { icon: XCircle, color: 'bg-red-100 text-red-700', label: '失败' },
  cancelled: { icon: XCircle, color: 'bg-slate-100 text-slate-500', label: '已取消' },
};

export function JobList() {
  const [filter, setFilter] = useState('');
  const { data, isLoading } = useQuery({ queryKey: ['jobs', filter], queryFn: () => api.listJobs({ status: filter || undefined }) });

  return (
    <div className="p-6 space-y-4">
      <h1 className="text-2xl font-bold">任务列表</h1>
      <div className="flex gap-2">
        {['', 'pending', 'running', 'completed', 'failed'].map((s) => (
          <button key={s} onClick={() => setFilter(s)} className={`px-3 py-1.5 rounded text-sm ${filter === s ? 'bg-primary text-white' : 'bg-slate-100 text-slate-700'}`}>
            {s || '全部'}
          </button>
        ))}
      </div>
      {isLoading ? <p className="text-slate-400">加载中...</p> : (
        <div className="space-y-3">
          {data?.data?.items?.map((job: any) => {
            const cfg = statusConfig[job.status as keyof typeof statusConfig] || statusConfig.pending;
            const Icon = cfg.icon;
            return (
              <div key={job.id} className="bg-white rounded-lg border border-slate-200 p-4 flex items-center justify-between">
                <div className="flex items-center gap-3">
                  <Icon className="w-5 h-5" />
                  <div>
                    <div className="font-medium">{job.pool_name} · Phase {job.phase}</div>
                    <div className="text-sm text-slate-500">{new Date(job.created_at).toLocaleString()}</div>
                  </div>
                </div>
                <div className="flex items-center gap-4">
                  {job.status === 'running' && (
                    <div className="w-32">
                      <div className="h-2 bg-slate-100 rounded-full overflow-hidden">
                        <div className="h-full bg-primary transition-all" style={{ width: `${job.progress}%` }} />
                      </div>
                      <div className="text-xs text-slate-500 text-right mt-0.5">{job.progress}%</div>
                    </div>
                  )}
                  <span className={`px-2 py-1 rounded-full text-xs ${cfg.color}`}>{cfg.label}</span>
                  <Link to={`/jobs/${job.id}`} className="text-sm text-primary hover:underline">详情</Link>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
```

- [ ] **Step 5: 创建 JobDetail 页面（含 WebSocket 进度）**

```tsx
// src/pages/JobDetail.tsx
import { useParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { api } from '../api/client';
import { useWebSocket } from '../hooks/useWebSocket';
import { useEffect, useState } from 'react';
import { CheckCircle, XCircle, Clock, Activity } from 'lucide-react';

export function JobDetail() {
  const { id } = useParams<{ id: string }>();
  const { data, refetch } = useQuery({ queryKey: ['job', id], queryFn: () => api.getJob(id!) });
  const job = data?.data;
  const [wsMessage, setWsMessage] = useState<string>('');

  useWebSocket(id!, (msg) => {
    if (msg.type === 'progress') setWsMessage(msg.message);
    if (msg.type === 'completed' || msg.type === 'failed') refetch();
  });

  if (!job) return <div className="p-6">加载中...</div>;

  const statusIcon = { pending: Clock, running: Activity, completed: CheckCircle, failed: XCircle }[job.status] || Clock;
  const Icon = statusIcon;

  return (
    <div className="p-6 space-y-6 max-w-2xl">
      <h1 className="text-2xl font-bold">任务详情</h1>
      <div className="bg-white rounded-lg border border-slate-200 p-6 space-y-4">
        <div className="flex items-center gap-3">
          <Icon className="w-6 h-6 text-slate-600" />
          <div>
            <div className="font-semibold">{job.pool_name} · Phase {job.phase}</div>
            <div className="text-sm text-slate-500">{job.status} · {job.progress}%</div>
          </div>
        </div>
        {job.status === 'running' && (
          <div>
            <div className="h-3 bg-slate-100 rounded-full overflow-hidden">
              <div className="h-full bg-primary transition-all duration-500" style={{ width: `${job.progress}%` }} />
            </div>
            <div className="mt-2 text-sm text-slate-600">{wsMessage || '处理中...'}</div>
          </div>
        )}
        <div className="grid grid-cols-2 gap-4 text-sm">
          <div><span className="text-slate-500">创建时间:</span> {new Date(job.created_at).toLocaleString()}</div>
          {job.started_at && <div><span className="text-slate-500">开始时间:</span> {new Date(job.started_at).toLocaleString()}</div>}
          {job.completed_at && <div><span className="text-slate-500">完成时间:</span> {new Date(job.completed_at).toLocaleString()}</div>}
        </div>
        {job.error_message && (
          <div className="p-3 bg-red-50 border border-red-200 rounded text-sm text-red-700 font-mono">{job.error_message}</div>
        )}
      </div>
    </div>
  );
}
```

- [ ] **Step 6: 创建 PoolList 页面**

```tsx
// src/pages/PoolList.tsx
import { useQuery } from '@tanstack/react-query';
import { api } from '../api/client';
import { Layers, ChevronRight } from 'lucide-react';
import { Link } from 'react-router-dom';

export function PoolList() {
  const { data } = useQuery({ queryKey: ['pools'], queryFn: () => api.listPools() });

  return (
    <div className="p-6 space-y-4">
      <h1 className="text-2xl font-bold">类别池</h1>
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {data?.data?.pools?.map((pool: any) => (
          <Link key={pool.name} to={`/pools/${pool.name}`} className="bg-white rounded-lg border border-slate-200 p-5 flex items-center justify-between hover:border-primary transition-colors">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 bg-primary/10 rounded flex items-center justify-center">
                <Layers className="w-5 h-5 text-primary" />
              </div>
              <div>
                <div className="font-semibold capitalize">{pool.name}</div>
                <div className="text-sm text-slate-500">{pool.has_data ? '已有数据' : '暂无数据'}</div>
              </div>
            </div>
            <ChevronRight className="w-5 h-5 text-slate-400" />
          </Link>
        ))}
      </div>
    </div>
  );
}
```

- [ ] **Step 7: 配置路由**

```tsx
// src/App.tsx
import { BrowserRouter, Routes, Route } from 'react-router-dom';
import { Navbar } from './components/Navbar';
import { Dashboard } from './pages/Dashboard';
import { DatasetList } from './pages/DatasetList';
import { JobList } from './pages/JobList';
import { JobDetail } from './pages/JobDetail';
import { PoolList } from './pages/PoolList';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';

const queryClient = new QueryClient();

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <div className="min-h-screen bg-slate-50">
          <Navbar />
          <Routes>
            <Route path="/" element={<Dashboard />} />
            <Route path="/datasets" element={<DatasetList />} />
            <Route path="/datasets/:id" element={<DatasetList />} />
            <Route path="/jobs" element={<JobList />} />
            <Route path="/jobs/:id" element={<JobDetail />} />
            <Route path="/pools" element={<PoolList />} />
          </Routes>
        </div>
      </BrowserRouter>
    </QueryClientProvider>
  );
}
```

---

## Chunk 6: 端到端集成与配置

**目标:** 确保前后端联调正常，添加 docker-compose 一键启动

**文件:**
- Create: `docker-compose.yml`
- Create: `frontend/.env.example`
- Create: `backend/.env.example`
- Modify: `frontend/vite.config.ts` (代理配置)
- Modify: `frontend/src/api/client.ts` (修正 import)

- [ ] **Step 1: 配置 Vite 代理**

```ts
// vite.config.ts
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
    },
  },
});
```

- [ ] **Step 2: 创建 docker-compose.yml**

```yaml
version: '3.8'
services:
  backend:
    build:
      context: ./backend
      dockerfile: Dockerfile
    ports:
      - "8000:8000"
    volumes:
      - ./data_pool:/app/data_pool
      - ./uploads:/app/uploads
    environment:
      - DATA_ROOT=/app/data_pool
      - UPLOAD_DIR=/app/uploads
    command: uvicorn main:app --host 0.0.0.0 --port 8000 --reload

  frontend:
    build:
      context: ./frontend
      dockerfile: Dockerfile
    ports:
      - "5173:5173"
    environment:
      - VITE_API_URL=/api
      - VITE_WS_URL=ws://localhost:8000/api
    volumes:
      - ./frontend:/app
      - /app/node_modules
    command: npm run dev -- --host
```

- [ ] **Step 3: 创建 backend/Dockerfile**

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
```

- [ ] **Step 4: 创建 frontend/Dockerfile**

```dockerfile
FROM node:20-alpine
WORKDIR /app
COPY package*.json ./
RUN npm install
COPY . .
EXPOSE 5173
```

- [ ] **Step 5: 修正 frontend/src/api/client.ts 的 import**

```typescript
// 确认 API_BASE 和 client 定义正确...
```

- [ ] **Step 6: 验证前后端能启动**

```bash
# 后端
cd backend && uvicorn main:app --reload --port 8000 &
# 前端
cd frontend && npm run dev &
```

---

## Chunk 7: 最终测试与验证

**目标:** 运行 pytest 验证后端，验证前端构建

- [ ] **Step 1: 运行后端测试**

```bash
cd /Users/frontis/Downloads/data_pool_system
source .venv/bin/activate
cd backend
pip install pytest pytest-asyncio httpx -q
python -c "import sys; sys.path.insert(0, '..'); from core.database import engine; print('DB OK')"
```

- [ ] **Step 2: 验证前端构建**

```bash
cd frontend
npm run build
# 期望: 构建成功，dist/ 目录生成
```

---

## 执行顺序

1. **Chunk 1** → 后端骨架（必须先完成）
2. **Chunk 2** → 数据集 CRUD（依赖 Chunk 1）
3. **Chunk 3** → 任务管理 API（依赖 Chunk 1+2）
4. **Chunk 4** → 前端骨架（独立于后端，可并行）
5. **Chunk 5** → 前端页面（依赖 Chunk 4）
6. **Chunk 6** → 集成配置（依赖 Chunk 1+5）
7. **Chunk 7** → 验证

**并行建议:**
- 后端 Chunk 1-3 可用一个 agent
- 前端 Chunk 4-5 可用另一个 agent
- Chunk 6-7 在两者完成后执行
