"""
数据集拆分模块 - Phase 3
train/val/test 分层采样，source_map.csv，增量拆分
优化：并行文件复制，批量CSV写入，使用相对路径
"""
import csv
import random
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from tqdm import tqdm

from pipeline.utils.models import SplitRecord
from pipeline.utils.fileio import ensure_dir, safe_copy, list_images
from pipeline.utils.config import get_num_workers


class DatasetSplitter:
    """
    数据集拆分器。
    输入：pool/filtered/
    输出：pool/split/{train,val,test}/
    """

    def __init__(self, pool_root: Path, config: dict, logger=None):
        self.pool_root = pool_root
        self.filtered_dir = pool_root / "filtered"
        self.split_dir = pool_root / "split"
        self.config = config
        self.split_cfg = config.get("split", {})
        self.logger = logger
        self.num_workers = get_num_workers(config)

        # 读取拆分比例
        self.train_ratio = self.split_cfg.get("train_ratio", 0.7)
        self.val_ratio = self.split_cfg.get("val_ratio", 0.2)
        self.test_ratio = self.split_cfg.get("test_ratio", 0.1)
        self.stratified = self.split_cfg.get("stratified", True)
        self.seed = self.split_cfg.get("random_seed", 42)

        assert abs(self.train_ratio + self.val_ratio + self.test_ratio - 1.0) < 1e-6, \
            "train+val+test比例之和必须为1"

    def split(self, incremental: bool = True) -> List[SplitRecord]:
        """
        执行拆分。
        incremental=True：仅对新增数据拆分，不重处理已有。
        """
        ensure_dir(self.split_dir / "train" / "images")
        ensure_dir(self.split_dir / "train" / "labels")
        ensure_dir(self.split_dir / "val" / "images")
        ensure_dir(self.split_dir / "val" / "labels")
        ensure_dir(self.split_dir / "test" / "images")
        ensure_dir(self.split_dir / "test" / "labels")

        # 读取已拆分的记录（使用相对路径）
        existing_paths = self._load_existing_paths() if incremental else set()

        # 收集所有图片及其标注
        items = self._collect_items(existing_paths)

        if not items:
            if self.logger:
                self.logger.info("无新增数据需要拆分")
            return []

        # 执行拆分
        if self.stratified:
            split_assignments = self._stratified_split(items)
        else:
            split_assignments = self._random_split(items)

        # 并行复制文件并生成记录
        records = self._copy_files_parallel(split_assignments)

        # 批量写入source_map
        self._write_source_map_batch(records, append=incremental)

        if self.logger:
            splits_count = defaultdict(int)
            for _, s in split_assignments:
                splits_count[s] += 1
            self.logger.info(
                f"拆分完成: train={splits_count['train']}, "
                f"val={splits_count['val']}, test={splits_count['test']}"
            )

        return records

    def _copy_files_parallel(self, split_assignments: List[Tuple]) -> List[SplitRecord]:
        """并行复制文件并生成记录"""
        records = []
        lock = __import__("threading").Lock()

        def copy_one(item_split: Tuple) -> SplitRecord:
            item, split_name = item_split
            img_path, label_path, source_ds, class_ids = item

            # 复制图片
            img_dst = self.split_dir / split_name / "images" / img_path.name
            safe_copy(img_path, img_dst)

            # 复制标注
            lbl_dst = None
            if label_path and label_path.exists():
                lbl_dst = self.split_dir / split_name / "labels" / (img_path.stem + ".txt")
                safe_copy(label_path, lbl_dst)

            # 使用相对路径存储（跨平台兼容）
            rel_img = str(img_path.resolve().relative_to(self.split_dir.resolve()))
            rel_lbl = str(lbl_dst.resolve().relative_to(self.split_dir.resolve())) if lbl_dst else ""

            return SplitRecord(
                image_path=rel_img,
                label_path=rel_lbl,
                split=split_name,
                source_dataset=source_ds,
                class_ids=",".join(str(c) for c in class_ids),
            )

        with ThreadPoolExecutor(max_workers=self.num_workers) as executor:
            futures = [executor.submit(copy_one, item_split) for item_split in split_assignments]

            for future in tqdm(as_completed(futures), total=len(futures), desc="拆分文件复制"):
                try:
                    records.append(future.result())
                except Exception as e:
                    if self.logger:
                        self.logger.warning(f"文件复制失败: {e}")

        return records

    def _collect_items(self, existing_paths: set) -> List[Tuple]:
        """收集filtered/下所有图片，排除已处理的"""
        items = []
        for ds_dir in sorted(self.filtered_dir.iterdir()):
            if not ds_dir.is_dir():
                continue
            ds_name = ds_dir.name
            img_dir = ds_dir / "images"
            lbl_dir = ds_dir / "labels"
            images = list_images(img_dir) if img_dir.exists() else list_images(ds_dir)

            for img in images:
                # 使用相对路径作为唯一标识
                img_rel = str(img.resolve().relative_to(self.split_dir.resolve()))
                if img_rel in existing_paths:
                    continue
                label = lbl_dir / (img.stem + ".txt") if lbl_dir.exists() else None
                # 读取class_ids
                class_ids = []
                if label and label.exists():
                    for line in label.read_text().splitlines():
                        parts = line.strip().split()
                        if parts:
                            class_ids.append(int(parts[0]))
                items.append((img, label, ds_name, class_ids))
        return items

    def _random_split(self, items: List) -> List[Tuple]:
        rng = random.Random(self.seed)
        shuffled = list(items)
        rng.shuffle(shuffled)
        n = len(shuffled)
        n_train = int(n * self.train_ratio)
        n_val = int(n * self.val_ratio)

        result = []
        for i, item in enumerate(shuffled):
            if i < n_train:
                result.append((item, "train"))
            elif i < n_train + n_val:
                result.append((item, "val"))
            else:
                result.append((item, "test"))
        return result

    def _stratified_split(self, items: List) -> List[Tuple]:
        """按类别分层采样，保证各split中类别分布均衡"""
        rng = random.Random(self.seed)

        # 按主要类别分组（取第一个class_id作为分层key）
        groups: Dict[str, List] = defaultdict(list)
        for item in items:
            _, _, _, class_ids = item
            key = str(class_ids[0]) if class_ids else "no_label"
            groups[key].append(item)

        result = []
        for key, group in groups.items():
            rng.shuffle(group)
            n = len(group)
            n_train = max(1, int(n * self.train_ratio))
            n_val = max(1, int(n * self.val_ratio))

            for i, item in enumerate(group):
                if i < n_train:
                    result.append((item, "train"))
                elif i < n_train + n_val:
                    result.append((item, "val"))
                else:
                    result.append((item, "test"))

        return result

    def _load_existing_paths(self) -> set:
        """从 source_map.csv 加载已处理的图片相对路径"""
        source_map = self.split_dir / "source_map.csv"
        if not source_map.exists():
            return set()
        existing = set()
        with open(source_map, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                existing.add(row.get("image_path", ""))
        return existing

    def _write_source_map_batch(self, records: List[SplitRecord], append: bool = False):
        """批量写入 source_map.csv"""
        if not records:
            return
        source_map = self.split_dir / "source_map.csv"
        mode = "a" if append and source_map.exists() else "w"

        with open(source_map, mode, newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=[
                "image_path", "label_path", "split", "source_dataset", "class_ids"
            ])
            if mode == "w":
                writer.writeheader()
            # 批量写入减少IO次数
            for r in records:
                writer.writerow({
                    "image_path": r.image_path,
                    "label_path": r.label_path,
                    "split": r.split,
                    "source_dataset": r.source_dataset,
                    "class_ids": r.class_ids,
                })
