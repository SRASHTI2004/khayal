# Khayal Project Status

## Implemented

- FastAPI + SQLAlchemy data model and SQLite persistence for profile, medicines, dose events, contacts, family outbox, and audit log.
- Deterministic Hindi/Hinglish/English rule parsing and saved-list-only medicine matching, with optional Gemini parsing that cannot invent missing regimen details.
- Explicit setup review and Haan/Yes confirmation; missing strength, dose, exact time, or food instructions stop setup without saving. Manual medicine entry requires all regimen fields, valid exact times, and stock.
- Dose schedule creation, background reminder processing every 15 seconds, louder repeat, up to three 15-minute repeats, delayed family outbox alert, stock decrement/refill alerts, weekly summary, and audit records.
- India Standard Time schedule timestamps, React screens and action wiring, speech APIs, camera/photo UI, and demo data/clock.
- Docker Compose and Render Blueprint configuration with `/api/health` and persistent `/data` storage.

## Redesign and regression coverage

- Refill alerts use a unique medicine ID in SQLite. Existing outbox messages are preserved. Loading Kamla's demo creates the Metformin reminder for Rahul.
- The weekly report and its seven daily markers use on-time confirmations and elapsed doses. Upcoming doses have their own count. The live header uses India time even when the browser runs in another time zone.
- Five bilingual screens share bundled fonts, large touch controls, focus rings and reduced-motion support. Home supports interim transcripts, microphone metering and a typed fallback.
- The browser suite covers five screens at 390px and 1440px, axe accessibility checks, mobile font and target sizes, strip upload, stock and contact changes, reminder actions, a failed request and simulated speech recognition.
- Physical microphone, audible speech output, physical camera capture and Render deployment require separate verification. The Family Outbox provides links that the user can open manually.

## Verification completed on 28 November 2026

A fresh local clone with an empty Gemini key and no `.env`, prebuilt frontend or installed node modules started on port 3000 with `docker compose up --build -d` and a new SQLite volume. The health endpoint returned `ok` and `ai_enabled: false`. Loading the demo produced one refill reminder for Metformin, 5 of 5 elapsed doses on time and 4 pending doses.

All 25 backend tests passed inside the final image. All five Playwright tests passed against the running Compose service in Chrome. Each of the five screens passed the automated WCAG A/AA checks at both 390px and 1440px. The mobile checks found no visible text smaller than 24px, undersized tap targets or horizontal page overflow. No external page asset requests were observed. Speech recognition events were simulated and the strip image was supplied as a file.

## Verification commands

```bash
python -m pytest -q backend/tests
npm --prefix frontend test
docker compose up --build
```
