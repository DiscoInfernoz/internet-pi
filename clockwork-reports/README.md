# Clockwork Moving — Weekly Report Automation

Automatically logs into Smart Moving every Friday afternoon, downloads your four key reports, combines them into a single formatted email, and sends it to you and your partners.

**No manual work. No copy-pasting. Just an email in your inbox every Friday.**

---

## How It Works

1. GitHub Actions wakes up every Friday at 4 PM Eastern
2. Logs into Smart Moving with your credentials
3. Downloads Leads, Close Rate, Revenue, and Jobs Scheduled reports
4. Calculates key metrics (close %, revenue vs target, lead sources, etc.)
5. Emails a clean HTML report to everyone on your list

---

## Setup (one-time, ~30 minutes)

### Step 1 — Create a new GitHub repository

Create a new **private** repository on GitHub (e.g. `clockwork-reports`).
Copy all files from this folder into the root of that new repo.

> The `.github/workflows/` folder must be at the **root** of the repo for GitHub Actions to find it.

### Step 2 — Find your Smart Moving report URLs

1. Log into [app.smartmoving.com](https://app.smartmoving.com) manually
2. Navigate to each of these 4 reports in the Reports section
3. Copy the URL from your browser address bar
4. Paste the URLs into `report.py` in the `REPORT_URLS` dictionary (around line 50)

### Step 3 — Set up Gmail App Password

Gmail requires an **App Password** (not your regular password) for SMTP sending:

1. Go to [myaccount.google.com](https://myaccount.google.com) → Security
2. Enable 2-Step Verification if not already on
3. Go to Security → App passwords
4. Create a new app password named "Clockwork Reports"
5. Copy the 16-character password (you'll use it in Step 4)

### Step 4 — Add GitHub Secrets

In your new GitHub repo: **Settings → Secrets and variables → Actions → New repository secret**

Add each of these:

| Secret Name | Value |
|---|---|
| `SMARTMOVING_USERNAME` | Your Smart Moving login email |
| `SMARTMOVING_PASSWORD` | Your Smart Moving password |
| `GMAIL_SENDER` | The Gmail address sending the report |
| `GMAIL_APP_PASSWORD` | The 16-character App Password from Step 3 |
| `REPORT_RECIPIENTS` | Comma-separated list of recipient emails |
| `WEEKLY_REVENUE_TARGET` | Your weekly revenue goal (e.g. `50000`) |

### Step 5 — Test it manually

1. Go to your repo → **Actions** tab
2. Click **"Clockwork Moving — Weekly Report"**
3. Click **"Run workflow"** → **"Run workflow"**
4. Watch the logs — you should receive the email within 2–3 minutes

---

## Troubleshooting

**Login fails / can't find the page elements?**

Run locally with debug mode to save screenshots of what the browser sees:

```bash
pip install -r requirements.txt
playwright install chromium --with-deps

cp .env.example .env
# fill in your credentials in .env

DEBUG=true DRY_RUN=true python report.py
```

This saves `debug_login_before.png`, `debug_login_after.png`, etc. so you can see exactly what the browser is seeing and update the CSS selectors in `report.py` if needed.

**Metrics show "N/A"?**

The script auto-detects column names in Smart Moving's Excel exports, but Smart Moving may use different names than expected. To see the actual column names:

```python
import pandas as pd
df = pd.read_excel("downloads/your_report.xlsx")
print(df.columns.tolist())
```

Then update the candidate column names in the `_find_col()` calls inside `process_reports()`.

**Report URLs don't work?**

Smart Moving may use URL parameters to specify report type and date range. If navigating directly to the URL doesn't load the right report, you may need to record the exact navigation steps and update `download_report()` in `report.py`.

---

## Local Development

```bash
# Install dependencies
pip install -r requirements.txt
playwright install chromium --with-deps

# Copy and fill in credentials
cp .env.example .env

# Test without sending email (saves report_preview.html instead)
DRY_RUN=true python report.py

# Open the preview
open report_preview.html   # macOS
xdg-open report_preview.html  # Linux
```

---

## Schedule

Runs every **Friday at 4:00 PM Eastern Time** via GitHub Actions (free tier).

To change the schedule, edit the `cron` line in `.github/workflows/weekly_report.yml`:
- `0 21 * * 5` = Friday 9pm UTC = 4pm Eastern / 1pm Pacific
- Use [crontab.guru](https://crontab.guru) to build a different schedule

You can also trigger it manually anytime from the GitHub Actions tab.
