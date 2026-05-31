"""Runtime settings for the talent intelligence scraper."""

import os
from pathlib import Path

MIN_FUNDING_USD = 4_000_000
MAX_COMPANIES = 10
REQUEST_TIMEOUT = 15_000
RETRY_ATTEMPTS = 3
RETRY_DELAY_S = 2
HEADLESS = True
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36"
)
SERPAPI_API_KEY = os.getenv("SERPAPI_API_KEY", "").strip()
MAX_SEARCH_RESULTS_PER_QUERY = 2
REQUESTED_SEARCH_RESULTS_PER_QUERY = 2
SEARCH_RESULTS_PER_QUERY = min(REQUESTED_SEARCH_RESULTS_PER_QUERY, MAX_SEARCH_RESULTS_PER_QUERY)

ROOT_DIR = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT_DIR / "output"
LOGS_DIR = ROOT_DIR / "logs"
EXCEL_PATH = OUTPUT_DIR / "companies.xlsx"
JSON_PATH = OUTPUT_DIR / "companies.json"
CSV_PATH = OUTPUT_DIR / "companies.csv"
LOG_FILE = LOGS_DIR / "scraper.log"

DISCOVERY_SOURCES = {
    "crunchbase": "https://www.crunchbase.com/discover/organization.companies/0785e2bebd4a21c5e9e5545ac88f7cf5",
    "wellfound": "https://wellfound.com/companies?filter_hiring=true",
    "yc": "https://www.ycombinator.com/companies?isHiring=true",
    "techcrunch": "https://techcrunch.com/category/venture/",
    "tracxn": "https://tracxn.com/explore/Artificial-Intelligence-Startups-in-United-States",
}

DISCOVERY_SEARCH_QUERIES = [
    '"raised $5M" startup hiring',
    '"raised $10M" startup hiring',
    '"raised $20M" startup hiring',
    '"Series A" startup "we are hiring"',
    '"Series B" startup "careers"',
    '"seed funding" startup "careers"',
    '"funding round" startup "jobs"',
    '"raises" "Series A" "startup"',
    '"raises" "$" "AI startup"',
    '"raised" "$" "we are hiring"',
]

CAREERS_KEYWORDS = [
    "careers",
    "jobs",
    "join-us",
    "join us",
    "hiring",
    "openings",
    "work-with-us",
    "work with us",
    "opportunities",
    "apply",
    "positions",
]

HIRING_SIGNALS = [
    "open positions",
    "we're hiring",
    "we are hiring",
    "now hiring",
    "apply now",
    "view openings",
    "join our team",
    "join our",
    "currently hiring",
    "check out our",
    "view jobs",
    "see our jobs",
]

JOB_LISTING_SELECTORS = [
    ".job-listing",
    "[data-testid*='job']",
    "li[class*='job']",
    ".opening",
    "[class*='position']",
    "[class*='role']",
    ".job",
    ".job-card",
    "[class*='vacancy']",
    ".listing",
    "[data-testid*='position']",
    "div[class*='job-item']",
    "div[class*='opening']",
]

OUTPUT_FIELDS = [
    "name",
    "industry",
    "total_funding",
    "funding_usd",
    "funding_stage",
    "funding_date",
    "headquarters",
    "description",
    "website",
    "linkedin_url",
    "twitter_url",
    "facebook_url",
    "instagram_url",
    "youtube_url",
    "careers_page",
    "hiring_status",
    "job_count",
    "hiring_roles",
    "source_url",
]

OUTPUT_LABELS = {
    "name": "Company",
    "industry": "Industry",
    "total_funding": "Funding",
    "funding_usd": "Funding USD",
    "funding_stage": "Funding Stage",
    "funding_date": "Funding Date",
    "headquarters": "Headquarters",
    "description": "Description",
    "website": "Website",
    "linkedin_url": "LinkedIn",
    "twitter_url": "X/Twitter",
    "facebook_url": "Facebook",
    "instagram_url": "Instagram",
    "youtube_url": "YouTube",
    "careers_page": "Careers Page",
    "hiring_status": "Hiring",
    "job_count": "Job Count",
    "hiring_roles": "Hiring Roles",
    "source_url": "Source",
}
