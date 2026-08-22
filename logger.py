from __future__ import annotations

import logging
import sys
from datetime import datetime

from config.settings import Settings


def setup_logger(settings: Settings, logger_name: str = "mmp_reddit_monitor") -> logging.Logger:
    logs_dir = settings.base_dir / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    if getattr(sys.stdout, "encoding", None) != "utf-8" and hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    logger = logging.getLogger(logger_name)
    if logger.handlers:
        return logger

    logger.setLevel(logging.INFO)
    log_date = datetime.now(settings.zoneinfo()).strftime("%Y-%m-%d")
    formatter = logging.Formatter("%(asctime)s | %(levelname)s | %(message)s")

    stream_handler = logging.StreamHandler(sys.stdout)
    stream_handler.setFormatter(formatter)
    logger.addHandler(stream_handler)

    file_handler = logging.FileHandler(
        logs_dir / f"{logger_name}_{log_date}.log",
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    logger.propagate = False
    return logger
