# Khayal | India Runs on Voice, Round 2

Khayal helps older adults in India manage a medicine schedule by voice. Its core flow takes a Hindi, Hinglish or Indian English instruction, reads the regimen back for approval, and turns it into a reminder. A missed confirmation creates an item in a family outbox.

## Requirements and dates

- Deliver one exceptional voice-first workflow for India as a working prototype.
- Use a [public GitHub repository](https://github.com/SRASHTI2004/khayal). A fresh checkout must start with `docker compose up --build` on port 3000 without a `.env` file, secrets or API keys.
- Submit once, with a demo video of at most three minutes. The supplied deadline is **30 November 2026, 11:59 PM IST**. The internal target is **29 November 2026, 4:00 PM IST**.
- The organizer describes building by voice with Wispr Flow, allows any editor or AI tool, and permits solo entrants or teams of up to three. Public copies show both 29 and 30 November for the Round 2 hand-in. The authenticated dashboard is the place to verify the controlling timestamp, prompt, judging criteria, and rules on previous work or code reuse. The public FAQ does not publish rubric weights. [Organizer page](https://hackos.scaler.com/wispr/) · [Organizer page showing 30 November](https://hackos.scaler.com/wispr/?trk=public_profile__reactions-text)

## Judge assessment

| Area | Evidence and remaining weakness |
| --- | --- |
| Innovation | Voice leads from regimen review to an auditable reminder outcome. The differentiator over a phone alarm is that it distinguishes a recorded dose from an unconfirmed one and gives family a next step. |
| Usability and India fit | India time, Hindi and Indian English recognition settings, Hinglish commands, and large bilingual controls support the target audience. Mixed-language medicine names and full Devanagari setup remain unreliable with the deterministic parser. Real-device speech and target-user usability still need validation. |
| Safety | Explicit readback approval, saved-medicine matching, and refusal of supported medical-advice questions are demonstrable. The strip photo is an optional reference. The parser uses a limited set of commands and medical-advice patterns, and voice setup starts with a 15-tablet stock estimate until corrected. |
| Reliability and usefulness | The server schedules reminders and writes escalation to SQLite. Browser audio requires an open app, speech recognition depends on the browser, and the outbox requires manual sharing. The shared prototype has no authentication. Use sample data on public hosting. |

## Three-minute demo

| Time | What to show |
| --- | --- |
| 0:00–0:20 | Introduce Kamla, 72, and the problem her family faces when a phone alarm rings without a recorded response. Open the running app on port 3000. |
| 0:20–1:10 | Load demo data and say “Dolo 650, one tablet raat 9 baje, khane ke baad, roz.” Show the readback and say “Haan.” Show the saved regimen. Use a pretested browser and disclose any typed fallback. |
| 1:10–2:10 | Start the one-minute reminder cycle, which reloads the sample profile. Let Telma go unanswered, show the simulated clock and reminder repeats, then show the missed-dose item in the Family Outbox. Leave the WhatsApp link unopened. |
| 2:10–2:45 | Ask “Should I stop Ecosprin?” Show the refusal and the option to save a draft for family. Close with the public repository and no-key Compose command. |

## Submission checklist

- [ ] Confirm the Round 2 dashboard deadline, problem fit, eligibility, reuse rules and Wispr Flow evidence requirements.
- [ ] Check the public `main` link and review release verification in [PROGRESS.md](PROGRESS.md).
- [ ] Rehearse live microphone recognition and audible readback on the recording device. Test the camera if it appears in the demo.
- [ ] Record and time the video, check viewer access, and verify all links and required fields before the single authorized submission.
