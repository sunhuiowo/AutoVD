"""
数据接入 & 格式标准化模块
Phase 1: 将 COCO / VOC / YOLO / Labelme 统一转换为 YOLO 格式
支持多标签、多进程并行、断点续传
"""
import json
import os
import xml.etree.ElementTree as ET
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import yaml
from tqdm import tqdm

from pipeline.utils.models import Annotation, BBox, DatasetMeta
from pipeline.utils.fileio import ensure_dir, safe_copy, write_text, list_images
from pipeline.utils.checkpoint import Checkpoint
from pipeline.utils.config import get_num_workers


# ─── 各格式解析器 ──────────────────────────────────────────────────────────────

class COCOConverter:
    """COCO JSON 格式转换器"""

    @staticmethod
    def load(dataset_root: Path) -> Tuple[List[Annotation], List[str]]:
        """返回 (annotations, class_names)"""
        json_files = list(dataset_root.rglob("*.json"))
        if not json_files:
            raise FileNotFoundError(f"COCO JSON not found in {dataset_root}")

        annotations: List[Annotation] = []
        all_classes: Dict[int, str] = {}

        for json_path in json_files:
            with open(json_path, "r", encoding="utf-8") as f:
                data = json.load(f)

            # 构建 id→类名映射
            cat_map: Dict[int, str] = {}
            for cat in data.get("categories", []):
                cat_map[cat["id"]] = cat["name"]
                all_classes[cat["id"]] = cat["name"]

            # 本地类别→连续ID
            local_id_map: Dict[int, int] = {
                orig: idx for idx, orig in enumerate(sorted(cat_map.keys()))
            }
            classes = [cat_map[k] for k in sorted(cat_map.keys())]

            # 图片ID→信息
            img_info: Dict[int, dict] = {img["id"]: img for img in data.get("images", [])}

            # 按图片聚合标注
            img_annotations: Dict[int, List[BBox]] = {}
            for ann in data.get("annotations", []):
                img_id = ann["image_id"]
                cat_id = ann["category_id"]
                if img_id not in img_annotations:
                    img_annotations[img_id] = []

                x, y, w, h = ann["bbox"]
                img = img_info.get(img_id, {})
                iw, ih = img.get("width", 1), img.get("height", 1)
                cx = (x + w / 2) / iw
                cy = (y + h / 2) / ih
                nw, nh = w / iw, h / ih
                local_id = local_id_map.get(cat_id, 0)
                img_annotations[img_id].append(BBox(local_id, cx, cy, nw, nh))

            for img_id, img in img_info.items():
                # file_name 可能含子路径（如 "images/train/img.jpg"），需拼上 dataset_root
                file_name = img.get("file_name", "")
                if not file_name:
                    continue
                img_path = dataset_root / file_name
                ann = Annotation(
                    image_path=img_path,
                    bboxes=img_annotations.get(img_id, []),
                    width=img.get("width", 0),
                    height=img.get("height", 0),
                )
                annotations.append(ann)

        return annotations, [all_classes[k] for k in sorted(all_classes.keys())]


class VOCConverter:
    """Pascal VOC XML 格式转换器"""

    @staticmethod
    def load(dataset_root: Path) -> Tuple[List[Annotation], List[str]]:
        xml_files = list(dataset_root.rglob("*.xml"))
        annotations: List[Annotation] = []
        class_set: List[str] = []
        class_index: Dict[str, int] = {}

        # Build image index once to avoid O(n²) lookups
        image_index: Dict[str, Path] = {}
        for img_path in dataset_root.rglob("*"):
            if img_path.is_file() and img_path.suffix.lower() in {".jpg", ".jpeg", ".png", ".bmp"}:
                image_index[img_path.stem] = img_path

        for xml_path in xml_files:
            tree = ET.parse(xml_path)
            root = tree.getroot()

            filename = root.findtext("filename", "")
            size = root.find("size")
            iw = int(size.findtext("width", "1")) if size is not None else 1
            ih = int(size.findtext("height", "1")) if size is not None else 1

            # 搜索图片 - 使用预建的索引
            img_path = None
            img_stem = Path(filename).stem
            if img_stem in image_index:
                img_path = image_index[img_stem]
            bboxes: List[BBox] = []

            for obj in root.findall("object"):
                name = obj.findtext("name", "unknown")
                if name not in class_index:
                    class_index[name] = len(class_set)
                    class_set.append(name)

                bndbox = obj.find("bndbox")
                if bndbox is None:
                    continue
                xmin = float(bndbox.findtext("xmin", "0"))
                ymin = float(bndbox.findtext("ymin", "0"))
                xmax = float(bndbox.findtext("xmax", "1"))
                ymax = float(bndbox.findtext("ymax", "1"))

                cx = ((xmin + xmax) / 2) / iw
                cy = ((ymin + ymax) / 2) / ih
                w = (xmax - xmin) / iw
                h = (ymax - ymin) / ih
                bboxes.append(BBox(class_index[name], cx, cy, w, h))

            annotations.append(Annotation(image_path=img_path or Path(filename),
                                          bboxes=bboxes, width=iw, height=ih))

        return annotations, class_set

    @staticmethod
    def _find_image(root: Path, filename: str) -> Optional[Path]:
        for ext in [".jpg", ".jpeg", ".png", ".bmp"]:
            stem = Path(filename).stem
            for candidate in root.rglob(stem + ext):
                return candidate
        return None


class YOLOConverter:
    """YOLO 原生格式（直接复制/映射）"""

    @staticmethod
    def load(dataset_root: Path) -> Tuple[List[Annotation], List[str]]:
        # 读取 classes.txt / data.yaml
        classes = YOLOConverter._read_classes(dataset_root)
        annotations: List[Annotation] = []
        images = list_images(dataset_root)

        for img_path in images:
            label_path = YOLOConverter._label_path(img_path, dataset_root)
            bboxes: List[BBox] = []
            if label_path and label_path.exists():
                for line in label_path.read_text().strip().splitlines():
                    if line.strip():
                        bboxes.append(BBox.from_yolo_line(line))
            # Get image dimensions
            try:
                from PIL import Image
                with Image.open(img_path) as img:
                    iw, ih = img.size
            except Exception:
                iw, ih = 0, 0
            annotations.append(Annotation(
                image_path=img_path,
                bboxes=bboxes,
                width=iw,
                height=ih,
                original_label_path=label_path,
            ))

        return annotations, classes

    @staticmethod
    def _read_classes(root: Path) -> List[str]:
        for name in ["classes.txt", "obj.names"]:
            p = root / name
            if p.exists():
                return [l.strip() for l in p.read_text().splitlines() if l.strip()]
        # 尝试 data.yaml
        for yaml_path in root.rglob("data.yaml"):
            with open(yaml_path) as f:
                d = yaml.safe_load(f)
                if "names" in d:
                    names = d["names"]
                    if isinstance(names, dict):
                        return [names[k] for k in sorted(names.keys())]
                    return names
        return []

    @staticmethod
    def _label_path(img_path: Path, dataset_root: Path) -> Optional[Path]:
        """
        根据图片路径解析 YOLO label 文件路径。
        支持两种目录结构：
        1. 标准 YOLO：dataset_root/{images,labels}/{split}/*.jpg
        2. 扁平结构：dataset_root/{images,labels}/*.jpg（无 split 子目录）
        """
        # 方式1：从 dataset_root 出发的标准 YOLO 结构
        # img: ds/images/train/img.jpg → label: ds/labels/train/img.txt
        # 需要将 images/train 上报到 ds，再进入 labels/train
        # img.parent.parent.parent = ds (当 images/train/ 是深度2)
        # 但如果 ds 直接含 images/ 和 labels/（深度1），则只需 parent.parent
        # 为兼容两者，优先以 dataset_root 为基准构建路径
        img_rel = img_path.resolve().relative_to(dataset_root.resolve())
        parts = img_rel.parts  # 如 ['images', 'train', 'img_0000.jpg'] 或 ['train', 'images', 'img.jpg'] 或 ['data', 'train', 'images', 'img.jpg']
        if len(parts) >= 3:
            # Handle YOLO directory structures:
            # 1. images/<split>/xxx.jpg → labels/<split>/xxx.txt  (parts[1] = split)
            # 2. <split>/images/xxx.jpg → <split>/labels/xxx.txt  (parts[0] = split)
            # 3. <prefix>/<split>/images/xxx.jpg → <prefix>/<split>/labels/xxx.txt (e.g. data/train/images/)
            if parts[0] in ("train", "val", "valid", "test"):
                # Structure 2: <split>/images/... e.g. train/images/xxx.jpg
                split_name = parts[0]
                label_rel = Path(split_name) / "labels" / (Path(parts[-1]).stem + ".txt")
                p = dataset_root / label_rel
                if p.exists():
                    return p
            elif len(parts) >= 4 and parts[1] in ("train", "val", "valid", "test"):
                # Structure 3: <prefix>/<split>/images/... e.g. data/train/images/xxx.jpg
                prefix = parts[0]
                split_name = parts[1]
                label_rel = Path(prefix) / split_name / "labels" / (Path(parts[-1]).stem + ".txt")
                p = dataset_root / label_rel
                if p.exists():
                    return p
            else:
                # Structure 1: images/<split>/... e.g. images/train/xxx.jpg
                split_name = parts[1]
                label_rel = Path("labels") / split_name / (Path(parts[-1]).stem + ".txt")
                p = dataset_root / label_rel
                if p.exists():
                    return p
        elif len(parts) == 2:
            # images/xxx.jpg → labels/xxx.txt（扁平结构）
            label_rel = Path("labels") / (Path(parts[-1]).stem + ".txt")
            p = dataset_root / label_rel
            if p.exists():
                return p

        # fallback：与图片同目录（直接在 images/ 下找同名 .txt）
        p3 = img_path.with_suffix(".txt")
        if p3.exists() and YOLOConverter._is_valid_yolo_label_file(p3):
            return p3
        return None

    @staticmethod
    def _is_valid_yolo_label_file(txt_path: Path) -> bool:
        """
        检查 .txt 文件是否符合 YOLO label 格式。
        YOLO label 文件每行应该是: <class_id> <cx> <cy> <w> <h>
        其中 class_id 是整数，cx/cy/w/h 是 0-1 的浮点数
        """
        try:
            content = txt_path.read_text().strip()
            if not content:
                return False
            for line in content.splitlines():
                line = line.strip()
                if not line:
                    continue
                parts = line.split()
                # YOLO label 至少需要 5 个值 (class_id, cx, cy, w, h)
                if len(parts) < 5:
                    return False
                # class_id 必须是整数
                int(parts[0])
                # cx, cy, w, h 必须是浮点数
                float(parts[1])
                float(parts[2])
                float(parts[3])
                float(parts[4])
            return True
        except (ValueError, UnicodeDecodeError, OSError):
            return False


class LabelmeConverter:
    """Labelme JSON 格式转换器"""

    @staticmethod
    def load(dataset_root: Path) -> Tuple[List[Annotation], List[str]]:
        json_files = [p for p in dataset_root.rglob("*.json")
                      if not p.name.startswith("_")]
        annotations: List[Annotation] = []
        class_set: List[str] = []
        class_index: Dict[str, int] = {}

        for jf in json_files:
            with open(jf, "r", encoding="utf-8") as f:
                data = json.load(f)

            iw = data.get("imageWidth", 1)
            ih = data.get("imageHeight", 1)
            img_path = jf.parent / data.get("imagePath", "")
            bboxes: List[BBox] = []

            for shape in data.get("shapes", []):
                label = shape.get("label", "unknown")
                shape_type = shape.get("shape_type", "")

                if label not in class_index:
                    class_index[label] = len(class_set)
                    class_set.append(label)

                pts = shape.get("points", [])
                if shape_type == "rectangle" and len(pts) >= 2:
                    xs = [p[0] for p in pts]
                    ys = [p[1] for p in pts]
                elif shape_type == "polygon" and len(pts) >= 3:
                    xs = [p[0] for p in pts]
                    ys = [p[1] for p in pts]
                else:
                    continue

                xmin, xmax = min(xs), max(xs)
                ymin, ymax = min(ys), max(ys)
                cx = ((xmin + xmax) / 2) / iw
                cy = ((ymin + ymax) / 2) / ih
                w = (xmax - xmin) / iw
                h = (ymax - ymin) / ih
                bboxes.append(BBox(class_index[label], cx, cy, w, h))

            annotations.append(Annotation(image_path=img_path, bboxes=bboxes,
                                           width=iw, height=ih))

        return annotations, class_set


# ─── 统一接入器 ────────────────────────────────────────────────────────────────

CONVERTER_MAP = {
    "coco": COCOConverter,
    "voc": VOCConverter,
    "yolo": YOLOConverter,
    "labelme": LabelmeConverter,
}

# 格式检测缓存
_FORMAT_CACHE: Dict[Path, str] = {}


def detect_format(dataset_root: Path) -> str:
    """自动检测数据集格式（带缓存）"""
    if dataset_root in _FORMAT_CACHE:
        return _FORMAT_CACHE[dataset_root]

    # 优化：一次遍历同时检测 xml 和部分 json
    has_xml = False
    json_candidates = []
    txt_found = False

    for p in dataset_root.rglob("*"):
        if p.is_file():
            suffix = p.suffix.lower()
            if suffix == ".xml":
                has_xml = True
            elif suffix == ".json":
                json_candidates.append(p)
            elif suffix == ".txt" and p.name not in ("classes_local.txt", "pool_classes.txt"):
                txt_found = True

    if has_xml:
        result = "voc"
    else:
        result = "unknown"
        for json_path in json_candidates[:10]:  # 只检查前10个json
            try:
                with open(json_path) as f:
                    d = json.load(f)
                    if "categories" in d and "annotations" in d:
                        result = "coco"
                        break
                    if "shapes" in d:
                        result = "labelme"
                        break
            except Exception:
                pass
        if result == "unknown" and txt_found:
            result = "yolo"

    _FORMAT_CACHE[dataset_root] = result
    return result


# ─── 单工作单元（进程安全）──────────────────────────────────────────────────────

def _convert_single_worker(args):
    """多进程工作函数"""
    ann_dict, out_dir_str, backup = args
    try:
        img_path = Path(ann_dict["image_path"])
        bboxes = ann_dict["bboxes"]
        out_dir = Path(out_dir_str)

        # 复制图片
        img_dst = out_dir / "images" / img_path.name
        img_dst.parent.mkdir(parents=True, exist_ok=True)
        safe_copy(img_path, img_dst)

        # 写YOLO标注
        label_dst = out_dir / "labels" / (img_path.stem + ".txt")
        label_dst.parent.mkdir(parents=True, exist_ok=True)
        label_content = "\n".join(
            f"{b['class_id']} {b['cx']:.6f} {b['cy']:.6f} {b['w']:.6f} {b['h']:.6f}"
            for b in bboxes
        )
        label_dst.write_text(label_content, encoding="utf-8")

        return str(img_path), None
    except Exception as e:
        return ann_dict.get("image_path", "?"), str(e)


# ─── 主接入器 ──────────────────────────────────────────────────────────────────

class DataIngestor:
    """
    数据接入模块主类。
    将原始数据集（多格式）转换为统一YOLO格式，写入 pool/unified/。
    支持多进程、断点续传、备份。
    """

    def __init__(self, pool_root: Path, config: dict, logger=None):
        self.pool_root = pool_root
        self.unified_dir = pool_root / "unified"
        self.config = config
        self.logger = logger
        self.num_workers = get_num_workers(config)

    def ingest_dataset(
        self,
        dataset_root: Path,
        dataset_name: str,
        fmt: Optional[str] = None,
        split: str = "train",
        resume: bool = True,
        progress_callback: Optional[callable] = None,
    ) -> DatasetMeta:
        """
        接入单个数据集。
        返回 DatasetMeta。
        """
        fmt = fmt or detect_format(dataset_root)
        if fmt == "unknown":
            raise ValueError(f"无法检测 {dataset_root} 的格式")

        out_dir = self.unified_dir / dataset_name / split
        ensure_dir(out_dir)

        checkpoint = Checkpoint(out_dir / ".checkpoint.json") if resume else None

        converter_cls = CONVERTER_MAP.get(fmt)
        if converter_cls is None:
            raise ValueError(f"不支持的格式: {fmt}")

        annotations, classes = converter_cls.load(dataset_root)

        if self.logger:
            self.logger.info(
                f"接入 {dataset_name} [{fmt}] {len(annotations)}张, classes={classes}"
            )

        # 序列化为可多进程传递的dict
        tasks = []
        for ann in annotations:
            key = str(ann.image_path)
            if checkpoint and checkpoint.is_done(key):
                continue
            tasks.append(({
                "image_path": str(ann.image_path),
                "bboxes": [{"class_id": b.class_id, "cx": b.cx,
                             "cy": b.cy, "w": b.w, "h": b.h}
                            for b in ann.bboxes],
            }, str(out_dir), self.config["ingest"].get("backup_originals", True)))

        errors = []
        done_keys = []

        total_tasks = len(tasks)
        with ProcessPoolExecutor(max_workers=self.num_workers) as executor:
            futures = {executor.submit(_convert_single_worker, t): t[0]["image_path"]
                       for t in tasks}
            interval = self.config["ingest"].get("checkpoint_interval", 500)

            for i, future in enumerate(tqdm(as_completed(futures),
                                            total=len(futures),
                                            desc=f"转换 {dataset_name}")):
                key, err = future.result()
                if err:
                    errors.append((key, err))
                else:
                    done_keys.append(key)
                    if checkpoint and len(done_keys) % interval == 0:
                        checkpoint.mark_done_batch(done_keys[-interval:])
                        checkpoint.save()
                # Report progress
                if progress_callback:
                    progress_callback(i + 1, total_tasks, "ingest")

        if checkpoint:
            checkpoint.mark_done_batch(done_keys)
            checkpoint.save()

        if errors and self.logger:
            self.logger.warning(f"{dataset_name} 转换失败 {len(errors)} 张")

        # 写 classes_local.txt
        classes_path = self.unified_dir / dataset_name / "classes_local.txt"
        write_text(classes_path, "\n".join(classes))

        meta = DatasetMeta(
            name=dataset_name,
            version="1.0",
            collect_date="",
            format=fmt,
            classes=classes,
            image_count=len(annotations),
            root_path=dataset_root,
        )

        # 写元信息
        import json as _json
        meta_path = self.unified_dir / dataset_name / "meta.json"
        write_text(meta_path, _json.dumps(meta.to_dict(), ensure_ascii=False, indent=2))

        return meta

    def ingest_all(self, resume: bool = True):
        """扫描 raw_datasets/ 并接入所有子数据集（并行处理）"""
        raw_root = self.pool_root / "raw_datasets"
        if not raw_root.exists():
            raise FileNotFoundError(f"raw_datasets/ 不存在: {raw_root}")

        # 收集所有待处理的数据集
        dataset_tasks = [
            (ds_dir, ds_dir.name)
            for ds_dir in sorted(raw_root.iterdir())
            if ds_dir.is_dir()
        ]

        if not dataset_tasks:
            return []

        # 并行处理所有数据集
        from concurrent.futures import ThreadPoolExecutor, as_completed

        metas = []
        with ThreadPoolExecutor(max_workers=min(len(dataset_tasks), self.num_workers)) as executor:
            futures = {
                executor.submit(self.ingest_dataset, ds_dir, ds_name, None, "train", resume): ds_name
                for ds_dir, ds_name in dataset_tasks
            }

            for future in as_completed(futures):
                ds_name = futures[future]
                try:
                    meta = future.result()
                    metas.append(meta)
                except Exception as e:
                    if self.logger:
                        self.logger.warning(f"数据集 {ds_name} 处理失败: {e}")

        return metas
