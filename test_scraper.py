"""Build a small sample dataset and exercise the exporter."""

import pandas as pd

from config.config import CSV_PATH, EXCEL_PATH, JSON_PATH, OUTPUT_FIELDS
from scraper.exporter import export


def create_sample_data() -> list[dict]:
    sample_companies = [
        {
            "name": "TechVision AI",
            "industry": "Artificial Intelligence",
            "total_funding": "$25.0M",
            "funding_usd": 25_000_000.0,
            "funding_stage": "Series B",
            "funding_date": "2024-06-15",
            "headquarters": "San Francisco, CA",
            "description": "Building AI tools for enterprise software teams.",
            "website": "https://www.techvisionai.com",
            "linkedin_url": "https://www.linkedin.com/company/techvisionai",
            "twitter_url": "https://twitter.com/TechVisionAI",
            "facebook_url": "https://www.facebook.com/TechVisionAI",
            "instagram_url": "https://www.instagram.com/techvisionai",
            "youtube_url": "https://www.youtube.com/c/TechVisionAI",
            "careers_page": "https://www.techvisionai.com/careers",
            "hiring_status": "Hiring",
            "job_count": 12,
            "hiring_roles": "Software Engineer, Product Manager, Data Scientist",
            "source_url": "https://www.crunchbase.com",
        },
        {
            "name": "CloudScape Analytics",
            "industry": "Data Analytics",
            "total_funding": "$18.5M",
            "funding_usd": 18_500_000.0,
            "funding_stage": "Series A",
            "funding_date": "2024-03-22",
            "headquarters": "New York, NY",
            "description": "Real-time cloud analytics for operations teams.",
            "website": "https://www.cloudscapeanalytics.com",
            "linkedin_url": "https://www.linkedin.com/company/cloudscape-analytics",
            "twitter_url": "https://twitter.com/CloudScapeData",
            "facebook_url": "N/A",
            "instagram_url": "N/A",
            "youtube_url": "https://www.youtube.com/channel/cloudscape",
            "careers_page": "https://www.cloudscapeanalytics.com/jobs",
            "hiring_status": "Hiring",
            "job_count": 8,
            "hiring_roles": "Full Stack Engineer, Data Engineer, Business Analyst",
            "source_url": "https://wellfound.com",
        },
        {
            "name": "SecureChain Solutions",
            "industry": "Cybersecurity",
            "total_funding": "$12.0M",
            "funding_usd": 12_000_000.0,
            "funding_stage": "Series A",
            "funding_date": "2024-01-10",
            "headquarters": "Boston, MA",
            "description": "Security infrastructure for enterprise networks.",
            "website": "https://www.securechainsolutions.io",
            "linkedin_url": "https://www.linkedin.com/company/securechain",
            "twitter_url": "https://twitter.com/SecureChainSec",
            "facebook_url": "N/A",
            "instagram_url": "N/A",
            "youtube_url": "N/A",
            "careers_page": "https://www.securechainsolutions.io/careers",
            "hiring_status": "Not Hiring",
            "job_count": 0,
            "hiring_roles": "N/A",
            "source_url": "https://www.ycombinator.com",
        },
    ]

    for company in sample_companies:
        for field in OUTPUT_FIELDS:
            company.setdefault(field, "N/A")

    return sample_companies


def test_export() -> None:
    print("=" * 60)
    print("SAMPLE DATA EXPORT TEST")
    print("=" * 60)

    companies = create_sample_data()
    print(f"\nCreated {len(companies)} sample companies")
    export(companies)

    print("\nVerifying output files...")
    for path, label in [(CSV_PATH, "CSV"), (EXCEL_PATH, "Excel"), (JSON_PATH, "JSON")]:
        if path.exists():
            print(f"[ok] {label}: {path} ({path.stat().st_size} bytes)")
        else:
            print(f"[missing] {label}: {path}")

    print("\n" + "=" * 60)
    print("SAMPLE OUTPUT (CSV format)")
    print("=" * 60)
    df = pd.read_csv(CSV_PATH)
    print(f"\nColumns: {list(df.columns)}")
    print(f"Records: {len(df)}")
    print("\nFirst record:")
    print(df.iloc[0].to_string())


def verify_config() -> None:
    from config.config import (
        HEADLESS,
        LOGS_DIR,
        MAX_COMPANIES,
        MIN_FUNDING_USD,
        OUTPUT_DIR,
        REQUEST_TIMEOUT,
        RETRY_ATTEMPTS,
    )

    print("\n" + "=" * 60)
    print("CONFIGURATION VERIFICATION")
    print("=" * 60)
    print(f"Minimum Funding: ${MIN_FUNDING_USD:,}")
    print(f"Max Companies: {MAX_COMPANIES}")
    print(f"Request Timeout: {REQUEST_TIMEOUT}ms")
    print(f"Retry Attempts: {RETRY_ATTEMPTS}")
    print(f"Headless Mode: {HEADLESS}")
    print(f"Output Directory: {OUTPUT_DIR}")
    print(f"Logs Directory: {LOGS_DIR}")
    print(f"\nOutput Fields: {len(OUTPUT_FIELDS)} fields")


if __name__ == "__main__":
    verify_config()
    test_export()
    print("\nExport test completed successfully.")
