"""YOLO format converter"""
import json
from pathlib import Path
from typing import List, Tuple

from .base import BaseConverter, Annotation, BoundingBox


class YOLOConverter(BaseConverter):
    """Handles YOLO format datasets"""

    def detect_format(self, dataset_path: Path) -> bool:
        # Check for typical YOLO structure
        has_labels = (dataset_path / "labels").exists() or (dataset_path / "Label").exists()
        has_images = (dataset_path / "images").exists() or (dataset_path / "images").exists()
        return has_labels or (dataset_path / "data.yaml").exists()

    def get_classes(self, dataset_path: Path) -> List[str]:
        # Try data.yaml first (search recursively for nested datasets)
        for yaml_file in dataset_path.rglob("data.yaml"):
            import yaml
            try:
                with open(yaml_file) as f:
                    data = yaml.safe_load(f)
                    if data and "names" in data:
                        names = data["names"]
                        if isinstance(names, dict):
                            return [names[i] for i in sorted(names.keys())]
                        # Check if names are numeric strings (Roboflow export issue)
                        if names and all(str(n).isdigit() for n in names):
                            # Try to get class names from label files
                            label_names = self._extract_class_names_from_labels(yaml_file.parent, len(names))
                            if label_names:
                                return label_names
                            # Generate placeholder names
                            return [f"class_{i}" for i in range(len(names))]
                        return names
            except Exception:
                continue

        # Try classes.txt
        classes_file = dataset_path / "classes.txt"
        if classes_file.exists():
            with open(classes_file) as f:
                return [line.strip() for line in f if line.strip()]

        # Try obj.names
        names_file = dataset_path / "obj.names"
        if names_file.exists():
            with open(names_file) as f:
                return [line.strip() for line in f if line.strip()]

        return []

    def _extract_class_names_from_labels(self, dataset_path: Path, num_classes: int) -> List[str]:
        """Try to extract class names from sample label files"""
        for split in ["train", "valid", "test", ""]:
            search_path = dataset_path / split / "labels" if split else dataset_path / "labels"
            if search_path.exists():
                for label_file in search_path.glob("*.txt"):
                    content = label_file.read_text().strip()
                    if content:
                        # Get unique class IDs from the file
                        class_ids = set()
                        for line in content.splitlines():
                            parts = line.strip().split()
                            if parts:
                                class_ids.add(int(parts[0]))
                        if class_ids and len(class_ids) == num_classes:
                            # Found matching classes, use numeric IDs as names
                            return [f"class_{i}" for i in range(num_classes)]
        return []

    def get_annotations(self, dataset_path: Path) -> Tuple[List[Annotation], List[str]]:
        class_names = self.get_classes(dataset_path)

        # Find images and labels directories
        # Support multiple structures:
        # 1. Root level: images/, labels/
        # 2. Split dirs: train/images/, train/labels/, valid/images/, etc.
        # 3. Mixed: train/ and valid/ contain images/ and labels/

        images_dirs = []
        labels_dirs = []

        # Check for root level images/labels
        for name in ["images", "Images", "img"]:
            if (dataset_path / name).exists():
                images_dirs.append(dataset_path / name)
        for name in ["labels", "Label", "annotations"]:
            if (dataset_path / name).exists():
                labels_dirs.append(dataset_path / name)

        # Check for train/val/test split structure
        for split in ["train", "valid", "test"]:
            split_path = dataset_path / split
            if split_path.exists() and split_path.is_dir():
                for name in ["images", "Images", "img"]:
                    img_dir = split_path / name
                    if img_dir.exists():
                        images_dirs.append(img_dir)
                for name in ["labels", "Label", "annotations"]:
                    lbl_dir = split_path / name
                    if lbl_dir.exists():
                        labels_dirs.append(lbl_dir)

        # If still not found, look for images recursively and infer labels_dir
        if not images_dirs:
            image_exts = {".jpg", ".jpeg", ".png", ".bmp"}
            img_parents = set()
            for f in dataset_path.rglob("*"):
                if f.suffix.lower() in image_exts:
                    img_parents.add(f.parent)
            images_dirs = list(img_parents)

        if not labels_dirs:
            # Try to find labels in the same parent as images
            for img_dir in images_dirs:
                potential_labels = img_dir.parent / "labels"
                if potential_labels.exists():
                    labels_dirs.append(potential_labels)
                # Also try sibling directories
                for sibling in img_dir.parent.iterdir():
                    if sibling.is_dir() and "label" in sibling.name.lower():
                        labels_dirs.append(sibling)

        annotations = []

        # Pair images_dirs with labels_dirs by split
        for img_dir in images_dirs:
            # Find corresponding labels_dir
            lbl_dir = None
            # Same parent structure
            potential_lbl = img_dir.parent / "labels"
            if potential_lbl.exists():
                lbl_dir = potential_lbl
            else:
                # Look in sibling directories
                for sibling in img_dir.parent.iterdir():
                    if sibling.is_dir() and "label" in sibling.name.lower():
                        lbl_dir = sibling
                        break

            if not lbl_dir:
                continue

            # Process label files
            for label_file in lbl_dir.rglob("*.txt"):
                if label_file.name == "classes.txt":
                    continue
                image_stem = label_file.stem

                # Find corresponding image
                image_path = None
                for ext in [".jpg", ".jpeg", ".png", ".bmp"]:
                    img_path = img_dir / f"{image_stem}{ext}"
                    if img_path.exists():
                        image_path = img_path
                        break

                if image_path is None:
                    continue

                bboxes = []
                with open(label_file) as f:
                    for line in f:
                        parts = line.strip().split()
                        if len(parts) >= 5:
                            class_id = int(parts[0])
                            cx, cy, w, h = map(float, parts[1:5])
                            bboxes.append(BoundingBox(class_id=class_id, cx=cx, cy=cy, w=w, h=h))

                if bboxes:
                    annotations.append(Annotation(image_path=image_path, bboxes=bboxes))

        return annotations, class_names
