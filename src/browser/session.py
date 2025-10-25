from __future__ import annotations

import os
from pathlib import Path
from typing import Tuple

from playwright.sync_api import Browser, BrowserContext, Error, Page, Playwright, sync_playwright

from ..types import Settings
from ..logging_utils import get_logger


def _resolve_device(pw: Playwright, device_name: str | None) -> dict:
    if not device_name:
        return {}
    device = pw.devices.get(device_name)
    return device or {}


def launch_browser(settings: Settings) -> Tuple[Playwright, Browser, BrowserContext, Page]:
    pw = sync_playwright().start()
    headless = os.getenv("PLAYWRIGHT_HEADLESS", "false").lower() == "true"
    browser = pw.chromium.launch(headless=headless)
    device_kwargs = _resolve_device(pw, os.getenv("PLAYWRIGHT_DEVICE"))

    context_kwargs: dict = {**device_kwargs}
    storage_state_path = settings.login.storage_path
    if settings.login.use_storage_state and storage_state_path.exists():
        context_kwargs["storage_state"] = str(storage_state_path)

    context = browser.new_context(**context_kwargs)
    page = context.new_page()
    page.set_default_timeout(settings.apply.per_job_timeout_sec * 1000)
    get_logger().info(
        "Browser launched (headless=%s, storage_state=%s)",
        headless,
        context_kwargs.get("storage_state", "none"),
    )
    return pw, browser, context, page


def save_storage_state(context: BrowserContext, path: Path) -> None:
    context.storage_state(path=str(path))


def shutdown(pw: Playwright, browser: Browser, context: BrowserContext) -> None:
    logger = get_logger()
    try:
        try:
            context.close()
        except Error:
            logger.warning("Browser context already closed.")
            pass
        try:
            browser.close()
        except Error:
            logger.warning("Browser already closed.")
            pass
    finally:
        pw.stop()
        logger.info("Playwright shut down cleanly.")
