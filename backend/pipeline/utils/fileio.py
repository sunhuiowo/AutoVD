"""文件IO工具（同步 + 异步）"""
import os
import shutil
import asyncio
from pathlib import Path
from typing import List, Optional
import aiofiles


def ensure_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


def safe_copy(src: Path, dst: Path):
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(str(src), str(dst))


def make_symlink(target: Path, link: Path):
    """创建软链接（覆盖已有）"""
    if link.exists() or link.is_symlink():
        link.unlink()
    link.symlink_to(target.resolve())


def write_text(path: Path, content: str, encoding: str = "utf-8"):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding=encoding) as f:
        f.write(content)


def read_text(path: Path, encoding: str = "utf-8") -> Optional[str]:
    if not path.exists():
        return None
    with open(path, "r", encoding=encoding) as f:
        return f.read()


def list_images(directory: Path) -> List[Path]:
    """递归列出目录下所有图片文件"""
    extensions = {".jpg", ".jpeg", ".png", ".bmp", ".tiff", ".webp"}
    images = []
    for p in directory.rglob("*"):
        if p.suffix.lower() in extensions and p.is_file():
            images.append(p)
    return sorted(images)


def list_labels(directory: Path) -> List[Path]:
    """递归列出目录下所有标注txt文件"""
    return sorted(directory.rglob("*.txt"))


# ─── 异步IO ────────────────────────────────────────────────────────────────────

async def async_write_text(path: Path, content: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    async with aiofiles.open(path, "w", encoding="utf-8") as f:
        await f.write(content)


async def async_copy(src: Path, dst: Path):
    """流式异步复制（不将整个文件加载到内存）"""
    dst.parent.mkdir(parents=True, exist_ok=True)
    async with aiofiles.open(src, "rb") as f_in:
        async with aiofiles.open(dst, "wb") as f_out:
            while True:
                chunk = await f_in.read(1024 * 1024)  # 1MB chunks
                if not chunk:
                    break
                await f_out.write(chunk)


async def async_write_batch(tasks: List[tuple]):
    """
    批量异步写入文件。
    tasks: List[(Path, content_str)]
    """
    coros = [async_write_text(path, content) for path, content in tasks]
    await asyncio.gather(*coros)
