from __future__ import annotations

import sys
import traceback
from pathlib import Path

from playwright.sync_api import Error as PlaywrightError

from .browser.apply import attempt_easy_apply
from .browser.login import ensure_logged_in
from .browser.search import collect_job_cards, extract_job_details, focus_job_card, open_jobs_search
from .browser.session import launch_browser, shutdown
from .config import get_settings
from .human_gate import pause_for_human
from .logging_utils import configure_run_logger, get_logger
from .storage.db import db_connection, has_recent_application, record_application
from .storage.logger import log_application_csv, log_application_json, save_text_snapshot
from .utils import current_timestamp_iso, random_delay


def run() -> None:
    settings = get_settings()
    logger, log_path = configure_run_logger(settings)
    logger.info("Starting LinkedIn automation run; logs at %s", log_path)
    pw, browser, context, page = launch_browser(settings)
    applications_today = 0

    try:
        ensure_logged_in(page, context, settings)
        logger.info("Login confirmed; navigating to LinkedIn Jobs search")
        open_jobs_search(page, settings)
        job_cards = collect_job_cards(page, settings)
        logger.info("Collected %s job cards for review", len(job_cards))

        with db_connection() as conn:
            for card in job_cards:
                job_details = card.to_dict()
                job_details["timestamp"] = current_timestamp_iso()
                status = "pending"
                resume_attached = None

                if settings.dedupe.enable and has_recent_application(
                    conn, card.job_id, card.company, settings.dedupe.lookback_days
                ):
                    status = "skipped_duplicate"
                    logger.info("Skipping %s at %s (duplicate within %s days)", card.job_title, card.company, settings.dedupe.lookback_days)
                    _log_attempt(settings, job_details, status, resume_attached)
                    record_application(conn, card.job_id, card.company, status, settings.run_id, settings.apply.notes_template)
                    continue

                try:
                    focus_job_card(page, card)
                    logger.info("Focused job %s at %s", card.job_title, card.company)
                    job_details.update(extract_job_details(page, card))

                    if settings.logging.save_job_html_snapshot:
                        html = page.content()
                        save_text_snapshot(settings.logging.json_dir, f"{card.job_id}_detail", html)

                    if settings.search.only_easy_apply and not card.via_easy_apply:
                        status = "no_easy_apply"
                        logger.info("Job %s at %s lacks Easy Apply; status=%s", card.job_title, card.company, status)
                    else:
                        logger.info("Attempting Easy Apply for %s at %s", card.job_title, card.company)
                        status, resume_attached = attempt_easy_apply(page, job_details, settings)
                        if status == "applied":
                            applications_today += 1
                        logger.info("Easy Apply result for %s at %s: %s (resume_attached=%s)", card.job_title, card.company, status, resume_attached)
                    _log_attempt(settings, job_details, status, resume_attached)
                    record_application(conn, card.job_id, card.company, status, settings.run_id, settings.apply.notes_template)

                    if settings.rate_limits.enable:
                        if applications_today >= settings.rate_limits.daily_application_cap:
                            print("Daily application cap reached. Stopping further submissions.")
                            logger.info("Daily application cap %s reached; stopping run", settings.rate_limits.daily_application_cap)
                            break
                        random_delay(settings.rate_limits.min_delay_sec, settings.rate_limits.max_delay_sec)

                except PlaywrightError as pw_err:
                    status = "error"
                    _handle_exception(page, settings, card.job_id, pw_err)
                    pause_for_human("Resolve the browser issue, then press ENTER to continue or close to exit.")
                    _log_attempt(settings, job_details, status, resume_attached)
                    record_application(conn, card.job_id, card.company, status, settings.run_id, settings.apply.notes_template)
                except Exception as exc:
                    status = "error"
                    _handle_exception(page, settings, card.job_id, exc)
                    pause_for_human("An unexpected error occurred. Fix it, then press ENTER to continue.")
                    _log_attempt(settings, job_details, status, resume_attached)
                    record_application(conn, card.job_id, card.company, status, settings.run_id, settings.apply.notes_template)

    finally:
        shutdown(pw, browser, context)


def _handle_exception(page, settings, job_id: str, exc: Exception) -> None:
    logger = get_logger()
    print("Error:", exc)
    traceback.print_exc()
    logger.exception("Error while processing job %s: %s", job_id, exc)
    if settings.debug.screenshot_on_error:
        screenshot_path = Path(settings.debug.screenshot_dir) / f"{job_id}_error.png"
        screenshot_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            page.screenshot(path=str(screenshot_path))
            print(f"Saved screenshot to {screenshot_path}")
        except Exception as shot_err:
            print("Failed to save screenshot:", shot_err)


def _log_attempt(settings, job_details: dict, status: str, resume_attached) -> None:
    logger = get_logger()
    row = {
        **job_details,
        "status": status,
        "resume_attached": resume_attached,
        "run_id": settings.run_id,
        "notes": settings.apply.notes_template,
    }
    row.setdefault("timestamp", current_timestamp_iso())
    log_application_csv(settings.logging.csv_path, row)
    log_application_json(settings.logging.json_dir, job_details.get("job_id", "unknown"), row)
    logger.info("Logged job %s at %s with status %s", job_details.get("job_title"), job_details.get("company"), status)


if __name__ == "__main__":
    try:
        run()
    except KeyboardInterrupt:
        sys.exit(0)
