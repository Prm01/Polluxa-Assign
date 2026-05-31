"""Run the talent intelligence scraping pipeline."""

import asyncio
import logging

from scraper.company_discovery import discover_companies
from scraper.exporter import export
from scraper.hiring_checker import check_all_companies
from scraper.social_media_finder import enrich_all_social
from scraper.validator import validate
from utils.init import setup_logging

logger = logging.getLogger(__name__)


async def main():
    """Discover, enrich, validate, and export company records."""
    setup_logging()
    logger.info("Starting live Talent Intelligence Scraper")

    logger.info("Phase 1: Discovering companies with funding > $4M...")
    companies = await discover_companies()
    logger.info("Discovered %d companies", len(companies))

    logger.info("Phase 2: Verifying hiring status...")
    companies = await check_all_companies(companies)

    logger.info("Phase 3: Enriching social media profiles...")
    companies = await enrich_all_social(companies)

    logger.info("Phase 4: Validating and deduplicating data...")
    companies = validate(companies)

    logger.info("Phase 5: Exporting results...")
    export(companies)

    logger.info("Finished. Exported %s validated companies.", len(companies))


if __name__ == "__main__":
    asyncio.run(main())
