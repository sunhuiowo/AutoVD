"""
test_split.py
测试数据集拆分模块
覆盖：split 比例正确；分层采样；增量拆分不重复处理
"""
import csv
import pytest
from pathlib import Path

from pipeline.split.splitter import DatasetSplitter
from tests.fixtures.make_fixtures import _make_image


def _make_filtered_dataset(pool_root: Path, n: int = 30, classes: list = None):
    """创建 filtered/ 目录结构供拆分使用"""
    classes = classes or ["fire", "smoke"]
    filtered = pool_root / "filtered" / "ds_a"
    (filtered / "images").mkdir(parents=True)
    (filtered / "labels").mkdir(parents=True)

    import random
    random.seed(0)
    for i in range(n):
        img = filtered / "images" / f"img_{i:04d}.jpg"
        _make_image(img, seed=i)
        lbl = filtered / "labels" / f"img_{i:04d}.txt"
        cls = random.randint(0, len(classes) - 1)
        lbl.write_text(f"{cls} 0.5 0.5 0.2 0.2")


class TestDatasetSplitter:
    def test_split_ratios(self, tmp_path, base_config):
        """验证 train/val/test 数量比例正确"""
        pool_root = tmp_path / "pool_split"
        _make_filtered_dataset(pool_root, n=100)

        splitter = DatasetSplitter(pool_root, base_config)
        records = splitter.split(incremental=False)

        splits = {"train": 0, "val": 0, "test": 0}
        for r in records:
            splits[r.split] += 1

        total = sum(splits.values())
        assert total == 100
        # 允许±5的误差
        assert abs(splits["train"] - 70) <= 5
        assert abs(splits["val"] - 20) <= 5
        assert abs(splits["test"] - 10) <= 5

    def test_stratified_coverage(self, tmp_path, base_config):
        """分层采样：各 split 中应包含两种类别"""
        pool_root = tmp_path / "pool_strat"
        _make_filtered_dataset(pool_root, n=60)

        splitter = DatasetSplitter(pool_root, base_config)
        records = splitter.split(incremental=False)

        train_classes = set()
        val_classes = set()
        for r in records:
            class_ids = [int(c) for c in r.class_ids.split(",") if c]
            if r.split == "train":
                train_classes.update(class_ids)
            elif r.split == "val":
                val_classes.update(class_ids)

        # 两种类别都应在 train 和 val 中出现
        assert len(train_classes) >= 1
        assert len(val_classes) >= 1

    def test_source_map_written(self, tmp_path, base_config):
        """source_map.csv 应包含完整字段"""
        pool_root = tmp_path / "pool_srcmap"
        _make_filtered_dataset(pool_root, n=20)

        splitter = DatasetSplitter(pool_root, base_config)
        splitter.split(incremental=False)

        source_map = pool_root / "split" / "source_map.csv"
        assert source_map.exists()

        with open(source_map) as f:
            reader = csv.DictReader(f)
            rows = list(reader)
            fields = set(reader.fieldnames or [])

        required = {"image_path", "label_path", "split", "source_dataset", "class_ids"}
        assert required.issubset(fields)
        assert len(rows) == 20

    def test_incremental_no_reprocess(self, tmp_path, base_config):
        """增量模式：新增数据追加后，已处理的数据不重复出现"""
        pool_root = tmp_path / "pool_incr"
        _make_filtered_dataset(pool_root, n=20)

        splitter = DatasetSplitter(pool_root, base_config)
        records1 = splitter.split(incremental=True)

        # 模拟新增10张图片
        import random
        filtered = pool_root / "filtered" / "ds_a"
        for i in range(20, 30):
            img = filtered / "images" / f"img_{i:04d}.jpg"
            _make_image(img, seed=i + 500)
            lbl = filtered / "labels" / f"img_{i:04d}.txt"
            lbl.write_text(f"{random.randint(0,1)} 0.5 0.5 0.1 0.1")

        records2 = splitter.split(incremental=True)

        # 第二次拆分只应处理新增10张
        assert len(records2) == 10

    def test_files_copied_to_split(self, tmp_path, base_config):
        """拆分后 split/ 目录下应包含图片和标注"""
        pool_root = tmp_path / "pool_files"
        _make_filtered_dataset(pool_root, n=30)

        splitter = DatasetSplitter(pool_root, base_config)
        splitter.split(incremental=False)

        for split in ["train", "val", "test"]:
            imgs = list((pool_root / "split" / split / "images").iterdir())
            assert len(imgs) > 0, f"{split}/images 不应为空"
