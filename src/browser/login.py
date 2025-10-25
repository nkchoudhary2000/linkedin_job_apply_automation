from __future__ import annotations

import os
import time

import re

from playwright.sync_api import BrowserContext, Page

from ..human_gate import pause_for_human
from ..logging_utils import get_logger
from ..types import Settings
from .session import save_storage_state


def _is_authenticated(page: Page) -> bool:
    try:
        page.goto("https://www.linkedin.com/feed/", wait_until="domcontentloaded")
        url = page.url.lower()
        if "checkpoint" in url or "login" in url:
            return False
        jobs_nav = page.locator("a[data-test-global-nav-link='jobs']")
        jobs_text_link = page.get_by_role("link", name=re.compile("jobs", re.I))
        shortcut_links = page.locator("a[href*='/jobs/']")
        profile_chip = page.locator("button[data-control-name='nav.settings']")
        for locator in (jobs_nav, jobs_text_link, shortcut_links, profile_chip):
            try:
                if locator and locator.count() > 0:
                    return True
            except Exception:
                continue
        return "linkedin.com/feed" in url
    except Exception:
        return False


def ensure_logged_in(page: Page, context: BrowserContext, settings: Settings) -> None:
    logger = get_logger()
    if _is_authenticated(page):
        if settings.login.use_storage_state:
            save_storage_state(context, settings.login.storage_path)
            logger.info("Authenticated via existing storage state.")
        return

    username = os.getenv("LINKEDIN_USERNAME")
    password = os.getenv("LINKEDIN_PASSWORD")
    if not username or not password:
        raise RuntimeError("LINKEDIN_USERNAME and LINKEDIN_PASSWORD must be set in the environment")

    logger.info("Performing credential-based login for %s", username)
    page.goto(settings.login.login_url, wait_until="domcontentloaded")
    page.fill("input#username", username)
    page.fill("input#password", password)
    page.click("button[type='submit']")

    if settings.login.two_fa_enabled:
        pause_for_human("Two-factor authentication detected. Complete verification, then press ENTER.")

    # Poll for authentication
    for _ in range(10):
        if _is_authenticated(page):
            if settings.login.use_storage_state:
                save_storage_state(context, settings.login.storage_path)
            page.goto("https://www.linkedin.com/jobs/", wait_until="domcontentloaded")
            logger.info("Login successful and storage state saved.")
            return
        time.sleep(2)

    pause_for_human("Login not yet confirmed. Resolve any browser prompts, then press ENTER to retry.")
    logger.warning("Login confirmation timed out; awaiting human intervention.")
    if not _is_authenticated(page):
        raise RuntimeError("Unable to confirm LinkedIn login.")
