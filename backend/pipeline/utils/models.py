"""共享数据模型"""
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional, Tuple


@dataclass
class BBox:
    """YOLO格式边界框（归一化）"""
    class_id: int
    cx: float   # center x (0~1)
    cy: float   # center y (0~1)
    w: float    # width    (0~1)
    h: float    # height   (0~1)

    def to_yolo_line(self) -> str:
        return f"{self.class_id} {self.cx:.6f} {self.cy:.6f} {self.w:.6f} {self.h:.6f}"

    @staticmethod
    def from_yolo_line(line: str) -> "BBox":
        parts = line.strip().split()
        return BBox(
            class_id=int(parts[0]),
            cx=float(parts[1]),
            cy=float(parts[2]),
            w=float(parts[3]),
            h=float(parts[4]),
        )


@dataclass
class Annotation:
    """单张图片的完整标注"""
    image_path: Path
    bboxes: List[BBox] = field(default_factory=list)
    width: int = 0
    height: int = 0
    source_dataset: str = ""
    original_label_path: Optional[Path] = None

    @property
    def has_labels(self) -> bool:
        return len(self.bboxes) > 0

    def class_ids(self) -> List[int]:
        return [b.class_id for b in self.bboxes]


@dataclass
class DatasetMeta:
    """数据集元信息"""
    name: str
    version: str
    collect_date: str
    format: str          # coco / voc / yolo / labelme
    classes: List[str]
    image_count: int
    root_path: Path

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "version": self.version,
            "collect_date": self.collect_date,
            "format": self.format,
            "classes": self.classes,
            "image_count": self.image_count,
            "root_path": str(self.root_path),
        }


@dataclass
class FilterResult:
    """单张图片的过滤结果"""
    image_path: Path
    passed: bool
    reasons: List[str] = field(default_factory=list)  # 过滤原因
    metrics: dict = field(default_factory=dict)         # 具体指标值


@dataclass
class SplitRecord:
    """拆分记录（用于source_map.csv）"""
    image_path: str
    label_path: str
    split: str           # train / val / test
    source_dataset: str
    class_ids: str       # 逗号分隔
