# ख़याल • Khayal — Voice-First Medicine Companion

Built for the **India Runs on Voice** hackathon, **Khayal** helps older adults in India (60–80) manage daily medicines by voice in Hindi, Indian English, and Hinglish, while keeping adult children informed with an audit log and simulated WhatsApp outbox.

## Key Features
- **Voice-First + Bilingual UI**: Very large text, high contrast, every button labelled in Hindi and English, Web Speech API (`hi-IN` / `en-IN`) + gentle Web Audio chime + Read-Screen-Aloud speaker button.
- **Deterministic Core (Plain Code)**:
  - **Setup & Confirmation**: Parses medicine name, strength, dose, time, food instruction; speaks it back; requests strip photo for spelling confirmation; never saves without a clear `"Haan"` / `"Yes"`.
  - **Dose Reminders & Escalation**: Gentle chime + spoken greeting -> if no answer, repeats once louder -> `"Baad mein"` snoozes 15 min up to 3 times -> if unconfirmed 60 min after 3rd reminder, creates `"Papa did not confirm ... today, please call once."` in the Family Outbox.
  - **Refill & Stock Tracking**: Calculates remaining days (`stock / daily_doses`); alerts user and Family Outbox when `< 5` days.
  - **Safety Guardrails**: Noise/low-confidence never guesses (shows Hindi retry + `Le li` / `Baad mein` buttons); matches names **only** against user's saved list; asks for clarification on similar names (`Telma` vs `Telsar`); refuses medical advice and offers to message the son.
- **No Gemini Key Required**: The deterministic rule-based parser works without `.env` or secrets. An optional `GEMINI_API_KEY` can help interpret messy sentences; it cannot fill missing medicine regimen details.
- **Demo Mode**: One-click **Try with Demo Data** (Kamla, 72, 4 medicines + son Rahul) and **Demo Clock** (runs the full reminder -> louder repeat -> 3 repeats -> family alert cycle in under 1 minute).

Medicine setup never fills in missing strength, dose, exact time, or food instructions. Say all details, review the spoken summary, then confirm with Haan/Yes. Manual entry also requires these details and an explicit stock count. Alerts are written to the in-app Family Outbox and create `wa.me` links; Khayal never sends WhatsApp messages.

While the service is running, the server checks reminders every 15 seconds, including while no one has the UI open. If a dose remains unconfirmed, the missed-dose alert is persisted to the Family Outbox. Spoken reminders and chimes play in the browser while the app is open; this web app does not register browser push notifications. Schedule and audit timestamps use India Standard Time.

## Quick Start

### Option 1: Docker Compose (Single Container on Port 3000)
```bash
docker compose up --build
```
Open `http://localhost:3000`. No `.env` file or API key is required.

### Option 2: Local Run (FastAPI + Built Frontend on Port 3000)
```bash
npm --prefix frontend ci
npm --prefix frontend run build
python -m pip install -r backend/requirements.txt
python -m uvicorn backend.app.main:app --host 0.0.0.0 --port 3000
```
Open `http://localhost:3000`. The local SQLite database defaults to `khayal.db` in the project root; it is ignored by Git. Set `KHAYAL_DB_PATH` to change it.

### Using the redesigned screens

Home displays India Standard Time. Open **डेमो • Demo** for Kamla's demo data, the clock controls, the one-minute reminder cycle, and Test Noise. Loading the demo replaces the current records. Returning to Live time resumes the real India clock.

Today groups doses by morning, afternoon and night. Schedule shows stock in days. The Family Outbox creates one refill reminder per medicine when stock falls below five days, including when demo data loads. Weekly Summary divides on-time doses by elapsed doses, using the existing 45-minute confirmation window. Future and pending doses are excluded. Each daily marker shows on-time doses over elapsed doses for that day.

The production bundle includes Nunito, Noto Sans Devanagari and the icons. The offline parser accepts typed commands whenever browser speech recognition is unavailable.

### Run frontend browser tests

Install the backend requirements and frontend dependencies from the local-run steps above. The browser suite starts FastAPI with a temporary database on port 3039.

```bash
cd frontend
npx playwright install chromium
npm test
```

Set `KHAYAL_BROWSER_CHANNEL=chrome` to use an installed Google Chrome. The browser suite loads demo data and writes its screen captures to `frontend/test-results`.

### Run Backend Tests
```bash
python -m pytest -v backend/tests
```

## Render Deployment

The root `render.yaml` defines a Docker web service on Render's Free plan, with health check at `/api/health`, `PORT=3000`, and SQLite at `/tmp/khayal/khayal.db`. No persistent disk or secret key is required. Free web services have an ephemeral filesystem: medicine, schedule, and outbox data resets after a restart, spin-down, or redeploy. The **Try with Demo Data** button reloads the Kamla sample profile and medicines whenever you want to restore the demo. Render Free services can spin down after 15 idle minutes, and the reminder worker runs only while the service is up. Use this setup for demos and testing, not durable medication records. [Render free service limitations](https://render.com/docs/free).

Set `GEMINI_API_KEY` in Render's environment settings only if optional Gemini parsing is wanted; the app starts without it using the rule-based parser. Do not upload or commit `.env`; `.env.example` contains no secret. After deployment, verify `/api/health` and the home page. No external WhatsApp provider is configured or contacted.

## Verification Notes

Backend tests: `python -m pytest -v backend/tests`. Frontend production bundle: `npm --prefix frontend run build`. Docker/Compose verification must be run in an environment with Docker installed (`docker compose up --build`); visual mobile/desktop browser checks require an available browser. Never treat these checks as passed unless their commands or UI flows have actually run.
