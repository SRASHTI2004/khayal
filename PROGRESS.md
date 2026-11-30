# Khayal Project Status

## 30 November 2026 final Edge acceptance repair

- The owner verified real Edge microphone recognition and audible speech, Hindi medicine setup and Taken, reminder interruption, missed-dose and weekly drafts, refill and resolved history, and low-confidence handling. They reproduced a clear Hindi stock question that went unrecognized, a time correction that cleared Vitamin C strength, the `विटामिन Si` name, a multi-clause Hindi Later reply that failed, a popup after demo completion, and awkward Hindi weekly narration.
- Stock questions now recognize Hindi, Roman Hindi and mixed wording. Setup corrections update only the requested field, and clear Vitamin C name variants normalize before review. Later replies stay bound to the exact dose and contradictory replies ask for clarification. Demo completion clears queued reminders and records the final poll baseline. Weekly speech describes taken, missed, skipped and upcoming doses in each supported language, separately from the family draft.
- PASS production build, 69 backend tests, 7 targeted Chromium Playwright tests, and isolated startup and voice requests with `GEMINI_API_KEY` unset. Playwright synthesized browser events. The dose-safety questions left records unchanged, and the browser regression checked one missed-dose draft, no reopened overlay, and a legitimate later reminder.
- Docker rebuild was blocked by access to the Docker engine pipe. The existing port 3000 service reported `ai_enabled: true`. The Git index lock could not be created. The owner’s final physical Edge retest is pending. Hinglish recognition depends on the browser.


## 30 November 2026 voice repair

- Normalized Devanagari, Roman Hindi and mixed transcripts before intent routing. The saved language is explicit and controls recognition and replies. Hinglish uses the browser Hindi recognition locale and best-effort mixed transcripts.
- Retained partial medication drafts through clarification and correction. Explicit confirmation records a receipt in SQLite so repeat callbacks save once. Unknown or ambiguous doses require a specific reminder or selection. Reminder speech, capture and the accelerated demo share cancellation and bounded waits.
- PASS `npm --prefix frontend run build`, all 49 backend tests, 26 focused tests after the matching guard, and all 10 Playwright Chrome cases. Browser speech events were simulated. The background scheduler was tested with controlled time, and the browser verified one actual accelerated draft without sending it.
- PASS isolated FastAPI startup and a next-dose query with `GEMINI_API_KEY` unset and no `.env`. Compose configuration passed. Docker API access was denied for the requested rebuild. Port 3000 reports the existing service with `ai_enabled: true`.
- The Git index is read-only in this session. Local commit and owner microphone acceptance remain pending.


## 30 November 2026 release review

- The five screens share the ivory, forest and sage design system. Home uses browser recognition and synthesis events for the voice orb. Schedule supports manual editing, Today groups doses chronologically, Family labels drafts, and Summary charts stored adherence.
- The deterministic parser handles next-dose and stock questions, recognized Devanagari schedule phrases, and double-dose questions. Setup approval stays explicit. Uncertain speech, an exact strength mismatch and a reminder reply cannot approve the wrong medication record.
- PASS `npm --prefix frontend run build` (TypeScript and Vite) and `python -m pytest -q --tb=short backend/tests` (28 passed, one upstream Starlette warning).
- PASS Chrome/Playwright checked all five screens at 320, 390, 768 and 1440 pixels, including automated WCAG A/AA checks. The final targeted rerun passed both the mobile dose workflow and the simulated reminder reply with an unsaved setup draft. Startup on the isolated FastAPI server returned `ai_enabled: false`.
- PASS `docker compose config --quiet`. NOT RUN a fresh Compose startup because the Docker engine named pipe was unavailable.
- Ten reviewed screenshots are in the ignored `screenshots/release-2026-11-30/` directory. Physical microphone recognition, audible synthesis and the owner’s submission steps remain pending.


## Implemented

- FastAPI + SQLAlchemy data model and SQLite persistence for profile, medicines, dose events, contacts, family outbox, and audit log.
- Deterministic Hindi/Hinglish/English rule parsing and saved-list-only medicine matching, with optional Gemini parsing that cannot invent missing regimen details.
- Explicit setup review and Haan/Yes confirmation; missing strength, dose, exact time, or food instructions stop setup without saving. Manual medicine entry requires all regimen fields, valid exact times, and stock.
- Dose schedule creation, background reminder processing every 15 seconds, louder repeat, up to three 15-minute repeats, delayed family outbox alert, stock decrement/refill alerts, weekly summary, and audit records.
- India Standard Time schedule timestamps, React screens and action wiring, speech APIs, camera/photo UI, and demo data/clock.
- Docker Compose uses a named volume at `/data`. The free Render Blueprint uses ephemeral SQLite and checks `/api/health`.

## Redesign and regression coverage

- Refill alerts use a unique medicine ID in SQLite. Existing outbox messages are preserved. Loading Kamla's demo creates the Metformin reminder for Rahul.
- The weekly report and its seven daily markers use on-time confirmations and elapsed doses. Upcoming doses have their own count. The live header uses India time even when the browser runs in another time zone.
- Five bilingual screens share bundled fonts, large touch controls, focus rings and reduced-motion support. Home supports interim transcripts, microphone metering and a typed fallback.
- The browser suite covers five screens at 390px and 1440px, axe accessibility checks, mobile font and target sizes, strip upload, stock and contact changes, reminder actions, a failed request and simulated speech recognition.
- Physical microphone, audible speech output, physical camera capture and Render deployment require separate verification. The Family Outbox provides links that the user can open manually.

## Verification completed on 28 November 2026

A fresh local clone with an empty Gemini key and no `.env`, prebuilt frontend or installed node modules started on port 3000 with `docker compose up --build -d` and a new SQLite volume. The health endpoint returned `ok` and `ai_enabled: false`. Loading the demo produced one refill reminder for Metformin, 5 of 5 elapsed doses on time and 4 pending doses.

All 25 backend tests passed inside the final image. All five Playwright tests passed against the running Compose service in Chrome. Each of the five screens passed the automated WCAG A/AA checks at both 390px and 1440px. The mobile checks found no visible text smaller than 24px, undersized tap targets or horizontal page overflow. No external page asset requests were observed. Speech recognition events were simulated and the strip image was supplied as a file.

## Hackathon submission checks

- Primary orange buttons and the microphone now use `#C2410C` with white text. The contrast ratio is **5.18:1**, above the WCAG AA minimum of 4.5:1 for normal text.
- All five screens passed Chrome checks at 320px, 390px and 1440px. Checks covered bilingual navigation names, active tabs, 56px targets, text overflow and automated WCAG A/AA findings. Visible text in the tested mobile states measured at least 24px. At 365px and below, the navigation uses two rows to keep Hindi and English labels inside their buttons.
- The frontend production build passed. All 6 Playwright tests passed, including dose actions, reminders, stock, contacts, strip upload, retry, offline commands, simulated speech recognition and the India clock. All 25 backend tests passed with one upstream Starlette deprecation warning.
- `ui-redesign` was already included in `main` at `61dfbfc`. Physical microphone recognition, audible playback, physical camera capture and Render deployment were outside this verification run.

## Round 2 release verification on 28 November 2026

The release application at `ed16d7d` keeps the existing UI and tightens the voice workflow. The parser rejects invalid or ambiguous setup times, preserves explicit dayparts, and requires an unambiguous approval. An unknown medicine name or negated response leaves the active dose unchanged. Spoken dose actions target due or snoozed doses. The strip photo is presented as an attachment, and the Family Outbox describes stored drafts.

| Result | Command and evidence |
| --- | --- |
| PASS | `python -m pytest -q backend/tests` ran 27 tests. One upstream Starlette deprecation warning. |
| PASS | `git push origin main` and anonymous HTTPS clone verified the public `ed16d7d` checkout. A history scan using `git grep -l -I -E` over all reachable revisions found no matches for common private-key, API-token, JWT, or embedded URL credential formats. The sensitive-filename history check found only the empty-key `.env.example`. |
| PASS | `docker compose config --quiet` and `docker compose up --build -d` in a separate public clone with no `.env`, Gemini key, frontend build or node modules in the checkout. Docker reused cached dependency layers and rebuilt the frontend. Port 3000 returned the Khayal HTML and built JavaScript. `GET /api/health` returned `{"status":"ok","ai_enabled":false}`. |
| PASS | HTTP smoke checks against the running release verified draft readback, cancellation, explicit Hindi confirmation, missed-dose and refill drafts, advice refusal and its optional family draft. Invalid time, low confidence, mixed replies, negation and an unknown medicine left records unchanged. Demo Clock exercised the louder repeat, three further reminders, escalation, duplicate-alert protection and return to live time. |
| PASS | `docker compose restart` preserved the missed-dose and medical-question drafts in the local SQLite volume. |
| PASS | `npm --prefix frontend test` with `KHAYAL_TEST_COMPOSE=1` and `KHAYAL_BROWSER_CHANNEL=chrome` passed the TypeScript/Vite build and all six Playwright cases against port 3000. Speech events were simulated and the strip image was supplied as a file. |
| PASS | A separate Chrome run used simulated speech to confirm and save Dolo, then exercised the actual timed demo controls. The browser reached the Telma draft in Family Outbox in 40.5 seconds. |
| PASS | Local YAML assertions verified one Free Docker web service, `/api/health`, port 3000, temporary SQLite and no attached disk. |
| NOT RUN | Physical microphone, audible playback, physical camera, WhatsApp delivery and live Render deployment. Free Render loses its SQLite records on spin-down, restart or redeploy. The Compose volume retained data in the local restart test. |

Confirm the controlling deadline and round rules on the organizer dashboard, rehearse on the recording device, and record and check the video before submitting. See [HACKATHON.md](HACKATHON.md) for the timed demo and checklist.

## Verification commands

```bash
python -m pytest -q backend/tests
npm --prefix frontend test
docker compose up --build
```
