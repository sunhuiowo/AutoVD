"""VOC format converter"""
from pathlib import Path
from typing import List, Tuple
from xml.etree import ElementTree as ET

from .base import BaseConverter, Annotation, BoundingBox


class VOCConverter(BaseConverter):
    """Handles Pascal VOC format datasets"""

    def detect_format(self, dataset_path: Path) -> bool:
        # Check for VOC structure: Annotations/, JPEGImages/
        has_annots = (dataset_path / "Annotations").exists() or (dataset_path / "annotations").exists()
        has_images = (dataset_path / "JPEGImages").exists() or (dataset_path / "JPEGImages").exists()
        return has_annots and has_images

    def get_classes(self, dataset_path: Path) -> List[str]:
        # Parse a sample XML to get class names
        annots_dir = None
        for name in ["Annotations", "annotations"]:
            if (dataset_path / name).exists():
                annots_dir = dataset_path / name
                break

        if not annots_dir:
            return []

        classes = set()
        sample_files = list(annots_dir.glob("*.xml"))[:10]  # Sample first 10

        for xml_file in sample_files:
            try:
                tree = ET.parse(xml_file)
                root = tree.getroot()
                for obj in root.findall(".//object"):
                    name = obj.find("name")
                    if name is not None and name.text:
                        classes.add(name.text)
            except Exception:
                continue

        return sorted(classes)

    def get_annotations(self, dataset_path: Path) -> Tuple[List[Annotation], List[str]]:
        annots_dir = None
        images_dir = None

        for name in ["Annotations", "annotations"]:
            if (dataset_path / name).exists():
                annots_dir = dataset_path / name

        for name in ["JPEGImages", "images", "Images"]:
            if (dataset_path / name).exists():
                images_dir = dataset_path / name

        if not annots_dir or not images_dir:
            return [], []

        class_names = self.get_classes(dataset_path)
        class_to_id = {c: i for i, c in enumerate(class_names)}

        annotations = []

        for xml_file in annots_dir.glob("*.xml"):
            try:
                tree = ET.parse(xml_file)
                root = tree.getroot()

                filename = root.find("filename").text
                image_path = images_dir / filename

                if not image_path.exists():
                    continue

                # Get image size
                size = root.find("size")
                if size is not None:
                    img_w = float(size.find("width").text)
                    img_h = float(size.find("height").text)
                else:
                    img_w, img_h = 1.0, 1.0

                bboxes = []
                for obj in root.findall(".//object"):
                    name = obj.find("name").text
                    if name not in class_to_id:
                        continue

                    class_id = class_to_id[name]
                    bbox = obj.find("bndbox")
                    xmin = float(bbox.find("xmin").text)
                    ymin = float(bbox.find("ymin").text)
                    xmax = float(bbox.find("xmax").text)
                    ymax = float(bbox.find("ymax").text)

                    # Convert to YOLO format (normalized cx, cy, w, h)
                    cx = ((xmin + xmax) / 2) / img_w
                    cy = ((ymin + ymax) / 2) / img_h
                    w = (xmax - xmin) / img_w
                    h = (ymax - ymin) / img_h

                    bboxes.append(BoundingBox(class_id=class_id, cx=cx, cy=cy, w=w, h=h))

                if bboxes:
                    annotations.append(Annotation(image_path=image_path, bboxes=bboxes))

            except Exception:
                continue

        return annotations, class_names
