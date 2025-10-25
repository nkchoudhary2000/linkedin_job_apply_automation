from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

import pandas as pd


def _ensure_parent(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)


def log_application_csv(csv_path: str, row: Dict[str, Any]) -> None:
    path = Path(csv_path)
    _ensure_parent(path)
    df = pd.DataFrame([row])
    if path.exists():
        df.to_csv(path, mode="a", index=False, header=False)
    else:
        df.to_csv(path, index=False)


def log_application_json(json_dir: str, job_id: str, payload: Dict[str, Any]) -> Path:
    out_dir = Path(json_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    timestamp = str(payload.get("timestamp", "event")).replace(":", "").replace(" ", "_")
    filename = f"{timestamp}_{job_id}.json"
    out_path = out_dir / filename
    with out_path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
    return out_path


def save_text_snapshot(directory: str, job_id: str, html: str) -> Path:
    out_dir = Path(directory)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{job_id}.html"
    with out_path.open("w", encoding="utf-8") as handle:
        handle.write(html)
    return out_path
