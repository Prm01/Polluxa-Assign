"""Find company sites and check whether they are hiring."""

import asyncio
import logging
import re
from urllib.parse import urlparse

from playwright.async_api import async_playwright

from config.config import (
    CAREERS_KEYWORDS,
    HEADLESS,
    HIRING_SIGNALS,
    JOB_LISTING_SELECTORS,
    REQUEST_TIMEOUT,
    USER_AGENT,
)
from scraper.utils import (
    absolute_url,
    clean_text,
    duckduckgo_first_result,
    goto_with_render_delay,
    infer_industry,
    search_api_first_result,
    valid_url,
)

logger = logging.getLogger(__name__)


ROLE_PATTERN = re.compile(
    r"\b("
    r"(?:Senior|Staff|Principal|Lead)?\s*"
    r"(?:Software|Frontend|Backend|Full Stack|Data|Machine Learning|AI|"
    r"Platform|DevOps|Security|Product|Sales|Marketing|Customer Success|Solutions)\s+"
    r"(?:Engineer|Developer|Scientist|Manager|Designer|Architect|Analyst|Representative|Executive|Specialist)"
    r"|Product Manager|Engineering Manager|Data Scientist"
    r")\b",
    re.IGNORECASE,
)


async def _find_website(context, company: dict) -> str:
    website = company.get("website")
    if valid_url(website):
        return website
    excluded_domains = [
        "linkedin.com",
        "crunchbase.com",
        "techcrunch.com",
        "wellfound.com",
        "ycombinator.com",
        "tracxn.com",
        "facebook.com",
        "twitter.com",
        "x.com",
        "instagram.com",
        "youtube.com",
    ]
    query = f"{company.get('name')} official website"
    result = await search_api_first_result(query, excluded_domains=excluded_domains)
    if valid_url(result):
        return result
    result = await duckduckgo_first_result(context, query)
    return result if valid_url(result) else "N/A"


async def _description_from_page(page) -> str:
    for selector, attr in [
        ("meta[name='description']", "content"),
        ("meta[property='og:description']", "content"),
    ]:
        try:
            value = await page.locator(selector).first.get_attribute(attr, timeout=1000)
            if value:
                return clean_text(value)[:500]
        except Exception:
            continue
    try:
        paragraphs = await page.locator("main p, p").all_inner_texts()
        for paragraph in paragraphs:
            text = clean_text(paragraph)
            if len(text) >= 80:
                return text[:500]
    except Exception:
        pass
    return "N/A"


async def _find_careers_link(page, website: str) -> str:
    """Return a careers URL from page links or common fallback paths."""
    try:
        links = await page.locator("a[href]").evaluate_all(
            """els => els.map(a => ({href: a.getAttribute('href'), text: a.innerText || ''}))"""
        )
    except Exception:
        links = []

    for link in links:
        href = link.get("href") or ""
        text = f"{href} {link.get('text') or ''}".lower()
        if any(keyword in text for keyword in CAREERS_KEYWORDS):
            return absolute_url(href, website)

    parsed = urlparse(website)
    base = f"{parsed.scheme}://{parsed.netloc}"
    for path in ["/careers", "/jobs", "/join-us", "/hiring", "/openings", "/work-with-us"]:
        candidate_url = absolute_url(path, base)
        if valid_url(candidate_url):
            return candidate_url
    return "N/A"


async def _scan_jobs(page) -> tuple[str, int, list[str]]:
    body = clean_text(await page.locator("body").inner_text(timeout=5000)).lower()
    has_signal = any(signal in body for signal in HIRING_SIGNALS)

    listing_count = 0
    for selector in JOB_LISTING_SELECTORS:
        try:
            listing_count += await page.locator(selector).count()
        except Exception:
            continue

    title_texts: list[str] = []
    try:
        title_texts = await page.locator("h1, h2, h3, a, li").all_inner_texts()
    except Exception:
        pass
    roles: list[str] = []
    for text in title_texts:
        for match in ROLE_PATTERN.finditer(text):
            role = clean_text(match.group(1)).title()
            if role not in roles:
                roles.append(role)

    if roles and listing_count < len(roles):
        listing_count = len(roles)

    if has_signal or listing_count > 0 or roles:
        return "Hiring", listing_count, roles[:25]
    if "no open positions" in body or "no current openings" in body:
        return "Not Hiring", 0, []
    return "Unknown", 0, []


async def _check_company(context, company: dict) -> dict:
    page = await context.new_page()
    name = company.get("name", "N/A")
    try:
        website = await _find_website(context, company)
        company["website"] = website
        if not valid_url(website):
            company["hiring_status"] = "Unknown"
            logger.info("%s | hiring=%s | jobs=%s", name, company["hiring_status"], 0)
            return company

        await goto_with_render_delay(page, website)
        if company.get("description") in {"", "N/A", None}:
            company["description"] = await _description_from_page(page)
        if company.get("industry") in {"", "N/A", None}:
            company["industry"] = infer_industry(
                company.get("name"),
                company.get("description"),
                website,
            )

        try:
            await page.keyboard.press("End")
            await page.wait_for_timeout(1000)
        except Exception:
            pass

        careers_url = await _find_careers_link(page, website)
        if valid_url(careers_url):
            company["careers_page"] = careers_url
            try:
                await goto_with_render_delay(page, careers_url)
                status, count, roles = await _scan_jobs(page)
                company["hiring_status"] = status
                company["job_count"] = count
                company["hiring_roles"] = roles
            except Exception as exc:
                logger.debug("Careers scan failed for %s: %s", name, exc)
                company["hiring_status"] = "Unknown"
        else:
            company["hiring_status"] = "Unknown"

        logger.info(
            "%s | hiring=%s | jobs=%s",
            name,
            company.get("hiring_status", "Unknown"),
            company.get("job_count", 0),
        )
        return company
    except Exception as exc:
        logger.warning("Hiring check failed for %s: %s", name, exc)
        company["hiring_status"] = company.get("hiring_status") or "Unknown"
        return company
    finally:
        await page.close()


async def check_all_companies(companies: list[dict]) -> list[dict]:
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=HEADLESS)
        context = await browser.new_context(user_agent=USER_AGENT)
        context.set_default_timeout(REQUEST_TIMEOUT)
        try:
            enriched = []
            for company in companies:
                enriched.append(await _check_company(context, company))
                await asyncio.sleep(1)
            return enriched
        finally:
            await browser.close()
