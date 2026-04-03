# BabyBuddy Migration Project

## Overview
Import baby tracking data from Baby Tracker app backups into BabyBuddy.
User sends a `.abt` or `.zip` backup file via Telegram, Claude parses and imports it.

## When You Receive a Backup File via Telegram

1. Save the file to `/tmp/babybuddy-import/`
2. Run the pipeline:
   ```bash
   cd /path/to/migration_project
   uv run python -m src --file /tmp/babybuddy-import/<filename>
   ```
3. Report the results back to the user (record counts per type, any errors)
4. Clean up: `rm /tmp/babybuddy-import/<filename>`

For a dry run (parse only, no changes to BabyBuddy):
```bash
uv run python -m src --file /tmp/babybuddy-import/<filename> --dry-run
```

## Import Strategy
- **Full replace**: deletes ALL existing records in BabyBuddy for the child, then imports everything from the backup
- This guarantees no duplicates and always reflects the latest app data
- Every import is a clean slate

## Stack
- Python 3.11+, managed with `uv`
- `httpx` for BabyBuddy API calls, `python-dotenv` for config
- No external services needed (no rclone, no cron)

## Config
All via environment variables (see `.env.example`):
- `BABYBUDDY_URL` — BabyBuddy instance URL
- `BABYBUDDY_API_KEY` — API token from BabyBuddy User Settings
- `CHILD_ID` — numeric child ID in BabyBuddy
- `TIMEZONE` — defaults to Europe/Tallinn
