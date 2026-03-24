"""Pool management API"""
import sys
from pathlib import Path
from typing import Optional, List, Dict, Any

sys.path.insert(0, str(Path(__file__).parent.parent))

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel

from core.database import get_db
from core.models import Dataset
from core.config import settings
from pipeline.utils.config import load_config

router = APIRouter()


# DedupConfig models
class DedupMethodConfig(BaseModel):
    id: str
    enabled: bool = False
    params: Dict[str, Any] = {}


class DedupConfig(BaseModel):
    methods: List[DedupMethodConfig] = []
    combination_strategy: str = "all"


class MergeRequest(BaseModel):
    dataset_names: List[str]
    merged_name: str
    dedup: bool = True
    train_ratio: float = 0.7
    val_ratio: float = 0.2
    test_ratio: float = 0.1
    dedup_config: Optional[DedupConfig] = None

# Get data_root from config.yaml (same as pool_manager)
PROJECT_ROOT = Path(__file__).parent.parent.parent
config = load_config(str(PROJECT_ROOT / "config.yaml"))


@router.get("/pools")
async def list_pools(db: AsyncSession = Depends(get_db)):
    """
    列出所有池（扫描 data_pool/pool_* 目录）。
    类别优先从 class_registry/pool_classes.txt 读取，否则从 datasets 的 detected_classes 推断。
    """
    data_root = PROJECT_ROOT / config["data_root"]  # Use config's data_root (data_pool)
    if not data_root.exists():
        return {"pools": []}

    pools = []
    for pool_dir in sorted(data_root.iterdir()):
        if not pool_dir.name.startswith("pool_"):
            continue
        pool_name = pool_dir.name  # e.g. "pool_fire-smoke"

        # 读取类别
        class_file = pool_dir / "class_registry" / "pool_classes.txt"
        if class_file.exists():
            classes = [c.strip() for c in class_file.read_text().splitlines() if c.strip()]
        else:
            # 从 datasets 反推
            result = await db.execute(
                select(Dataset).where(Dataset.pool_name == pool_name)
            )
            datasets = result.scalars().all()
            all_classes = set()
            for ds in datasets:
                if ds.detected_classes:
                    all_classes.update(ds.detected_classes)
            classes = sorted(all_classes)

        # 统计 filtered/ 图片数
        filtered_dir = pool_dir / "filtered"
        image_count = 0
        if filtered_dir.exists():
            for img_dir in filtered_dir.rglob("images"):
                image_count += len(list(img_dir.glob("*.jpg"))) + len(list(img_dir.glob("*.png")))

        # 判断池状态
        has_final = (pool_dir / "dataset_final").exists()
        has_filtered = filtered_dir.exists()
        status = "final" if has_final else "filtered" if has_filtered else "empty"

        pools.append({
            "name": pool_name,
            "classes": classes,
            "image_count": image_count,
            "status": status,
        })

    return {"pools": pools}


@router.get("/pools/{pool_name}")
async def get_pool(pool_name: str, db: AsyncSession = Depends(get_db)):
    """获取指定池的详细信息"""
    pool_dir = PROJECT_ROOT / config["data_root"] / pool_name
    if not pool_dir.exists():
        raise HTTPException(404, "Pool not found")

    # 类别
    class_file = pool_dir / "class_registry" / "pool_classes.txt"
    if class_file.exists():
        classes = [c.strip() for c in class_file.read_text().splitlines() if c.strip()]
    else:
        result = await db.execute(select(Dataset).where(Dataset.pool_name == pool_name))
        datasets = result.scalars().all()
        all_classes = set()
        for ds in datasets:
            if ds.detected_classes:
                all_classes.update(ds.detected_classes)
        classes = sorted(all_classes)

    # 关联的数据集
    result = await db.execute(select(Dataset).where(Dataset.pool_name == pool_name))
    datasets = result.scalars().all()
    dataset_list = [{
        "id": ds.id,
        "name": ds.name,
        "source_format": ds.source_format,
        "status": ds.status,
        "image_count": ds.image_count,
    } for ds in datasets]

    return {
        "name": pool_name,
        "classes": classes,
        "datasets": dataset_list,
    }


@router.get("/pools/{pool_name}/distribution")
async def get_pool_distribution(pool_name: str):
    """
    读取池内 filtered/ 目录，统计各类别的图片数量分布。
    通过扫描 labels/ 目录下 txt 文件中的 class_id 来统计。
    """
    import collections

    pool_dir = PROJECT_ROOT / config["data_root"] / pool_name
    if not pool_dir.exists():
        raise HTTPException(404, "Pool not found")

    filtered_dir = pool_dir / "filtered"
    if not filtered_dir.exists():
        raise HTTPException(404, "No filtered data yet, please run Phase 1-2 first")

    # 读取全局类别列表
    class_file = pool_dir / "class_registry" / "pool_classes.txt"
    if class_file.exists():
        class_names = [c.strip() for c in class_file.read_text().splitlines() if c.strip()]
    else:
        # 尝试从 datasets 推断
        class_names = []

    distribution = collections.defaultdict(int)
    for label_file in filtered_dir.rglob("labels/*.txt"):
        try:
            for line in label_file.read_text().splitlines():
                parts = line.strip().split()
                if parts:
                    cid = int(parts[0])
                    if cid < len(class_names):
                        distribution[class_names[cid]] += 1
                    else:
                        distribution[f"class_{cid}"] += 1
        except Exception:
            pass

    return {
        "pool_name": pool_name,
        "distribution": dict(distribution),
        "total": sum(distribution.values()),
    }


@router.post("/pools/{pool_name}/trigger-phase34")
async def trigger_phase34(pool_name: str, db: AsyncSession = Depends(get_db)):
    """
    为指定池触发 Phase 3（类别映射+拆分）和 Phase 4（输出）。
    返回一个 Job 对象供前端追踪。
    """
    from core.models import Job, JobStatus
    from services.pipeline_runner import start_job_background
    from fastapi import BackgroundTasks

    pool_dir = PROJECT_ROOT / config["data_root"] / pool_name
    if not pool_dir.exists():
        raise HTTPException(404, "Pool not found")

    filtered_dir = pool_dir / "filtered"
    if not filtered_dir.exists():
        raise HTTPException(400, "Filtered data not found, please run Phase 1-2 first")

    # 找一个关联的 dataset 来创建 job
    result = await db.execute(
        select(Dataset).where(Dataset.pool_name == pool_name).order_by(Dataset.created_at.desc())
    )
    dataset = result.scalar_one_or_none()
    if not dataset:
        raise HTTPException(400, "No dataset found for this pool")

    # 检查是否有正在运行的 Phase 3/4 job
    existing = await db.execute(
        select(Job).where(
            Job.pool_name == pool_name,
            Job.phase.in_(["3", "4", "all"]),
            Job.status == JobStatus.RUNNING.value,
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(409, "该池已有 Phase 3/4 任务在运行")

    # 创建 Phase 3+4 job（使用 Phase "all" 来跑 3+4）
    job = Job(
        dataset_id=dataset.id,
        pool_name=pool_name,
        phase="all",
        status=JobStatus.PENDING.value,
    )
    db.add(job)
    await db.commit()
    await db.refresh(job)

    # 在后台运行（简化版：直接触发，不走 BackgroundTasks）
    # 实际生产中应该用 BackgroundTasks
    return {"job_id": job.id, "pool_name": pool_name, "phase": "3-4"}


@router.post("/pools/merge")
async def merge_pools(request: MergeRequest, db: AsyncSession = Depends(get_db)):
    """
    合并多个池的 filtered 数据生成统一的训练集。
    """
    from pipeline.merge.merger import DatasetMerger

    pool_dirs = []
    for name in request.dataset_names:
        pool_dir = PROJECT_ROOT / config["data_root"] / name
        if not pool_dir.exists():
            raise HTTPException(404, f"Pool not found: {name}")
        pool_dirs.append(pool_dir)

    merger = DatasetMerger(config={"data_root": str(PROJECT_ROOT / config["data_root"])}, logger=None)
    merge_dir = merger.merge(
        request.dataset_names,
        merged_name=request.merged_name,
        dedup=request.dedup,
        train_ratio=request.train_ratio,
        val_ratio=request.val_ratio,
        test_ratio=request.test_ratio,
        dedup_config=request.dedup_config,
    )

    return {"message": "Merge completed", "output_dir": str(merge_dir)}
