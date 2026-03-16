# linkedin-leads-extractor

> **Built for a client in the B2B sales industry** — a SaaS startup needed qualified marketing decision-maker leads from LinkedIn Sales Navigator to feed their outbound sales pipeline.

A Python Selenium automation tool that extracts targeted professional profiles from LinkedIn Sales Navigator based on custom filters (title, industry, company size, geography) and exports enriched lead lists — including a pattern-based email guess — to CSV.

---

## Features

- Automates **LinkedIn Sales Navigator** people search
- Configurable filters: job title keywords, industry, company size, geography
- Paginates through up to 20 pages (≈ 500 leads) per run
- Extracts: name, title, company, location, LinkedIn URL, connection degree
- Generates a **heuristic work email** using common `firstname.lastname@company.com` patterns
- Human-like typing and scroll simulation to reduce detection risk
- Exports to timestamped **CSV** files

## Tech Stack

| Library | Purpose |
|---|---|
| `selenium` | Browser automation |
| `csv` (stdlib) | CSV export |
| `logging` (stdlib) | Structured logs |

## Project Structure

```
linkedin-leads-extractor/
├── extractor.py        # Login, pagination, parsing, export
├── requirements.txt
└── README.md
```

## Setup

```bash
git clone https://github.com/hahmedfawzy-hub/linkedin-leads-extractor.git
cd linkedin-leads-extractor
pip install -r requirements.txt
# ChromeDriver required — must match your Chrome version
```

Add your LinkedIn credentials in `extractor.py`:

```python
LINKEDIN_EMAIL    = "your-email@example.com"
LINKEDIN_PASSWORD = "your-password"
```

Set `HEADLESS = False` on first run to handle 2FA or CAPTCHA interactively, then:

```bash
python extractor.py
```

Results are saved to `output/linkedin_leads_YYYYMMDD_HHMM.csv`.

## Configuration

```python
SEARCH_FILTERS = {
    "title_keywords": ["Head of Marketing", "CMO", "VP Marketing"],
    "industries":     ["Software Development", "Information Technology"],
    "company_size":   "51-200",
    "geography":      "Egypt",
}
MAX_PAGES = 20          # 25 results/page = up to 500 leads
HEADLESS  = False       # True for unattended runs after first login
```

## Output Columns

| Column | Description |
|---|---|
| `full_name` | Lead's full name |
| `title` | Current job title |
| `company` | Current employer |
| `location` | City / country |
| `linkedin_url` | Sales Navigator profile URL |
| `connection` | 1st / 2nd / 3rd+ degree |
| `email_guess` | Heuristic email pattern (not verified) |
| `scraped_at` | UTC timestamp |

> **Note:** `email_guess` is a pattern-based estimate. Always verify emails before sending outreach to comply with anti-spam regulations.

## Legal & Ethical Use

This tool is intended for **authorised Sales Navigator users** extracting data they are permitted to access. Do not use it to scrape data you don't have permission to access. Comply with LinkedIn's Terms of Service and applicable data-protection laws (GDPR, CAN-SPAM, etc.).

---

*Developed by [Hamza Ahmed](https://github.com/hahmedfawzy-hub) · Cairo, Egypt*
