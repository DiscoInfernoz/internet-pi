"""
Clockwork Moving — Weekly CRM Report Generator
===============================================
Logs into Smart Moving, downloads 4 reports, computes key metrics,
and emails a formatted HTML summary to all partners.

Usage:
    python report.py            # Normal run
    DRY_RUN=true python report.py  # Preview email without sending
    DEBUG=true python report.py    # Save screenshots for troubleshooting
"""

import asyncio
import os
import smtplib
from datetime import datetime, timedelta
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path

from dotenv import load_dotenv
from jinja2 import Template
from playwright.async_api import TimeoutError as PlaywrightTimeout
from playwright.async_api import async_playwright

load_dotenv()

# ── Configuration ────────────────────────────────────────────────────────────

USERNAME = os.environ["SMARTMOVING_USERNAME"]
PASSWORD = os.environ["SMARTMOVING_PASSWORD"]
GMAIL_SENDER = os.environ["GMAIL_SENDER"]
GMAIL_APP_PASSWORD = os.environ["GMAIL_APP_PASSWORD"]
RECIPIENTS = [r.strip() for r in os.environ["REPORT_RECIPIENTS"].split(",")]
REVENUE_TARGET = float(os.getenv("WEEKLY_REVENUE_TARGET", "50000"))
DRY_RUN = os.getenv("DRY_RUN", "false").lower() == "true"
DEBUG = os.getenv("DEBUG", "false").lower() == "true"

DOWNLOAD_DIR = Path("downloads")
DOWNLOAD_DIR.mkdir(exist_ok=True)

# ── Smart Moving Report URLs ──────────────────────────────────────────────────
#
# HOW TO FIND THESE URLS:
# 1. Log into app.smartmoving.com manually
# 2. Click each report in the Reports section
# 3. Copy the URL from your browser address bar and paste it below
#
REPORT_URLS = {
    "leads":          "https://app.smartmoving.com/reports/leads",
    "close_rate":     "https://app.smartmoving.com/reports/booked-jobs",
    "revenue":        "https://app.smartmoving.com/reports/revenue",
    "jobs_scheduled": "https://app.smartmoving.com/reports/jobs-scheduled",
}

# ── Scraper ───────────────────────────────────────────────────────────────────

async def login(page, username: str, password: str):
    """Log in to Smart Moving CRM."""
    print("  Logging in...")
    await page.goto("https://app.smartmoving.com/login", wait_until="networkidle")

    # Fill credentials
    # NOTE: If login fails, run with DEBUG=true and inspect debug_login.png
    #       to see what the page looks like and update selectors below.
    await page.fill('input[type="email"], input[name="email"], #email', username)
    await page.fill('input[type="password"], input[name="password"], #password', password)

    if DEBUG:
        await page.screenshot(path="debug_login_before.png")

    await page.click('button[type="submit"]')

    try:
        await page.wait_for_url("**/dashboard**", timeout=20000)
    except PlaywrightTimeout:
        if DEBUG:
            await page.screenshot(path="debug_login_after.png")
        raise RuntimeError(
            "Login failed or redirected to unexpected URL. "
            "Check credentials and run with DEBUG=true to inspect screenshots."
        )

    print("  Login successful.")


async def download_report(page, name: str, url: str, date_from: str, date_to: str) -> Path | None:
    """
    Navigate to a Smart Moving report, set the date range, and export as Excel.

    If the download doesn't trigger automatically, run with DEBUG=true and
    inspect the screenshot to find the correct Export button selector.
    """
    print(f"  Downloading {name} report...")

    await page.goto(url, wait_until="networkidle")

    if DEBUG:
        await page.screenshot(path=f"debug_{name}_loaded.png")

    # Set date range — Smart Moving uses various date input patterns
    # If this doesn't work, inspect the page with DEBUG=true and update selectors
    date_selectors = [
        ('input[placeholder*="start" i]', 'input[placeholder*="end" i]'),
        ('input[name*="start" i]',        'input[name*="end" i]'),
        ('input[aria-label*="from" i]',   'input[aria-label*="to" i]'),
        ('input[data-testid*="start" i]', 'input[data-testid*="end" i]'),
    ]
    for start_sel, end_sel in date_selectors:
        try:
            await page.fill(start_sel, date_from, timeout=3000)
            await page.fill(end_sel, date_to, timeout=3000)
            await page.keyboard.press("Enter")
            await page.wait_for_load_state("networkidle")
            break
        except Exception:
            continue

    if DEBUG:
        await page.screenshot(path=f"debug_{name}_dated.png")

    # Click Export and capture the downloaded file
    export_selectors = [
        'button:has-text("Export to Excel")',
        'button:has-text("Export")',
        'a:has-text("Export")',
        'button:has-text("Download")',
        '[data-testid*="export" i]',
    ]
    for selector in export_selectors:
        try:
            async with page.expect_download(timeout=30000) as dl_info:
                await page.click(selector, timeout=5000)
            download = await dl_info.value
            save_path = DOWNLOAD_DIR / f"{name}_{date_to.replace('/', '-')}.xlsx"
            await download.save_as(save_path)
            print(f"    Saved: {save_path.name}")
            return save_path
        except Exception:
            continue

    print(f"    WARNING: Could not download {name}. Run with DEBUG=true to troubleshoot.")
    return None


async def scrape_all_reports() -> dict[str, Path]:
    """Log in and download all 4 reports for the current week."""
    today = datetime.now()
    # Week range: Monday through today
    week_start = (today - timedelta(days=today.weekday())).strftime("%m/%d/%Y")
    week_end = today.strftime("%m/%d/%Y")

    print(f"\nReport period: {week_start} → {week_end}")

    files = {}
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=not DEBUG)
        context = await browser.new_context(accept_downloads=True)
        page = await context.new_page()
        try:
            await login(page, USERNAME, PASSWORD)
            for name, url in REPORT_URLS.items():
                path = await download_report(page, name, url, week_start, week_end)
                if path:
                    files[name] = path
        finally:
            await browser.close()

    return files


# ── Report Processor ──────────────────────────────────────────────────────────

def process_reports(files: dict[str, Path]) -> dict:
    """
    Parse downloaded Excel files and compute key metrics.

    COLUMN NAMES: Smart Moving's Excel exports use specific column headers.
    If metrics show "N/A", run with DEBUG=true and print df.columns to see
    the actual column names, then update the column-detection logic below.
    """
    import pandas as pd

    today = datetime.now()
    metrics = {
        "week_of": today.strftime("%B %d, %Y"),
        "week_range": f"{(today - timedelta(days=today.weekday())).strftime('%b %d')} – {today.strftime('%b %d, %Y')}",
        "generated_at": today.strftime("%A, %B %d at %I:%M %p"),
        "leads": {"total": "N/A", "by_source": {}, "error": None},
        "close_rate": {"quotes_sent": "N/A", "jobs_booked": "N/A", "close_pct": "N/A", "error": None},
        "revenue": {"total": "N/A", "formatted": "N/A", "avg_job": "N/A", "target": REVENUE_TARGET,
                    "target_pct": 0, "on_track": False, "error": None},
        "jobs": {"total": "N/A", "by_type": {}, "error": None},
        "missing_reports": [],
    }

    # ── Leads ────────────────────────────────────────────────────────────────
    if "leads" in files:
        try:
            df = pd.read_excel(files["leads"])
            # Find a "source" column (common Smart Moving names)
            source_col = _find_col(df, ["lead source", "source", "how did you hear", "referral"])
            metrics["leads"]["total"] = len(df)
            if source_col:
                top = df[source_col].value_counts().nlargest(5)
                metrics["leads"]["by_source"] = top.to_dict()
        except Exception as e:
            metrics["leads"]["error"] = str(e)
    else:
        metrics["missing_reports"].append("Leads")

    # ── Close Rate / Booked Jobs ─────────────────────────────────────────────
    if "close_rate" in files:
        try:
            df = pd.read_excel(files["close_rate"])
            status_col = _find_col(df, ["status", "job status", "booking status", "stage"])
            quotes = len(df)
            if status_col:
                booked = df[status_col].str.lower().str.contains("book|confirm|won", na=False).sum()
            else:
                booked = 0
            close_pct = round(booked / quotes * 100, 1) if quotes > 0 else 0
            metrics["close_rate"].update({
                "quotes_sent": quotes,
                "jobs_booked": int(booked),
                "close_pct": close_pct,
            })
        except Exception as e:
            metrics["close_rate"]["error"] = str(e)
    else:
        metrics["missing_reports"].append("Close Rate")

    # ── Revenue ──────────────────────────────────────────────────────────────
    if "revenue" in files:
        try:
            df = pd.read_excel(files["revenue"])
            rev_col = _find_col(df, ["revenue", "total revenue", "job value", "amount", "total amount", "price"])
            if rev_col:
                df[rev_col] = pd.to_numeric(df[rev_col].astype(str).str.replace(r"[$,]", "", regex=True), errors="coerce")
                total = df[rev_col].sum()
                avg = round(total / len(df), 2) if len(df) > 0 else 0
                target_pct = round(total / REVENUE_TARGET * 100, 1) if REVENUE_TARGET > 0 else 0
                metrics["revenue"].update({
                    "total": total,
                    "formatted": f"${total:,.0f}",
                    "avg_job": f"${avg:,.0f}",
                    "target_pct": target_pct,
                    "on_track": target_pct >= 100,
                })
        except Exception as e:
            metrics["revenue"]["error"] = str(e)
    else:
        metrics["missing_reports"].append("Revenue")

    # ── Jobs Scheduled ───────────────────────────────────────────────────────
    if "jobs_scheduled" in files:
        try:
            df = pd.read_excel(files["jobs_scheduled"])
            type_col = _find_col(df, ["job type", "type", "move type", "service type"])
            metrics["jobs"]["total"] = len(df)
            if type_col:
                metrics["jobs"]["by_type"] = df[type_col].value_counts().to_dict()
        except Exception as e:
            metrics["jobs"]["error"] = str(e)
    else:
        metrics["missing_reports"].append("Jobs Scheduled")

    return metrics


def _find_col(df, candidates: list[str]) -> str | None:
    """Case-insensitive column name search."""
    lower_cols = {c.lower(): c for c in df.columns}
    for name in candidates:
        if name.lower() in lower_cols:
            return lower_cols[name.lower()]
    # Partial match fallback
    for name in candidates:
        for col_lower, col in lower_cols.items():
            if name.lower() in col_lower:
                return col
    return None


# ── Email Sender ──────────────────────────────────────────────────────────────

def send_report(metrics: dict):
    """Render the HTML template and send via Gmail SMTP."""
    template_path = Path(__file__).parent / "email_template.html"
    html_body = Template(template_path.read_text()).render(**metrics)

    subject = f"Clockwork Moving — Weekly Report · {metrics['week_range']}"

    if DRY_RUN:
        preview_path = Path("report_preview.html")
        preview_path.write_text(html_body)
        print(f"\nDRY RUN — Email not sent. Preview saved to: {preview_path.resolve()}")
        return

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = GMAIL_SENDER
    msg["To"] = ", ".join(RECIPIENTS)
    msg.attach(MIMEText(html_body, "html"))

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(GMAIL_SENDER, GMAIL_APP_PASSWORD)
        server.sendmail(GMAIL_SENDER, RECIPIENTS, msg.as_string())

    print(f"\nReport sent to: {', '.join(RECIPIENTS)}")


# ── Cleanup ───────────────────────────────────────────────────────────────────

def cleanup(files: dict[str, Path]):
    for path in files.values():
        if path and path.exists():
            path.unlink()


# ── Entry Point ───────────────────────────────────────────────────────────────

async def main():
    print("=" * 50)
    print("  Clockwork Moving — Weekly Report")
    print("=" * 50)

    if DRY_RUN:
        print("  Mode: DRY RUN (no email will be sent)")
    if DEBUG:
        print("  Mode: DEBUG (screenshots will be saved)")

    try:
        files = await scrape_all_reports()
    except RuntimeError as e:
        print(f"\nFATAL: {e}")
        raise

    if not files:
        print("\nERROR: No reports downloaded. Check credentials and REPORT_URLS.")
        print("Run with DEBUG=true for troubleshooting screenshots.")
        return

    print(f"\nProcessing {len(files)} report(s)...")
    metrics = process_reports(files)

    if metrics["missing_reports"]:
        print(f"  Missing reports: {', '.join(metrics['missing_reports'])}")

    send_report(metrics)
    cleanup(files)

    print("\nDone.")


if __name__ == "__main__":
    asyncio.run(main())
