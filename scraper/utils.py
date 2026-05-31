"""Shared helpers for async Playwright scraping."""

import asyncio
import json
import logging
import re
import urllib.error
import urllib.request
from datetime import datetime
from functools import wraps
from typing import Any, Awaitable, Callable
from urllib.parse import parse_qs, quote_plus, unquote, urlencode, urljoin, urlparse

from config.config import (
    RETRY_ATTEMPTS,
    RETRY_DELAY_S,
    SEARCH_RESULTS_PER_QUERY,
    SERPAPI_API_KEY,
)

logger = logging.getLogger(__name__)

_MOJIBAKE_REPLACEMENTS = {
    "\u2013": "-",
    "\u2014": "-",
    "\u00e2\u20ac\u201c": "-",
    "\u00e2\u20ac\u201d": "-",
    "\u00e2\u20ac\u00a2": " ",
    "\u00e2\u20ac\u2122": "'",
    "\u00e2\u20ac\u02dc": "'",
    "\u00e2\u20ac\u0153": '"',
    "\u00e2\u20ac\u009d": '"',
    "\ufffd": "-",
}

_INDUSTRY_KEYWORDS = {
    "Artificial Intelligence": [
        "ai",
        "artificial intelligence",
        "generative ai",
        "machine learning",
        "ml",
        "llm",
        "computer vision",
        "ai-native",
        "ai native",
        "agent",
        "agents",
    ],
    "HR Tech": [
        "hr",
        "human resources",
        "recruiting",
        "recruitment",
        "hiring",
        "talent",
        "workforce",
        "employee",
        "credentialing",
        "frontline workers",
    ],
    "FinTech": [
        "fintech",
        "finance",
        "financial",
        "banking",
        "payments",
        "billing",
        "accounting",
        "wealth",
        "trading",
        "insurance",
    ],
    "HealthTech": [
        "health",
        "healthcare",
        "medical",
        "clinical",
        "patient",
        "hospital",
        "diagnostic",
        "biotech",
        "pharma",
    ],
    "CleanTech": [
        "clean tech",
        "cleantech",
        "climate",
        "carbon",
        "emissions",
        "energy",
        "renewable",
        "sustainability",
        "sensors",
        "drone-supported",
    ],
    "Cybersecurity": [
        "cybersecurity",
        "security",
        "identity",
        "fraud",
        "threat",
        "privacy",
        "compliance",
        "network security",
    ],
    "Education": [
        "education",
        "edtech",
        "learning",
        "students",
        "school",
        "training",
        "course",
        "teaching",
    ],
    "Real Estate": [
        "real estate",
        "property",
        "housing",
        "student housing",
        "construction",
        "mortgage",
    ],
    "E-commerce": [
        "ecommerce",
        "e-commerce",
        "commerce",
        "retail",
        "marketplace",
        "shopping",
        "stores",
    ],
    "Developer Tools": [
        "developer",
        "devops",
        "api",
        "infrastructure",
        "platform",
        "software teams",
        "automation",
        "cloud",
    ],
    "Software": [
        "software",
        "saas",
        "app",
        "platform",
        "workflow",
        "productivity",
        "operations",
        "enterprise",
    ],
}


def retry_async(max_attempts: int = RETRY_ATTEMPTS, delay_s: int = RETRY_DELAY_S):
    """Retry async browser operations without failing the whole pipeline."""

    def decorator(func: Callable[..., Awaitable[Any]]):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            last_error = None
            for attempt in range(1, max_attempts + 1):
                try:
                    return await func(*args, **kwargs)
                except Exception as exc:
                    last_error = exc
                    if attempt == max_attempts:
                        break
                    wait_s = delay_s * attempt
                    logger.warning(
                        "%s failed on attempt %s/%s; retrying in %ss: %s",
                        func.__name__,
                        attempt,
                        max_attempts,
                        wait_s,
                        exc,
                    )
                    await asyncio.sleep(wait_s)
            logger.error("%s failed after %s attempts: %s", func.__name__, max_attempts, last_error)
            raise last_error

        return wrapper

    return decorator


def parse_funding_to_usd(value: str | int | float | None) -> float:
    """Parse values like '$15M', '$4.2 billion', '500K' into a USD float."""
    if value is None:
        return 0.0
    if isinstance(value, (int, float)):
        return float(value)

    text = str(value).replace(",", "").strip()
    if not text:
        return 0.0

    match = re.search(
        r"(?:US\$|USD|\$)?\s*([0-9]+(?:\.[0-9]+)?)\s*(billion|million|thousand|bn|mm|m|b|k)?",
        text,
        re.IGNORECASE,
    )
    if not match:
        return 0.0

    amount = float(match.group(1))
    suffix = (match.group(2) or "").lower()
    if suffix in {"b", "bn", "billion"}:
        amount *= 1_000_000_000
    elif suffix in {"m", "mm", "million"}:
        amount *= 1_000_000
    elif suffix in {"k", "thousand"}:
        amount *= 1_000
    return amount


def format_funding(usd: float) -> str:
    if usd >= 1_000_000_000:
        return f"${usd / 1_000_000_000:.1f}B"
    if usd >= 1_000_000:
        return f"${usd / 1_000_000:.1f}M"
    if usd >= 1_000:
        return f"${usd / 1_000:.1f}K"
    return f"${usd:.0f}"


def parse_funding_date(text: str | None) -> str:
    """Extract a visible funding date when the source card/news text contains one."""
    if not text:
        return "N/A"

    patterns = [
        r"\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?\s+\d{1,2},?\s+\d{4}\b",
        r"\b\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?\s+\d{4}\b",
        r"\b\d{4}-\d{1,2}-\d{1,2}\b",
        r"\bQ[1-4]\s+\d{4}\b",
    ]
    formats = [
        "%b %d, %Y",
        "%b %d %Y",
        "%B %d, %Y",
        "%B %d %Y",
        "%d %b %Y",
        "%d %B %Y",
        "%Y-%m-%d",
    ]

    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if not match:
            continue
        raw = match.group(0).replace("Sept", "Sep").replace(".", "")
        if raw.upper().startswith("Q"):
            return raw.upper()
        for fmt in formats:
            try:
                return datetime.strptime(raw, fmt).strftime("%Y-%m-%d")
            except ValueError:
                continue
        return raw
    return "N/A"


def normalize_company_name(name: str | None) -> str:
    if not name:
        return ""
    cleaned = clean_text(name).strip(" -|\n\t")
    cleaned = re.sub(r"\b(inc\.?|llc|ltd\.?|corp\.?|co\.?)$", "", cleaned, flags=re.IGNORECASE).strip()
    return cleaned.title() if cleaned.isupper() else cleaned


def clean_text(text: str | None) -> str:
    value = str(text or "")
    for mojibake, replacement in _MOJIBAKE_REPLACEMENTS.items():
        value = value.replace(mojibake, replacement)
    return re.sub(r"\s+", " ", value).strip()


def infer_industry(*texts: str | None) -> str:
    haystack = " ".join(clean_text(text).lower() for text in texts if clean_text(text))
    if not haystack:
        return "N/A"

    scores: dict[str, int] = {}
    for industry, keywords in _INDUSTRY_KEYWORDS.items():
        score = 0
        for keyword in keywords:
            pattern = rf"(?<![a-z0-9]){re.escape(keyword.lower())}(?![a-z0-9])"
            if re.search(pattern, haystack):
                score += 2 if " " in keyword else 1
        if score:
            scores[industry] = score

    if not scores:
        return "N/A"

    return max(scores, key=scores.get)


def valid_url(url: str | None) -> bool:
    if not url or url == "N/A":
        return False
    parsed = urlparse(url)
    return bool(parsed.scheme and parsed.netloc)


def absolute_url(url: str | None, base_url: str = "") -> str:
    if not url:
        return ""
    value = url.strip()
    if value.startswith("//"):
        value = "https:" + value
    if urlparse(value).scheme:
        return value
    if base_url:
        return urljoin(base_url, value)
    return "https://" + value.lstrip("/")


def unwrap_duckduckgo_url(url: str) -> str:
    parsed = urlparse(url)
    if "duckduckgo.com" in parsed.netloc and parsed.query:
        target = parse_qs(parsed.query).get("uddg", [""])[0]
        if target:
            return unquote(target)
    return url


def _fetch_json(url: str, headers: dict[str, str] | None = None) -> dict[str, Any]:
    request = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


async def _fetch_json_async(url: str, headers: dict[str, str] | None = None) -> dict[str, Any]:
    return await asyncio.to_thread(_fetch_json, url, headers)


def _allowed_search_url(url: str, url_filter: str | None, excluded_domains: list[str]) -> bool:
    if not valid_url(url):
        return False
    lowered = url.lower()
    if url_filter and url_filter not in lowered:
        return False
    return not any(domain in lowered for domain in excluded_domains)


async def search_api_first_result(
    query: str,
    url_filter: str | None = None,
    excluded_domains: list[str] | None = None,
) -> str:
    """Return the first SerpAPI result matching optional URL constraints."""
    excluded = excluded_domains or []

    if not SERPAPI_API_KEY:
        return "N/A"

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
            link = item.get("link", "")
            if _allowed_search_url(link, url_filter, excluded):
                return link
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        logger.debug("SerpAPI lookup failed for %r: %s", query, exc)

    return "N/A"


@retry_async()
async def goto_with_render_delay(page, url: str) -> bool:
    try:
        await page.goto(url, wait_until="networkidle", timeout=30_000)
    except Exception:
        await page.goto(url, wait_until="domcontentloaded", timeout=30_000)
    await page.wait_for_timeout(2000)
    return True


async def scroll_page(page, times: int = 8, delay_ms: int = 2000) -> None:
    for _ in range(times):
        await page.keyboard.press("End")
        await page.wait_for_timeout(delay_ms)


async def extract_visible_cards(page, selectors: list[str]) -> list[dict[str, str]]:
    """Return visible card-like nodes as text/html snippets using selector fallbacks."""
    cards: list[dict[str, str]] = []
    for selector in selectors:
        try:
            locators = await page.locator(selector).all()
            for locator in locators[:150]:
                try:
                    text = clean_text(await locator.inner_text(timeout=1500))
                    html = await locator.evaluate("el => el.outerHTML")
                    if len(text) >= 3:
                        cards.append({"text": text, "html": html})
                except Exception:
                    continue
            if cards:
                return cards
        except Exception:
            continue
    return cards


async def duckduckgo_first_result(context, query: str, url_filter: str | None = None) -> str:
    page = await context.new_page()
    try:
        await goto_with_render_delay(page, f"https://duckduckgo.com/html/?q={quote_plus(query)}")
        links = await page.locator("a.result__a, a[href]").evaluate_all(
            """els => els.map(a => a.href).filter(Boolean)"""
        )
        for link in links:
            candidate = unwrap_duckduckgo_url(link)
            if url_filter and url_filter not in candidate:
                continue
            if valid_url(candidate):
                return candidate
    except Exception as exc:
        logger.debug("DuckDuckGo search failed for %r: %s", query, exc)
    finally:
        await page.close()
    return "N/A"
