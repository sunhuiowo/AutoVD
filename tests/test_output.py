"""
test_output.py
测试数据池输出模块
覆盖：data.yaml 合法；YOLOv8/v5 直接导入无报错；distribution_report 生成
"""
import pytest
import yaml
from pathlib import Path

from pipeline.output.builder import DatasetOutputBuilder
from pipeline.registry.class_registry import ClassRegistry
from tests.fixtures.make_fixtures import _make_image


def _make_split_dataset(pool_root: Path, n: int = 30, classes: list = None):
    """在 split/ 目录下创建测试数据"""
    classes = classes or ["fire", "smoke"]
    import random
    random.seed(42)

    for split in ["train", "val", "test"]:
        counts = {"train": int(n * 0.7), "val": int(n * 0.2), "test": n - int(n * 0.7) - int(n * 0.2)}
        (pool_root / "split" / split / "images").mkdir(parents=True)
        (pool_root / "split" / split / "labels").mkdir(parents=True)

        for i in range(counts[split]):
            img = pool_root / "split" / split / "images" / f"{split}_img_{i:04d}.jpg"
            _make_image(img, seed=i + hash(split) % 100)
            lbl = pool_root / "split" / split / "labels" / f"{split}_img_{i:04d}.txt"
            cls = random.randint(0, len(classes) - 1)
            lbl.write_text(f"{cls} 0.5 0.5 0.2 0.2")

    # 写 class_registry
    reg_dir = pool_root / "class_registry"
    reg_dir.mkdir(parents=True)
    (reg_dir / "pool_classes.txt").write_text("\n".join(classes))


class TestDatasetOutputBuilder:
    def test_dataset_final_structure(self, tmp_path, base_config):
        """验证 dataset_final/ 目录结构正确"""
        pool_root = tmp_path / "pool_output"
        _make_split_dataset(pool_root, n=30)

        builder = DatasetOutputBuilder(pool_root, base_config)
        final_dir = builder.build(["fire", "smoke"])

        assert (final_dir / "images" / "train").exists()
        assert (final_dir / "images" / "val").exists()
        assert (final_dir / "images" / "test").exists()
        assert (final_dir / "labels" / "train").exists()
        assert (final_dir / "labels" / "val").exists()
        assert (final_dir / "labels" / "test").exists()

    def test_data_yaml_valid(self, tmp_path, base_config):
        """data.yaml 应合法，包含必要字段"""
        pool_root = tmp_path / "pool_yaml"
        _make_split_dataset(pool_root, n=30)

        builder = DatasetOutputBuilder(pool_root, base_config)
        final_dir = builder.build(["fire", "smoke"])

        yaml_path = final_dir / "data.yaml"
        assert yaml_path.exists()

        with open(yaml_path) as f:
            data = yaml.safe_load(f)

        assert "nc" in data
        assert data["nc"] == 2
        assert "names" in data
        assert data["names"] == ["fire", "smoke"]
        assert "train" in data
        assert "val" in data
        assert "test" in data
        assert "path" in data

    def test_yolo_import_compatible(self, tmp_path, base_config):
        """验证 data.yaml 格式与 YOLOv8/v5 兼容"""
        pool_root = tmp_path / "pool_yolo_compat"
        _make_split_dataset(pool_root, n=30)

        builder = DatasetOutputBuilder(pool_root, base_config)
        final_dir = builder.build(["fire", "smoke"])

        with open(final_dir / "data.yaml") as f:
            cfg = yaml.safe_load(f)

        # YOLOv8 兼容：names 为 list，nc 为整数
        assert isinstance(cfg["nc"], int)
        assert isinstance(cfg["names"], list)
        assert len(cfg["names"]) == cfg["nc"]

    def test_version_file(self, tmp_path, base_config):
        """VERSION 文件应存在"""
        pool_root = tmp_path / "pool_version"
        _make_split_dataset(pool_root, n=20)

        builder = DatasetOutputBuilder(pool_root, base_config)
        final_dir = builder.build(["fire", "smoke"])

        assert (final_dir / "VERSION").exists()
        content = (final_dir / "VERSION").read_text()
        assert "version" in content

    def test_benchmark_symlink(self, tmp_path, base_config):
        """benchmark 应为指向 dataset_final/images/test/ 的软链接"""
        pool_root = tmp_path / "pool_benchmark"
        _make_split_dataset(pool_root, n=30)

        builder = DatasetOutputBuilder(pool_root, base_config)
        builder.build(["fire", "smoke"])

        benchmark = pool_root / "benchmark"
        assert benchmark.exists() or benchmark.is_symlink()
        if benchmark.is_symlink():
            target = benchmark.resolve()
            assert "test" in str(target)

    def test_distribution_report_generated(self, tmp_path, base_config):
        """distribution_report.html 应自动生成"""
        pool_root = tmp_path / "pool_report"
        _make_split_dataset(pool_root, n=30)

        builder = DatasetOutputBuilder(pool_root, base_config)
        final_dir = builder.build(["fire", "smoke"])

        report = final_dir / "distribution_report.html"
        assert report.exists()
        content = report.read_text()
        assert "Chart.js" in content or "chart" in content.lower()
        assert "fire" in content
