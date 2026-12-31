# Merrito Lead Status Automation

Streamlit application to process a Merrito Excel/CSV export and update **only the `lead_status` column** in a Google Spreadsheet, searching across all worksheet tabs.

## Important matching and safety rules

- Merrito upload columns expected:
  - `Registered Name`
  - `Registered Email`
  - `Registered Mobile`
  - `Lead Stage`
- Google Sheet columns expected (case/spacing-insensitive header detection):
  - `Full name`
  - `Email`
  - `phone_number`
  - `lead_status`
- Every worksheet tab is searched. Tabs without all four matching columns are skipped.
- Name comparison is case-insensitive and ignores repeated/leading/trailing spaces.
- Email is compared case-insensitively.
- Phone comparison removes punctuation and country prefix by comparing the last 10 digits.
- A match requires exact normalized name AND at least one matching identifier (email or phone).
- If email/phone hits a row but the name differs, it is reported for manual review.
- If multiple verified rows are found, no update is made.
- If no match is found, the lead is reported as not found. **No new rows are inserted.**
- The only Google Sheets write is `update_cell(row, lead_status_column, new_status)`. No other cell is edited.

> Note: The sheet's `lead_status` header must exist in each tab that should be updated. Make a backup before the first live run.

## 1. Create Google Cloud service account

1. Open https://console.cloud.google.com/
2. Create a project (or select an existing one).
3. Go to **APIs & Services → Library** and enable:
   - Google Sheets API
   - Google Drive API
4. Go to **IAM & Admin → Service Accounts → Create Service Account**.
5. Give it a name such as `merrito-sheet-agent`.
6. Open the created service account → **Keys → Add Key → Create new key → JSON**.
7. Download the JSON key.
8. Rename it to `service_account.json` and place it in this project root (same folder as `app.py`).

## 2. Give the agent write access to the Google Sheet

1. Open the downloaded `service_account.json`.
2. Copy the `client_email` value. It looks like `something@project-id.iam.gserviceaccount.com`.
3. Open your Google Spreadsheet.
4. Click **Share**.
5. Paste that service-account email.
6. Give it **Editor** access and click Send/Share.

This is the permission that allows the app to read tabs and update cells. Do not make the sheet public.

## 3. Configure the project

1. Create a copy of `.env.example` and rename it to `.env`.
2. Put your Google Spreadsheet ID in `GOOGLE_SHEET_ID`.
   - Example URL: `https://docs.google.com/spreadsheets/d/SPREADSHEET_ID/edit`
   - Copy only the ID between `/d/` and `/edit`.
3. Keep `GOOGLE_SERVICE_ACCOUNT_FILE=service_account.json`.

## 4. Install and run

Open a terminal in the project folder:

### Windows

```bash
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
streamlit run app.py
```

Your browser should open the Streamlit dashboard.

## 5. First test

- Use a copy of your spreadsheet first.
- Upload a small CSV/Excel containing 2–3 test leads.
- Click **Test Google Sheets connection**.
- Process the file.
- Check that only the `lead_status` cells changed.
- Review the Not Found and Needs Manual Review sections.

## Troubleshooting

- `SpreadsheetNotFound`: wrong spreadsheet ID, or service account has not been shared as Editor.
- `API has not been used/enabled`: enable Google Sheets API and Google Drive API in the Cloud project.
- `service_account.json not found`: put the JSON file beside `app.py` or update `.env`.
- Missing upload columns: the upload headers must match the expected names exactly. If Merrito's export uses different spelling, update the constants in `src/processor.py`.
- A worksheet tab is skipped: it must contain Full name, Email, phone_number and lead_status headers. The code intentionally skips tabs that cannot be safely matched and updated.

## Security

Never upload `service_account.json` or `.env` to GitHub or share them publicly. The service account key grants access to any spreadsheet shared with that service account.
