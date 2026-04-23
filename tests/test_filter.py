"""
test_filter.py
测试质量过滤模块
覆盖：各过滤维度阈值边界；仅标记模式；filter_report.csv 完整性
"""
import csv
import pytest
import numpy as np
from pathlib import Path

from pipeline.filter.quality_filter import QualityFilter, _filter_single


class TestFilterSingle:
    """单图过滤函数单元测试"""

    def _make_img(self, path: Path, width=640, height=480,
                  blur=True, brightness=128):
        """创建测试图片"""
        import cv2
        path.parent.mkdir(parents=True, exist_ok=True)
        img = np.full((height, width, 3), brightness, dtype=np.uint8)
        if blur:
            # 添加锐利边缘
            cv2.rectangle(img, (10, 10), (100, 100), (0, 0, 0), 5)
            cv2.line(img, (0, 0), (width, height), (255, 255, 255), 3)
        else:
            # 完全均匀 = 极度模糊
            pass
        cv2.imwrite(str(path), img)

    def test_pass_normal_image(self, tmp_path):
        img = tmp_path / "good.jpg"
        self._make_img(img, width=640, height=480, blur=True, brightness=128)
        cfg = {"min_width": 320, "min_height": 320,
               "blur_threshold": 5, "brightness_min": 30, "brightness_max": 220}
        result = _filter_single((str(img), cfg))
        assert result["passed"]

    def test_fail_low_resolution(self, tmp_path):
        img = tmp_path / "small.jpg"
        self._make_img(img, width=100, height=100)
        cfg = {"min_width": 320, "min_height": 320,
               "blur_threshold": 5, "brightness_min": 30, "brightness_max": 220}
        result = _filter_single((str(img), cfg))
        assert not result["passed"]
        assert any("low_resolution" in r for r in result["reasons"])

    def test_fail_blurry(self, tmp_path):
        img = tmp_path / "blurry.jpg"
        self._make_img(img, width=640, height=480, blur=False, brightness=128)
        cfg = {"min_width": 100, "min_height": 100,
               "blur_threshold": 1000, "brightness_min": 30, "brightness_max": 220}
        result = _filter_single((str(img), cfg))
        assert not result["passed"]
        assert any("blurry" in r for r in result["reasons"])

    def test_fail_too_dark(self, tmp_path):
        img = tmp_path / "dark.jpg"
        self._make_img(img, width=640, height=480, blur=True, brightness=10)
        cfg = {"min_width": 100, "min_height": 100,
               "blur_threshold": 5, "brightness_min": 30, "brightness_max": 220}
        result = _filter_single((str(img), cfg))
        assert not result["passed"]
        assert any("too_dark" in r for r in result["reasons"])

    def test_fail_overexposed(self, tmp_path):
        img = tmp_path / "bright.jpg"
        self._make_img(img, width=640, height=480, blur=True, brightness=240)
        cfg = {"min_width": 100, "min_height": 100,
               "blur_threshold": 5, "brightness_min": 30, "brightness_max": 220}
        result = _filter_single((str(img), cfg))
        assert not result["passed"]
        assert any("overexposed" in r for r in result["reasons"])

    def test_metrics_present(self, tmp_path):
        img = tmp_path / "metrics.jpg"
        self._make_img(img, width=640, height=480)
        cfg = {"min_width": 100, "min_height": 100,
               "blur_threshold": 5, "brightness_min": 30, "brightness_max": 220}
        result = _filter_single((str(img), cfg))
        assert "width" in result["metrics"]
        assert "height" in result["metrics"]
        assert "blur_score" in result["metrics"]
        assert "brightness" in result["metrics"]


class TestQualityFilter:
    def _setup_pool(self, tmp_path, base_config, yolo_ds):
        """先接入数据，再过滤"""
        from pipeline.ingest.converter import DataIngestor
        pool_root = tmp_path / "pool_filter_test"
        ingestor = DataIngestor(pool_root, base_config)
        ingestor.ingest_dataset(yolo_ds, "ds_a", fmt="yolo", resume=False)
        return pool_root

    def test_filter_all_produces_report(self, tmp_path, base_config, yolo_ds):
        pool_root = self._setup_pool(tmp_path, base_config, yolo_ds)
        qf = QualityFilter(pool_root, base_config)
        results = qf.filter_all()

        assert "ds_a" in results
        report = pool_root / "filtered" / "ds_a" / "filter_report.csv"
        assert report.exists(), "filter_report.csv 必须生成"

    def test_filter_report_fields(self, tmp_path, base_config, yolo_ds):
        pool_root = self._setup_pool(tmp_path, base_config, yolo_ds)
        qf = QualityFilter(pool_root, base_config)
        qf.filter_all()

        report = pool_root / "filtered" / "ds_a" / "filter_report.csv"
        with open(report) as f:
            reader = csv.DictReader(f)
            rows = list(reader)

        assert len(rows) > 0
        required_fields = {"image_path", "passed", "filter_reason", "width",
                           "height", "blur_score", "brightness"}
        assert required_fields.issubset(set(reader.fieldnames or []))

    def test_mark_only_mode(self, tmp_path, base_config, yolo_ds):
        """仅标记模式：不应删除文件，仅打 flag"""
        cfg = dict(base_config)
        cfg["filter"] = dict(base_config["filter"])
        cfg["filter"]["mark_only"] = True
        cfg["filter"]["blur_threshold"] = 99999  # 让所有图片都被标记

        pool_root = self._setup_pool(tmp_path, cfg, yolo_ds)
        qf = QualityFilter(pool_root, cfg)
        qf.filter_all()

        # mark_only 模式下文件应该仍然存在（被复制）
        filtered_images = list((pool_root / "filtered" / "ds_a").rglob("*.jpg"))
        assert len(filtered_images) > 0

    def test_no_crash_empty_dataset(self, tmp_path, base_config):
        pool_root = tmp_path / "pool_empty"
        (pool_root / "unified" / "empty_ds" / "images").mkdir(parents=True)
        qf = QualityFilter(pool_root, base_config)
        results = qf.filter_all()
        # 空数据集应返回空列表，不崩溃
        assert results.get("empty_ds", []) == []
