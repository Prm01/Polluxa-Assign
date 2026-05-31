# Quick Reference

Short commands and notes for running the Talent Intelligence Scraper.

## Setup

```bash
pip install -r requirements.txt
playwright install chromium
```

## Optional SerpAPI Key

PowerShell:

```powershell
$env:SERPAPI_API_KEY="your-serpapi-key"
```

Check it:

```powershell
echo $env:SERPAPI_API_KEY
```

## Run Scraper

```bash
python main.py
```

## Run Tests

```bash
python -m unittest
```

Company-name extraction tests only:

```bash
python -m unittest test_company_name_extraction.py
```

## Sample Export

```bash
python test_scraper.py
```

Note: this writes sample data into `output/`.

## Main Config

Edit `config/config.py`.

Current defaults:

```python
MIN_FUNDING_USD = 4_000_000
MAX_COMPANIES = 10
REQUEST_TIMEOUT = 15_000
HEADLESS = True
REQUESTED_SEARCH_RESULTS_PER_QUERY = 2
```

## Output Files

```text
output/companies.csv
output/companies.xlsx
output/companies.json
logs/scraper.log
```

## View Logs

PowerShell:

```powershell
Get-Content logs/scraper.log -Tail 100
```

## Common Fixes

| Problem | Try |
| --- | --- |
| Chromium missing | `playwright install chromium` |
| Too few companies | Increase `MAX_COMPANIES` |
| No SerpAPI results | Check `SERPAPI_API_KEY` |
| Slow run | Keep `HEADLESS = True` |
| Many `N/A` fields | Check source access and `logs/scraper.log` |
