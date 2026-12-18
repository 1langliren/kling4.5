"""运行日志：控制台 + 文件，敏感字段脱敏。"""

from __future__ import annotations

import logging
import re
from datetime import datetime
from pathlib import Path

SENSITIVE_KEY = re.compile(r"cookie|session|token|msToken|uifid|pass", re.IGNORECASE)


def redact(value):
    """对字典/字符串做脱敏，避免 Cookie 等敏感信息进入日志。"""
    if isinstance(value, dict):
        return {
            key: ("***" if SENSITIVE_KEY.search(str(key)) else redact(item))
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [redact(item) for item in value]
    if isinstance(value, str) and len(value) > 300:
        return value[:300] + "...(truncated)"
    return value


def setup_logging(out_dir: Path, level: str = "INFO") -> logging.Logger:
    logger = logging.getLogger("douyin_collector")
    logger.setLevel(getattr(logging, level.upper(), logging.INFO))
    logger.propagate = False
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()

    formatter = logging.Formatter("%(asctime)s %(levelname)-7s %(message)s", "%Y-%m-%d %H:%M:%S")

    console = logging.StreamHandler()
    console.setFormatter(formatter)
    logger.addHandler(console)

    log_dir = out_dir / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / f"collect-{datetime.now():%Y%m%d-%H%M%S}.log"
    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    logger.debug("日志文件: %s", log_file)
    return logger
