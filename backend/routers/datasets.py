"""Dataset management API"""
import json
import shutil
from pathlib import Path
from typing import List, Optional
from fastapi import APIRouter, HTTPException, UploadFile, File, Form
from pydantic import BaseModel

from core.config import settings
from pipeline.ingest.converter import CONVERTER_MAP
from pipeline.utils.fileio import list_images, ensure_dir
from services.pool_manager import pool_manager

router = APIRouter()

# In-memory dataset registry (for simplicity, could use SQLite)
DATASETS_FILE = settings.DATA_ROOT / "datasets.json"


def _load_datasets() -> dict:
    if DATASETS_FILE.exists():
        with open(DATASETS_FILE) as f:
            return json.load(f)
    return {}


def _save_datasets(datasets: dict):
    settings.DATA_ROOT.mkdir(parents=True, exist_ok=True)
    with open(DATASETS_FILE, "w") as f:
        json.dump(datasets, f, indent=2)


@router.get("/datasets")
async def list_datasets() -> dict:
    """List all registered datasets"""
    datasets = _load_datasets()

    # Also check pools_metadata for datasets not in datasets.json
    from services.pool_manager import pool_manager
    for pool_name, pool_info in pool_manager.metadata.items():
        for ds_name, ds_info in pool_info.get("datasets", {}).items():
            if ds_name not in datasets:
                datasets[ds_name] = {
                    "id": ds_name,
                    "name": ds_name,
                    "pool_name": pool_name,
                    "status": "unified",
                    "classes": pool_info.get("classes", []),
                    "image_count": ds_info.get("image_count", 0),
                    "source_format": "yolo",
                }

    return {"items": list(datasets.values()), "total": len(datasets)}


@router.get("/datasets/check-name")
async def check_dataset_name(name: str) -> dict:
    """Check if a dataset name is available, suggest alternative if not"""
    datasets = _load_datasets()

    if name not in datasets:
        return {"available": True, "suggested": name, "original": name}

    # Name exists, find next available
    base_name = name
    counter = 1
    suggested = f"{base_name}_{counter}"

    while suggested in datasets:
        counter += 1
        suggested = f"{base_name}_{counter}"

    return {"available": False, "suggested": suggested, "original": name}


class RegisterDatasetRequest(BaseModel):
    name: str
    path: str
    format: str  # yolo, voc, coco


@router.post("/datasets")
async def register_dataset(req: RegisterDatasetRequest) -> dict:
    """Register an existing dataset directory"""
    datasets = _load_datasets()

    if req.name in datasets:
        raise HTTPException(400, f"Dataset '{req.name}' already exists")

    dataset_path = Path(req.path)
    if not dataset_path.exists():
        raise HTTPException(400, f"Path does not exist: {req.path}")

    # Detect classes using pipeline converter
    fmt = req.format.lower()
    converter_cls = CONVERTER_MAP.get(fmt)
    if not converter_cls:
        raise HTTPException(400, f"Unsupported format: {fmt}. Supported: {', '.join(CONVERTER_MAP.keys())}")

    _, class_names = converter_cls.load(dataset_path)

    if not class_names:
        raise HTTPException(400, "No classes found in dataset")

    # Count images
    image_count = len(list_images(dataset_path))

    dataset_info = {
        "name": req.name,
        "path": str(dataset_path),
        "format": req.format,
        "classes": class_names,
        "image_count": image_count,
    }

    datasets[req.name] = dataset_info
    _save_datasets(datasets)

    return dataset_info


@router.get("/datasets/{name}")
async def get_dataset(name: str) -> dict:
    """Get dataset details"""
    datasets = _load_datasets()
    if name not in datasets:
        raise HTTPException(404, f"Dataset '{name}' not found")
    return datasets[name]


@router.delete("/datasets/{name}")
async def delete_dataset(name: str) -> dict:
    """Delete a dataset registration and its files"""
    datasets = _load_datasets()
    if name not in datasets:
        raise HTTPException(404, f"Dataset '{name}' not found")

    dataset_info = datasets[name]
    dataset_path = Path(dataset_info["path"])

    # Delete the actual dataset directory if it exists
    if dataset_path.exists():
        shutil.rmtree(dataset_path)

    # Also check in DATASETS_ROOT (uploaded datasets)
    dataset_dir_in_root = settings.DATASETS_ROOT / name
    if dataset_dir_in_root.exists():
        shutil.rmtree(dataset_dir_in_root)

    del datasets[name]
    _save_datasets(datasets)
    return {"message": f"Dataset '{name}' deleted"}


@router.post("/datasets/upload")
async def upload_dataset(
    name: str = Form(...),
    source_format: str = Form(...),
    file: UploadFile = File(...),
    auto_convert: bool = Form(True),
) -> dict:
    """Upload a dataset archive (zip) with optional auto-convert to YOLO"""
    import logging
    logger = logging.getLogger("datapool")
    logger.info(f"Upload request: name={name}, source_format={source_format}, auto_convert={auto_convert}, filename={file.filename}")

    datasets = _load_datasets()

    if name in datasets:
        raise HTTPException(400, f"Dataset '{name}' already exists")

    # Validate source_format (use pipeline's CONVERTER_MAP which supports all formats)
    fmt = source_format.lower()
    if fmt not in CONVERTER_MAP:
        raise HTTPException(400, f"Invalid format. Supported: {', '.join(CONVERTER_MAP.keys())}")

    # Create dataset directory
    dataset_dir = settings.DATASETS_ROOT / name
    if dataset_dir.exists():
        shutil.rmtree(dataset_dir)
    dataset_dir.mkdir(parents=True, exist_ok=True)

    # Save uploaded file
    filename = file.filename or "upload.zip"
    file_path = dataset_dir / filename
    content = await file.read()
    with open(file_path, "wb") as f:
        f.write(content)
    logger.info(f"File saved: {file_path}")

    # Extract if zip
    actual_dataset_dir = dataset_dir
    if file_path.suffix.lower() == ".zip":
        import zipfile
        try:
            with zipfile.ZipFile(file_path, "r") as zip_ref:
                zip_ref.extractall(dataset_dir)
            file_path.unlink()  # Remove zip after extraction
            logger.info(f"Extracted zip to {dataset_dir}")

            # Check if zip had a single subdirectory - if so, use that
            # Filter out __MACOSX which is created by macOS Finder zip
            subdirs = [d for d in dataset_dir.iterdir() if d.is_dir() and d.name != "__MACOSX"]
            if len(subdirs) == 1:
                actual_dataset_dir = subdirs[0]
                logger.info(f"Using nested directory: {actual_dataset_dir}")
        except Exception as e:
            logger.error(f"Zip extraction failed: {e}")
            raise HTTPException(400, f"Failed to extract zip: {e}")

    # Detect classes using pipeline converter
    try:
        converter_cls = CONVERTER_MAP.get(fmt)
        _, class_names = converter_cls.load(actual_dataset_dir)
        logger.info(f"Detected classes: {class_names}")
    except Exception as e:
        logger.error(f"Converter failed: {e}")
        raise HTTPException(400, f"Failed to read dataset: {e}")

    if not class_names:
        raise HTTPException(400, "No classes found in dataset")

    # Count images
    image_count = len(list_images(actual_dataset_dir))

    # Auto-convert to YOLO format in unified/ directory
    if auto_convert:
        from pipeline.utils.config import get_pool_root, load_config
        from pipeline.ingest.converter import DataIngestor

        # Generate pool name from classes
        pool_name = "-".join(sorted(class_names))

        # Load config and get pool root
        config = load_config()
        PROJECT_ROOT = Path(__file__).parent.parent.parent
        pool_root = get_pool_root(config, pool_name, base_path=PROJECT_ROOT)
        pool_root.mkdir(parents=True, exist_ok=True)

        # Define unified_path before try block
        unified_path = str(pool_root / "unified" / name)
        status = "unified"

        logger.info(f"Auto-converting to YOLO in {pool_root / 'unified' / name}")

        # Convert using DataIngestor (uses ProcessPoolExecutor which may have issues in Python 3.13)
        try:
            ingestor = DataIngestor(pool_root=pool_root, config=config, logger=logger)
            meta = ingestor.ingest_dataset(
                dataset_root=actual_dataset_dir,
                dataset_name=name,
                fmt=fmt,
                split="train",
                resume=False,
            )
        except Exception as e:
            logger.error(f"Conversion failed: {e}")
            # Fall back to just storing the raw data
            unified_path = str(actual_dataset_dir)
            status = "raw"
            # Still create the dataset info
            dataset_info = {
                "name": name,
                "path": str(actual_dataset_dir),
                "format": source_format.lower(),
                "classes": class_names,
                "image_count": image_count,
                "pool_name": pool_name,
                "status": "raw",
            }
            datasets[name] = dataset_info
            _save_datasets(datasets)
            logger.info(f"Dataset registered (raw, no conversion): {name}")
            return dataset_info

        # Note: Phase 2 filter (QualityFilter) skipped during upload due to
        # multiprocessing issues in Python 3.13. Copy files to filtered/ directly.
        # This is a simplified version that just copies all files without quality filtering.
        from pipeline.utils.fileio import safe_copy
        unified_ds_dir = pool_root / "unified" / name
        filtered_ds_dir = pool_root / "filtered" / name
        ensure_dir(filtered_ds_dir)

        # Copy all split directories (train, val, test) from unified to filtered
        for split_dir in unified_ds_dir.iterdir():
            if split_dir.is_dir() and split_dir.name in ("train", "val", "test"):
                split_images_src = split_dir / "images"
                split_labels_src = split_dir / "labels"
                if split_images_src.exists():
                    split_images_dst = filtered_ds_dir / split_images_src.name
                    split_labels_dst = filtered_ds_dir / split_labels_src.name
                    ensure_dir(split_images_dst)
                    ensure_dir(split_labels_dst)
                    for img in split_images_src.iterdir():
                        safe_copy(img, split_images_dst / img.name)
                    for lbl in split_labels_src.iterdir():
                        safe_copy(lbl, split_labels_dst / lbl.name)
        logger.info(f"Copied unified to filtered for {name}")

        # Update dataset_info to point to unified location
        dataset_info = {
            "name": name,
            "path": unified_path,
            "format": "yolo",
            "classes": class_names,
            "image_count": image_count,
            "pool_name": pool_name,
            "status": "unified",
        }

        # Update pool_manager metadata
        from datetime import datetime
        if pool_name not in pool_manager.metadata:
            pool_manager.metadata[pool_name] = {
                "classes": class_names,
                "created_at": datetime.utcnow().isoformat(),
                "sources": [],
                "datasets": {},
            }
        pool_manager.metadata[pool_name].setdefault("datasets", {})
        pool_manager.metadata[pool_name]["datasets"][name] = {
            "added_at": datetime.utcnow().isoformat(),
            "image_count": image_count,
        }
        if name not in pool_manager.metadata[pool_name].get("sources", []):
            pool_manager.metadata[pool_name].setdefault("sources", []).append(name)
        pool_manager._save_metadata()

        # Clean up temporary upload directory
        if dataset_dir.exists():
            shutil.rmtree(dataset_dir)
    else:
        dataset_info = {
            "name": name,
            "path": str(actual_dataset_dir),
            "format": source_format.lower(),
            "classes": class_names,
            "image_count": image_count,
            "status": "raw",
        }

    datasets[name] = dataset_info
    _save_datasets(datasets)
    logger.info(f"Dataset registered: {name}")

    return dataset_info


@router.get("/formats")
async def list_formats() -> dict:
    """List supported dataset formats"""
    return {"formats": list(CONVERTER_MAP.keys())}


@router.get("/datasets/{name}/preview")
async def preview_dataset(name: str, pool_name: str = None, offset: int = 0, limit: int = 12) -> dict:
    """
    Get preview of dataset images with annotations.
    Returns paginated list of images with their bounding box annotations.
    """
    datasets = _load_datasets()

    # If dataset not in datasets.json, try to find it in pools_metadata
    if name not in datasets:
        from services.pool_manager import pool_manager
        for p_name, pool_info in pool_manager.metadata.items():
            if name in pool_info.get("datasets", {}):
                pool_root = pool_manager.pools_dir / f"pool_{p_name}"
                dataset_path = pool_root / "unified" / name
                if not dataset_path.exists():
                    dataset_path = pool_root / "filtered" / name
                if dataset_path.exists():
                    datasets[name] = {
                        "name": name,
                        "path": str(dataset_path),
                        "format": "yolo",
                        "classes": pool_info.get("classes", []),
                        "pool_name": p_name,
                    }
                break

    if name not in datasets:
        raise HTTPException(404, f"Dataset '{name}' not found")

    dataset_info = datasets[name]
    dataset_path = Path(dataset_info["path"])
    fmt = dataset_info.get("format", "yolo").lower()
    classes = dataset_info.get("classes", [])

    if not dataset_path.exists():
        raise HTTPException(400, f"Dataset path no longer exists: {dataset_path}")

    # Use converter to load annotations
    converter_cls = CONVERTER_MAP.get(fmt)
    if not converter_cls:
        raise HTTPException(400, f"Unsupported format: {fmt}")

    try:
        annotations, _ = converter_cls.load(dataset_path)
    except Exception as e:
        raise HTTPException(400, f"Failed to load dataset: {e}")

    # Filter to only images with bboxes for preview
    images_with_bboxes = [ann for ann in annotations if ann.bboxes]

    # Apply pagination
    total = len(images_with_bboxes)
    paginated = images_with_bboxes[offset:offset + limit]

    # Build response
    items = []
    for ann in paginated:
        items.append({
            "image_name": ann.image_path.name,
            "image_path": str(ann.image_path),
            "width": ann.width or 0,
            "height": ann.height or 0,
            "bboxes": [
                {
                    "class_id": bbox.class_id,
                    "class_name": classes[bbox.class_id] if bbox.class_id < len(classes) else f"class_{bbox.class_id}",
                    "cx": bbox.cx,
                    "cy": bbox.cy,
                    "w": bbox.w,
                    "h": bbox.h,
                }
                for bbox in ann.bboxes
            ],
        })

    return {
        "items": items,
        "total": total,
        "offset": offset,
        "limit": limit,
    }
