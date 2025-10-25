from __future__ import annotations

import hashlib
import random
import re
import time
from datetime import datetime
from typing import Any, Optional

from playwright.sync_api import Locator, Page, TimeoutError as PlaywrightTimeoutError


def random_delay(min_delay: float, max_delay: float) -> float:
    """Sleep for a random duration between min and max seconds and return the delay."""
    delay = random.uniform(min_delay, max_delay)
    time.sleep(delay)
    return delay


def slugify(value: str) -> str:
    value = value.lower().strip()
    value = re.sub(r"[^a-z0-9]+", "-", value)
    return re.sub(r"-{2,}", "-", value).strip("-")


def stable_job_id(
    job_url: str | None,
    fallback_fields: Optional[list[str]] = None,
) -> str:
    if job_url and "currentJobId=" in job_url:
        return job_url.split("currentJobId=")[-1].split("&", 1)[0]
    if job_url and "/view/" in job_url:
        try:
            return job_url.rstrip("/").split("/")[-1].split("?")[0]
        except IndexError:
            pass
    joined = "|".join(fallback_fields or [])
    digest = hashlib.sha1(joined.encode("utf-8")).hexdigest()
    return digest[:16]


def safe_click(page: Page, locator_or_selector: str | Locator, timeout: int = 10_000) -> bool:
    try:
        locator = page.locator(locator_or_selector) if isinstance(locator_or_selector, str) else locator_or_selector
        locator.wait_for(state="visible", timeout=timeout)
        locator.click(timeout=timeout)
        return True
    except PlaywrightTimeoutError:
        return False


def current_timestamp_iso() -> str:
    return datetime.utcnow().replace(microsecond=0).isoformat() + "Z"


def hash_dict(payload: dict[str, Any]) -> str:
    dump = "|".join(f"{k}:{payload[k]}" for k in sorted(payload))
    return hashlib.md5(dump.encode("utf-8")).hexdigest()

