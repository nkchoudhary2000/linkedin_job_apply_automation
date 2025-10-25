from __future__ import annotations

import uuid
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict

import yaml
from dotenv import load_dotenv

from .types import Settings


def _load_env() -> None:
    # Load .env only once.
    load_dotenv(override=False)


def _read_yaml_config(path: Path) -> Dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"Configuration file not found: {path}")
    with path.open("r", encoding="utf-8") as handle:
        return yaml.safe_load(handle) or {}


@lru_cache(maxsize=1)
def get_settings(config_path: str = "config.yaml") -> Settings:
    _load_env()
    data = _read_yaml_config(Path(config_path))
    settings = Settings(**data)
    if not settings.run_id:
        settings.run_id = str(uuid.uuid4())
    return settings


settings = get_settings()
