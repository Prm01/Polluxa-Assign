"""Print selector counts for the discovery source pages."""

import asyncio

from playwright.async_api import async_playwright

from config.config import HEADLESS, REQUEST_TIMEOUT, USER_AGENT


async def inspect_website(url: str, name: str) -> None:
    print(f"\n{'=' * 60}")
    print(f"Inspecting: {name}")
    print(f"URL: {url}")
    print(f"{'=' * 60}")

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=HEADLESS)
        context = await browser.new_context(user_agent=USER_AGENT)
        context.set_default_timeout(REQUEST_TIMEOUT)
        page = await context.new_page()

        try:
            await page.goto(url, wait_until="networkidle", timeout=30_000)
        except Exception:
            await page.goto(url, wait_until="domcontentloaded", timeout=30_000)

        await page.wait_for_timeout(3000)

        selectors_to_try = [
            ("div[class*='card']", "Card divs"),
            ("div[class*='company']", "Company divs"),
            ("li[class*='startup']", "Startup list items"),
            ("tr", "Table rows"),
            ("article", "Articles"),
            ("section[class*='company']", "Company sections"),
            ("[class*='company-item']", "Company items"),
            ("[data-test*='Startup']", "Data test startup"),
            ("[data-testid*='company']", "Data testid company"),
            ("a[href*='/company/']", "Company links"),
            ("a[href*='/companies/']", "Companies links"),
        ]

        for selector, description in selectors_to_try:
            try:
                count = await page.locator(selector).count()
                if count:
                    print(f"\n[found] {description}: '{selector}' ({count})")
                    first = await page.locator(selector).first.inner_text()
                    print(f"  Preview: {first[:100] if first else 'No text'}")
            except Exception:
                pass

        print("\nPage Info:")
        try:
            print(f"  Title: {await page.title()}")
        except Exception:
            pass

        try:
            body_text = await page.locator("body").inner_text()
            print(f"  Body preview: {body_text[:200] if body_text else 'No text'}")
        except Exception:
            pass

        await browser.close()


async def main() -> None:
    sources = {
        "crunchbase": "https://www.crunchbase.com/discover/organization.companies/0785e2bebd4a21c5e9e5545ac88f7cf5",
        "wellfound": "https://wellfound.com/companies?filter_hiring=true",
        "yc": "https://www.ycombinator.com/companies?isHiring=true",
        "tracxn": "https://tracxn.com/explore/Artificial-Intelligence-Startups-in-United-States",
    }

    for source_name, url in sources.items():
        await inspect_website(url, source_name)


if __name__ == "__main__":
    asyncio.run(main())
