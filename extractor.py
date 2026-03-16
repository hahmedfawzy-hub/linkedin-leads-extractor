"""
linkedin-leads-extractor
========================
Automates extraction of targeted professional profiles from
LinkedIn Sales Navigator based on custom filters and exports
enriched lead lists to CSV.

Built for a client in the B2B sales industry.
"""

import csv
import logging
import random
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional
from datetime import datetime

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    TimeoutException,
    NoSuchElementException,
    StaleElementReferenceException,
)

# ── Logging ───────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger(__name__)

# ── Config ─────────────────────────────────────────────────────────────────────
LINKEDIN_EMAIL    = "your-email@example.com"
LINKEDIN_PASSWORD = "your-password"

OUTPUT_DIR   = Path("output")
MAX_PAGES    = 20       # Sales Navigator returns up to 25 results/page = 500 leads max
HEADLESS     = False    # Keep False to handle 2FA / CAPTCHA interactively first time
SCROLL_PAUSE = 1.5

# Target criteria (mirrors Sales Navigator filters)
SEARCH_FILTERS = {
    "title_keywords": ["Head of Marketing", "CMO", "VP Marketing", "Marketing Director"],
    "industries":     ["Software Development", "Information Technology"],
    "company_size":   "51-200",
    "geography":      "Egypt",
}


# ── Data classes ──────────────────────────────────────────────────────────────
@dataclass
class Lead:
    full_name:    str
    title:        str
    company:      str
    location:     Optional[str]
    linkedin_url: str
    connection:   Optional[str]  # 1st / 2nd / 3rd+
    email_guess:  Optional[str]  # pattern-based guess, NOT scraped
    scraped_at:   str = field(default_factory=lambda: datetime.utcnow().isoformat())


# ── Browser ────────────────────────────────────────────────────────────────────
def make_driver(headless: bool = HEADLESS) -> webdriver.Chrome:
    opts = Options()
    if headless:
        opts.add_argument("--headless=new")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_argument("--window-size=1440,900")
    opts.add_argument("--disable-blink-features=AutomationControlled")
    opts.add_experimental_option("excludeSwitches", ["enable-automation"])
    opts.add_experimental_option("useAutomationExtension", False)
    return webdriver.Chrome(options=opts)


def human_delay(low: float = 1.0, high: float = 3.5) -> None:
    time.sleep(random.uniform(low, high))


def human_type(element, text: str) -> None:
    for char in text:
        element.send_keys(char)
        time.sleep(random.uniform(0.04, 0.12))


# ── Login ──────────────────────────────────────────────────────────────────────
def login(driver: webdriver.Chrome, email: str = LINKEDIN_EMAIL, password: str = LINKEDIN_PASSWORD) -> bool:
    log.info("Logging in to LinkedIn …")
    driver.get("https://www.linkedin.com/login")
    try:
        wait = WebDriverWait(driver, 15)
        email_field = wait.until(EC.presence_of_element_located((By.ID, "username")))
        human_type(email_field, email)
        human_delay(0.5, 1.2)

        pass_field = driver.find_element(By.ID, "password")
        human_type(pass_field, password)
        human_delay(0.4, 0.9)
        pass_field.send_keys(Keys.RETURN)

        # Wait for redirect away from /login
        WebDriverWait(driver, 20).until(EC.url_changes("https://www.linkedin.com/login"))
        log.info("Login successful.")
        return True
    except TimeoutException:
        log.error("Login timed out. Check credentials or solve CAPTCHA manually.")
        return False


# ── Sales Navigator scraper ────────────────────────────────────────────────────
def build_sales_nav_url(filters: dict) -> str:
    """
    Build a Sales Navigator people-search URL.
    In practice you'd encode the filter params; here we return the base URL
    since SN uses heavy JS state — the user pastes the search URL after applying filters.
    """
    return "https://www.linkedin.com/sales/search/people"


def scroll_to_bottom(driver: webdriver.Chrome) -> None:
    last_height = driver.execute_script("return document.body.scrollHeight")
    while True:
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(SCROLL_PAUSE)
        new_height = driver.execute_script("return document.body.scrollHeight")
        if new_height == last_height:
            break
        last_height = new_height


def parse_leads_on_page(driver: webdriver.Chrome) -> list[Lead]:
    leads = []
    try:
        WebDriverWait(driver, 12).until(
            EC.presence_of_element_located(
                (By.CSS_SELECTOR, "[data-x--lead-list-view-lead-item], .artdeco-list__item")
            )
        )
    except TimeoutException:
        log.warning("No lead cards found on page.")
        return leads

    scroll_to_bottom(driver)

    cards = driver.find_elements(
        By.CSS_SELECTOR,
        "[data-x--lead-list-view-lead-item], .artdeco-list__item"
    )
    log.info("  Found %d cards on this page.", len(cards))

    for card in cards:
        try:
            name_el    = card.find_element(By.CSS_SELECTOR, "[data-anonymize='person-name'], .result-lockup__name")
            title_el   = card.find_element(By.CSS_SELECTOR, "[data-anonymize='title'], .result-lockup__highlight-keyword")
            company_el = card.find_element(By.CSS_SELECTOR, "[data-anonymize='company-name'], .result-lockup__position-company")

            try:
                loc_el   = card.find_element(By.CSS_SELECTOR, "[data-anonymize='location']")
                location = loc_el.text.strip()
            except NoSuchElementException:
                location = None

            try:
                link_el      = card.find_element(By.CSS_SELECTOR, "a[href*='/sales/lead/']")
                linkedin_url = link_el.get_attribute("href").split("?")[0]
            except NoSuchElementException:
                linkedin_url = ""

            try:
                conn_el    = card.find_element(By.CSS_SELECTOR, ".degree-icon, [class*='connection-degree']")
                connection = conn_el.text.strip()
            except NoSuchElementException:
                connection = None

            name    = name_el.text.strip()
            company = company_el.text.strip()

            lead = Lead(
                full_name    = name,
                title        = title_el.text.strip(),
                company      = company,
                location     = location,
                linkedin_url = linkedin_url,
                connection   = connection,
                email_guess  = guess_email(name, company),
            )
            leads.append(lead)
        except (NoSuchElementException, StaleElementReferenceException) as exc:
            log.debug("Skipping card: %s", exc)

    return leads


def paginate(driver: webdriver.Chrome, max_pages: int = MAX_PAGES) -> list[Lead]:
    all_leads: list[Lead] = []
    for page in range(1, max_pages + 1):
        log.info("── Page %d/%d ──────────────────────────────────────────", page, max_pages)
        leads = parse_leads_on_page(driver)
        all_leads.extend(leads)

        if not leads:
            log.info("Empty page, stopping pagination.")
            break

        # Click "Next" button
        try:
            next_btn = driver.find_element(
                By.CSS_SELECTOR,
                "button[aria-label='Next'], .artdeco-pagination__button--next"
            )
            if not next_btn.is_enabled():
                log.info("Reached last page.")
                break
            next_btn.click()
            human_delay(3.0, 6.0)
        except NoSuchElementException:
            log.info("No Next button found — last page.")
            break

    log.info("Total leads collected: %d", len(all_leads))
    return all_leads


# ── Email guesser ─────────────────────────────────────────────────────────────
def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


def guess_email(full_name: str, company: str) -> Optional[str]:
    """
    Generates a best-guess work email using common naming conventions.
    This is a heuristic — not a verified address.
    """
    parts = full_name.strip().split()
    if len(parts) < 2:
        return None
    first = _slug(parts[0])
    last  = _slug(parts[-1])
    domain = _slug(company.split()[0]) + ".com" if company else "company.com"
    return f"{first}.{last}@{domain}"


# ── Export ─────────────────────────────────────────────────────────────────────
def export_csv(leads: list[Lead], filename: str) -> Path:
    OUTPUT_DIR.mkdir(exist_ok=True)
    path = OUTPUT_DIR / filename
    if not leads:
        log.warning("No leads to export.")
        return path
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=leads[0].__dataclass_fields__.keys())
        writer.writeheader()
        for lead in leads:
            writer.writerow(lead.__dict__)
    log.info("Exported %d leads to %s", len(leads), path)
    return path


# ── Main ────────────────────────────────────────────────────────────────────────
def main() -> None:
    driver = make_driver()
    try:
        if not login(driver):
            log.error("Aborting — login failed.")
            return

        human_delay(3, 6)

        # Navigate to Sales Navigator search (user pre-applies filters in the UI)
        search_url = build_sales_nav_url(SEARCH_FILTERS)
        log.info("Opening Sales Navigator: %s", search_url)
        driver.get(search_url)
        human_delay(4, 7)

        leads = paginate(driver)

        if leads:
            timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M")
            export_csv(leads, f"linkedin_leads_{timestamp}.csv")
        else:
            log.warning("No leads extracted.")
    finally:
        driver.quit()


if __name__ == "__main__":
    main()
