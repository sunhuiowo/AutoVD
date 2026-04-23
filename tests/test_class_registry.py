"""
test_class_registry.py
测试类别 ID 映射模块
覆盖：多源冲突自动消解；别名合并；版本化记录
"""
import pytest
from pathlib import Path

from pipeline.registry.class_registry import ClassRegistry, GlobalClassMapper


class TestClassRegistry:
    def _make_unified(self, root: Path, datasets: dict) -> Path:
        """
        datasets: {ds_name: [class_names]}
        """
        unified = root / "unified"
        for ds_name, classes in datasets.items():
            p = unified / ds_name / "classes_local.txt"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("\n".join(classes))
        return unified

    def test_single_dataset(self, tmp_path):
        unified = self._make_unified(tmp_path, {"ds_a": ["fire", "smoke"]})
        pool_root = tmp_path
        reg = ClassRegistry(pool_root)
        classes, id_map = reg.build(unified)

        assert "fire" in classes
        assert "smoke" in classes
        assert id_map["fire"] != id_map["smoke"]
        assert sorted(id_map.values()) == list(range(len(classes)))

    def test_multi_source_conflict(self, tmp_path):
        """两个数据集类别顺序不同，应合并到统一ID"""
        unified = self._make_unified(tmp_path, {
            "ds_a": ["fire", "smoke"],
            "ds_b": ["smoke", "fire", "flame"],  # 顺序不同
        })
        reg = ClassRegistry(tmp_path)
        classes, id_map = reg.build(unified)

        # fire 和 smoke 应各只有一个 ID
        assert classes.count("fire") == 1
        assert classes.count("smoke") == 1
        assert "flame" in classes
        assert len(classes) == 3

    def test_alias_merging(self, tmp_path):
        """别名合并：helmet -> hard_hat"""
        unified = self._make_unified(tmp_path, {
            "ds_a": ["hard_hat"],
            "ds_b": ["helmet"],
        })
        reg = ClassRegistry(tmp_path)
        # 配置别名映射
        reg.save_alias_map({"helmet": "hard_hat"})
        classes, id_map = reg.build(unified)

        # helmet 应被合并为 hard_hat，最终只有一个类别
        assert "hard_hat" in classes
        assert "helmet" not in classes
        assert len(classes) == 1

    def test_version_history(self, tmp_path):
        """每次变更应自动记录历史版本"""
        unified = self._make_unified(tmp_path, {"ds_a": ["fire"]})
        reg = ClassRegistry(tmp_path)
        reg.build(unified)

        # 第二次 build（新增类别）
        (unified / "ds_b" / "classes_local.txt").parent.mkdir(parents=True, exist_ok=True)
        (unified / "ds_b" / "classes_local.txt").write_text("smoke")
        reg.build(unified)

        versions = list(reg.versions_dir.glob("*.txt"))
        assert len(versions) >= 1, "应有至少1个历史版本"

    def test_pool_classes_txt_written(self, tmp_path):
        unified = self._make_unified(tmp_path, {"ds_a": ["fire", "smoke"]})
        reg = ClassRegistry(tmp_path)
        reg.build(unified)
        assert reg.classes_path.exists()
        content = reg.classes_path.read_text()
        assert "fire" in content
        assert "smoke" in content

    def test_load_returns_same(self, tmp_path):
        unified = self._make_unified(tmp_path, {"ds_a": ["fire", "smoke"]})
        reg = ClassRegistry(tmp_path)
        classes_built, map_built = reg.build(unified)
        classes_loaded, map_loaded = reg.load()
        assert classes_built == classes_loaded
        assert map_built == map_loaded

    def test_remap_labels(self, tmp_path):
        """验证标注 class_id 按统一映射重写"""
        unified = self._make_unified(tmp_path, {
            "ds_a": ["smoke", "fire"],   # 原始: smoke=0, fire=1
        })
        reg = ClassRegistry(tmp_path)
        _, name_to_id = reg.build(unified)  # 统一后 fire=0, smoke=1（按字母序）

        # 模拟 filtered/ 目录中的标注文件
        filtered = tmp_path / "filtered" / "ds_a" / "labels"
        filtered.mkdir(parents=True)
        lbl = filtered / "img_0000.txt"
        # 原始标注: class_id=0(smoke), class_id=1(fire)
        lbl.write_text("0 0.5 0.5 0.2 0.2\n1 0.3 0.3 0.1 0.1")

        local_classes = ["smoke", "fire"]  # ds_a 的原始类别列表
        reg.remap_labels(tmp_path / "filtered" / "ds_a", name_to_id, {}, local_classes)

        new_content = lbl.read_text().strip().splitlines()
        new_ids = [int(line.split()[0]) for line in new_content]

        # smoke(原0) -> name_to_id["smoke"]
        # fire(原1)  -> name_to_id["fire"]
        expected = [name_to_id["smoke"], name_to_id["fire"]]
        assert new_ids == expected


class TestGlobalClassMapper:
    def _make_pool(self, root: Path, pool_name: str, classes: list) -> Path:
        pool_root = root / f"pool_{pool_name}"
        reg_dir = pool_root / "class_registry"
        reg_dir.mkdir(parents=True)
        (reg_dir / "pool_classes.txt").write_text("\n".join(classes))
        return pool_root

    def test_no_conflict(self, tmp_path):
        """不同池的类别名称完全不同，不应产生冲突"""
        p1 = self._make_pool(tmp_path, "fire", ["fire", "smoke"])
        p2 = self._make_pool(tmp_path, "hardhat", ["hard_hat", "no_hard_hat"])

        mapper = GlobalClassMapper([p1, p2])
        global_classes, pool_remap = mapper.build_global_map()

        assert len(global_classes) == 4
        # 每个池的ID映射应指向全局正确的ID
        assert pool_remap["pool_fire"]["0"] == global_classes.index("fire")
        assert pool_remap["pool_hardhat"]["0"] == global_classes.index("hard_hat")

    def test_shared_class_dedup(self, tmp_path):
        """两个池共享类别名称时，全局只有一个ID"""
        p1 = self._make_pool(tmp_path, "fire", ["fire", "smoke"])
        p2 = self._make_pool(tmp_path, "vest", ["smoke", "reflective_vest"])

        mapper = GlobalClassMapper([p1, p2])
        global_classes, _ = mapper.build_global_map()

        assert global_classes.count("smoke") == 1
        assert len(global_classes) == 3

    def test_save_global_map(self, tmp_path):
        p1 = self._make_pool(tmp_path, "fire", ["fire"])
        mapper = GlobalClassMapper([p1])
        global_classes, pool_remap = mapper.build_global_map()
        mapper.save_global_map(tmp_path / "merge_out", global_classes, pool_remap)
        assert (tmp_path / "merge_out" / "global_class_map.yaml").exists()
