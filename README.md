# Aviator Analyzer

A complete local-first web app for recording and exploring historical multiplier results.

## Features
- Persistent local SQLite database (`aviator_analyzer.db`)
- Manual multiplier entry
- CSV import and CSV export
- Undo latest entry and delete-all confirmation
- Filter by multiplier range and data source
- Timeline chart, recent results and frequency bands
- Distribution percentiles and histogram
- Streak summaries
- Time-ordered holdout test for a constant-rate statistical baseline
- No betting-account integration, scraping, or guaranteed prediction claims

## Requirements
- Python 3.10 or newer

## Run on Windows
1. Extract the ZIP.
2. Open Command Prompt or PowerShell in the extracted folder.
3. Run:

```powershell
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

## Run on macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

The app opens at `http://localhost:8501`.

## CSV format

Required column: `multiplier`

Optional columns: `recorded_at`, `source`

Example:

```csv
multiplier,recorded_at
1.24,2026-11-27 10:30:00
2.15,2026-11-27 10:31:00
1.00,2026-11-27 10:32:00
```

## Data and privacy
Records are stored in `aviator_analyzer.db` in the folder where Streamlit is launched. The app does not transmit your results to a server. Back up your data using the CSV export.

## Deploying online
This MVP is local-first. For public hosting, add authentication, managed database storage, HTTPS, secrets management and access controls before entering personal data.

## Important limitation
Past multipliers, streaks and fitted models do not establish the next result. A model should only be considered useful if it repeatedly beats appropriate baselines on untouched, time-ordered data. Even then, it cannot guarantee an individual crash multiplier.
