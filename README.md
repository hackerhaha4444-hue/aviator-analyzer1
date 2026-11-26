# Aviator Analyzer V4 - Private cloud edition

## What changed
- Supabase email/password sign-up and sign-in
- Per-user row ownership and Row Level Security
- Cloud-persisted rounds
- Mobile-friendly dark purple dashboard
- Manual entry, CSV import/export, charts and statistical summaries

## Update GitHub
Replace `app.py` and `requirements.txt` with these files. Add `supabase_user_policies.sql` to the repository.

## Supabase setup
1. In Supabase SQL Editor, run `supabase_user_policies.sql`.
2. Confirm the `rounds` table has a `user_id` UUID column and the three policies.
3. In Streamlit Community Cloud -> app -> Settings -> Secrets, add:
```toml
SUPABASE_URL = "https://YOUR_PROJECT.supabase.co"
SUPABASE_KEY = "sb_publishable_YOUR_KEY"
```
Never use a secret/service-role key in Streamlit secrets for this app.

## Supabase Auth
In Supabase -> Authentication -> Providers, enable Email.
For testing, email confirmation can remain enabled; users must confirm their email before signing in. Configure SMTP before public launch if needed.

## Important
Existing rows created before the user_id migration will have a null owner and won't be visible to signed-in users. New rounds are saved with the current authenticated user's ID.
