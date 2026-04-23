"""Database models"""
import uuid
from datetime import datetime
from enum import Enum
from typing import Optional, List
from sqlalchemy import String, Integer, DateTime, Text, ForeignKey, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


class DatasetStatus(str, Enum):
    RAW = "raw"
    PROCESSING = "processing"
    FILTERED = "filtered"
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
    # 用户上传时指定的原始格式
    source_format: Mapped[str] = mapped_column(String(20), nullable=False)
    # 数据集原始文件路径
    raw_path: Mapped[str] = mapped_column(String(500), nullable=False)
    # 该数据集检测到的所有类别（Phase 1 扫描后写入）
    detected_classes: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    # 所属池名，由 detected_classes 拼接生成（如 "fire-smoke"）
    pool_name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default=DatasetStatus.RAW.value)
    image_count: Mapped[int] = mapped_column(Integer, default=0)
    class_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    jobs: Mapped[List["Job"]] = relationship("Job", back_populates="dataset", cascade="all, delete-orphan")


class Job(Base):
    __tablename__ = "jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    dataset_id: Mapped[str] = mapped_column(String(36), ForeignKey("datasets.id"), nullable=False)
    # Job 所属池名，从 Dataset.pool_name 读取
    pool_name: Mapped[str] = mapped_column(String(100), nullable=False)
    # 执行哪些 Phase: "1" | "1-2" | "3" | "4"
    phase: Mapped[str] = mapped_column(String(10), default="1-2")
    status: Mapped[str] = mapped_column(String(20), default=JobStatus.PENDING.value)
    progress: Mapped[int] = mapped_column(Integer, default=0)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    result_summary: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    dataset: Mapped["Dataset"] = relationship("Dataset", back_populates="jobs")
