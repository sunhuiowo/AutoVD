"""
数据池输出模块 - Phase 4
生成 dataset_final/（YOLO标准结构）、data.yaml、benchmark软链接、分布报告
优化：使用aiofiles流式异步复制，data.yaml使用相对路径，并行生成报告
"""
import asyncio
import json
import os
import shutil
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import yaml
from tqdm import tqdm

from pipeline.utils.fileio import ensure_dir, make_symlink, list_images
from pipeline.utils.config import get_num_workers


class DatasetOutputBuilder:
    """
    Phase 4：从 split/ 构建 dataset_final/，生成 data.yaml 和分布报告。
    """

    def __init__(self, pool_root: Path, config: dict, logger=None):
        self.pool_root = pool_root
        self.split_dir = pool_root / "split"
        self.final_dir = pool_root / "dataset_final"
        self.benchmark_link = pool_root / "benchmark"
        self.config = config
        self.logger = logger
        self.num_workers = get_num_workers(config)

    def build(self, class_names: List[str]) -> Path:
        """
        构建 dataset_final/，返回 dataset_final 路径。
        """
        ensure_dir(self.final_dir)
        splits = ["train", "val", "test"]

        # 并行复制文件
        self._copy_splits_parallel(splits)

        # 写 data.yaml（使用相对路径）
        self._write_data_yaml(class_names, splits)

        # 写 VERSION
        self._write_version()

        # benchmark 软链接
        if self.config.get("output", {}).get("benchmark_symlink", True):
            test_dir = self.final_dir / "images" / "test"
            if test_dir.exists():
                make_symlink(test_dir, self.benchmark_link)

        # 并行生成分布报告
        if self.config.get("output", {}).get("generate_report", True):
            self._generate_report_parallel(class_names)

        if self.logger:
            self.logger.info(f"dataset_final 构建完成: {self.final_dir}")

        return self.final_dir

    def _copy_splits_parallel(self, splits: List[str]):
        """并行复制文件（使用线程池+shutil，避开GIL的IO密集型任务）"""
        copy_tasks = []

        for split in splits:
            src_img_dir = self.split_dir / split / "images"
            src_lbl_dir = self.split_dir / split / "labels"
            dst_img_dir = self.final_dir / "images" / split
            dst_lbl_dir = self.final_dir / "labels" / split
            ensure_dir(dst_img_dir)
            ensure_dir(dst_lbl_dir)

            if src_img_dir.exists():
                for img in src_img_dir.iterdir():
                    copy_tasks.append((img, dst_img_dir / img.name))
            if src_lbl_dir.exists():
                for lbl in src_lbl_dir.iterdir():
                    copy_tasks.append((lbl, dst_lbl_dir / lbl.name))

        def copy_pair(src_dst: Tuple[Path, Path]):
            shutil.copy2(src_dst[0], src_dst[1])

        with ThreadPoolExecutor(max_workers=self.num_workers) as executor:
            list(tqdm(
                executor.map(copy_pair, copy_tasks),
                total=len(copy_tasks),
                desc="复制文件到 dataset_final",
            ))

    async def _async_copy_splits(self, splits: List[str]):
        """异步IO批量复制文件（保留方法，兼容旧代码）"""
        tasks = []
        for split in splits:
            src_img_dir = self.split_dir / split / "images"
            src_lbl_dir = self.split_dir / split / "labels"
            dst_img_dir = self.final_dir / "images" / split
            dst_lbl_dir = self.final_dir / "labels" / split
            ensure_dir(dst_img_dir)
            ensure_dir(dst_lbl_dir)

            if src_img_dir.exists():
                for img in src_img_dir.iterdir():
                    tasks.append(self._async_copy_stream(img, dst_img_dir / img.name))

            if src_lbl_dir.exists():
                for lbl in src_lbl_dir.iterdir():
                    tasks.append(self._async_copy_stream(lbl, dst_lbl_dir / lbl.name))

        # 批量执行，避免同时开启太多文件句柄
        batch_size = 200
        for i in range(0, len(tasks), batch_size):
            await asyncio.gather(*tasks[i:i + batch_size])

    async def _async_copy_stream(self, src: Path, dst: Path):
        """真正的流式异步复制（不把整个文件加载到内存）"""
        import aiofiles
        dst.parent.mkdir(parents=True, exist_ok=True)
        async with aiofiles.open(src, "rb") as f_in:
            async with aiofiles.open(dst, "wb") as f_out:
                # 流式复制，1MB chunk
                while True:
                    chunk = await f_in.read(1024 * 1024)
                    if not chunk:
                        break
                    await f_out.write(chunk)

    def _write_data_yaml(self, class_names: List[str], splits: List[str]):
        """写标准 YOLO data.yaml（使用相对路径）"""
        # 使用相对于 dataset_final 的路径
        data = {
            "path": "./",  # 相对路径，便于移动
            "train": "images/train",
            "val": "images/val",
            "test": "images/test",
            "nc": len(class_names),
            "names": class_names,
        }
        yaml_path = self.final_dir / "data.yaml"
        with open(yaml_path, "w", encoding="utf-8") as f:
            yaml.dump(data, f, allow_unicode=True, default_flow_style=False)

    def _write_version(self):
        """写 VERSION 文件"""
        from datetime import datetime
        version_content = (
            f"version: {datetime.now().strftime('%Y%m%d_%H%M%S')}\n"
            f"pool: {self.pool_root.name}\n"
            f"generated_by: data_pool_system v1.2\n"
        )
        (self.final_dir / "VERSION").write_text(version_content, encoding="utf-8")

    def _generate_report(self, class_names: List[str]):
        """生成 distribution_report.html"""
        stats = self._collect_stats_parallel(class_names)
        html = self._render_report_html(stats, class_names)
        report_path = self.final_dir / "distribution_report.html"
        report_path.write_text(html, encoding="utf-8")
        if self.logger:
            self.logger.info(f"分布报告已生成: {report_path}")

    def _generate_report_parallel(self, class_names: List[str]):
        """并行生成分布报告"""
        stats = self._collect_stats_parallel(class_names)
        html = self._render_report_html(stats, class_names)
        report_path = self.final_dir / "distribution_report.html"
        report_path.write_text(html, encoding="utf-8")
        if self.logger:
            self.logger.info(f"分布报告已生成: {report_path}")

    def _collect_stats_parallel(self, class_names: List[str]) -> dict:
        """并行收集统计数据"""
        stats = {
            "splits": {},
            "class_counts": defaultdict(lambda: defaultdict(int)),
            "image_sizes": [],
        }

        def collect_split(split: str) -> dict:
            """收集单个split的统计"""
            split_stats = {"images": 0, "labels": 0, "boxes": 0}
            class_counts = defaultdict(int)
            sizes = []

            img_dir = self.final_dir / "images" / split
            lbl_dir = self.final_dir / "labels" / split
            images = list_images(img_dir) if img_dir.exists() else []
            split_stats["images"] = len(images)

            for img in images:
                try:
                    import cv2
                    im = cv2.imread(str(img))
                    if im is not None:
                        sizes.append((im.shape[1], im.shape[0]))
                except Exception:
                    pass

                lbl = lbl_dir / (img.stem + ".txt") if lbl_dir.exists() else None
                if lbl and lbl.exists():
                    split_stats["labels"] += 1
                    for line in lbl.read_text().splitlines():
                        parts = line.strip().split()
                        if parts:
                            cls_id = int(parts[0])
                            split_stats["boxes"] += 1
                            if cls_id < len(class_names):
                                class_counts[class_names[cls_id]] += 1

            return split, split_stats, dict(class_counts), sizes

        # 并行收集所有split的统计
        with ThreadPoolExecutor(max_workers=3) as executor:
            futures = [executor.submit(collect_split, split) for split in ["train", "val", "test"]]
            for future in futures:
                split, split_stats, class_counts, sizes = future.result()
                stats["splits"][split] = split_stats
                stats["class_counts"][split] = class_counts
                stats["image_sizes"].extend(sizes[:1000])  # 每个split最多1000个样本

        # 限制总样本数
        stats["image_sizes"] = stats["image_sizes"][:5000]

        return stats

    def _collect_stats(self, class_names: List[str]) -> dict:
        """保留旧方法，委托给并行版本"""
        return self._collect_stats_parallel(class_names)

    def _render_report_html(self, stats: dict, class_names: List[str]) -> str:
        """渲染HTML分布报告"""
        splits_json = json.dumps(stats["splits"])
        class_counts_json = json.dumps(dict(stats["class_counts"]))
        sizes_json = json.dumps(stats["image_sizes"][:5000])  # 限制前5000条

        return f"""<!DOCTYPE html>
<html lang="zh">
<head>
<meta charset="UTF-8">
<title>{self.pool_root.name} - 数据分布报告</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4"></script>
<style>
  body {{ font-family: Arial, sans-serif; margin: 20px; background: #f5f5f5; }}
  h1 {{ color: #333; }}
  .card {{ background: white; border-radius: 8px; padding: 20px; margin: 16px 0;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1); }}
  table {{ border-collapse: collapse; width: 100%; }}
  th, td {{ border: 1px solid #ddd; padding: 8px 12px; text-align: left; }}
  th {{ background: #4472C4; color: white; }}
  tr:nth-child(even) {{ background: #f2f2f2; }}
  .charts {{ display: flex; flex-wrap: wrap; gap: 20px; }}
  .chart-box {{ flex: 1; min-width: 300px; }}
</style>
</head>
<body>
<h1>📊 {self.pool_root.name} 数据分布报告</h1>

<div class="card">
  <h2>Split 统计</h2>
  <table id="splitTable">
    <tr><th>Split</th><th>图片数</th><th>有标注</th><th>目标框总数</th></tr>
  </table>
</div>

<div class="card">
  <h2>类别分布</h2>
  <div class="charts">
    <div class="chart-box"><canvas id="classChart"></canvas></div>
  </div>
</div>

<div class="card">
  <h2>图片尺寸分布</h2>
  <div class="charts">
    <div class="chart-box"><canvas id="sizeChart"></canvas></div>
  </div>
</div>

<script>
const splitsData = {splits_json};
const classData = {class_counts_json};
const sizesData = {sizes_json};

// Split表格
const tbl = document.getElementById('splitTable');
for (const [split, d] of Object.entries(splitsData)) {{
  const row = tbl.insertRow();
  row.insertCell().textContent = split;
  row.insertCell().textContent = d.images;
  row.insertCell().textContent = d.labels;
  row.insertCell().textContent = d.boxes;
}}

// 类别分布柱状图
const classLabels = {json.dumps(class_names)};
const datasets = [];
const colors = ['#4472C4','#ED7D31','#A9D18E','#FF0000','#FFC000'];
const splitKeys = Object.keys(classData);
splitKeys.forEach((split, si) => {{
  datasets.push({{
    label: split,
    data: classLabels.map(cls => classData[split][cls] || 0),
    backgroundColor: colors[si % colors.length],
  }});
}});
new Chart(document.getElementById('classChart'), {{
  type: 'bar',
  data: {{ labels: classLabels, datasets }},
  options: {{ responsive: true, plugins: {{ legend: {{ position: 'top' }} }} }}
}});

// 尺寸分布散点图（前5000条）
const scatterData = sizesData.slice(0, 2000).map(([w, h]) => ({{x: w, y: h}}));
new Chart(document.getElementById('sizeChart'), {{
  type: 'scatter',
  data: {{ datasets: [{{ label: '图片尺寸 (WxH)', data: scatterData,
    backgroundColor: 'rgba(68,114,196,0.3)' }}] }},
  options: {{ responsive: true,
    scales: {{ x: {{ title: {{ display: true, text: '宽度(px)' }} }},
               y: {{ title: {{ display: true, text: '高度(px)' }} }} }} }}
}});
</script>
</body>
</html>
"""
