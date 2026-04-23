"""Conversion API - converts datasets to YOLO and adds to pools via Pipeline"""
import asyncio
import shutil
import time
from pathlib import Path
from typing import Optional
from fastapi import APIRouter, HTTPException, Query, BackgroundTasks
from pydantic import BaseModel

from services.pool_manager import pool_manager
from routers.datasets import _load_datasets, _save_datasets
from pipeline.utils.config import load_config, get_pool_root
from pipeline.utils.logger import setup_logger
from pipeline.ingest.converter import DataIngestor
from pipeline.filter.quality_filter import QualityFilter
from pipeline.utils.fileio import ensure_dir, list_images

# Project root (parent of backend/)
PROJECT_ROOT = Path(__file__).parent.parent.parent

router = APIRouter()

# Task storage for async conversion
convert_tasks: dict = {}


class ConvertRequest(BaseModel):
    dataset_name: str
    convert_to_yolo: bool = True


def _run_pipeline_for_dataset(
    pool_name: str,
    dataset_path: Path,
    dataset_name: str,
    source_format: str,
    class_names: list,
    enable_filter: bool = True,
    task_id: str = None,
) -> dict:
    """
    Run Pipeline Phase 1 (ingest) and Phase 2 (filter) for a single dataset.
    Returns dict with conversion results.
    """
    config = load_config(str(PROJECT_ROOT / "config.yaml"))
    pool_root = get_pool_root(config, pool_name, base_path=PROJECT_ROOT)
    ensure_dir(pool_root)

    logger = setup_logger(f"convert.{pool_name}", config, pool_name)

    # Progress callback to update task status
    def progress_callback(current, total, phase):
        if task_id and task_id in convert_tasks:
            convert_tasks[task_id]["progress"] = {
                "current": current,
                "total": total,
                "phase": phase,
            }
            # Update message to show current phase
            phase_messages = {
                "ingest": "正在接入转换图片...",
                "filter_quality": "正在进行质量过滤...",
                "filter_dedup": "正在进行去重检测...",
                "filter_copy": "正在复制过滤后的文件...",
                "copy": "正在复制到池目录...",
            }
            convert_tasks[task_id]["message"] = phase_messages.get(phase, phase)

    # Phase 1: Ingest (convert to unified YOLO)
    if task_id and task_id in convert_tasks:
        convert_tasks[task_id]["progress"] = {"current": 0, "total": 1, "phase": "ingest"}
        convert_tasks[task_id]["message"] = "正在接入转换图片..."

    ingestor = DataIngestor(pool_root, config, logger)
    meta = ingestor.ingest_dataset(
        dataset_root=dataset_path,
        dataset_name=dataset_name,
        fmt=source_format,
        resume=True,
        progress_callback=progress_callback,
    )

    # Copy images/labels to pool directory (write to filtered/ for Phase 2 output)
    pool_dataset_dir = pool_root / "filtered" / dataset_name
    pool_images_dir = pool_dataset_dir / "images"
    pool_labels_dir = pool_dataset_dir / "labels"
    ensure_dir(pool_images_dir)
    ensure_dir(pool_labels_dir)

    # Determine source directory (filtered if enabled, else unified)
    if enable_filter:
        # Phase 2: Quality filter + dedup (with progress tracking)
        if task_id and task_id in convert_tasks:
            convert_tasks[task_id]["message"] = "正在进行质量过滤..."
        quality_filter = QualityFilter(pool_root, config, logger)
        filter_results = quality_filter.filter_dataset(dataset_name, progress_callback=progress_callback)

        passed_count = sum(1 for r in filter_results if r.passed)
        total_count = len(filter_results)
        logger.info(f"Filtered: {passed_count}/{total_count} passed")

        # Copy ONLY images that passed the filter
        unified_dir = pool_root / "unified" / dataset_name
        if task_id and task_id in convert_tasks:
            convert_tasks[task_id]["progress"] = {"current": 0, "total": passed_count, "phase": "copy"}
            convert_tasks[task_id]["message"] = "正在复制到池目录..."

        copied_count = 0
        for i, result in enumerate(filter_results):
            if not result.passed:
                continue

            img_path = Path(result.image_path)
            dst_img = pool_images_dir / img_path.name
            if not dst_img.exists():
                shutil.copy(img_path, dst_img)

            # Find corresponding label file in unified directory
            label_path_str = str(img_path).replace('/images/', '/labels/')
            label_src = Path(label_path_str).with_suffix('.txt')
            if label_src.exists():
                shutil.copy(label_src, pool_labels_dir / label_src.name)

            copied_count += 1
            # Report progress
            if task_id and task_id in convert_tasks:
                convert_tasks[task_id]["progress"] = {"current": i + 1, "total": len(filter_results), "phase": "copy"}

        logger.info(f"Copied {copied_count} images to pool")
    else:
        # Skip filtering - use unified directory directly
        source_ds_dir = pool_root / "unified" / dataset_name
        all_images = list_images(source_ds_dir)
        total_count = len(all_images)
        passed_count = total_count

        if task_id and task_id in convert_tasks:
            convert_tasks[task_id]["progress"] = {"current": 0, "total": passed_count, "phase": "copy"}
            convert_tasks[task_id]["message"] = "正在复制到池目录..."

        copied_count = 0
        source_images = source_ds_dir
        all_images_list = list_images(source_images)
        for i, img_path in enumerate(all_images_list):
            dst_img = pool_images_dir / img_path.name
            if not dst_img.exists():
                shutil.copy(img_path, dst_img)

            # For unified, labels are in same split's labels/ subdirectory
            label_path_str = str(img_path).replace('/images/', '/labels/')
            label_src = Path(label_path_str).with_suffix('.txt')
            if label_src.exists():
                shutil.copy(label_src, pool_labels_dir / label_src.name)

            copied_count += 1
            # Report progress
            if task_id and task_id in convert_tasks:
                convert_tasks[task_id]["progress"] = {"current": i + 1, "total": len(all_images_list), "phase": "copy"}

        logger.info(f"Copied {copied_count} images to pool")

    # Update pool_manager metadata
    from datetime import datetime
    if pool_name not in pool_manager.metadata:
        pool_manager.metadata[pool_name] = {
            "classes": class_names,
            "created_at": datetime.utcnow().isoformat(),
            "sources": [],
            "datasets": {},
        }

    # Update datasets sub-structure
    pool_manager.metadata[pool_name].setdefault("datasets", {})
    pool_manager.metadata[pool_name]["datasets"][dataset_name] = {
        "added_at": datetime.utcnow().isoformat(),
        "image_count": copied_count,
    }

    # Keep sources array for backwards compatibility
    if dataset_name not in pool_manager.metadata[pool_name].get("sources", []):
        pool_manager.metadata[pool_name].setdefault("sources", []).append(dataset_name)

    pool_manager._save_metadata()

    return {
        "pool_name": pool_name,
        "classes": class_names,
        "added_images": copied_count,
        "total_images": total_count,
        "filtered_passed": passed_count,
    }


@router.post("/convert")
async def convert_dataset(
    dataset_name: str,
    enable_filter: bool = Query(True),
    background_tasks: BackgroundTasks = None,
) -> dict:
    """Convert a dataset to YOLO format - runs asynchronously in background"""
    import logging
    logger = logging.getLogger("datapool.convert")
    datasets = _load_datasets()

    if dataset_name not in datasets:
        raise HTTPException(404, f"Dataset '{dataset_name}' not found")

    dataset = datasets[dataset_name]
    dataset_path = Path(dataset["path"])
    source_format = dataset["format"]
    class_names = dataset.get("classes", [])

    if not dataset_path.exists():
        raise HTTPException(400, f"Dataset path no longer exists: {dataset_path}")

    if not class_names:
        raise HTTPException(400, f"No classes found in dataset '{dataset_name}'")

    # Generate pool name from class names
    pool_name = "-".join(sorted(class_names))

    # Check if dataset already exists in this pool - if so, allow re-conversion
    # by removing it first (it will be overwritten)
    if pool_name in pool_manager.metadata:
        datasets_in_pool = pool_manager.metadata[pool_name].get("datasets", {})
        if dataset_name in datasets_in_pool:
            # Remove existing dataset from pool to allow re-conversion
            logger.info(f"Dataset '{dataset_name}' already in pool '{pool_name}', removing for re-conversion")
            if dataset_name in pool_manager.metadata[pool_name].get("sources", []):
                pool_manager.metadata[pool_name]["sources"].remove(dataset_name)
            if dataset_name in pool_manager.metadata[pool_name].get("datasets", {}):
                del pool_manager.metadata[pool_name]["datasets"][dataset_name]
            pool_manager._save_metadata()
            # Also remove the dataset directory from filtered/
            dataset_dir = pool_manager.pools_dir / f"pool_{pool_name}" / "filtered" / dataset_name
            if dataset_dir.exists():
                import shutil
                shutil.rmtree(dataset_dir)

    # Create task ID
    task_id = f"{dataset_name}_{int(time.time() * 1000)}"

    # Store initial task status
    convert_tasks[task_id] = {
        "status": "running",
        "dataset_name": dataset_name,
        "pool_name": pool_name,
        "message": "转换任务已创建，正在后台执行..."
    }

    # Start conversion in background using FastAPI's BackgroundTasks
    background_tasks.add_task(
        _run_convert_background,
        task_id=task_id,
        pool_name=pool_name,
        dataset_path=dataset_path,
        dataset_name=dataset_name,
        source_format=source_format,
        class_names=class_names,
        enable_filter=enable_filter,
    )

    return {
        "message": "转换任务已创建，正在后台执行",
        "task_id": task_id,
        "dataset_name": dataset_name,
        "pool_name": pool_name,
    }


async def _run_convert_background(
    task_id: str,
    pool_name: str,
    dataset_path: Path,
    dataset_name: str,
    source_format: str,
    class_names: list,
    enable_filter: bool = True,
):
    """Run conversion in background"""
    import logging
    logger = logging.getLogger("datapool.convert")
    logger.info(f"[{task_id}] Starting background conversion: {dataset_name} -> pool {pool_name}")
    try:
        # Run the blocking pipeline in a thread to not block the event loop
        result = await asyncio.to_thread(
            _run_pipeline_for_dataset,
            pool_name=pool_name,
            dataset_path=dataset_path,
            dataset_name=dataset_name,
            source_format=source_format,
            class_names=class_names,
            enable_filter=enable_filter,
            task_id=task_id,
        )

        # Update dataset with pool_name after successful conversion
        datasets = _load_datasets()
        datasets[dataset_name]["pool_name"] = pool_name
        _save_datasets(datasets)

        convert_tasks[task_id] = {
            "status": "done",
            "dataset_name": dataset_name,
            "pool_name": pool_name,
            "result": result,
            "message": f"转换完成：{result.get('added_images', 0)} 张图片已添加",
        }
    except Exception as e:
        convert_tasks[task_id] = {
            "status": "error",
            "dataset_name": dataset_name,
            "pool_name": pool_name,
            "error": str(e),
            "message": f"转换失败：{str(e)}",
        }


@router.get("/convert/{task_id}/status")
async def get_convert_status(task_id: str) -> dict:
    """Get status of a conversion task"""
    if task_id not in convert_tasks:
        raise HTTPException(404, f"Task '{task_id}' not found")
    return convert_tasks[task_id]


@router.post("/convert/batch")
async def convert_multiple(dataset_names: list[str]) -> dict:
    """Convert multiple datasets to their respective pools (via Pipeline)"""
    datasets = _load_datasets()
    results = []
    errors = []

    for name in dataset_names:
        if name not in datasets:
            errors.append({"dataset": name, "error": "Not found"})
            continue

        dataset = datasets[name]
        dataset_path = Path(dataset["path"])
        class_names = dataset.get("classes", [])

        if not dataset_path.exists():
            errors.append({"dataset": name, "error": "Path not found"})
            continue

        if not class_names:
            errors.append({"dataset": name, "error": "No classes found"})
            continue

        try:
            pool_name = "-".join(sorted(class_names))
            result = _run_pipeline_for_dataset(
                pool_name=pool_name,
                dataset_path=dataset_path,
                dataset_name=name,
                source_format=dataset["format"],
                class_names=class_names,
            )
            # Update dataset with pool_name after successful conversion
            datasets[name]["pool_name"] = pool_name
            results.append(result)
        except Exception as e:
            errors.append({"dataset": name, "error": str(e)})

    # Save all dataset updates
    _save_datasets(datasets)

    return {
        "converted": results,
        "errors": errors,
        "total_converted": len(results),
        "total_errors": len(errors)
    }
