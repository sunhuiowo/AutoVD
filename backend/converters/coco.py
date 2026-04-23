"""COCO format converter"""
import json
from pathlib import Path
from typing import List, Tuple, Dict

from .base import BaseConverter, Annotation, BoundingBox


class COCOConverter(BaseConverter):
    """Handles COCO format datasets"""

    def detect_format(self, dataset_path: Path) -> bool:
        # Check for COCO structure: annotations/instances*.json
        has_annots = (dataset_path / "annotations").exists()
        if has_annots:
            annot_files = list((dataset_path / "annotations").glob("*.json"))
            return len(annot_files) > 0

        # Also check for standalone annotations .json files
        json_files = list(dataset_path.glob("*.json"))
        for f in json_files:
            if "instances" in f.name.lower() or "annotations" in f.name.lower():
                return True
        return False

    def get_classes(self, dataset_path: Path) -> List[str]:
        ann_file = self._find_annotations_file(dataset_path)
        if not ann_file:
            return []

        with open(ann_file) as f:
            data = json.load(f)

        if "categories" in data:
            categories = data["categories"]
            if isinstance(categories, list) and len(categories) > 0:
                if isinstance(categories[0], dict) and "name" in categories[0]:
                    return [c["name"] for c in sorted(categories, key=lambda x: x["id"])]
                return [c for c in categories]

        return []

    def get_annotations(self, dataset_path: Path) -> Tuple[List[Annotation], List[str]]:
        ann_file = self._find_annotations_file(dataset_path)
        if not ann_file:
            return [], []

        with open(ann_file) as f:
            data = json.load(f)

        # Build image id -> image info mapping
        images: Dict[int, dict] = {}
        for img in data.get("images", []):
            images[img["id"]] = img

        # Build class id -> class name mapping
        categories = data.get("categories", [])
        class_names = [c["name"] for c in sorted(categories, key=lambda x: x["id"])]
        class_to_id = {c["name"]: i for i, c in enumerate(sorted(categories, key=lambda x: x["id"]))}

        # Find images directory
        images_dir = None
        for name in ["images", "Images", "train2017", "val2017", "train", "val"]:
            if (dataset_path / name).exists():
                images_dir = dataset_path / name
                break

        if not images_dir:
            # Try to find from image info
            first_img = next(iter(images.values()), None)
            if first_img:
                img_filename = Path(first_img.get("file_name", ""))
                for candidate in dataset_path.rglob(img_filename.name):
                    images_dir = candidate.parent
                    break

        # Group annotations by image
        image_annotations: Dict[int, List[dict]] = {}
        for ann in data.get("annotations", []):
            img_id = ann["image_id"]
            if img_id not in image_annotations:
                image_annotations[img_id] = []
            image_annotations[img_id].append(ann)

        annotations = []
        for img_id, img_info in images.items():
            if img_id not in image_annotations:
                continue

            img_filename = img_info.get("file_name", "")
            if images_dir:
                image_path = images_dir / img_filename
            else:
                image_path = Path(img_filename)

            if not image_path.exists():
                continue

            img_w = img_info.get("width", 1.0)
            img_h = img_info.get("height", 1.0)

            bboxes = []
            for ann in image_annotations[img_id]:
                cat_id = ann.get("category_id", 0)
                # Find the category name and map to our class id
                cat_name = next((c["name"] for c in categories if c["id"] == cat_id), None)
                if cat_name is None or cat_name not in class_to_id:
                    continue

                class_id = class_to_id[cat_name]

                bbox = ann.get("bbox", [0, 0, 0, 0])
                x, y, w, h = bbox

                # Convert to YOLO format (normalized cx, cy, w, h)
                cx = (x + w / 2) / img_w
                cy = (y + h / 2) / img_h
                norm_w = w / img_w
                norm_h = h / img_h

                bboxes.append(BoundingBox(class_id=class_id, cx=cx, cy=cy, w=norm_w, h=norm_h))

            if bboxes:
                annotations.append(Annotation(image_path=image_path, bboxes=bboxes))

        return annotations, class_names

    def _find_annotations_file(self, dataset_path: Path) -> Path | None:
        # Check annotations directory
        if (dataset_path / "annotations").exists():
            for f in (dataset_path / "annotations").glob("*.json"):
                if "instances" in f.name.lower():
                    return f

        # Check root level
        for f in dataset_path.glob("*.json"):
            if "instances" in f.name.lower():
                return f

        # Try annotations.json
        annot_file = dataset_path / "annotations.json"
        if annot_file.exists():
            return annot_file

        return None
