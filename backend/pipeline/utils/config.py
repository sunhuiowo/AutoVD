"""配置管理工具"""
import yaml
import os
from pathlib import Path
from typing import Any, Dict


_DEFAULT_CONFIG = {
    "data_root": "./data_pool",
    "concurrency": {
        "worker_multiplier": 2,
        "max_workers": 32,
        "batch_size": 1000,
        "async_io": True,
    },
    "ingest": {
        "supported_formats": ["coco", "voc", "yolo", "labelme"],
        "backup_originals": True,
        "checkpoint_interval": 500,
    },
    "filter": {
        "min_width": 320,
        "min_height": 320,
        "blur_threshold": 100,
        "brightness_min": 30,
        "brightness_max": 220,
        "mark_only": False,
    },
    "dedup": {
        "phash_hamming_threshold": 10,
        "clip_cosine_threshold": 0.95,
        "use_clip": False,
        "faiss_batch_size": 10000,
    },
    "split": {
        "train_ratio": 0.7,
        "val_ratio": 0.2,
        "test_ratio": 0.1,
        "stratified": True,
        "random_seed": 42,
    },
    "output": {
        "yolo_version": "v8",
        "generate_report": True,
        "benchmark_symlink": True,
    },
    "logging": {
        "level": "INFO",
        "format": "json",
        "per_pool": True,
    },
    "monitoring": {
        "prometheus": False,
        "metrics_port": 9090,
    },
}


def load_config(config_path: str = "config.yaml") -> Dict[str, Any]:
    """加载配置，合并默认值"""
    cfg = _DEFAULT_CONFIG.copy()
    p = Path(config_path)
    if p.exists():
        with open(p, "r", encoding="utf-8") as f:
            user_cfg = yaml.safe_load(f) or {}
        cfg = _deep_merge(cfg, user_cfg)
    return cfg


def _deep_merge(base: dict, override: dict) -> dict:
    result = base.copy()
    for k, v in override.items():
        if k in result and isinstance(result[k], dict) and isinstance(v, dict):
            result[k] = _deep_merge(result[k], v)
        else:
            result[k] = v
    return result


def get_pool_root(config: Dict, pool_name: str, base_path: Path = None) -> Path:
    """获取类别池根目录（相对于PROJECT_ROOT解析）

    Args:
        config: 配置字典
        pool_name: 池名称
        base_path: 可选的基础路径，默认为config.py的上两级目录（即backend/的父目录/项目根）
    """
    if base_path is None:
        # base_path是pipeline模块的上两级（pipeline -> backend -> 项目根）
        base_path = Path(__file__).parent.parent.parent
    # data_root可能是相对路径如"./backend/data_pool"，需要resolve以获取绝对路径
    data_root = Path(config["data_root"])
    if not data_root.is_absolute():
        # 相对路径基于base_path解析
        data_root = (base_path / data_root).resolve()
    else:
        data_root = data_root.resolve()
    return data_root / f"pool_{pool_name}"


def get_num_workers(config: Dict) -> int:
    """根据配置和CPU核数计算并发数"""
    cpu_count = os.cpu_count() or 4
    desired = cpu_count * config["concurrency"]["worker_multiplier"]
    return min(desired, config["concurrency"]["max_workers"])
