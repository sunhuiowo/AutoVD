"""
Pipeline 主协调器
将 Phase 1-4 串联，管理各阶段执行与状态
"""
import json
from pathlib import Path
from typing import Dict, List, Optional

from pipeline.utils.config import get_pool_root
from pipeline.utils.logger import setup_logger, PoolLogger
from pipeline.utils.fileio import ensure_dir
from pipeline.ingest.converter import DataIngestor
from pipeline.filter.quality_filter import QualityFilter
from pipeline.registry.class_registry import ClassRegistry
from pipeline.split.splitter import DatasetSplitter
from pipeline.output.builder import DatasetOutputBuilder


class PoolPipeline:
    """
    单个类别池的完整 Pipeline（Phase 1-4）。
    支持按阶段执行、断点续传、状态查询。
    """

    def __init__(self, pool_name: str, config: dict, logger=None):
        self.pool_name = pool_name
        self.config = config
        self.pool_root = get_pool_root(config, pool_name)
        ensure_dir(self.pool_root)

        base_logger = logger or setup_logger(f"pool.{pool_name}", config, pool_name)
        self.logger = PoolLogger(base_logger, pool_name)

        # 各阶段模块
        self.ingestor = DataIngestor(self.pool_root, config, base_logger)
        self.quality_filter = QualityFilter(self.pool_root, config, base_logger)
        self.registry = ClassRegistry(self.pool_root, base_logger)
        self.splitter = DatasetSplitter(self.pool_root, config, base_logger)
        self.output_builder = DatasetOutputBuilder(self.pool_root, config, base_logger)

    # ─── Phase 1: 数据接入 & 格式标准化 ───────────────────────────────────────

    def run_phase1(self, resume: bool = True):
        self.logger.info("=== Phase 1: 数据接入 & 格式标准化 ===", phase="1")
        metas = self.ingestor.ingest_all(resume=resume)
        self.logger.info(f"Phase 1 完成: 接入 {len(metas)} 个数据集", phase="1",
                         count=len(metas))
        self._update_status("phase1", "done", {"datasets": len(metas)})
        return metas

    # ─── Phase 2: 质量过滤 & 重复检测 ─────────────────────────────────────────

    def run_phase2(self):
        self.logger.info("=== Phase 2: 质量过滤 ===", phase="2")
        all_results = self.quality_filter.filter_all()
        total = sum(len(v) for v in all_results.values())
        passed = sum(sum(1 for r in v if r.passed) for v in all_results.values())
        self.logger.info(f"Phase 2 完成: {passed}/{total} 通过", phase="2",
                         count=total)
        self._update_status("phase2", "done", {"total": total, "passed": passed})

    # ─── Phase 3: 类别 ID 映射 & 数据集拆分 ───────────────────────────────────

    def run_phase3(self):
        self.logger.info("=== Phase 3: 类别注册 & 数据集拆分 ===", phase="3")

        # 3a. 构建类别注册表
        unified_dir = self.pool_root / "unified"
        class_names, name_to_id = self.registry.build(unified_dir)

        # 3b. 重写 filtered/ 下各数据集的标注 ID
        alias_map = self.registry.load_alias_map()
        filtered_dir = self.pool_root / "filtered"
        if filtered_dir.exists():
            for ds_dir in sorted(filtered_dir.iterdir()):
                if not ds_dir.is_dir():
                    continue
                # 读取该数据集的原始类别列表
                local_txt = unified_dir / ds_dir.name / "classes_local.txt"
                local_classes = []
                if local_txt.exists():
                    local_classes = [l.strip() for l in
                                     local_txt.read_text().splitlines() if l.strip()]
                self.registry.remap_labels(ds_dir, name_to_id, alias_map, local_classes)

        # 3c. 数据集拆分
        records = self.splitter.split(incremental=True)

        self.logger.info(f"Phase 3 完成: {len(class_names)} 类别, {len(records)} 条记录",
                         phase="3", count=len(records))
        self._update_status("phase3", "done",
                            {"class_count": len(class_names), "records": len(records)})
        return class_names

    # ─── Phase 4: 数据池输出 ──────────────────────────────────────────────────

    def run_phase4(self):
        self.logger.info("=== Phase 4: 数据池输出 ===", phase="4")
        class_names, _ = self.registry.load()
        if not class_names:
            raise RuntimeError("类别注册表为空，请先运行 Phase 3")
        final_dir = self.output_builder.build(class_names)
        self.logger.info(f"Phase 4 完成: {final_dir}", phase="4")
        self._update_status("phase4", "done", {"output": str(final_dir)})
        return final_dir

    # ─── 全流程 ───────────────────────────────────────────────────────────────

    def run_all(self, resume: bool = True):
        self.logger.info(f"开始完整 Pipeline: pool_{self.pool_name}")
        self.run_phase1(resume=resume)
        self.run_phase2()
        self.run_phase3()
        self.run_phase4()
        self.logger.info(f"Pipeline 全部完成: pool_{self.pool_name}")

    # ─── 工具方法 ─────────────────────────────────────────────────────────────

    def generate_report(self):
        """单独刷新分布报告"""
        class_names, _ = self.registry.load()
        self.output_builder._generate_report(class_names)
        self.logger.info("分布报告已刷新")

    def print_status(self):
        """打印当前 Pipeline 状态"""
        status = self._load_status()
        print(f"\n=== pool_{self.pool_name} 状态 ===")
        for phase, info in status.items():
            state = info.get("state", "pending")
            meta = info.get("meta", {})
            icon = "✅" if state == "done" else "⏳"
            print(f"  {icon} {phase}: {state}  {meta}")
        print()

    def _status_path(self) -> Path:
        return self.pool_root / ".pipeline_status.json"

    def _load_status(self) -> dict:
        p = self._status_path()
        if p.exists():
            with open(p) as f:
                return json.load(f)
        return {}

    def _update_status(self, phase: str, state: str, meta: dict = None):
        status = self._load_status()
        status[phase] = {"state": state, "meta": meta or {}}
        with open(self._status_path(), "w") as f:
            json.dump(status, f, ensure_ascii=False, indent=2)
