# HeyPoro — AI Study Assistant

A starter full-stack study assistant with a responsive frontend, FastAPI backend, SQLite conversation history/profile, and Google Gemini API integration.

## Requirements
- Python 3.10+
- A Gemini API key from https://aistudio.google.com/app/apikey

## Run on Windows
1. Extract the ZIP and open a terminal in the `heyporo` folder.
2. Create and activate a virtual environment:
   ```powershell
   py -m venv .venv
   .venv\Scripts\activate
   ```
3. Install dependencies:
   ```powershell
   pip install -r requirements.txt
   ```
4. Copy `.env.example` to `.env`, open `.env`, and paste your API key after `GEMINI_API_KEY=`.
5. Start the server:
   ```powershell
   uvicorn main:app --reload
   ```
6. Open http://127.0.0.1:8000 in your browser.

## Run on macOS/Linux
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Add your key to .env
uvicorn main:app --reload
```

## Included
- AI tutor chat powered by Gemini; API key stays on the server.
- Profile editor (name, email, education level, preferred language).
- Dashboard stats and recent activity.
- Saved conversation history, reopen and delete.
- English/Bangla response-language selection.
- Responsive layout for desktop, tablet and mobile.

## Important limitations before public launch
This is a runnable MVP, not a production-ready multi-user service. It has no login/authentication, so do not deploy it publicly with private student data. Before public launch add user accounts, per-user database ownership, CSRF/rate limiting, request quotas, secure hosting, backups, privacy/terms pages, and abuse monitoring. Keep `.env` secret and never put the Gemini key in frontend JavaScript.
