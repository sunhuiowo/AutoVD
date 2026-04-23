"""Base converter interface"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import List, Tuple

@dataclass
class BoundingBox:
    class_id: int
    cx: float  # center x (normalized 0-1)
    cy: float  # center y (normalized 0-1)
    w: float   # width (normalized 0-1)
    h: float   # height (normalized 0-1)
    class_name: str = ""  # optional class name for display

@dataclass
class Annotation:
    image_path: Path
    bboxes: List[BoundingBox]

class BaseConverter(ABC):
    """Base class for dataset format converters"""

    @abstractmethod
    def detect_format(self, dataset_path: Path) -> bool:
        """Check if this converter can handle the given path"""
        pass

    @abstractmethod
    def get_classes(self, dataset_path: Path) -> List[str]:
        """Extract class names from dataset"""
        pass

    @abstractmethod
    def get_annotations(self, dataset_path: Path) -> Tuple[List[Annotation], List[str]]:
        """Extract all annotations and return class list"""
        pass

    def to_yolo(self, annotations: List[Annotation], output_path: Path, class_names: List[str]):
        """Convert annotations to YOLO format and save"""
        output_path.mkdir(parents=True, exist_ok=True)
        labels_dir = output_path / "labels"
        labels_dir.mkdir(exist_ok=True)

        for ann in annotations:
            label_file = labels_dir / f"{ann.image_path.stem}.txt"
            with open(label_file, "w") as f:
                for bbox in ann.bboxes:
                    f.write(f"{bbox.class_id} {bbox.cx:.6f} {bbox.cy:.6f} {bbox.w:.6f} {bbox.h:.6f}\n")
