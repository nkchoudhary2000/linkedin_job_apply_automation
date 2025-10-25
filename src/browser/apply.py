from __future__ import annotations

import re
from typing import Optional, Tuple

from playwright.sync_api import Page

from ..human_gate import confirm_yes_no, pause_for_human
from ..logging_utils import get_logger
from ..storage.human_inputs import HumanInputStore, describe_field
from ..types import Settings

PRIMARY_BUTTON_RE = re.compile(r"(next|review|submit|continue|done)", re.I)
FILLABLE_INPUT_SELECTOR = "input:not([type='hidden']):not([type='file']):not([type='checkbox']):not([type='radio']):not([type='submit']):not([type='button'])"

human_input_store = HumanInputStore()


def detect_resume_attached(page: Page) -> Optional[bool]:
    try:
        resume_markers = page.locator("text=/Resume|résumé|CV/i")
        if resume_markers.count() > 0:
            file_chip = page.locator("span,div").filter(has_text=re.compile(r"\.(pdf|docx?)$", re.I))
            if file_chip.count() > 0:
                return True
        file_inputs = page.locator("input[type='file']")
        if file_inputs.count() > 0:
            return None
    except Exception:
        return None
    return None


def _click_primary_button(page: Page) -> bool:
    buttons = page.locator("button")
    for idx in range(buttons.count()):
        btn = buttons.nth(idx)
        text = btn.inner_text().strip()
        if PRIMARY_BUTTON_RE.search(text):
            try:
                btn.click()
                page.wait_for_timeout(800)
                return True
            except Exception:
                continue
    return False


def _dialog_scope(page: Page) -> Page:
    dialog = page.locator("div[role='dialog']")
    if dialog.count() > 0:
        return dialog.nth(dialog.count() - 1)
    return page


def _iter_fillable_fields(page: Page):
    scope = _dialog_scope(page)
    selectors = [
        FILLABLE_INPUT_SELECTOR,
        "textarea",
        "select",
    ]
    for selector in selectors:
        elements = scope.locator(selector)
        count = elements.count()
        for idx in range(count):
            field = elements.nth(idx)
            try:
                if not field.is_visible() or not field.is_enabled():
                    continue
            except Exception:
                continue
            yield field


def _field_value(field) -> str:
    try:
        value = field.input_value()
    except Exception:
        try:
            value = field.evaluate("(el) => el.value ?? ''")
        except Exception:
            value = ""
    return (value or "").strip()


def _autofill_known_fields(page: Page, store: HumanInputStore, logger) -> None:
    for field in _iter_fillable_fields(page):
        descriptor = describe_field(field)
        if not descriptor:
            continue
        stored_value = store.get(descriptor)
        if not stored_value:
            continue
        if _field_value(field):
            continue
        try:
            if descriptor.tag == "select":
                field.select_option(stored_value)
            else:
                field.fill(stored_value)
            logger.info(
                "Auto-filled %s",
                descriptor.label or f"{descriptor.attr}:{descriptor.attr_value}",
            )
        except Exception:
            logger.warning("Failed to auto-fill field %s", descriptor.key)


def _capture_field_values(page: Page, store: HumanInputStore, logger) -> None:
    captured = 0
    for field in _iter_fillable_fields(page):
        descriptor = describe_field(field)
        if not descriptor:
            continue
        value = _field_value(field)
        if not value:
            continue
        store.remember(descriptor, value)
        captured += 1
    if captured:
        store.save_if_dirty()
        logger.info("Stored %s human-provided field values for reuse", captured)


def attempt_easy_apply(page: Page, job_payload: dict, settings: Settings) -> Tuple[str, Optional[bool]]:
    logger = get_logger()
    easy_apply_button = page.get_by_role("button", name=re.compile("Easy Apply", re.I)).first
    if easy_apply_button.count() == 0:
        logger.info("Easy Apply button not found for %s at %s", job_payload.get("job_title"), job_payload.get("company"))
        return "no_easy_apply", None

    easy_apply_button.click()
    page.wait_for_timeout(1500)
    logger.info("Easy Apply modal opened for %s at %s", job_payload.get("job_title"), job_payload.get("company"))

    resume_state: Optional[bool] = None

    while True:
        _autofill_known_fields(page, human_input_store, logger)
        pause_for_human(
            f"{job_payload.get('job_title')} at {job_payload.get('company')}\n"
            f"{settings.apply.pause_message}"
        )
        _capture_field_values(page, human_input_store, logger)
        if settings.apply.check_resume_attached and resume_state is None:
            resume_state = detect_resume_attached(page)
            if resume_state is None:
                logger.info("Resume detection inconclusive for %s; requesting human confirmation.", job_payload.get("job_title"))
                resume_state = confirm_yes_no("Is a resume already attached in the Easy Apply dialog?")
        progressed = _click_primary_button(page)
        if not progressed:
            confirmation = page.locator("text=/application submitted/i")
            if confirmation.count() > 0:
                logger.info("Application submitted text detected for %s.", job_payload.get("job_title"))
                return "applied", resume_state
            if not confirm_yes_no("Unable to find the Next/Submit button automatically. Continue trying?"):
                logger.warning("Human opted to handle application manually for %s.", job_payload.get("job_title"))
                return "manual_review", resume_state
        if page.locator("div[role='dialog']").count() == 0:
            break

    confirmation = page.locator("text=/application submitted|thanks for applying/i")
    if confirmation.count() > 0:
        logger.info("LinkedIn confirmation banner detected for %s.", job_payload.get("job_title"))
        _capture_field_values(page, human_input_store, logger)
        return "applied", resume_state

    logger.warning("Unable to confirm Easy Apply outcome for %s.", job_payload.get("job_title"))
    _capture_field_values(page, human_input_store, logger)
    return "unknown", resume_state
