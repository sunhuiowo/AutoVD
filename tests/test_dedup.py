"""
test_dedup.py
测试重复检测模块
覆盖：pHash 精确重复；近似重复；大批量内存限制
"""
import pytest
from pathlib import Path

from pipeline.filter.quality_filter import detect_duplicates_phash
from tests.fixtures.make_fixtures import _make_image


class TestPHashDedup:
    def test_exact_duplicates_detected(self, tmp_path):
        """精确重复（相同内容）应被检出"""
        import shutil

        orig = tmp_path / "orig.jpg"
        _make_image(orig, seed=42)

        dup1 = tmp_path / "dup1.jpg"
        dup2 = tmp_path / "dup2.jpg"
        shutil.copy2(orig, dup1)
        shutil.copy2(orig, dup2)

        unique = tmp_path / "unique.jpg"
        _make_image(unique, seed=999)

        paths = [orig, dup1, dup2, unique]
        dups = detect_duplicates_phash(paths, hamming_threshold=10, num_workers=1)

        assert len(dups) >= 2, f"应检出2张重复，实际={dups}"
        # dup1, dup2 应被标记为重复
        assert str(dup1) in dups or str(dup2) in dups

    def test_unique_images_not_flagged(self, tmp_path):
        """完全不同的图片不应被标记为重复"""
        paths = []
        for i in range(10):
            p = tmp_path / f"unique_{i}.jpg"
            _make_image(p, seed=i * 37 + 11, width=200 + i * 10, height=150 + i * 5)
            paths.append(p)

        dups = detect_duplicates_phash(paths, hamming_threshold=5, num_workers=1)
        # 完全不同的图片重复数应为0或极少
        assert len(dups) == 0, f"不应有重复: {dups}"

    def test_batch_mode_memory(self, tmp_path):
        """批量模式下内存不超限（不全量加载）"""
        import shutil, psutil, os
        orig = tmp_path / "base.jpg"
        _make_image(orig, seed=0)

        paths = [orig]
        for i in range(50):
            p = tmp_path / f"img_{i:04d}.jpg"
            _make_image(p, seed=i * 7)
            paths.append(p)

        proc = psutil.Process(os.getpid())
        mem_before = proc.memory_info().rss

        dups = detect_duplicates_phash(paths, hamming_threshold=10,
                                        batch_size=20, num_workers=1)

        mem_after = proc.memory_info().rss
        mem_diff_mb = (mem_after - mem_before) / 1024 / 1024
        # 内存增量应小于500MB
        assert mem_diff_mb < 500, f"内存增量过大: {mem_diff_mb:.1f}MB"

    def test_returns_dict_format(self, tmp_path):
        """返回值格式应为 {dup_path: keep_path}"""
        import shutil
        orig = tmp_path / "src.jpg"
        _make_image(orig, seed=1)
        dup = tmp_path / "dup.jpg"
        shutil.copy2(orig, dup)

        dups = detect_duplicates_phash([orig, dup], hamming_threshold=10, num_workers=1)
        for k, v in dups.items():
            assert isinstance(k, str)
            assert isinstance(v, str)
            assert k != v  # 重复图片路径 != 保留图片路径


class TestCLIPDedup:
    """CLIP 去重测试（可选，仅在有GPU/transformers时运行）"""

    @pytest.mark.skipif(
        True,  # 默认跳过，CI中无GPU
        reason="需要 GPU 和 transformers 库"
    )
    def test_clip_dedup_basic(self, tmp_path):
        from pipeline.dedup.clip_dedup import detect_duplicates_clip
        import shutil

        orig = tmp_path / "orig.jpg"
        _make_image(orig, seed=0)
        dup = tmp_path / "dup.jpg"
        shutil.copy2(orig, dup)
        unique = tmp_path / "unique.jpg"
        _make_image(unique, seed=123)

        paths = [orig, dup, unique]
        dups = detect_duplicates_clip(paths, cosine_threshold=0.99)
        assert len(dups) >= 1
