"""
跨类别合并模块 - dataset_merge
将多个类别池的 dataset_final 合并为多类联合训练集
不修改各池原始文件，在临时副本中重写标注
"""
import asyncio
import shutil
import tempfile
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import yaml

from pipeline.utils.fileio import ensure_dir, list_images
from pipeline.registry.class_registry import GlobalClassMapper
from pipeline.output.builder import DatasetOutputBuilder


class DatasetMerger:
    """
    跨类别合并器。
    输入：任意多个 pool_*/dataset_final/
    输出：data_pool/dataset_merge/
    """

    def __init__(self, config: dict, logger=None):
        self.config = config
        self.logger = logger
        self.data_root = Path(config["data_root"])
        self.merge_dir = self.data_root / "dataset_merge"

    def merge(
        self,
        pool_names: List[str],
        output_dir: Optional[str] = None,
    ) -> Path:
        """
        执行跨池合并。
        pool_names: ["fire", "hardhat", "vest", ...]
        """
        out_dir = Path(output_dir) if output_dir else self.merge_dir
        ensure_dir(out_dir)

        pool_roots = [self.data_root / f"pool_{name}" for name in pool_names]

        # 检查各池 dataset_final 是否存在
        for pool_root in pool_roots:
            final = pool_root / "dataset_final"
            if not final.exists():
                raise FileNotFoundError(
                    f"{pool_root.name}/dataset_final 不存在，请先运行 pipeline"
                )

        if self.logger:
            self.logger.info(f"开始跨池合并: {pool_names} -> {out_dir}")

        # Step 1: 构建全局 class_id 映射表
        mapper = GlobalClassMapper(pool_roots)
        global_classes, pool_remap = mapper.build_global_map()
        mapper.save_global_map(out_dir, global_classes, pool_remap)

        if self.logger:
            self.logger.info(f"全局类别: {len(global_classes)}个 {global_classes}")

        # Step 2 & 3: 在临时目录中重写标注，合并写入 dataset_merge/
        splits = ["train", "val", "test"]
        for split in splits:
            ensure_dir(out_dir / "images" / split)
            ensure_dir(out_dir / "labels" / split)

        for pool_root in pool_roots:
            pool_name = pool_root.name  # e.g. pool_fire
            remap = pool_remap.get(pool_name, {})
            self._merge_pool(pool_root, out_dir, remap, splits)

        # 写 merged_data.yaml
        self._write_merged_yaml(out_dir, global_classes, splits)

        # 生成分布报告
        self._generate_report(out_dir, global_classes)

        if self.logger:
            self.logger.info(f"合并完成: {out_dir}")

        return out_dir

    def _merge_pool(
        self,
        pool_root: Path,
        out_dir: Path,
        remap: Dict[str, int],
        splits: List[str],
    ):
        """将单个类别池的数据合并到 dataset_merge/"""
        pool_name = pool_root.name
        final_dir = pool_root / "dataset_final"

        for split in splits:
            src_img_dir = final_dir / "images" / split
            src_lbl_dir = final_dir / "labels" / split
            dst_img_dir = out_dir / "images" / split
            dst_lbl_dir = out_dir / "labels" / split

            if not src_img_dir.exists():
                continue

            for img_path in list_images(src_img_dir):
                # 重命名避免跨池冲突：pool_fire_xxx.jpg
                new_name = f"{pool_name}_{img_path.name}"
                dst_img = dst_img_dir / new_name
                if not dst_img.exists():
                    shutil.copy2(img_path, dst_img)

                # 标注：重写 class_id（在内存中，不修改原始文件）
                lbl_src = src_lbl_dir / (img_path.stem + ".txt")
                dst_lbl = dst_lbl_dir / (Path(new_name).stem + ".txt")
                if lbl_src.exists():
                    remapped_lines = self._remap_label_file(lbl_src, remap)
                    dst_lbl.write_text("\n".join(remapped_lines), encoding="utf-8")

    def _remap_label_file(self, label_path: Path, remap: Dict[str, int]) -> List[str]:
        """将标注文件的 class_id 按全局映射重写，返回新行列表（不修改原文件）"""
        lines = label_path.read_text(encoding="utf-8").strip().splitlines()
        new_lines = []
        for line in lines:
            parts = line.strip().split()
            if not parts:
                continue
            old_id = parts[0]
            new_id = remap.get(old_id, int(old_id))
            new_lines.append(f"{new_id} " + " ".join(parts[1:]))
        return new_lines

    def _write_merged_yaml(self, out_dir: Path, global_classes: List[str], splits: List[str]):
        """写 data.yaml (YOLO标准) 和 merged_data.yaml"""
        # 使用相对于data.yaml位置的路径，方便YOLO直接训练
        data = {
            "path": str(out_dir.resolve()),
            "train": str((out_dir / "images" / "train").resolve()),
            "val": str((out_dir / "images" / "val").resolve()),
            "test": str((out_dir / "images" / "test").resolve()),
            "nc": len(global_classes),
            "names": {i: name for i, name in enumerate(global_classes)},
        }
        # YOLO标准命名: data.yaml
        with open(out_dir / "data.yaml", "w", encoding="utf-8") as f:
            yaml.dump(data, f, allow_unicode=True, default_flow_style=False)
        # 保留merged_data.yaml作为备份
        with open(out_dir / "merged_data.yaml", "w", encoding="utf-8") as f:
            yaml.dump(data, f, allow_unicode=True, default_flow_style=False)

    def _generate_report(self, out_dir: Path, global_classes: List[str]):
        """生成合并后的分布报告"""
        import json

        stats: Dict = {"splits": {}, "class_counts": defaultdict(lambda: defaultdict(int))}
        for split in ["train", "val", "test"]:
            img_dir = out_dir / "images" / split
            lbl_dir = out_dir / "labels" / split
            images = list_images(img_dir) if img_dir.exists() else []
            stats["splits"][split] = {"images": len(images), "labels": 0, "boxes": 0}

            for img in images:
                lbl = lbl_dir / (img.stem + ".txt")
                if lbl.exists():
                    stats["splits"][split]["labels"] += 1
                    for line in lbl.read_text().splitlines():
                        parts = line.strip().split()
                        if parts:
                            cls_id = int(parts[0])
                            stats["splits"][split]["boxes"] += 1
                            if cls_id < len(global_classes):
                                stats["class_counts"][split][global_classes[cls_id]] += 1

        html = self._render_html(out_dir, stats, global_classes)
        (out_dir / "distribution_report.html").write_text(html, encoding="utf-8")

    def _render_html(self, out_dir: Path, stats: dict, global_classes: List[str]) -> str:
        import json
        return f"""<!DOCTYPE html>
<html lang="zh">
<head>
<meta charset="UTF-8">
<title>dataset_merge - 合并分布报告</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4"></script>
<style>
  body {{ font-family: Arial, sans-serif; margin: 20px; background: #f5f5f5; }}
  .card {{ background: white; border-radius: 8px; padding: 20px; margin: 16px 0;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1); }}
  table {{ border-collapse: collapse; width: 100%; }}
  th, td {{ border: 1px solid #ddd; padding: 8px 12px; text-align: left; }}
  th {{ background: #4472C4; color: white; }}
  tr:nth-child(even) {{ background: #f2f2f2; }}
</style>
</head>
<body>
<h1>📊 dataset_merge - 跨类别合并分布报告</h1>
<p>输出路径: {out_dir}</p>
<div class="card">
  <h2>Split 统计</h2>
  <table id="splitTable">
    <tr><th>Split</th><th>图片数</th><th>有标注</th><th>目标框总数</th></tr>
  </table>
</div>
<div class="card">
  <h2>全局类别分布</h2>
  <canvas id="classChart" style="max-height:400px"></canvas>
</div>
<script>
const splitsData = {json.dumps(dict(stats["splits"]))};
const classData = {json.dumps({k: dict(v) for k, v in stats["class_counts"].items()})};
const classNames = {json.dumps(global_classes)};

const tbl = document.getElementById('splitTable');
for (const [split, d] of Object.entries(splitsData)) {{
  const row = tbl.insertRow();
  row.insertCell().textContent = split;
  row.insertCell().textContent = d.images;
  row.insertCell().textContent = d.labels;
  row.insertCell().textContent = d.boxes;
}}

const colors = ['#4472C4','#ED7D31','#A9D18E'];
const splitKeys = Object.keys(classData);
const datasets = splitKeys.map((split, si) => ({{
  label: split,
  data: classNames.map(cls => classData[split]?.[cls] || 0),
  backgroundColor: colors[si % colors.length],
}}));
new Chart(document.getElementById('classChart'), {{
  type: 'bar',
  data: {{ labels: classNames, datasets }},
  options: {{ responsive: true }}
}});
</script>
</body>
</html>"""
