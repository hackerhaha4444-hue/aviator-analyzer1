# Aviator Analyzer V3

Mobile-friendly Streamlit dashboard for tracking historical crash-game multipliers and exploring descriptive statistics.

## Features
- Responsive dark purple dashboard
- Manual multiplier entry
- CSV import and backup export
- Timeline, recent rounds and multiplier bands
- Streak analysis
- Historical event-rate explorer with Wilson confidence interval
- Time-ordered holdout frequency-baseline check
- SQLite fallback and optional Supabase cloud storage

## Deploy/update on Streamlit Community Cloud
1. Replace your repository's `app.py` and `requirements.txt` with these versions.
2. Keep your repository branch as `main` and main file as `app.py`.
3. Streamlit Community Cloud should rebuild after the GitHub commit.

## Optional persistent cloud storage (Supabase)
Without Supabase credentials, the app uses local SQLite. On hosted ephemeral environments, local SQLite may not be durable across rebuilds/restarts.

1. Create a project at https://supabase.com/
2. Open SQL Editor and run `supabase_schema.sql`.
3. In Streamlit app settings -> Secrets, add:

```toml
SUPABASE_URL = "https://YOUR_PROJECT.supabase.co"
SUPABASE_KEY = "YOUR_SUPABASE_KEY"
```

Use the anon/public key only with appropriate Row Level Security. The included prototype policy is permissive and is suitable only for a private test app. Do not use it for a public multi-user service. For public use, add Supabase Auth, a user_id column, and user-scoped RLS policies. Never expose a service-role key in the app.

## Run locally

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

## CSV format

Required: `multiplier`
Optional: `recorded_at`, `source`

```csv
multiplier,recorded_at
1.24,2026-11-27T10:30:00Z
2.15,2026-11-27T10:31:00Z
1.00,2026-11-27T10:32:00Z
```

## Important
This is a historical analysis and record-keeping tool. It does not predict future crash multipliers or provide betting signals. Statistical intervals describe uncertainty in a recorded sample; they are not guarantees about future rounds.
