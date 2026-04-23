"""
类别ID映射模块 - Phase 3
池内统一类别注册表，消除不同数据源间的ID冲突
支持别名合并、版本化管理
"""
import json
import shutil
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import yaml

from pipeline.utils.fileio import ensure_dir, write_text, read_text


class ClassRegistry:
    """
    池内类别注册表。
    扫描所有 classes_local.txt，构建统一 class_id 映射。
    支持别名合并（alias_map.yaml）和版本化历史。
    """

    def __init__(self, pool_root: Path, logger=None):
        self.pool_root = pool_root
        self.registry_dir = pool_root / "class_registry"
        self.classes_path = self.registry_dir / "pool_classes.txt"
        self.alias_map_path = self.registry_dir / "alias_map.yaml"
        self.versions_dir = self.registry_dir / "versions"
        self.logger = logger

        ensure_dir(self.registry_dir)
        ensure_dir(self.versions_dir)

    # ── 别名映射 ────────────────────────────────────────────────────────────────

    def load_alias_map(self) -> Dict[str, str]:
        """加载别名映射配置（如 helmet -> hard_hat）"""
        if not self.alias_map_path.exists():
            return {}
        with open(self.alias_map_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        return data.get("aliases", {})

    def save_alias_map(self, aliases: Dict[str, str]):
        """保存别名映射"""
        write_text(self.alias_map_path, yaml.dump(
            {"aliases": aliases}, allow_unicode=True, default_flow_style=False
        ))

    # ── 构建注册表 ──────────────────────────────────────────────────────────────

    def build(self, unified_dir: Path) -> Tuple[List[str], Dict[str, int]]:
        """
        扫描 unified/ 下所有 classes_local.txt，
        构建池内统一类别列表和映射表。
        返回 (class_names, name_to_id)
        """
        alias_map = self.load_alias_map()
        all_classes: List[str] = []
        seen = set()

        for local_txt in sorted(unified_dir.rglob("classes_local.txt")):
            classes = [l.strip() for l in local_txt.read_text().splitlines() if l.strip()]
            for cls in classes:
                # 应用别名
                canonical = alias_map.get(cls, cls)
                if canonical not in seen:
                    seen.add(canonical)
                    all_classes.append(canonical)

        name_to_id: Dict[str, int] = {name: idx for idx, name in enumerate(all_classes)}

        # 写入 pool_classes.txt
        self._save_classes(all_classes)

        if self.logger:
            self.logger.info(f"类别注册表: {len(all_classes)}个类别 {all_classes}")

        return all_classes, name_to_id

    def _save_classes(self, class_names: List[str]):
        """保存到 pool_classes.txt 并记录历史版本"""
        content = "\n".join(class_names)

        # 备份到 versions/
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        version_file = self.versions_dir / f"pool_classes_{ts}.txt"
        if self.classes_path.exists():
            shutil.copy2(self.classes_path, version_file)

        write_text(self.classes_path, content)

    def load(self) -> Tuple[List[str], Dict[str, int]]:
        """加载已有的注册表"""
        if not self.classes_path.exists():
            return [], {}
        classes = [l.strip() for l in
                   self.classes_path.read_text().splitlines() if l.strip()]
        return classes, {name: idx for idx, name in enumerate(classes)}

    # ── ID重写 ──────────────────────────────────────────────────────────────────

    def remap_labels(
        self,
        filtered_dir: Path,
        name_to_id: Dict[str, int],
        alias_map: Dict[str, str],
        local_classes: List[str],
    ) -> int:
        """
        将 filtered/ 下的标注文件 class_id 按池内统一映射重写。
        local_classes: 该数据集原始类别列表（顺序对应原始 class_id）
        返回重写成功的文件数。
        """
        count = 0
        for label_path in filtered_dir.rglob("*.txt"):
            if label_path.name in ("classes_local.txt", "pool_classes.txt"):
                continue
            lines = label_path.read_text(encoding="utf-8").strip().splitlines()
            new_lines = []
            for line in lines:
                parts = line.strip().split()
                if not parts:
                    continue
                old_id = int(parts[0])
                if old_id < len(local_classes):
                    original_name = local_classes[old_id]
                    canonical = alias_map.get(original_name, original_name)
                    new_id = name_to_id.get(canonical, old_id)
                else:
                    new_id = old_id
                new_lines.append(f"{new_id} " + " ".join(parts[1:]))
            label_path.write_text("\n".join(new_lines), encoding="utf-8")
            count += 1
        return count


# ─── 全局跨池映射（用于merge）──────────────────────────────────────────────────

class GlobalClassMapper:
    """
    跨类别池的全局 class_id 映射，用于 dataset_merge。
    扫描各池的 pool_classes.txt，构建全局不冲突映射。
    """

    def __init__(self, pool_roots: List[Path]):
        self.pool_roots = pool_roots

    def build_global_map(self) -> Tuple[List[str], Dict[str, Dict[str, int]]]:
        """
        返回:
          global_classes: 全局类别名称列表（去重后）
          pool_remap: {pool_name: {old_id_str: new_global_id}}
        """
        global_classes: List[str] = []
        seen: set = set()
        pool_class_lists: Dict[str, List[str]] = {}

        for pool_root in self.pool_roots:
            pool_name = pool_root.name
            classes_path = pool_root / "class_registry" / "pool_classes.txt"
            if not classes_path.exists():
                # 尝试从dataset_final/data.yaml读取
                data_yaml = pool_root / "dataset_final" / "data.yaml"
                if data_yaml.exists():
                    with open(data_yaml) as f:
                        d = yaml.safe_load(f)
                    names = d.get("names", [])
                    if isinstance(names, dict):
                        names = [names[k] for k in sorted(names.keys())]
                else:
                    continue
            else:
                names = [l.strip() for l in classes_path.read_text().splitlines() if l.strip()]

            pool_class_lists[pool_name] = names
            for cls in names:
                if cls not in seen:
                    seen.add(cls)
                    global_classes.append(cls)

        global_id_map: Dict[str, int] = {name: i for i, name in enumerate(global_classes)}

        pool_remap: Dict[str, Dict[str, int]] = {}
        for pool_name, local_classes in pool_class_lists.items():
            remap = {}
            for local_id, name in enumerate(local_classes):
                global_id = global_id_map.get(name, local_id)
                remap[str(local_id)] = global_id
            pool_remap[pool_name] = remap

        if not global_classes:
            raise RuntimeError("未从任何池构建全局类别映射，请确认各池已完成 Phase 3")

        return global_classes, pool_remap

    def save_global_map(self, output_dir: Path, global_classes: List[str],
                        pool_remap: Dict[str, Dict[str, int]]):
        ensure_dir(output_dir)
        map_path = output_dir / "global_class_map.yaml"
        data = {
            "global_classes": global_classes,
            "pool_remap": pool_remap,
        }
        with open(map_path, "w", encoding="utf-8") as f:
            yaml.dump(data, f, allow_unicode=True, default_flow_style=False)
        return map_path
