# LinkedIn Auto Apply (Human-in-the-loop)

WARNING: Use responsibly. This project automates a real LinkedIn session. Respect LinkedIn's Terms of Service and safeguard any personal data stored in configs or logs.

## Features
- Playwright-driven LinkedIn Jobs automation in a visible Chromium browser.
- Storage-state reuse plus configurable login/2FA handling via `.env` and `config.yaml`.
- YAML + Pydantic config for search filters, rate limits, dedupe, and logging behavior.
- Human-in-the-loop Easy Apply flow that pauses before every modal step and resume check, but remembers confirmed answers and auto-fills them on future runs.
- CSV + JSON job records, SQLite dedupe, optional HTML snapshots, screenshots on error.
- Timestamped run logs under `records/logs/` describing every major action.

## Setup
1. Create and activate a virtual environment:
   ```bash
   python -m venv .venv
   # Windows PowerShell
   .\.venv\Scripts\Activate.ps1
   # macOS/Linux
   source .venv/bin/activate
   ```
2. Install dependencies (`uv pip install -r requirements.txt` or `pip install -r requirements.txt`).
3. Install Playwright browsers: `playwright install`.
4. Copy `.env.example` to `.env` and set `LINKEDIN_USERNAME`, `LINKEDIN_PASSWORD`, and any Playwright overrides. Edit `config.yaml`'s `search.keywords` for the Boolean role query.
5. Edit `config.yaml` to match your keywords, locations, rate limits, etc.

## Running
```bash
python -m src.main
```
- The script loads `.env`, parses `config.yaml`, launches a visible browser, and logs to `records/logs/run_*.log`.
- First run logs in with your credentials and saves `state/storage_state.json` (delete it to force re-login).
- Each Easy Apply step pauses in the terminal so you can finish entries before pressing ENTER.
- Resume detection pauses if uncertain so you can confirm attachments manually.

## Logs & Records
- CSV ledger: `records/applications.csv`
- JSON snapshots: `records/json/*.json`
- Run logs: `records/logs/run_*.log`
- Debug/screenshot artifacts: `records/debug_screens/`
- SQLite dedupe DB: `state/applications.db`

## Safety Notes
- Keep `apply.human_in_loop` enabled to avoid unintended submissions.
- Tune `rate_limits` and `daily_application_cap` to mimic human behavior.
- Watch the console/run log: on errors the script pauses and lets you fix issues before continuing.
- Consider testing with a non-primary LinkedIn account.
