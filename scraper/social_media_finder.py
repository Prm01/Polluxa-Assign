"""Collect social links from company websites and search fallback."""

import asyncio
import logging

from playwright.async_api import async_playwright

from config.config import HEADLESS, REQUEST_TIMEOUT, USER_AGENT
from scraper.utils import (
    absolute_url,
    duckduckgo_first_result,
    goto_with_render_delay,
    search_api_first_result,
    valid_url,
)

logger = logging.getLogger(__name__)

SOCIAL_DOMAINS = {
    "linkedin_url": ["linkedin.com/company"],
    "twitter_url": ["twitter.com/", "x.com/"],
    "facebook_url": ["facebook.com/"],
    "instagram_url": ["instagram.com/"],
    "youtube_url": ["youtube.com/", "youtu.be/"],
}


def _is_noise(url: str) -> bool:
    lowered = url.lower()
    return any(
        token in lowered
        for token in [
            "/share?",
            "sharer.php",
            "intent/tweet",
            "linkedin.com/share",
            "facebook.com/sharer",
            "instagram.com/p/",
            "youtube.com/watch?",
        ]
    )


async def _extract_social_links(page, website: str) -> dict[str, str]:
    found = {field: "N/A" for field in SOCIAL_DOMAINS}
    try:
        await page.keyboard.press("End")
        await page.wait_for_timeout(1000)
    except Exception:
        pass

    try:
        links = await page.locator("a[href]").evaluate_all(
            "els => els.map(a => a.getAttribute('href')).filter(Boolean)"
        )
    except Exception:
        links = []

    for href in links:
        url = absolute_url(href, website)
        lowered = url.lower()
        if _is_noise(lowered):
            continue
        for field, domains in SOCIAL_DOMAINS.items():
            if found[field] != "N/A":
                continue
            if any(domain in lowered for domain in domains):
                found[field] = url
    return found


async def _enrich_company(context, company: dict) -> dict:
    for field in SOCIAL_DOMAINS:
        company.setdefault(field, "N/A")

    website = company.get("website", "N/A")
    page = await context.new_page()
    try:
        if valid_url(website):
            await goto_with_render_delay(page, website)
            social = await _extract_social_links(page, website)
            for field, url in social.items():
                if url != "N/A":
                    company[field] = url

        if company.get("linkedin_url") == "N/A":
            query = f"{company.get('name')} site:linkedin.com/company"
            linkedin = await search_api_first_result(query, "linkedin.com/company")
            if not valid_url(linkedin):
                linkedin = await duckduckgo_first_result(context, query, "linkedin.com/company")
            if valid_url(linkedin):
                company["linkedin_url"] = linkedin

        logger.debug("Social links enriched for %s", company.get("name"))
        return company
    except Exception as exc:
        logger.warning("Social discovery failed for %s: %s", company.get("name"), exc)
        return company
    finally:
        await page.close()


async def enrich_all_social(companies: list[dict]) -> list[dict]:
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=HEADLESS)
        context = await browser.new_context(user_agent=USER_AGENT)
        context.set_default_timeout(REQUEST_TIMEOUT)
        try:
            enriched = []
            for company in companies:
                enriched.append(await _enrich_company(context, company))
                await asyncio.sleep(1)
            return enriched
        finally:
            await browser.close()
