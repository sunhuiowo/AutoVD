"""
测试夹具生成工具
生成各格式最小化示例数据集（每格式 >= 20 张带标注图片）
"""
import json
import os
import random
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import List, Tuple

import numpy as np


def _make_image(path: Path, width: int = 640, height: int = 480, seed: int = 0):
    """生成随机测试图片"""
    try:
        import cv2
        rng = np.random.RandomState(seed)
        img = rng.randint(30, 200, (height, width, 3), dtype=np.uint8)
        # 添加一些结构，避免模糊判定失败
        cv2.rectangle(img, (50, 50), (200, 200), (255, 0, 0), 3)
        cv2.circle(img, (width // 2, height // 2), 80, (0, 255, 0), 3)
        path.parent.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(path), img)
        return True
    except ImportError:
        # fallback: 用 PIL
        from PIL import Image
        rng = random.Random(seed)
        img = Image.new("RGB", (width, height),
                        (rng.randint(30, 200), rng.randint(30, 200), rng.randint(30, 200)))
        path.parent.mkdir(parents=True, exist_ok=True)
        img.save(str(path))
        return True


def make_yolo_fixture(root: Path, n: int = 20, classes: List[str] = None) -> Path:
    """生成 YOLO 格式数据集 fixture"""
    classes = classes or ["fire", "smoke"]
    ds = root / "yolo_dataset"
    (ds / "images" / "train").mkdir(parents=True, exist_ok=True)
    (ds / "labels" / "train").mkdir(parents=True, exist_ok=True)
    (ds / "images" / "val").mkdir(parents=True, exist_ok=True)
    (ds / "labels" / "val").mkdir(parents=True, exist_ok=True)

    # classes.txt
    (ds / "classes.txt").write_text("\n".join(classes))

    for i in range(n):
        split = "train" if i < int(n * 0.8) else "val"
        img_path = ds / "images" / split / f"img_{i:04d}.jpg"
        _make_image(img_path, seed=i)

        lbl_path = ds / "labels" / split / f"img_{i:04d}.txt"
        lines = []
        for _ in range(random.randint(1, 3)):
            cls = random.randint(0, len(classes) - 1)
            cx, cy = random.uniform(0.1, 0.9), random.uniform(0.1, 0.9)
            w, h = random.uniform(0.05, 0.3), random.uniform(0.05, 0.3)
            lines.append(f"{cls} {cx:.6f} {cy:.6f} {w:.6f} {h:.6f}")
        lbl_path.write_text("\n".join(lines))

    return ds


def make_coco_fixture(root: Path, n: int = 20, classes: List[str] = None) -> Path:
    """生成 COCO 格式数据集 fixture"""
    classes = classes or ["fire", "smoke"]
    ds = root / "coco_dataset"
    (ds / "images").mkdir(parents=True, exist_ok=True)

    images = []
    annotations = []
    ann_id = 1
    categories = [{"id": i + 1, "name": cls, "supercategory": "object"}
                  for i, cls in enumerate(classes)]

    for i in range(n):
        img_path = ds / "images" / f"img_{i:04d}.jpg"
        _make_image(img_path, seed=i + 100)
        images.append({"id": i + 1, "file_name": f"images/img_{i:04d}.jpg",
                       "width": 640, "height": 480})
        for _ in range(random.randint(1, 2)):
            cat_id = random.randint(1, len(classes))
            x = random.uniform(10, 500)
            y = random.uniform(10, 400)
            w = random.uniform(30, 100)
            h = random.uniform(30, 100)
            annotations.append({
                "id": ann_id, "image_id": i + 1, "category_id": cat_id,
                "bbox": [round(x, 1), round(y, 1), round(w, 1), round(h, 1)],
                "area": w * h, "iscrowd": 0,
            })
            ann_id += 1

    coco_json = {"images": images, "annotations": annotations, "categories": categories}
    (ds / "annotations.json").write_text(json.dumps(coco_json, indent=2))
    return ds


def make_voc_fixture(root: Path, n: int = 20, classes: List[str] = None) -> Path:
    """生成 Pascal VOC 格式数据集 fixture"""
    classes = classes or ["fire", "smoke"]
    ds = root / "voc_dataset"
    (ds / "JPEGImages").mkdir(parents=True, exist_ok=True)
    (ds / "Annotations").mkdir(parents=True, exist_ok=True)

    for i in range(n):
        img_path = ds / "JPEGImages" / f"img_{i:04d}.jpg"
        _make_image(img_path, seed=i + 200)

        xml_path = ds / "Annotations" / f"img_{i:04d}.xml"
        root_el = ET.Element("annotation")
        ET.SubElement(root_el, "filename").text = f"img_{i:04d}.jpg"
        sz = ET.SubElement(root_el, "size")
        ET.SubElement(sz, "width").text = "640"
        ET.SubElement(sz, "height").text = "480"
        ET.SubElement(sz, "depth").text = "3"

        for _ in range(random.randint(1, 2)):
            obj = ET.SubElement(root_el, "object")
            ET.SubElement(obj, "name").text = random.choice(classes)
            ET.SubElement(obj, "difficult").text = "0"
            bb = ET.SubElement(obj, "bndbox")
            xmin = random.randint(10, 400)
            ymin = random.randint(10, 300)
            ET.SubElement(bb, "xmin").text = str(xmin)
            ET.SubElement(bb, "ymin").text = str(ymin)
            ET.SubElement(bb, "xmax").text = str(xmin + random.randint(30, 150))
            ET.SubElement(bb, "ymax").text = str(ymin + random.randint(30, 150))

        tree = ET.ElementTree(root_el)
        tree.write(str(xml_path), xml_declaration=True, encoding="utf-8")

    return ds


def make_labelme_fixture(root: Path, n: int = 20, classes: List[str] = None) -> Path:
    """生成 Labelme 格式数据集 fixture"""
    classes = classes or ["fire", "smoke"]
    ds = root / "labelme_dataset"
    ds.mkdir(parents=True, exist_ok=True)

    for i in range(n):
        img_path = ds / f"img_{i:04d}.jpg"
        _make_image(img_path, seed=i + 300)

        shapes = []
        for _ in range(random.randint(1, 2)):
            label = random.choice(classes)
            x1, y1 = random.randint(10, 400), random.randint(10, 300)
            x2, y2 = x1 + random.randint(30, 150), y1 + random.randint(30, 150)
            shapes.append({
                "label": label,
                "shape_type": "rectangle",
                "points": [[x1, y1], [x2, y2]],
                "group_id": None, "flags": {},
            })

        jf = ds / f"img_{i:04d}.json"
        jf.write_text(json.dumps({
            "version": "5.3.1",
            "flags": {},
            "shapes": shapes,
            "imagePath": f"img_{i:04d}.jpg",
            "imageWidth": 640,
            "imageHeight": 480,
        }, indent=2))

    return ds


def make_duplicate_fixture(root: Path) -> Path:
    """生成重复检测测试集"""
    ds = root / "dedup_dataset"
    (ds / "images").mkdir(parents=True, exist_ok=True)

    # 20 张完全不同的图片
    for i in range(20):
        _make_image(ds / "images" / f"unique_{i:04d}.jpg", seed=i * 100)

    # 5 张精确重复（复制自 unique_0000.jpg）
    import shutil
    src = ds / "images" / "unique_0000.jpg"
    for i in range(5):
        shutil.copy2(src, ds / "images" / f"dup_{i:04d}.jpg")

    return ds
