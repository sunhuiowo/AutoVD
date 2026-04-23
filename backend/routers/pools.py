"""Pool management API"""
import sys
import time
import asyncio
from pathlib import Path
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, HTTPException, Query, BackgroundTasks
from pydantic import BaseModel

sys.path.insert(0, str(Path(__file__).parent.parent))

from services.pool_manager import pool_manager
from pipeline.utils.config import load_config
from pipeline.filter.quality_filter import QualityFilter

router = APIRouter()

PROJECT_ROOT = Path(__file__).parent.parent.parent
config = load_config(str(PROJECT_ROOT / "config.yaml"))

# Filter task storage for async progress tracking
filter_tasks: dict = {}


# DedupConfig models
class DedupMethodConfig(BaseModel):
    id: str
    enabled: bool = False
    params: Dict[str, Any] = {}


class DedupConfig(BaseModel):
    methods: List[DedupMethodConfig] = []
    combination_strategy: str = "all"


class BBoxResponse(BaseModel):
    class_id: int
    class_name: str
    cx: float
    cy: float
    w: float
    h: float


class ImageAnnotationResponse(BaseModel):
    image_name: str
    image_path: str
    width: int
    height: int
    bboxes: List[BBoxResponse]


@router.get("/pools")
async def list_pools() -> dict:
    """List all class data pools"""
    pools = pool_manager.get_all_pools()
    return {"items": pools, "total": len(pools)}


@router.get("/pools/{pool_name}")
async def get_pool(pool_name: str) -> dict:
    """Get pool details"""
    pool = pool_manager.get_pool(pool_name)
    if not pool:
        raise HTTPException(404, f"Pool '{pool_name}' not found")
    return pool


@router.get("/pools/{pool_name}/images")
async def get_pool_images(
    pool_name: str,
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
) -> dict:
    """Get images with annotations from a pool (paginated)"""
    pool = pool_manager.get_pool(pool_name)
    if not pool:
        raise HTTPException(404, f"Pool '{pool_name}' not found")

    images = pool_manager.get_pool_images(pool_name, offset=offset, limit=limit)
    total = pool_manager.get_pool_image_count(pool_name)

    return {
        "items": [
            ImageAnnotationResponse(
                image_name=img.image_name,
                image_path=img.image_path,
                width=img.width,
                height=img.height,
                bboxes=[BBoxResponse(**bbox.__dict__) for bbox in img.bboxes],
            )
            for img in images
        ],
        "total": total,
        "offset": offset,
        "limit": limit,
    }


@router.get("/pools/{pool_name}/merged/{merged_name}/images")
async def get_merged_images(
    pool_name: str,
    merged_name: str,
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
) -> dict:
    """Get images from a merged dataset (paginated)"""
    images = pool_manager.get_merged_images(pool_name, merged_name, offset=offset, limit=limit)
    total = pool_manager.get_merged_image_count(pool_name, merged_name)

    return {
        "items": [
            ImageAnnotationResponse(
                image_name=img.image_name,
                image_path=img.image_path,
                width=img.width,
                height=img.height,
                bboxes=[BBoxResponse(**bbox.__dict__) for bbox in img.bboxes],
            )
            for img in images
        ],
        "total": total,
        "offset": offset,
        "limit": limit,
    }


@router.delete("/pools/{pool_name}")
async def delete_pool(pool_name: str) -> dict:
    """Delete a pool"""
    success = pool_manager.delete_pool(pool_name)
    if not success:
        raise HTTPException(404, f"Pool '{pool_name}' not found")
    return {"message": f"Pool '{pool_name}' deleted"}


@router.post("/pools/{pool_name}/filter")
async def filter_pool(
    pool_name: str,
    min_bbox_size: Optional[float] = Query(None, ge=0, le=1),
    max_bboxes_per_image: Optional[int] = Query(None, ge=1),
    dedup_config: Optional[DedupConfig] = None,
) -> dict:
    """Filter annotations in a pool, optionally with image dedup"""
    pool = pool_manager.get_pool(pool_name)
    if not pool:
        raise HTTPException(404, f"Pool '{pool_name}' not found")

    result = pool_manager.filter_pool(
        pool_name,
        min_bbox_size=min_bbox_size,
        max_bboxes_per_image=max_bboxes_per_image,
        dedup_config=dedup_config.model_dump() if dedup_config else None,
    )

    return {
        "message": f"Filtered pool '{pool_name}'",
        "removed_annotations": result["annotations_removed"],
        "removed_images": result["images_removed"],
    }


@router.delete("/pools/{pool_name}/datasets/{dataset_name}")
async def delete_pool_dataset(pool_name: str, dataset_name: str) -> dict:
    """Delete a dataset from a pool (both metadata and files)"""
    pool = pool_manager.get_pool(pool_name)
    if not pool:
        raise HTTPException(404, f"Pool '{pool_name}' not found")

    # Check if dataset exists in pool
    datasets = pool.get("datasets", [])
    if isinstance(datasets, list):
        dataset_exists = any(ds.get("name") == dataset_name for ds in datasets)
    else:
        dataset_exists = dataset_name in datasets

    if not dataset_exists:
        raise HTTPException(404, f"Dataset '{dataset_name}' not found in pool '{pool_name}'")

    success = pool_manager.remove_dataset_from_pool(pool_name, dataset_name)
    if not success:
        raise HTTPException(500, f"Failed to remove dataset '{dataset_name}'")

    return {"message": f"Dataset '{dataset_name}' removed from pool '{pool_name}'"}


class FilterDatasetRequest(BaseModel):
    min_width: Optional[int] = 320
    min_height: Optional[int] = 320
    blur_threshold: Optional[float] = 100.0
    brightness_min: Optional[int] = 30
    brightness_max: Optional[int] = 220
    dedup_enabled: bool = True
    dedup_config: Optional[DedupConfig] = None


@router.post("/pools/{pool_name}/datasets/{dataset_name}/filter")
async def filter_pool_dataset(
    pool_name: str,
    dataset_name: str,
    request: FilterDatasetRequest,
    background_tasks: BackgroundTasks,
) -> dict:
    """Filter a single dataset within a pool using quality filters - runs asynchronously"""
    pool = pool_manager.get_pool(pool_name)
    if not pool:
        raise HTTPException(404, f"Pool '{pool_name}' not found")

    # Check if dataset exists in pool
    datasets = pool.get("datasets", [])
    if isinstance(datasets, list):
        dataset_exists = any(ds.get("name") == dataset_name for ds in datasets)
    else:
        dataset_exists = dataset_name in datasets

    if not dataset_exists:
        raise HTTPException(404, f"Dataset '{dataset_name}' not found in pool '{pool_name}'")

    # Create task ID
    task_id = f"filter_{dataset_name}_{int(time.time() * 1000)}"

    # Build filter config from request
    filter_config = {
        "min_width": request.min_width or 320,
        "min_height": request.min_height or 320,
        "blur_threshold": request.blur_threshold or 100.0,
        "brightness_min": request.brightness_min or 30,
        "brightness_max": request.brightness_max or 220,
        "dedup_enabled": request.dedup_enabled,
        "dedup_config": request.dedup_config.model_dump() if request.dedup_config else None,
    }

    # Store initial task status with config
    filter_tasks[task_id] = {
        "status": "running",
        "dataset_name": dataset_name,
        "pool_name": pool_name,
        "message": "正在准备过滤任务...",
        "progress": {"current": 0, "total": 0, "phase": ""},
        "filter_config": filter_config,
    }

    # Start filtering in background
    background_tasks.add_task(
        _run_filter_background,
        task_id=task_id,
        pool_name=pool_name,
        dataset_name=dataset_name,
    )

    return {
        "message": "过滤任务已创建，正在后台执行",
        "task_id": task_id,
        "dataset_name": dataset_name,
        "pool_name": pool_name,
    }


async def _run_filter_background(task_id: str, pool_name: str, dataset_name: str):
    """Run filter in background with progress tracking"""
    import logging
    logger = logging.getLogger("datapool.filter")

    try:
        # Build progress callback
        def progress_callback(current, total, phase):
            phase_messages = {
                "filter_quality": "正在进行质量过滤...",
                "filter_dedup": "正在进行去重检测...",
                "filter_copy": "正在复制过滤后的文件...",
            }
            filter_tasks[task_id]["progress"] = {
                "current": current,
                "total": total,
                "phase": phase,
            }
            filter_tasks[task_id]["message"] = phase_messages.get(phase, phase)
            logger.info(f"[{task_id}] Progress: {current}/{total} ({phase})")

        # Load config and create filter
        cfg = load_config(str(PROJECT_ROOT / "config.yaml"))
        pool_root = pool_manager.pools_dir / f"pool_{pool_name}"

        # Get filter params from request (stored in task)
        filter_cfg = filter_tasks[task_id].get("filter_config", {})
        cfg["filter"] = {
            "min_width": filter_cfg.get("min_width", 320),
            "min_height": filter_cfg.get("min_height", 320),
            "blur_threshold": filter_cfg.get("blur_threshold", 100.0),
            "brightness_min": filter_cfg.get("brightness_min", 30),
            "brightness_max": filter_cfg.get("brightness_max", 220),
        }
        if filter_cfg.get("dedup_enabled") and filter_cfg.get("dedup_config"):
            dedup_cfg = filter_cfg["dedup_config"]
            # dedup_config is a dict with "methods" key containing list of method configs
            methods = dedup_cfg.get("methods", []) if isinstance(dedup_cfg, dict) else []
            phash_method = next((m for m in methods if m.get("id") == "phash"), None)
            if phash_method:
                cfg["dedup"] = {
                    "phash_hamming_threshold": phash_method.get("params", {}).get("hamming_threshold", 10)
                }
            else:
                cfg["dedup"] = {
                    "phash_hamming_threshold": 10
                }

        quality_filter = QualityFilter(pool_root, cfg, logger)
        results = quality_filter.filter_dataset(dataset_name, progress_callback=progress_callback)

        passed_count = sum(1 for r in results if r.passed)
        total_count = len(results)

        # Update task status
        filter_tasks[task_id] = {
            "status": "done",
            "dataset_name": dataset_name,
            "pool_name": pool_name,
            "message": f"过滤完成：{passed_count}/{total_count} 张图片通过",
            "result": {
                "total_images": total_count,
                "passed_images": passed_count,
                "removed_images": total_count - passed_count,
            },
        }

        # Update dataset status - keep image_count as unified count, add filtered_count
        from datetime import datetime
        from routers.datasets import _load_datasets, _save_datasets
        ds_registry = _load_datasets()
        if dataset_name in ds_registry:
            ds_registry[dataset_name]["status"] = "filtered"
            ds_registry[dataset_name]["filtered_at"] = datetime.utcnow().isoformat()
            # Keep original unified image_count, add filtered_count
            if "image_count" not in ds_registry[dataset_name]:
                 ds_registry[dataset_name]["image_count"] = passed_count  # fallback
            ds_registry[dataset_name]["filtered_count"] = passed_count
            _save_datasets(ds_registry)

        # Also update pool_manager metadata
        if pool_name in pool_manager.metadata:
            if "datasets" in pool_manager.metadata[pool_name]:
                # Keep unified image_count, add filtered_count for pool display
                unified_count = pool_manager.metadata[pool_name]["datasets"][dataset_name].get("image_count", passed_count)
                pool_manager.metadata[pool_name]["datasets"][dataset_name]["status"] = "filtered"
                pool_manager.metadata[pool_name]["datasets"][dataset_name]["filtered_at"] = datetime.utcnow().isoformat()
                pool_manager.metadata[pool_name]["datasets"][dataset_name]["image_count"] = unified_count  # Keep unified count
                pool_manager.metadata[pool_name]["datasets"][dataset_name]["filtered_count"] = passed_count
                pool_manager._save_metadata()

    except Exception as e:
        filter_tasks[task_id] = {
            "status": "error",
            "dataset_name": dataset_name,
            "pool_name": pool_name,
            "error": str(e),
            "message": f"过滤失败：{str(e)}",
        }


@router.get("/pools/filter/{task_id}/status")
async def get_filter_status(task_id: str) -> dict:
    """Get status of a filter task"""
    if task_id not in filter_tasks:
        raise HTTPException(404, f"Task '{task_id}' not found")
    return filter_tasks[task_id]


class MergeDatasetsRequest(BaseModel):
    dataset_names: List[str]
    merged_name: str
    dedup: bool = True
    train_ratio: float = 0.7
    val_ratio: float = 0.2
    test_ratio: float = 0.1


@router.post("/pools/{pool_name}/merge-datasets")
async def merge_pool_datasets(pool_name: str, request: MergeDatasetsRequest) -> dict:
    """Merge multiple datasets within the same pool"""
    from services.pool_merger import PoolDatasetMerger

    # 检查池是否存在
    pool = pool_manager.get_pool(pool_name)
    if not pool:
        raise HTTPException(404, f"Pool '{pool_name}' not found")

    # 检查数据集是否存在
    datasets = pool.get("datasets", [])
    dataset_names_in_pool = [ds["name"] for ds in datasets] if isinstance(datasets, list) else list(datasets.keys())

    for ds_name in request.dataset_names:
        if ds_name not in dataset_names_in_pool:
            raise HTTPException(400, f"数据集不存在: {ds_name}")

    if len(request.dataset_names) < 2:
        raise HTTPException(400, "至少需要选择2个数据集进行合并")

    merger = PoolDatasetMerger(pool_name, config)
    result = merger.merge_datasets(
        dataset_names=request.dataset_names,
        merged_name=request.merged_name,
        dedup=request.dedup,
        train_ratio=request.train_ratio,
        val_ratio=request.val_ratio,
        test_ratio=request.test_ratio,
    )

    return result


@router.get("/pools/{pool_name}/merged")
async def get_pool_merged(pool_name: str) -> dict:
    """Get list of merged datasets in a pool"""
    pool = pool_manager.get_pool(pool_name)
    if not pool:
        raise HTTPException(404, f"Pool '{pool_name}' not found")

    from services.pool_merger import PoolDatasetMerger
    merger = PoolDatasetMerger(pool_name, config)
    items = merger.get_merged_list()

    return {"items": items, "total": len(items)}


@router.delete("/pools/{pool_name}/merged/{merged_name}")
async def delete_pool_merged(pool_name: str, merged_name: str) -> dict:
    """Delete a merged dataset"""
    pool = pool_manager.get_pool(pool_name)
    if not pool:
        raise HTTPException(404, f"Pool '{pool_name}' not found")

    from services.pool_merger import PoolDatasetMerger
    merger = PoolDatasetMerger(pool_name, config)
    success = merger.delete_merged(merged_name)

    if not success:
        raise HTTPException(404, f"Merged dataset '{merged_name}' not found")

    return {"message": f"Merged dataset '{merged_name}' deleted"}


@router.get("/pools/{pool_name}/merged/{merged_name}/download")
async def download_merged_dataset(pool_name: str, merged_name: str):
    """Download merged dataset as a zip file"""
    import shutil
    import tempfile
    from fastapi.responses import FileResponse

    pool = pool_manager.get_pool(pool_name)
    if not pool:
        raise HTTPException(404, f"Pool '{pool_name}' not found")

    merged_path = pool_manager.pools_dir / f"pool_{pool_name}" / "merged" / merged_name
    if not merged_path.exists():
        raise HTTPException(404, f"Merged dataset '{merged_name}' not found")

    # Create zip in temp directory
    zip_path = tempfile.NamedTemporaryFile(delete=False, suffix='.zip')
    zip_path.close()

    shutil.make_archive(zip_path.name.replace('.zip', ''), 'zip', merged_path)

    return FileResponse(
        zip_path.name,
        filename=f"{merged_name}.zip",
        media_type="application/zip"
    )
