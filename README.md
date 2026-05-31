# Talent Intelligence Scraper

A Python scraper that finds funded companies, checks whether they are hiring, enriches them with website and social links, and exports the cleaned data to CSV, Excel, and JSON.

The project starts from `main.py`.

## What It Does

- Finds companies from public startup/funding sources and optional SerpAPI search.
- Keeps companies above the configured funding threshold.
- Extracts company name, funding amount, funding stage, date, location, description, and source URL.
- Infers industry from keywords in descriptions, snippets, and website text.
- Finds the official website when it is missing.
- Looks for careers/jobs pages and checks hiring status.
- Extracts LinkedIn, X/Twitter, Facebook, Instagram, and YouTube links.
- Validates URLs, normalizes text, removes duplicates, and fills missing fields with `N/A`.
- Exports the final dataset to `output/companies.csv`, `output/companies.xlsx`, and `output/companies.json`.

## Tech Used

- `Python`: pipeline, parsing, validation, logging, and exports.
- `Playwright`: browser automation for live public pages.
- `SerpAPI`: optional search API for better discovery and enrichment.
- `pandas`: CSV and Excel data handling.
- `openpyxl`: Excel formatting.

## Project Structure

```text
polluxa-assignment/
|-- main.py
|-- README.md
|-- VIDEO_GUIDE.md
|-- requirements.txt
|-- test_scraper.py
|-- test_company_name_extraction.py
|-- debug_selectors.py
|
|-- config/
|   |-- config.py
|
|-- scraper/
|   |-- company_discovery.py
|   |-- hiring_checker.py
|   |-- social_media_finder.py
|   |-- validator.py
|   |-- exporter.py
|   |-- utils.py
|   |-- __init__.py
|
|-- utils/
|   |-- init.py
|   |-- __init__.py
|
|-- output/
|   |-- companies.csv
|   |-- companies.xlsx
|   |-- companies.json
|
|-- logs/
|   |-- scraper.log
```

## How It Works

The pipeline has five phases:

1. `company_discovery.py`
   - Reads configured sources such as Crunchbase, Wellfound, Y Combinator, TechCrunch, and Tracxn.
   - Uses SerpAPI when `SERPAPI_API_KEY` is set.
   - Parses funding amounts and company names from cards, headlines, and search snippets.
   - Filters out companies below `MIN_FUNDING_USD`.

2. `hiring_checker.py`
   - Finds the official company website.
   - Searches for careers links and common paths like `/careers`, `/jobs`, and `/openings`.
   - Scans pages for hiring text, job listings, and role names.

3. `social_media_finder.py`
   - Visits the website and extracts social links.
   - Uses search fallback for LinkedIn company pages when needed.

4. `validator.py`
   - Cleans text fields.
   - Fills industry when a description has clear signals such as AI, HR, finance, health, clean tech, or cybersecurity.
   - Validates URLs.
   - Converts funding to numeric USD.
   - Normalizes hiring status.
   - Deduplicates by company name.

5. `exporter.py`
   - Writes CSV, Excel, and JSON.
   - Styles the Excel file for easier review.

## Setup

Create a virtual environment:

```powershell
python -m venv venv
venv\Scripts\activate
```

Install dependencies:

```bash
pip install -r requirements.txt
playwright install chromium
```

## Optional SerpAPI Key

The scraper can run without SerpAPI, but the API improves discovery because search results help find recent funding and hiring pages.

Set the key for the current PowerShell session:

```powershell
$env:SERPAPI_API_KEY="your-serpapi-key"
```

Check it:

```powershell
echo $env:SERPAPI_API_KEY
```

Save it permanently for your Windows user:

```powershell
[Environment]::SetEnvironmentVariable("SERPAPI_API_KEY", "your-serpapi-key", "User")
```

Close and reopen PowerShell after saving it permanently.

## Run

Run the full scraper:

```bash
python main.py
```

Run tests:

```bash
python -m unittest
```

Generate sample output only:

```bash
python test_scraper.py
```

Note: `python test_scraper.py` overwrites the files in `output/` with sample data.

## Configuration

Edit `config/config.py`.

Current main settings:

```python
MIN_FUNDING_USD = 4_000_000
MAX_COMPANIES = 10
REQUEST_TIMEOUT = 15_000
RETRY_ATTEMPTS = 3
RETRY_DELAY_S = 2
HEADLESS = True
REQUESTED_SEARCH_RESULTS_PER_QUERY = 2
```

Important config sections:

- `DISCOVERY_SOURCES`: public source URLs.
- `DISCOVERY_SEARCH_QUERIES`: search phrases used with SerpAPI.
- `CAREERS_KEYWORDS`: words used to find careers pages.
- `HIRING_SIGNALS`: text used to detect hiring.
- `JOB_LISTING_SELECTORS`: selectors used to count job listings.
- `OUTPUT_FIELDS`: output field order.
- `OUTPUT_LABELS`: column names in exported files.

## Output

After `python main.py`, files are saved here:

| File | Use |
| --- | --- |
| `output/companies.csv` | Spreadsheet-friendly CSV |
| `output/companies.xlsx` | Formatted Excel workbook |
| `output/companies.json` | JSON data |
| `logs/scraper.log` | Run logs |

Main exported fields:

- Company
- Industry
- Funding
- Funding USD
- Funding Stage
- Funding Date
- Headquarters
- Description
- Website
- LinkedIn
- X/Twitter
- Facebook
- Instagram
- YouTube
- Careers Page
- Hiring
- Job Count
- Hiring Roles
- Source

## Useful Commands

View recent logs in PowerShell:

```powershell
Get-Content logs/scraper.log -Tail 100
```

Run only company-name parsing tests:

```bash
python -m unittest test_company_name_extraction.py
```

Inspect source page selectors when a website layout changes:

```bash
python debug_selectors.py
```

## Notes

- The scraper uses live public websites, so results can change between runs.
- Some websites may block automation, load slowly, or change their HTML.
- If a value cannot be found or validated, it is written as `N/A`.
- Company-name extraction is tested so article titles or founder posts are not used as company names.
