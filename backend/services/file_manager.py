"""File management service"""
import shutil
import zipfile
from pathlib import Path
from fastapi import UploadFile


class FileManager:
    """File upload and processing manager"""

    @staticmethod
    async def save_upload(upload_file: UploadFile, dest_dir: Path) -> Path:
        dest_dir.mkdir(parents=True, exist_ok=True)
        file_path = dest_dir / upload_file.filename
        with open(file_path, "wb") as f:
            shutil.copyfileobj(upload_file.file, f)
        return file_path

    @staticmethod
    async def extract_archive(archive_path: Path, dest_dir: Path) -> Path:
        """Extract zip archive to destination directory"""
        dest_dir.mkdir(parents=True, exist_ok=True)
        if archive_path.suffix == ".zip":
            with zipfile.ZipFile(archive_path, "r") as z:
                z.extractall(dest_dir)
        return dest_dir

    @staticmethod
    def delete_path(path: Path) -> bool:
        """Delete file or directory"""
        try:
            if path.is_dir():
                shutil.rmtree(path)
            elif path.is_file():
                path.unlink()
            return True
        except Exception:
            return False


file_manager = FileManager()