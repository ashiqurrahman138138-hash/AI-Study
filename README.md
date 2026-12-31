# HeyPoro — AI Study Assistant

A full-stack study assistant with a responsive frontend, FastAPI backend, SQLite accounts and conversation history, and Google Gemini API integration.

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
      .\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8001 --http h11
   ```
6. Open http://127.0.0.1:8001 in your browser.

## Run on macOS/Linux
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Add your key to .env
uvicorn main:app --reload --port 8001
```

## Included
- AI tutor chat powered by Gemini; API key stays on the server.
- Profile editor (name, email, education level, preferred language).
- Dashboard stats and recent activity.
- Saved conversation history, reopen and delete.
- English/Bangla response-language selection.
- Sign up, sign in, and sign out with separate account profiles and conversation histories.
- Local password reset can be enabled with `ALLOW_LOCAL_PASSWORD_RESET=true` in `.env`. Keep it disabled for any deployed or proxied app.
- Photo questions from JPG, PNG, WebP, and GIF images up to 8 MB.
- Voice input in browsers that support the Web Speech recognition API.
- Responsive layout for desktop, tablet and mobile.

## Important limitations before public launch
This is a runnable MVP, not a production-ready service. Email recovery is disabled by default; the local reset option does not verify email ownership and must stay disabled behind proxies or in public deployments. Before public launch add login rate limiting, email verification and verified email-based recovery, request quotas, backups, privacy/terms pages, and abuse monitoring. Set `COOKIE_SECURE=true` when serving over HTTPS. Keep `.env` secret and never put the Gemini key in frontend JavaScript. Voice recognition support depends on the browser; some browsers send speech audio to an online recognition service.
