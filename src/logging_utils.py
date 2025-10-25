from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path
from typing import Optional, Tuple

from .types import Settings

_RUN_LOGGER: Optional[logging.Logger] = None
_RUN_LOG_PATH: Optional[Path] = None


def configure_run_logger(settings: Settings) -> Tuple[logging.Logger, Path]:
    """Create a timestamped run logger writing to records/logs."""
    global _RUN_LOGGER, _RUN_LOG_PATH
    log_dir = Path(settings.logging.run_log_dir)
    log_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    log_path = log_dir / f"run_{timestamp}.log"

    logger = logging.getLogger("linkedin_auto_apply")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()

    formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
    file_handler = logging.FileHandler(log_path, encoding="utf-8")
    file_handler.setFormatter(formatter)
    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)

    logger.addHandler(file_handler)
    logger.addHandler(stream_handler)

    _RUN_LOGGER = logger
    _RUN_LOG_PATH = log_path
    logger.info("Run logger initialized at %s", log_path)
    return logger, log_path


def get_logger() -> logging.Logger:
    if _RUN_LOGGER is None:
        raise RuntimeError("Run logger has not been configured yet.")
    return _RUN_LOGGER


def get_log_path() -> Path:
    if _RUN_LOG_PATH is None:
        raise RuntimeError("Run logger has not been configured yet.")
    return _RUN_LOG_PATH

