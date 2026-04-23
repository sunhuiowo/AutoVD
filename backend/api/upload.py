"""File upload API"""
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
    """Upload a dataset file"""
    upload_dir = settings.UPLOAD_DIR / pool_type / name
    file_path = await file_manager.save_upload(file, upload_dir)
    return {"filename": file.filename, "path": str(file_path)}