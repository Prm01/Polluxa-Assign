"""Normalize scraped records before export."""

from urllib.parse import urlparse

from config.config import MIN_FUNDING_USD, OUTPUT_FIELDS
from scraper.utils import clean_text, infer_industry, normalize_company_name, parse_funding_to_usd


URL_FIELDS = [
    "website",
    "linkedin_url",
    "twitter_url",
    "facebook_url",
    "instagram_url",
    "youtube_url",
    "careers_page",
    "source_url",
]


def _valid_or_na(value: str) -> str:
    if not value or value == "N/A":
        return "N/A"
    parsed = urlparse(str(value))
    return str(value) if parsed.scheme and parsed.netloc else "N/A"


def _normalize_record(company: dict) -> dict:
    record = {field: company.get(field, "N/A") for field in OUTPUT_FIELDS}
    record["name"] = normalize_company_name(record.get("name"))
    record["industry"] = clean_text(record.get("industry"))
    if record["industry"] in {"", "N/A"}:
        record["industry"] = infer_industry(
            record.get("name"),
            record.get("description"),
            record.get("hiring_roles"),
        )
    record["funding_stage"] = clean_text(record.get("funding_stage")) or "N/A"
    record["funding_date"] = clean_text(record.get("funding_date")) or "N/A"
    record["headquarters"] = clean_text(record.get("headquarters")) or "N/A"
    record["description"] = clean_text(record.get("description")) or "N/A"

    funding_usd = parse_funding_to_usd(record.get("funding_usd") or record.get("total_funding"))
    record["funding_usd"] = funding_usd
    if not record.get("total_funding") or record.get("total_funding") == "N/A":
        record["total_funding"] = f"${funding_usd:,.0f}"

    for field in URL_FIELDS:
        record[field] = _valid_or_na(record.get(field))

    status = clean_text(record.get("hiring_status")).lower()
    if status == "hiring":
        record["hiring_status"] = "Hiring"
    elif status == "not hiring":
        record["hiring_status"] = "Not Hiring"
    else:
        record["hiring_status"] = "Unknown"

    try:
        record["job_count"] = int(record.get("job_count") or 0)
    except (TypeError, ValueError):
        record["job_count"] = 0

    roles = record.get("hiring_roles")
    if isinstance(roles, list):
        record["hiring_roles"] = ", ".join(clean_text(role) for role in roles if clean_text(role)) or "N/A"
    else:
        record["hiring_roles"] = clean_text(roles) or "N/A"

    for field, value in list(record.items()):
        if value is None or value == "" or value == []:
            record[field] = "N/A"

    return record


def validate(companies: list[dict]) -> list[dict]:
    normalized = []
    for company in companies:
        record = _normalize_record(company)
        if not record["name"] or record["name"] == "N/A":
            continue
        if record["funding_usd"] <= MIN_FUNDING_USD:
            continue
        normalized.append(record)

    seen: dict[str, dict] = {}
    for company in normalized:
        key = company["name"].lower()
        score = sum(1 for value in company.values() if value not in {"N/A", "", 0})
        if key not in seen:
            seen[key] = company
            continue
        current_score = sum(1 for value in seen[key].values() if value not in {"N/A", "", 0})
        if score > current_score:
            seen[key] = company

    return list(seen.values())
