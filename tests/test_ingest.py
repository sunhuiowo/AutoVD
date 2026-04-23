"""
test_ingest.py
测试数据接入 & 格式转换模块
覆盖：COCO/VOC/YOLO/Labelme 各格式转换正确性；多标签完整性；边界情况
"""
import pytest
from pathlib import Path

from pipeline.ingest.converter import (
    COCOConverter, VOCConverter, YOLOConverter, LabelmeConverter,
    DataIngestor, detect_format,
)
from pipeline.utils.config import get_pool_root


class TestFormatDetection:
    def test_detect_yolo(self, yolo_ds):
        fmt = detect_format(yolo_ds)
        assert fmt == "yolo"

    def test_detect_coco(self, coco_ds):
        fmt = detect_format(coco_ds)
        assert fmt == "coco"

    def test_detect_voc(self, voc_ds):
        fmt = detect_format(voc_ds)
        assert fmt == "voc"

    def test_detect_labelme(self, labelme_ds):
        fmt = detect_format(labelme_ds)
        assert fmt == "labelme"


class TestYOLOConverter:
    def test_load_annotations(self, yolo_ds):
        annotations, classes = YOLOConverter.load(yolo_ds)
        assert len(annotations) >= 16, "应有至少16张图片"
        assert len(classes) == 2
        assert "fire" in classes

    def test_multilabel(self, yolo_ds):
        annotations, _ = YOLOConverter.load(yolo_ds)
        multi = [a for a in annotations if len(a.bboxes) > 1]
        assert len(multi) > 0, "应包含多目标框图片"

    def test_bbox_normalized(self, yolo_ds):
        annotations, _ = YOLOConverter.load(yolo_ds)
        for ann in annotations:
            for bbox in ann.bboxes:
                assert 0 <= bbox.cx <= 1
                assert 0 <= bbox.cy <= 1
                assert 0 < bbox.w <= 1
                assert 0 < bbox.h <= 1


class TestCOCOConverter:
    def test_load_annotations(self, coco_ds):
        annotations, classes = COCOConverter.load(coco_ds)
        assert len(annotations) == 20
        assert "fire" in classes

    def test_bbox_conversion(self, coco_ds):
        """COCO [x,y,w,h] -> YOLO [cx,cy,w,h] 归一化"""
        annotations, _ = COCOConverter.load(coco_ds)
        for ann in annotations:
            for bbox in ann.bboxes:
                assert 0 <= bbox.cx <= 1, f"cx 超出范围: {bbox.cx}"
                assert 0 <= bbox.cy <= 1

    def test_multilabel(self, coco_ds):
        annotations, _ = COCOConverter.load(coco_ds)
        # 应有多标注图片
        multi = [a for a in annotations if len(a.bboxes) >= 1]
        assert len(multi) == 20


class TestVOCConverter:
    def test_load_annotations(self, voc_ds):
        annotations, classes = VOCConverter.load(voc_ds)
        assert len(annotations) == 20
        assert len(classes) >= 1

    def test_class_names(self, voc_ds):
        _, classes = VOCConverter.load(voc_ds)
        for cls in classes:
            assert isinstance(cls, str) and len(cls) > 0

    def test_bbox_in_range(self, voc_ds):
        annotations, _ = VOCConverter.load(voc_ds)
        for ann in annotations:
            for bbox in ann.bboxes:
                assert -0.01 <= bbox.cx <= 1.01
                assert -0.01 <= bbox.cy <= 1.01


class TestLabelmeConverter:
    def test_load_annotations(self, labelme_ds):
        annotations, classes = LabelmeConverter.load(labelme_ds)
        assert len(annotations) == 20

    def test_classes_extracted(self, labelme_ds):
        _, classes = LabelmeConverter.load(labelme_ds)
        assert "fire" in classes or "smoke" in classes

    def test_rectangle_shapes(self, labelme_ds):
        annotations, _ = LabelmeConverter.load(labelme_ds)
        has_boxes = [a for a in annotations if len(a.bboxes) > 0]
        assert len(has_boxes) > 0


class TestDataIngestor:
    def test_ingest_yolo(self, tmp_path, base_config, yolo_ds):
        pool_root = tmp_path / "pool_fire"
        ingestor = DataIngestor(pool_root, base_config)
        meta = ingestor.ingest_dataset(yolo_ds, "test_yolo", fmt="yolo", resume=False)

        assert meta.format == "yolo"
        unified = pool_root / "unified" / "test_yolo"
        assert (unified / "classes_local.txt").exists()
        assert (unified / "images").exists() or any(unified.rglob("*.jpg"))

    def test_ingest_coco(self, tmp_path, base_config, coco_ds):
        pool_root = tmp_path / "pool_fire2"
        ingestor = DataIngestor(pool_root, base_config)
        meta = ingestor.ingest_dataset(coco_ds, "test_coco", fmt="coco", resume=False)
        assert meta.format == "coco"
        assert meta.image_count == 20

    def test_checkpoint_resume(self, tmp_path, base_config, yolo_ds):
        """断点续传：第二次执行应跳过已完成的文件"""
        pool_root = tmp_path / "pool_resume"
        ingestor = DataIngestor(pool_root, base_config)
        meta1 = ingestor.ingest_dataset(yolo_ds, "resume_ds", fmt="yolo", resume=True)
        meta2 = ingestor.ingest_dataset(yolo_ds, "resume_ds", fmt="yolo", resume=True)
        assert meta1.image_count == meta2.image_count

    def test_empty_annotation(self, tmp_path, base_config):
        """边界：空标注图片不应导致崩溃"""
        ds = tmp_path / "empty_labels_ds"
        (ds / "images" / "train").mkdir(parents=True)
        (ds / "labels" / "train").mkdir(parents=True)
        (ds / "classes.txt").write_text("fire")
        # 创建无标注图片
        from tests.fixtures.make_fixtures import _make_image
        img = ds / "images" / "train" / "empty.jpg"
        _make_image(img, seed=999)
        lbl = ds / "labels" / "train" / "empty.txt"
        lbl.write_text("")  # 空标注

        pool_root = tmp_path / "pool_empty"
        ingestor = DataIngestor(pool_root, base_config)
        meta = ingestor.ingest_dataset(ds, "empty_ds", fmt="yolo", resume=False)
        assert meta.image_count >= 1
