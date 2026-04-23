"""Dataset management API"""
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, Form
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, delete
from sqlalchemy.orm import selectinload
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from core.database import get_db
from core.models import Dataset, Job
from core.config import settings
from services.file_manager import file_manager

router = APIRouter()


@router.get("/check-name")
async def check_dataset_name(
    name: str = Query(..., description="Dataset name to check"),
    db: AsyncSession = Depends(get_db),
):
    """
    Check if a dataset name is available, and suggest an alternative if not.
    """
    from sqlalchemy import select

    # Check if name exists
    result = await db.execute(
        select(Dataset).where(Dataset.name == name)
    )
    existing = result.scalar_one_or_none()

    if not existing:
        return {"available": True, "suggested": name, "original": name}

    # Name exists, find next available
    base_name = name
    counter = 1
    suggested = f"{base_name}_{counter}"

    while True:
        result = await db.execute(
            select(Dataset).where(Dataset.name == suggested)
        )
        if not result.scalar_one_or_none():
            break
        counter += 1
        suggested = f"{base_name}_{counter}"

    return {"available": False, "suggested": suggested, "original": name}


@router.get("/datasets")
async def list_datasets(
    pool_name: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """List datasets with pagination and filtering"""
    query = select(Dataset)
    if pool_name:
        query = query.where(Dataset.pool_name == pool_name)
    if status:
        query = query.where(Dataset.status == status)

    count_query = select(func.count(Dataset.id))
    if pool_name:
        count_query = count_query.where(Dataset.pool_name == pool_name)
    if status:
        count_query = count_query.where(Dataset.status == status)
    total = await db.scalar(count_query)

    query = query.order_by(Dataset.created_at.desc())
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
    name: str = Form(...),
    source_format: str = Form(...),  # COCO, VOC, YOLO, LABELME
    file: UploadFile = File(...),
    auto_convert: bool = Query(True),  # 默认自动转换
    db: AsyncSession = Depends(get_db),
):
    """
    Upload a raw dataset.
    source_format: 用户选择的原始格式（cOCO/cocO 等不区分大小写）
    auto_convert: 是否自动转换为 YOLO 格式并存入 unified/
    """
    fmt = source_format.lower()
    valid_formats = {"coco", "voc", "yolo", "labelme"}
    if fmt not in valid_formats:
        raise HTTPException(400, f"Unsupported format. Supported: {', '.join(valid_formats)}")

    # 保存上传文件到临时目录
    upload_dir = settings.UPLOAD_DIR / name
    file_path = await file_manager.save_upload(file, upload_dir)

    # 解压 zip 文件
    if file_path.suffix.lower() == ".zip":
        file_manager.extract_archive(file_path, upload_dir)

    # 提取数据集类别
    from pipeline.ingest.converter import CONVERTER_MAP
    converter_cls = CONVERTER_MAP.get(fmt)
    if not converter_cls:
        raise HTTPException(400, f"Cannot handle format: {fmt}")

    # converter.load() 需要指向包含 images/ 的目录
    img_dir = upload_dir
    if fmt in ("coco", "voc"):
        # 这些格式可能 images 在子目录
        sub_images = list(upload_dir.glob("images")) + list(upload_dir.glob("Images"))
        if sub_images:
            img_dir = sub_images[0].parent

    try:
        _, all_classes = converter_cls.load(img_dir)
    except Exception as e:
        raise HTTPException(400, f"Failed to read dataset: {e}")

    if not all_classes:
        raise HTTPException(400, "No classes found in dataset")

    # 去重、排序、生成池名
    unique_classes = sorted(set(all_classes))
    pool_name = "-".join(unique_classes)

    # 统计图片数
    from pipeline.utils.fileio import list_images
    images = list_images(upload_dir)
    image_count = len(images)

    if auto_convert:
        # 直接转换为 YOLO 格式并存入 unified/
        from pipeline.ingest.converter import DataIngestor
        from pipeline.utils.config import get_pool_root, load_config

        # config.yaml 在项目根目录，不是 backend/ 下
        config = load_config()

        # 使用 get_pool_root 正确解析 data_root（处理相对路径）
        pool_root = get_pool_root(config, pool_name)
        pool_root.mkdir(parents=True, exist_ok=True)

        # 创建 ingestor 并转换
        ingestor = DataIngestor(pool_root=pool_root, config=config, logger=None)
        meta = ingestor.ingest_dataset(
            dataset_root=img_dir,
            dataset_name=name,
            fmt=fmt,
            split="train",
            resume=False,  # 新数据不需要断点续传
        )

        # 清理临时上传目录
        import shutil
        if upload_dir.exists():
            shutil.rmtree(upload_dir)

        # raw_path 指向 unified 位置
        unified_path = str(pool_root / "unified" / name)
        status = "unified"
    else:
        # 保留原始数据路径
        unified_path = str(upload_dir)
        status = "raw"

    # 创建 Dataset 记录
    dataset = Dataset(
        name=name,
        source_format=fmt,
        raw_path=unified_path,
        detected_classes=unique_classes,
        pool_name=pool_name,
        image_count=image_count,
        class_count=len(unique_classes),
        status=status,
    )
    db.add(dataset)
    await db.commit()
    await db.refresh(dataset)

    return _dataset_to_dict(dataset)


@router.get("/datasets/{dataset_id}")
async def get_dataset(dataset_id: str, db: AsyncSession = Depends(get_db)):
    """Get dataset details"""
    result = await db.execute(
        select(Dataset).where(Dataset.id == dataset_id).options(selectinload(Dataset.jobs))
    )
    dataset = result.scalar_one_or_none()
    if not dataset:
        raise HTTPException(404, "Dataset not found")
    return _dataset_to_dict(dataset)


@router.delete("/datasets/{dataset_id}")
async def delete_dataset(dataset_id: str, db: AsyncSession = Depends(get_db)):
    """Delete a dataset and its files"""
    result = await db.execute(select(Dataset).where(Dataset.id == dataset_id))
    dataset = result.scalar_one_or_none()
    if not dataset:
        raise HTTPException(404, "Dataset not found")

    file_manager.delete_path(Path(dataset.raw_path))

    await db.execute(delete(Job).where(Job.dataset_id == dataset_id))
    await db.execute(delete(Dataset).where(Dataset.id == dataset_id))
    await db.commit()

    return {"message": "Deleted"}


@router.get("/datasets/{dataset_id}/preview")
async def preview_dataset(dataset_id: str, db: AsyncSession = Depends(get_db)):
    """Preview dataset (first 9 images with annotations)"""
    result = await db.execute(select(Dataset).where(Dataset.id == dataset_id))
    dataset = result.scalar_one_or_none()
    if not dataset:
        raise HTTPException(404, "Dataset not found")

    from pipeline.utils.fileio import list_images
    from pipeline.ingest.converter import CONVERTER_MAP

    img_dir = Path(dataset.raw_path)
    images = list_images(img_dir)[:9]

    previews = []
    converter_cls = CONVERTER_MAP.get(dataset.source_format)

    for img in images:
        bboxes = []
        if converter_cls:
            try:
                annotations, _ = converter_cls.load(img_dir)
                ann = next((a for a in annotations if str(a.image_path) == str(img)), None)
                if ann:
                    bboxes = [{"cx": b.cx, "cy": b.cy, "w": b.w, "h": b.h, "class_id": b.class_id} for b in ann.bboxes]
            except Exception:
                pass
        previews.append({
            "image": str(img),
            "bboxes": bboxes,
        })

    return {"images": previews}


def _dataset_to_dict(d: Dataset) -> dict:
    return {
        "id": d.id,
        "name": d.name,
        "source_format": d.source_format,
        "raw_path": d.raw_path,
        "detected_classes": d.detected_classes or [],
        "pool_name": d.pool_name,
        "status": d.status,
        "image_count": d.image_count,
        "class_count": d.class_count,
        "created_at": d.created_at.isoformat() if d.created_at else None,
        "updated_at": d.updated_at.isoformat() if d.updated_at else None,
    }
