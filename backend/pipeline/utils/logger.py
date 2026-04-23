"""结构化JSON日志工具"""
import logging
import json
import traceback
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional


class JsonFormatter(logging.Formatter):
    """JSON格式日志格式化器"""

    def format(self, record: logging.LogRecord) -> str:
        log_data: Dict[str, Any] = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        # 附加额外字段
        for key in ["pool", "phase", "count", "duration", "error"]:
            if hasattr(record, key):
                log_data[key] = getattr(record, key)
        if record.exc_info:
            log_data["traceback"] = traceback.format_exception(*record.exc_info)
        return json.dumps(log_data, ensure_ascii=False)


def setup_logger(
    name: str,
    config: Optional[Dict] = None,
    pool_name: Optional[str] = None,
) -> logging.Logger:
    """创建结构化日志器"""
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger

    cfg = config or {}
    log_cfg = cfg.get("logging", {})
    level = getattr(logging, log_cfg.get("level", "INFO").upper(), logging.INFO)
    logger.setLevel(level)

    formatter: logging.Formatter
    if log_cfg.get("format") == "json":
        formatter = JsonFormatter()
    else:
        formatter = logging.Formatter(
            "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
        )

    # 控制台输出
    ch = logging.StreamHandler()
    ch.setFormatter(formatter)
    logger.addHandler(ch)

    # 文件输出
    data_root = cfg.get("data_root", "./data_pool")
    if pool_name and log_cfg.get("per_pool", True):
        log_dir = Path(data_root) / f"pool_{pool_name}" / "logs"
    else:
        log_dir = Path(data_root) / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)

    log_file = log_dir / f"{name}_{datetime.now().strftime('%Y%m%d')}.log"
    fh = logging.FileHandler(log_file, encoding="utf-8")
    fh.setFormatter(formatter)
    logger.addHandler(fh)

    return logger


class PoolLogger:
    """带池名称上下文的日志包装器"""

    def __init__(self, logger: logging.Logger, pool_name: str):
        self._logger = logger
        self._pool = pool_name

    def _extra(self, **kwargs) -> Dict:
        return {"pool": self._pool, **kwargs}

    def info(self, msg: str, **kwargs):
        self._logger.info(msg, extra=self._extra(**kwargs))

    def warning(self, msg: str, **kwargs):
        self._logger.warning(msg, extra=self._extra(**kwargs))

    def error(self, msg: str, **kwargs):
        self._logger.error(msg, extra=self._extra(**kwargs))

    def debug(self, msg: str, **kwargs):
        self._logger.debug(msg, extra=self._extra(**kwargs))
