"""Live company discovery from public funding and startup sources."""

import json
import logging
import re
import urllib.error
import urllib.request
from typing import Any
from urllib.parse import urlencode

from playwright.async_api import async_playwright

from config.config import (
    DISCOVERY_SOURCES,
    DISCOVERY_SEARCH_QUERIES,
    HEADLESS,
    MAX_COMPANIES,
    MIN_FUNDING_USD,
    REQUEST_TIMEOUT,
    SEARCH_RESULTS_PER_QUERY,
    SERPAPI_API_KEY,
    USER_AGENT,
)
from scraper.utils import (
    clean_text,
    extract_visible_cards,
    format_funding,
    goto_with_render_delay,
    infer_industry,
    normalize_company_name,
    parse_funding_date,
    parse_funding_to_usd,
    scroll_page,
    valid_url,
)

logger = logging.getLogger(__name__)

_FUNDING_ACTION_PATTERN = r"raises|raised|lands|secures|closes|nabs|snags|gets|announces"
_COMPANY_NAME_PATTERN = r"[A-Z][A-Za-z0-9 .&'\u2019-]{1,80}?"
_BAD_COMPANY_NAME_TERMS = {
    "activity",
    "article",
    "founder",
    "founders",
    "funding",
    "guide",
    "hiring",
    "jobs",
    "learned",
    "lesson",
    "lessons",
    "list",
    "newsletter",
    "playbook",
    "post",
    "posts",
    "raised",
    "raises",
    "recent",
    "recently",
    "round",
    "startup",
    "startups",
}


def _base_record(source_url: str, source_name: str) -> dict[str, Any]:
    return {
        "name": "",
        "industry": "N/A",
        "total_funding": "N/A",
        "funding_usd": 0.0,
        "funding_stage": "N/A",
        "funding_date": "N/A",
        "headquarters": "N/A",
        "description": "N/A",
        "website": "N/A",
        "linkedin_url": "N/A",
        "twitter_url": "N/A",
        "facebook_url": "N/A",
        "instagram_url": "N/A",
        "youtube_url": "N/A",
        "careers_page": "N/A",
        "hiring_status": "Unknown",
        "job_count": 0,
        "hiring_roles": [],
        "source_url": source_url,
        "_source": source_name,
    }


def _funding_from_text(text: str) -> tuple[str, float]:
    patterns = [
        r"(?:raised|funding|total funding|funded)\D{0,30}"
        r"((?:US\$|USD|\$)\s*[0-9.,]+\s*(?:billion|million|thousand|bn|mm|m|b|k)?)",
        r"((?:US\$|USD|\$)\s*[0-9.,]+\s*(?:billion|million|thousand|bn|mm|m|b|k)?)",
        r"\b([0-9]+(?:\.[0-9]+)?\s*(?:billion|million|thousand|bn|mm|m|b|k))\b",
    ]
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            raw = clean_text(match.group(1))
            usd = parse_funding_to_usd(raw)
            if usd:
                return raw, usd
    return "N/A", 0.0


def _extract_name_from_card(text: str) -> str:
    text = clean_text(text)
    news_name = _company_name_from_search_text(text)
    if news_name:
        return news_name

    lines = [clean_text(line) for line in text.splitlines() if clean_text(line)]
    if lines:
        for line in lines[:4]:
            if not re.search(r"\$|raised|funding|hiring|jobs|founder", line, re.IGNORECASE):
                company_name = _clean_news_company_name(line[:120])
                if company_name:
                    return company_name
        first_line = _clean_news_company_name(lines[0][:120])
        if first_line:
            return first_line
    for chunk in re.split(r"\s{2,}|[|;]", text):
        company_name = _clean_news_company_name(chunk[:120])
        if company_name:
            return company_name
    return ""


def _extract_stage(text: str) -> str:
    match = re.search(r"\b(Pre-Seed|Seed|Series [A-Z]|Angel|Venture|Growth|IPO)\b", text, re.IGNORECASE)
    return match.group(1) if match else "N/A"


def _extract_location(text: str) -> str:
    match = re.search(
        r"\b([A-Z][A-Za-z .'-]+,\s*(?:CA|NY|MA|TX|WA|United States|USA|India|UK|Canada|Germany|France))\b",
        text,
    )
    return clean_text(match.group(1)) if match else "N/A"


def _trim_company_candidate(name: str) -> str:
    candidate = clean_text(name).strip(" -|:;,.\"'")
    candidate = re.sub(r"^(?:an?|the)\s+", "", candidate, flags=re.IGNORECASE)
    candidate = re.sub(
        r"^(?:techcrunch|crunchbase|forbes|fortune|bloomberg|business wire|"
        r"pr newswire|linkedin|medium|substack)\s*[-:]\s*",
        "",
        candidate,
        flags=re.IGNORECASE,
    )

    descriptor_match = re.search(
        r"\b(?:startup|company|firm|platform|app|developer|maker|provider)\s+"
        rf"(?P<name>{_COMPANY_NAME_PATTERN})$",
        candidate,
    )
    if descriptor_match:
        candidate = clean_text(descriptor_match.group("name")).strip(" -|:;,.\"'")

    return candidate


def _search_text_segments(text: str) -> list[str]:
    segments = re.split(r"(?<=[.!?])\s+", clean_text(text))
    return [segment.strip(" -|:;,.\"'") for segment in segments if segment.strip(" -|:;,.\"'")]


def _looks_like_company_name(name: str) -> bool:
    candidate = _trim_company_candidate(name)
    if not 2 <= len(candidate) <= 80:
        return False
    if re.search(r"[.!?]\s", candidate):
        return False

    words = re.findall(r"[A-Za-z0-9][A-Za-z0-9&'\u2019-]*", candidate)
    if not words or len(words) > 6:
        return False

    lowered_words = {word.lower().strip("&'\u2019-") for word in words}
    if lowered_words & _BAD_COMPANY_NAME_TERMS:
        return False
    if lowered_words & {"i", "i'm", "we", "you", "who", "that", "this", "these", "those", "here"}:
        return False

    first_alpha = re.search(r"[A-Za-z]", candidate)
    if not first_alpha:
        return False
    starts_like_brand = candidate[first_alpha.start()].isupper() or bool(re.search(r"[A-Z]{2,}", candidate))
    return starts_like_brand


def _clean_news_company_name(name: str) -> str:
    cleaned = _trim_company_candidate(name)
    cleaned = re.sub(r"^(how|why|inside|after|as|while)\s+", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s+(has|just|quietly)$", "", cleaned, flags=re.IGNORECASE)
    cleaned = _trim_company_candidate(cleaned)
    if not _looks_like_company_name(cleaned):
        return ""
    return normalize_company_name(cleaned)


def _fetch_json(url: str, headers: dict[str, str] | None = None) -> dict[str, Any]:
    request = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


async def _fetch_json_async(url: str, headers: dict[str, str] | None = None) -> dict[str, Any]:
    import asyncio

    return await asyncio.to_thread(_fetch_json, url, headers)


def _company_name_from_search_text(text: str) -> str:
    text = clean_text(text)
    patterns = [
        rf"\b(?P<name>{_COMPANY_NAME_PATTERN})\s+"
        rf"(?i:(?:has\s+)?(?:{_FUNDING_ACTION_PATTERN}))\s+"
        r"(?:(?:a|an)\s+)?(?:US\$|USD|\$)?\s*[0-9]",
        rf"\b(?P<name>{_COMPANY_NAME_PATTERN})\s+"
        rf"(?i:(?:has\s+)?(?:{_FUNDING_ACTION_PATTERN}))\s+"
        r"(?:(?:a|an)\s+)?(?i:(?:Pre-Seed|Seed|Series\s+[A-Z]|Angel|Growth))",
        r"(?:US\$|USD|\$)\s*[0-9.,]+\s*(?:billion|million|thousand|bn|mm|m|b|k)?\s+"
        rf"(?i:(?:for|into|in|to back))\s+(?P<name>{_COMPANY_NAME_PATTERN})",
    ]
    for segment in _search_text_segments(text):
        for pattern in patterns:
            for match in re.finditer(pattern, segment):
                company_name = _clean_news_company_name(match.group("name"))
                if company_name:
                    return company_name

    list_entry_pattern = rf"(?:^|[;|]\s*)(?P<name>{_COMPANY_NAME_PATTERN})\s*(?:-|\u2013|\u2014)\s+"
    for match in re.finditer(list_entry_pattern, text):
        company_name = _clean_news_company_name(match.group("name"))
        if company_name:
            return company_name

    return ""


def _record_from_search_result(result: dict[str, str], source_name: str) -> dict[str, Any] | None:
    title = clean_text(result.get("title"))
    snippet = clean_text(result.get("snippet"))
    link = result.get("link", "")
    text = clean_text(f"{title}. {snippet}")
    raw_funding, funding_usd = _funding_from_text(text)
    if funding_usd <= MIN_FUNDING_USD:
        return None

    record = _base_record(link, source_name)
    record["name"] = _company_name_from_search_text(text)
    record["industry"] = infer_industry(title, snippet, text)
    record["total_funding"] = raw_funding if raw_funding != "N/A" else format_funding(funding_usd)
    record["funding_usd"] = funding_usd
    record["funding_stage"] = _extract_stage(text)
    record["funding_date"] = parse_funding_date(text)
    record["headquarters"] = _extract_location(text)
    record["description"] = text[:500] if text else "N/A"
    return record if record["name"] and valid_url(link) else None


async def _discover_serpapi() -> list[dict]:
    if not SERPAPI_API_KEY:
        logger.info("SerpAPI discovery skipped; SERPAPI_API_KEY is not set")
        return []

    companies: list[dict] = []
    for query in DISCOVERY_SEARCH_QUERIES:
        before_count = len(companies)
        params = urlencode(
            {
                "engine": "google",
                "q": query,
                "num": SEARCH_RESULTS_PER_QUERY,
                "api_key": SERPAPI_API_KEY,
            }
        )
        try:
            payload = await _fetch_json_async(f"https://serpapi.com/search.json?{params}")
            for item in payload.get("organic_results", []):
                record = _record_from_search_result(
                    {
                        "title": item.get("title", ""),
                        "snippet": item.get("snippet", ""),
                        "link": item.get("link", ""),
                    },
                    "serpapi",
                )
                if record:
                    companies.append(record)
            logger.info("SerpAPI query returned %s candidate companies: %s", len(companies) - before_count, query)
        except (urllib.error.URLError, TimeoutError, ValueError) as exc:
            logger.warning("SerpAPI query failed for %r: %s", query, exc)
    return companies


async def _discover_search_apis() -> list[dict]:
    companies = await _discover_serpapi()
    if companies:
        logger.info("SerpAPI found %s funded company candidates", len(companies))
    return companies


def _record_from_card(card: dict[str, str], source_url: str, source_name: str) -> dict[str, Any] | None:
    text = clean_text(card["text"])
    raw_funding, funding_usd = _funding_from_text(text)
    if funding_usd <= MIN_FUNDING_USD:
        return None

    record = _base_record(source_url, source_name)
    record["name"] = _extract_name_from_card(card["text"])
    record["industry"] = infer_industry(record["name"], text)
    record["total_funding"] = raw_funding if raw_funding != "N/A" else format_funding(funding_usd)
    record["funding_usd"] = funding_usd
    record["funding_stage"] = _extract_stage(text)
    record["funding_date"] = parse_funding_date(text)
    record["headquarters"] = _extract_location(text)
    record["description"] = text[:500] if text else "N/A"
    return record if record["name"] else None


async def _discover_cards(page, source_name: str, url: str, selectors: list[str], scroll_times: int) -> list[dict]:
    try:
        logger.info("Scanning %s: %s", source_name, url)
        await goto_with_render_delay(page, url)
        await scroll_page(page, scroll_times, 2000)
        cards = await extract_visible_cards(page, selectors)
        companies = []
        for card in cards:
            record = _record_from_card(card, url, source_name)
            if record:
                companies.append(record)
        if not companies:
            logger.warning("No funded companies found from %s", source_name)
        else:
            logger.info("Found %s funded companies from %s", len(companies), source_name)
        return companies
    except Exception as exc:
        logger.exception("%s source failed; continuing: %s", source_name, exc)
        return []


async def _discover_techcrunch(page) -> list[dict]:
    url = DISCOVERY_SOURCES["techcrunch"]
    companies: list[dict] = []
    try:
        logger.info("Scanning TechCrunch funding news: %s", url)
        await goto_with_render_delay(page, url)
        headlines = await page.locator("article h2, article h3, h2 a, h3 a").all_inner_texts()
        pattern = re.compile(
            r"(?P<name>[A-Z][A-Za-z0-9 .&'-]{1,80}?)\s+"
            r"(?:has\s+)?raised\s+\$?(?P<amount>[0-9.,]+)\s*"
            r"(?P<unit>million|billion|m|b)",
            re.IGNORECASE,
        )
        for headline in headlines:
            match = pattern.search(clean_text(headline))
            if not match:
                continue
            funding_text = f"${match.group('amount')}{match.group('unit')}"
            funding_usd = parse_funding_to_usd(funding_text)
            if funding_usd <= MIN_FUNDING_USD:
                continue
            company_name = _clean_news_company_name(match.group("name"))
            if not company_name:
                continue
            record = _base_record(url, "techcrunch")
            record.update(
                {
                    "name": company_name,
                    "industry": infer_industry(company_name, headline),
                    "total_funding": format_funding(funding_usd),
                    "funding_usd": funding_usd,
                    "funding_date": parse_funding_date(headline),
                    "description": clean_text(headline),
                }
            )
            companies.append(record)
        if not companies:
            logger.warning("No funded companies found from TechCrunch")
        return companies
    except Exception as exc:
        logger.exception("TechCrunch source failed; continuing: %s", exc)
        return companies


def _dedupe(companies: list[dict]) -> list[dict]:
    seen: dict[str, dict] = {}
    for company in companies:
        key = normalize_company_name(company.get("name", "")).lower()
        if not key:
            continue
        current = seen.get(key)
        if not current or company.get("funding_usd", 0) > current.get("funding_usd", 0):
            seen[key] = company
    return list(seen.values())[:MAX_COMPANIES]


async def discover_companies() -> list[dict]:
    """Discover real companies from live public pages and filter by funding."""
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=HEADLESS)
        context = await browser.new_context(user_agent=USER_AGENT)
        context.set_default_timeout(REQUEST_TIMEOUT)
        page = await context.new_page()
        try:
            companies: list[dict] = []
            companies += await _discover_search_apis()
            companies += await _discover_cards(
                page,
                "crunchbase",
                DISCOVERY_SOURCES["crunchbase"],
                [
                    "mat-card",
                    "grid-row",
                    "[class*='card']",
                    "[class*='company']",
                    "[class*='entity']",
                    "tr",
                    "li[class*='result']",
                ],
                8,
            )
            companies += await _discover_cards(
                page,
                "wellfound",
                DISCOVERY_SOURCES["wellfound"],
                [
                    "[data-test*='StartupResult']",
                    "[class*='startup-item']",
                    "[class*='company-card']",
                    "[class*='styles_component']",
                    "[class*='company']",
                    "[class*='card']",
                    "li[role='listitem']",
                    "li",
                ],
                8,
            )
            companies += await _discover_cards(
                page,
                "yc",
                DISCOVERY_SOURCES["yc"],
                [
                    "[class*='company-tile']",
                    "[class*='company-item']",
                    "[class*='company']",
                    "a[href*='/companies/']",
                    "[class*='Company']",
                    "[class*='card']",
                    "div[role='listitem']",
                ],
                10,
            )
            companies += await _discover_techcrunch(page)
            companies += await _discover_cards(
                page,
                "tracxn",
                DISCOVERY_SOURCES["tracxn"],
                [
                    "[class*='startup-card']",
                    "[class*='company-card']",
                    "[class*='company']",
                    "[class*='startup']",
                    "[class*='card']",
                    "[class*='item']",
                    "tr",
                    "li",
                ],
                8,
            )
            deduped = _dedupe(companies)
            logger.info("Discovered %s unique companies above $%s", len(deduped), f"{MIN_FUNDING_USD:,}")
            return deduped
        finally:
            await browser.close()
