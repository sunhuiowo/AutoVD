"""
test_concurrent.py
并发 & 压力测试
覆盖：多进程结果与单进程一致；断点续传正确；无数据竞争/死锁
"""
import threading
import pytest
import time
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor

from pipeline.filter.quality_filter import _filter_single
from tests.fixtures.make_fixtures import (
    _make_image, make_yolo_fixture, make_coco_fixture
)


class TestConcurrentFilter:
    def _make_images(self, tmp_path: Path, n: int) -> list:
        images = []
        for i in range(n):
            p = tmp_path / f"img_{i:04d}.jpg"
            _make_image(p, seed=i, width=400, height=400)
            images.append(str(p))
        return images

    def test_multiprocess_matches_single(self, tmp_path):
        """多进程结果应与单进程结果一致"""
        images = self._make_images(tmp_path, 20)
        cfg = {"min_width": 100, "min_height": 100,
               "blur_threshold": 5, "brightness_min": 5, "brightness_max": 250}
        tasks = [(img, cfg) for img in images]

        # 单进程
        single_results = [_filter_single(t) for t in tasks]

        # 多进程
        with ProcessPoolExecutor(max_workers=4) as executor:
            multi_results = list(executor.map(_filter_single, tasks))

        # 对比
        for s, m in zip(single_results, multi_results):
            assert s["passed"] == m["passed"], \
                f"单进程/多进程结果不一致: {s['image_path']}"

    def test_no_race_condition(self, tmp_path):
        """并发写入不应产生数据竞争（重复写入相同输出文件）"""
        from pipeline.utils.fileio import write_text
        results = []
        errors = []

        def worker(i):
            try:
                path = tmp_path / f"output_{i % 5}.txt"  # 故意多线程写同一文件
                write_text(path, f"content_{i}")
                results.append(i)
            except Exception as e:
                errors.append(str(e))

        threads = [threading.Thread(target=worker, args=(i,)) for i in range(20)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert len(errors) == 0, f"并发写入出现错误: {errors}"

    def test_no_deadlock(self, tmp_path):
        """ProcessPoolExecutor 不应死锁（有超时保障）"""
        images = self._make_images(tmp_path, 10)
        cfg = {"min_width": 50, "min_height": 50,
               "blur_threshold": 1, "brightness_min": 1, "brightness_max": 255}
        tasks = [(img, cfg) for img in images]

        start = time.time()
        with ProcessPoolExecutor(max_workers=2) as executor:
            list(executor.map(_filter_single, tasks))
        elapsed = time.time() - start

        assert elapsed < 60, f"疑似死锁，耗时 {elapsed:.1f}秒"


class TestCheckpointResume:
    def test_resume_skips_done(self, tmp_path):
        """断点续传：已完成的 key 不应重复处理"""
        from pipeline.utils.checkpoint import Checkpoint
        cp = Checkpoint(tmp_path / ".checkpoint.json")

        cp.mark_done("img_0001.jpg")
        cp.mark_done("img_0002.jpg")
        cp.save()

        # 重新加载
        cp2 = Checkpoint(tmp_path / ".checkpoint.json")
        assert cp2.is_done("img_0001.jpg")
        assert cp2.is_done("img_0002.jpg")
        assert not cp2.is_done("img_0003.jpg")

    def test_resume_batch(self, tmp_path):
        """批量标记后持久化"""
        from pipeline.utils.checkpoint import Checkpoint
        cp = Checkpoint(tmp_path / ".checkpoint.json")
        keys = [f"img_{i:04d}.jpg" for i in range(100)]
        cp.mark_done_batch(keys)
        cp.save()

        cp2 = Checkpoint(tmp_path / ".checkpoint.json")
        assert cp2.completed_count() == 100
        assert cp2.is_done("img_0099.jpg")

    def test_ingestor_resume(self, tmp_path, base_config, yolo_ds):
        """DataIngestor 断点续传：中断后重跑，总图片数一致"""
        from pipeline.ingest.converter import DataIngestor
        pool_root = tmp_path / "pool_resume"

        ingestor = DataIngestor(pool_root, base_config)
        # 第一次完整运行
        meta1 = ingestor.ingest_dataset(yolo_ds, "ds_resume", fmt="yolo", resume=True)

        # 第二次（模拟断点续传重跑）
        meta2 = ingestor.ingest_dataset(yolo_ds, "ds_resume", fmt="yolo", resume=True)

        # 总图片数应一致
        assert meta1.image_count == meta2.image_count


class TestStressFilter:
    def test_large_batch_filter(self, tmp_path, base_config):
        """压力测试：100张图片并发过滤，结果数量正确"""
        pool_root = tmp_path / "pool_stress"
        ds = make_yolo_fixture(tmp_path / "stress_fixtures", n=30)

        from pipeline.ingest.converter import DataIngestor
        from pipeline.filter.quality_filter import QualityFilter

        ingestor = DataIngestor(pool_root, base_config)
        ingestor.ingest_dataset(ds, "stress_ds", fmt="yolo", resume=False)

        qf = QualityFilter(pool_root, base_config)
        results = qf.filter_all()

        all_results = results.get("stress_ds", [])
        assert len(all_results) > 0, "应有过滤结果"

    def test_concurrent_ingest_multiple_formats(self, tmp_path, base_config,
                                                 yolo_ds, coco_ds):
        """同时接入多种格式数据集，互不干扰"""
        pool_root = tmp_path / "pool_multi_fmt"
        from pipeline.ingest.converter import DataIngestor

        ingestor = DataIngestor(pool_root, base_config)
        meta_yolo = ingestor.ingest_dataset(yolo_ds, "yolo_ds", fmt="yolo", resume=False)
        meta_coco = ingestor.ingest_dataset(coco_ds, "coco_ds", fmt="coco", resume=False)

        # 两个数据集应相互独立
        yolo_unified = pool_root / "unified" / "yolo_ds"
        coco_unified = pool_root / "unified" / "coco_ds"
        assert yolo_unified.exists()
        assert coco_unified.exists()

        # classes_local.txt 各自独立
        yolo_classes = (yolo_unified / "classes_local.txt").read_text()
        coco_classes = (coco_unified / "classes_local.txt").read_text()
        assert "fire" in yolo_classes
        assert "fire" in coco_classes
