from __future__ import annotations

import urllib.parse
from urllib.parse import urljoin
from dataclasses import dataclass, asdict
from typing import Dict, List, Optional

from playwright.sync_api import Page

from ..logging_utils import get_logger
from ..types import Settings
from ..utils import slugify, stable_job_id


@dataclass
class JobCard:
    dom_id: str
    job_id: str
    job_url: Optional[str]
    job_title: str
    company: str
    location: str
    listed_date: Optional[str]
    via_easy_apply: bool
    seniority: Optional[str] = None
    employment_type: Optional[str] = None

    def to_dict(self) -> Dict:
        return asdict(self)


SEARCH_BASE = "https://www.linkedin.com/jobs/search/"


def _ensure_sequence(keywords) -> List[str]:
    if isinstance(keywords, str):
        return [keywords]
    return [k for k in keywords]


def _keywords_to_boolean_query(keywords) -> str:
    tokens = []
    for raw in _ensure_sequence(keywords):
        if not raw:
            continue
        value = raw.strip()
        if not value:
            continue
        if " " in value:
            tokens.append(f'"{value}"')
        else:
            tokens.append(value)
    return " OR ".join(tokens)


def _build_query(settings: Settings) -> str:
    keyword_query = _keywords_to_boolean_query(settings.search.keywords)
    params = {
        "keywords": keyword_query,
        "location": ", ".join(settings.search.locations) if settings.search.locations else "",
    }
    date_map = {
        "past_24_hours": "r86400",
        "past_week": "r604800",
        "past_month": "r2592000",
    }
    if settings.search.date_posted in date_map:
        params["f_TPR"] = date_map[settings.search.date_posted]
    if settings.search.only_easy_apply:
        params["f_AL"] = "true"
    query = urllib.parse.urlencode({k: v for k, v in params.items() if v})
    return f"{SEARCH_BASE}?{query}"


def open_jobs_search(page: Page, settings: Settings) -> None:
    logger = get_logger()
    keyword_query = _keywords_to_boolean_query(settings.search.keywords)
    target_url = _build_query(settings)
    page.goto(target_url, wait_until="domcontentloaded")
    logger.info("Opened jobs search page: %s", target_url)
    try:
        page.wait_for_selector(
            "li.scaffold-layout__list-item, ul.jobs-search-results__list li, ul.jobs-search__results-list li",
            timeout=8000,
        )
    except Exception:
        logger.warning("Job results list did not appear within timeout; proceeding anyway.")
    # If UI available, try populating search inputs for better fidelity.
    try:
        keyword_box = page.get_by_placeholder("Search jobs")
        location_box = page.get_by_placeholder("Search location")
        if keyword_box.count() > 0 and keyword_query:
            keyword_box.fill(keyword_query)
        if location_box.count() > 0 and settings.search.locations:
            location_box.fill(settings.search.locations[0])
        if keyword_box.count() > 0 or location_box.count() > 0:
            page.keyboard.press("Enter")
    except Exception:
        # rely on query params fallback
        logger.warning("Search boxes not available; relying on query parameters.")


RESULT_LIST_SELECTORS = [
    "div.jobs-search-results-list",
    "div.jobs-search__results-list",
    "section.two-pane-serp-page__results-list",
    "div.scaffold-layout__list-container",
    "ul.jobs-search-results__list",
    "ul.jobs-search__results-list",
    "ul.scaffold-layout__list-container",
    "ul[class*='jobs-search-results']",
    "ul[class*='scaffold-layout__list']",
]


def _get_results_container(page: Page):
    for selector in RESULT_LIST_SELECTORS:
        container = page.locator(selector)
        if container.count() > 0:
            return container
    # Fallback to body scroll if no dedicated container detected
    return page.locator("body")


def _scroll_results(page: Page, max_items: int) -> None:
    logger = get_logger()
    sidebar = _get_results_container(page)
    if sidebar.count() == 0:
        logger.warning("Jobs results sidebar not found; scrolling skipped.")
        return
    for _ in range(max(1, max_items // 5 + 2)):
        try:
            sidebar.evaluate("(el) => el.scrollTo(0, el.scrollHeight)")
        except Exception:
            logger.warning("Failed to scroll job results sidebar; attempting window scroll.")
            page.evaluate("window.scrollBy(0, window.innerHeight)")
        page.wait_for_timeout(1200)


def collect_job_cards(page: Page, settings: Settings) -> List[JobCard]:
    _scroll_results(page, settings.search.max_listings)
    logger = get_logger()
    cards: List[JobCard] = []
    locator = page.locator(
        "li.scaffold-layout__list-item, ul.jobs-search-results__list li, ul.jobs-search__results-list li"
    )
    count = min(locator.count(), settings.search.max_listings)
    for idx in range(count):
        item = locator.nth(idx)
        title_node = item.locator("a.job-card-list__title--link, a.job-card-container__link")
        company_node = item.locator(
            "a.job-card-container__company-name, span.job-card-container__primary-description, span.artdeco-entity-lockup__subtitle span"
        )
        location_node = item.locator("li.job-card-container__metadata-item span, li.job-card-container__metadata-item")
        job_url = title_node.first.get_attribute("href") if title_node.count() > 0 else None
        if job_url:
            job_url = urljoin("https://www.linkedin.com", job_url)
        job_title = "Unknown role"
        if title_node.count() > 0:
            job_title = title_node.first.inner_text().strip()
        elif item.locator("span.job-card-list__title").count() > 0:
            job_title = item.locator("span.job-card-list__title").first.inner_text().strip()

        company = "Unknown company"
        if company_node.count() > 0:
            company = company_node.first.inner_text().strip()

        location = ""
        if location_node.count() > 0:
            location = location_node.first.inner_text().strip()
        listed_date = None
        if item.locator("time").count() > 0:
            listed_date = item.locator("time").first.get_attribute("datetime")
        dom_id = item.get_attribute("data-occludable-job-id") or slugify(f"{company}-{job_title}-{idx}")
        job_id = stable_job_id(job_url, [company, job_title, location, listed_date or ""])
        via_easy_apply = item.locator("span").filter(has_text="Easy Apply").count() > 0
        cards.append(
            JobCard(
                dom_id=dom_id,
                job_id=job_id,
                job_url=job_url,
                job_title=job_title,
                company=company,
                location=location,
                listed_date=listed_date,
                via_easy_apply=via_easy_apply,
            )
        )
        logger.info("Queued job card: %s at %s (Easy Apply=%s)", job_title, company, via_easy_apply)
    return cards


def focus_job_card(page: Page, card: JobCard) -> None:
    locator = page.locator(f"li[data-occludable-job-id='{card.dom_id}']")
    if locator.count() == 0:
        # fallback to clicking using job title
        locator = page.locator("li").filter(has_text=card.job_title).first
    locator.click()
    page.wait_for_timeout(1500)


def extract_job_details(page: Page, card: JobCard) -> Dict:
    details = card.to_dict()
    logger = get_logger()
    details["job_url"] = page.url if "linkedin.com/jobs/view" in page.url else card.job_url
    details["description_text"] = ""
    description = page.locator("div.jobs-description__content")
    if description.count() == 0:
        description = page.locator("div.jobs-description-content__text")
    if description.count() > 0:
        details["description_text"] = description.first.inner_text()
    recruiter = page.locator(
        ".job-details-people-who-can-help__section--two-pane "
        ".job-details-people-who-can-help__connections-profile-card "
        ".artdeco-entity-lockup__title strong"
    )
    if recruiter.count() == 0:
        recruiter = page.locator("span.jobs-poster__name")
    if recruiter.count() > 0:
        details["recruiter_name"] = recruiter.first.inner_text().strip()
    salary = page.locator("span.jobs-unified-top-card__bullet")
    salary_text = ""
    for idx in range(salary.count()):
        text = salary.nth(idx).inner_text().strip()
        if "$" in text or "salary" in text.lower():
            salary_text = text
            break
    details["salary_text"] = salary_text
    insight = page.locator("span.jobs-unified-top-card__job-insight-text")
    details["employment_type"] = insight.first.inner_text().strip() if insight.count() > 0 else card.employment_type
    logger.info("Extracted details for %s at %s", details.get("job_title"), details.get("company"))
    return details
