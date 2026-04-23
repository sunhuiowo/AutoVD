"""
test_merge.py
测试跨类别合并模块
覆盖：全局 ID 映射正确；各池原始文件不被修改；合并结果完整
"""
import pytest
import yaml
import shutil
from pathlib import Path

from pipeline.merge.merger import DatasetMerger
from tests.fixtures.make_fixtures import _make_image


def _make_pool_final(data_root: Path, pool_name: str,
                     classes: list, n: int = 10) -> Path:
    """创建完整的 pool_*/dataset_final/ 结构"""
    pool_root = data_root / f"pool_{pool_name}"
    final = pool_root / "dataset_final"
    reg_dir = pool_root / "class_registry"
    reg_dir.mkdir(parents=True)
    (reg_dir / "pool_classes.txt").write_text("\n".join(classes))

    import random
    random.seed(42)

    for split in ["train", "val", "test"]:
        (final / "images" / split).mkdir(parents=True)
        (final / "labels" / split).mkdir(parents=True)
        cnt = max(1, int(n * {"train": 0.7, "val": 0.2, "test": 0.1}[split]))
        for i in range(cnt):
            img = final / "images" / split / f"{pool_name}_img_{i:04d}.jpg"
            _make_image(img, seed=i + sum(ord(c) for c in pool_name))
            lbl = final / "labels" / split / f"{pool_name}_img_{i:04d}.txt"
            cls = random.randint(0, len(classes) - 1)
            lbl.write_text(f"{cls} 0.5 0.5 0.2 0.2")

    # 写 data.yaml
    with open(final / "data.yaml", "w") as f:
        yaml.dump({
            "path": str(final.resolve()),
            "train": "images/train", "val": "images/val", "test": "images/test",
            "nc": len(classes), "names": classes,
        }, f, allow_unicode=True)

    return pool_root


class TestDatasetMerger:
    def _make_config(self, data_root: Path) -> dict:
        from pipeline.utils.config import _DEFAULT_CONFIG
        import copy
        cfg = copy.deepcopy(_DEFAULT_CONFIG)
        cfg["data_root"] = str(data_root)
        return cfg

    def test_merge_output_structure(self, tmp_path):
        """合并后 dataset_merge/ 应有标准目录结构"""
        data_root = tmp_path / "data_pool"
        _make_pool_final(data_root, "fire", ["fire", "smoke"], n=10)
        _make_pool_final(data_root, "hardhat", ["hard_hat", "no_hard_hat"], n=10)

        merger = DatasetMerger(self._make_config(data_root))
        out = merger.merge(["fire", "hardhat"])

        assert (out / "images" / "train").exists()
        assert (out / "images" / "val").exists()
        assert (out / "images" / "test").exists()
        assert (out / "labels" / "train").exists()
        assert (out / "merged_data.yaml").exists()
        assert (out / "global_class_map.yaml").exists()

    def test_global_id_no_conflict(self, tmp_path):
        """全局 ID 映射中类别不应有 ID 冲突"""
        data_root = tmp_path / "data_pool"
        _make_pool_final(data_root, "fire", ["fire", "smoke"], n=10)
        _make_pool_final(data_root, "hardhat", ["hard_hat", "no_hard_hat"], n=10)

        merger = DatasetMerger(self._make_config(data_root))
        out = merger.merge(["fire", "hardhat"])

        with open(out / "global_class_map.yaml") as f:
            gmap = yaml.safe_load(f)

        global_classes = gmap["global_classes"]
        # 全局类别应各不相同
        assert len(global_classes) == len(set(global_classes))
        assert len(global_classes) == 4

    def test_original_files_not_modified(self, tmp_path):
        """合并操作不应修改各池的原始标注文件"""
        data_root = tmp_path / "data_pool"
        _make_pool_final(data_root, "fire", ["fire", "smoke"], n=10)

        # 记录原始标注内容
        orig_labels = {}
        for lbl in (data_root / "pool_fire" / "dataset_final").rglob("*.txt"):
            orig_labels[str(lbl)] = lbl.read_text()

        merger = DatasetMerger(self._make_config(data_root))
        merger.merge(["fire"])

        # 检查原始文件未被修改
        for path, content in orig_labels.items():
            assert Path(path).read_text() == content, \
                f"原始文件被修改: {path}"

    def test_merged_yaml_valid(self, tmp_path):
        """merged_data.yaml 应合法"""
        data_root = tmp_path / "data_pool"
        _make_pool_final(data_root, "fire", ["fire", "smoke"], n=10)
        _make_pool_final(data_root, "vest", ["reflective_vest"], n=10)

        merger = DatasetMerger(self._make_config(data_root))
        out = merger.merge(["fire", "vest"])

        with open(out / "merged_data.yaml") as f:
            cfg = yaml.safe_load(f)

        assert "nc" in cfg
        assert "names" in cfg
        assert cfg["nc"] == len(cfg["names"])
        assert cfg["nc"] == 3  # fire + smoke + reflective_vest

    def test_merged_labels_have_global_ids(self, tmp_path):
        """合并后标注文件的 class_id 应在全局映射范围内"""
        data_root = tmp_path / "data_pool"
        _make_pool_final(data_root, "fire", ["fire", "smoke"], n=15)
        _make_pool_final(data_root, "hardhat", ["hard_hat", "no_hard_hat"], n=15)

        merger = DatasetMerger(self._make_config(data_root))
        out = merger.merge(["fire", "hardhat"])

        with open(out / "merged_data.yaml") as f:
            cfg = yaml.safe_load(f)
        nc = cfg["nc"]

        for lbl in out.rglob("labels/**/*.txt"):
            for line in lbl.read_text().strip().splitlines():
                parts = line.strip().split()
                if parts:
                    cls_id = int(parts[0])
                    assert 0 <= cls_id < nc, \
                        f"class_id {cls_id} 超出全局范围 [0, {nc})"

    def test_distribution_report_generated(self, tmp_path):
        data_root = tmp_path / "data_pool"
        _make_pool_final(data_root, "fire", ["fire", "smoke"], n=10)

        merger = DatasetMerger(self._make_config(data_root))
        out = merger.merge(["fire"])

        assert (out / "distribution_report.html").exists()

    def test_merge_with_shared_class(self, tmp_path):
        """两个池共享 'smoke' 类别，全局应去重"""
        data_root = tmp_path / "data_pool"
        _make_pool_final(data_root, "fire", ["fire", "smoke"], n=10)
        _make_pool_final(data_root, "vest", ["smoke", "reflective_vest"], n=10)

        merger = DatasetMerger(self._make_config(data_root))
        out = merger.merge(["fire", "vest"])

        with open(out / "merged_data.yaml") as f:
            cfg = yaml.safe_load(f)

        # smoke 应只出现一次
        assert cfg["names"].count("smoke") == 1
        assert cfg["nc"] == 3
