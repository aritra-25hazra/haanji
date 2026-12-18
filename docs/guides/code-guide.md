# HaanJi code guide: what is where

<p class="byline">Aritra Hazra · Prabhav Upadhyay · Anuj Uniyal · version 1.3 · 19 December 2026</p>

This guide is for anyone who has to explain or change the code. Start from section 1 and follow one call
through the files. After that, every other part makes sense.

## 1. The repository at a glance

| Folder | What it holds |
|---|---|
| `engine/` | The Python engine: the receptionist itself, its HTTP server, its tests. |
| `engine/haanji/` | The engine's source code (about 70 modules). |
| `engine/haanji/web/` | The pages the engine serves itself: `/talk`, `/whatsapp`, `/verify`, `/queue`, `/transparency`, `/my-data`. |
| `engine/tests/` | 68 test files (more than 800 tests). |
| `console/` | The owner's console: React + TypeScript + Vite, deployed on Vercel. |
| `packs/` | Ten research packs (YAML), one per kind of business. The report's numbers were measured on them. |
| `packs/product/` | The two shops the live demo sells: Smile Care Clinic and Pragati Classes. |
| `research/` | The report and paper, the benchmark results (`results.json`), the experiment scripts (`harness/`). |
| `docs/` | Setup guides, security and privacy notes, the viva kit, these guides. |
| `.github/workflows/` | CI, security scans, docs site, keep-awake ping, daily transparency log, release publishing. |
| `render.yaml`, `console/vercel.json` | How the engine and the console are deployed. |

## 2. One call, file by file

What happens when a patient types "mujhe bukhar ke liye doctor dikhana hai" on `/talk`:

1. **The page** `engine/haanji/web/talk.html` starts a session with `POST /api/sessions`, then sends each line with `POST /api/sessions/{id}/utterance`.
2. **The server** `engine/haanji/server.py` (`_new_session`) creates a `CallSession` for the pack, then passes the text to it.
3. **The turn controller** `engine/haanji/pipeline.py`:
   - `CallSession.handle_text_turn` marks each word confident or not;
   - Bhasha corrects words (`bhasha/bridge.py`);
   - the caller's language is detected (`nlu.caller_language`);
   - the guardrails run (`guardrails.py`).
4. **The policy** `engine/haanji/policy.py`:
   - `DialoguePolicy.absorb` reads the service, date, time, doctor, name and number out of the sentence, using `nlu.py`;
   - `DialoguePolicy.plan` decides the next step: ask something, or call a tool.
5. **The tools** `engine/haanji/tools/builtin.py`: `check_availability` asks the backend for free slots. Speculation may already have the answer (`speculation/engine.py`).
6. **The policy again**: `DialoguePolicy.after_tools` turns the tool's result into a reply, such as "Kal subah 9 baje khaali hai, Dr Mehta ke saath. Chalega?".
7. **On "haan"**, `book_appointment` asks the ledger to seal a receipt (`pramaan/ledger.py`) with the read-back question and the caller's reply. Only then does `backend/local.py` write the booking.
8. **The server** returns the reply, the tools used, the receipt code and the booking card (`_card`). The page draws the card.

## 3. The engine, module by module

### The core of a call

| File | What it does |
|---|---|
| `pipeline.py` | `CallSession`: one call. Opens it with a greeting, runs each turn (Bhasha → guardrails → policy → tools → ledger), finishes it with an outcome. |
| `policy.py` | `DialoguePolicy`: the deterministic state machine that decides what to say. Booking, cancelling, rescheduling, FAQ, emergencies, the department question, the read-back. |
| `nlu.py` | Small shared language understanding: dates, times, yes/no, names, phone numbers, services, staff, the caller's language. |
| `speak.py` | Turns data back into speech: "kal subah saade 9 baje"; the phrase tables for each language (Hinglish, Benglish, …, English). |
| `guardrails.py` | What the agent must not do: emergencies (escalate), medicine and diagnosis (refuse), complaints and refunds (hand to staff). |
| `models.py` | Shared data types: `ConversationContext`, `Turn`, `ToolCall`, `ToolResult`, `Outcome`. |
| `vertical.py` | Loads and validates a pack YAML into a `Pack` (services, staff, departments, hours, visit details, FAQ, scenarios). |

### The three contributions

| Folder | Files | What they do |
|---|---|---|
| `bhasha/` | `phonetics.py` (the Indic sound key), `lexicon.py` (the shop's words indexed by sound), `bridge.py` (the two-condition repair), `numeric.py` (dates and times), `baselines.py`, `calibration.py` | Hear the shop's own words right. |
| `speculation/` | `predictor.py` (guess the tool from a partial sentence), `engine.py` (budget and run), `cache.py` (claim once, expire in 4 s) | Answer sooner without changing the answer. |
| `pramaan/` | `receipt.py` (what is hashed and signed), `ledger.py` (append-only chain, Ed25519), `verifier.py`, `vault.py` (encrypted personal data, erasure) | Prove what was agreed. |

### Actions and data

| File | What it does |
|---|---|
| `tools/builtin.py` | The agent's tools: `check_availability`, `book_appointment`, `cancel_appointment`, `reschedule_appointment`, `search_knowledge`, `quote_price`, `queue_status`, `capture_lead`, `handoff`, `refuse`. |
| `tools/__init__.py` | The tool registry: which tools are read-only, which need confirmation, which are sealed. |
| `backend/local.py` | The booking system: services, staff, hours, availability, bookings, customers, waitlist, the FAQ search. |
| `db.py` | One interface over SQLite and Postgres (Neon). |
| `store.py` | Finished calls, WhatsApp threads, missed calls. |
| `token_queue.py` | The token queue: check in, walk-ins, next patient, the waiting-room display and its opening hours. |

### Channels

| File | What it does |
|---|---|
| `channels/whatsapp.py` | Meta WhatsApp Cloud API (sending, templates, signed webhooks). |
| `channels/twilio_whatsapp.py` | WhatsApp through the Twilio Sandbox. |
| `telephony/twilio.py`, `telephony/exotel.py` | Phone calls over a WebSocket media stream (with barge-in). |
| `telephony/deepgram.py`, `telephony/elevenlabs.py`, `telephony/g711.py` | Streaming speech recognition, speech synthesis, and telephone audio. |
| `adapters/claude.py`, `adapters/gemini.py`, `adapters/mock.py` | The dialogue boundary: the deterministic policy (default) or a hosted model behind the same rules. |

### The owner's side and operations

| File | What it does |
|---|---|
| `server.py` | Every HTTP route: calls, WhatsApp, the console API, sign-in, privacy, receipts, payments, the help bot, status, metrics. Also the security middleware (rate limits, headers, sign-in checks). |
| `auth.py`, `totp.py`, `google_login.py`, `mailer.py` | Sign-in: users and roles, passwords, codes by email or WhatsApp, two-step codes, Google, the audit log. |
| `admin.py`, `calendar.py`, `settings.py` | The console's calendar, customers and settings. |
| `insights.py` | The numbers on the owner's Today screen and the evening digest. |
| `reminders.py`, `push.py`, `gcal.py`, `payments.py` | Reminders, phone notifications, Google Calendar, deposits. |
| `helpbot.py` | The console's help assistant (Gemini, Claude, or a built-in FAQ). |
| `onboard.py` | Builds a new pack from five answers. |
| `backup.py`, `telemetry.py`, `metrics.py` | Backups, Prometheus metrics, benchmark counters. |
| `bench.py`, `corrupt.py`, `corrupt_learned.py`, `collect.py` | The evaluation harness and the noise models. |
| `cli.py` | `haanji selftest`, `haanji serve`, `haanji bench`, `haanji set-password`, `haanji db-copy`, … |

## 4. The console (`console/src`)

| Path | What it is |
|---|---|
| `main.tsx`, `App.tsx` | Start-up, routes and the top bar. Marketing pages (`/`, `/how`) when signed out; the app pages when signed in or in Sample mode. |
| `state.tsx` | App-wide state: engine status, the chosen shop, sign-in, Sample mode, read-only. |
| `engine.ts` | Every call to the engine's API, with types. |
| `pages/` | One file per screen: `Home` (landing), `HowItWorks`, `Login`, `Dashboard` (Today), `Calendar`, `Queue`, `Customers`, `Calls`, `CallDetail`, `Ledger`, `Lexicon`, `Packs`, `PackStudio`, `Onboard`, `Ops`, `Settings`. |
| `components/` | Shared building blocks: `Common.tsx` (page frame, tiles, chips, panels), `HelpChat`, `ErrorBoundary`, and animated bits. |
| `sample.ts` | The made-up sample shop: 100 customers, a calendar and today's calls, built from the product packs. |
| `i18n.ts`, `hi/` | English and Hinglish: every visible string has a Hinglish twin. |
| `labels.ts`, `callbacks.ts` | Shared wording: outcome names, why a call needs a callback, and URGENT. |
| `results.json`, `packs.json` | Generated copies of the benchmark numbers and the packs. A test fails when they are stale. |
| `vercel.json` | Hosting: rewrites `/engine/*` to the engine, redirects `/talk`, `/verify`, `/whatsapp`, and sets a strict Content-Security-Policy. |

## 5. Packs: the business as data

Each pack is a YAML file:

- `persona`: the greeting, the closing line and the speaking style.
- `guardrails`: what to refuse and what to escalate, with the shop's own rules (the clinic's `emergency.chest`, `emergency.breathing`, `emergency.child_fever`).
- `staff`, `departments` (with token codes like `GP`), `hours`.
- `services`: the name, duration, price, which staff, a preparation note, and the spoken aliases ("daant mein dard", "my son").
- `visit`: the address, map, how early to come, what to bring, how to pay and how to change a booking, with a Hinglish version under `hi:`.
- `lexicon`: places, brands, phrases, spelling variants.
- `knowledge`: the FAQ, as questions, answers and tags, with an English answer (`a_en`) for English callers.
- `scenarios`: scripted calls with the outcome each must reach.

## 6. Tests and quality checks

- `engine/tests/` runs with `pytest -q` (more than 800 tests). Some names worth knowing:
  - `test_product.py` covers the clinic and coaching shops and the review fixes;
  - `test_pramaan_properties.py` covers tampering;
  - `test_speculation.py` checks that answers are identical with speculation on and off.
- The scenarios run with `haanji selftest`: 44 research scenarios, plus 9 and 6 for the product packs.
- `console/` runs with `npm test` (more than 900 tests), plus `tsc`, `eslint` and the build.
- `research/harness/readme_sync.py` keeps the README's numbers equal to `results.json`. `console_results.py` and `console_packs.py` keep the console's copies fresh. CI fails when any copy is stale.

## 7. Deployment

| Piece | Where | How it updates |
|---|---|---|
| Engine | Render (`render.yaml`, Docker, built from the repository root) | Automatically on every push to `main`. |
| Console | Vercel (`console/vercel.json`) | `cd console && vercel deploy --prod`. |
| Database | Neon Postgres | Set by `HAANJI_DATABASE_URL` in the Render dashboard. |
| Email | Brevo HTTPS API | `HAANJI_BREVO_API_KEY` and `HAANJI_MAIL_FROM` in Render. |
| Secrets | The Render dashboard (marked `sync: false`) or `engine/.env` locally | Never in git; gitleaks checks every push. |

## 8. Running it on a laptop

```
cd engine
python3.11 -m venv .venv && .venv/bin/pip install -e ".[dev,web]"
.venv/bin/pytest -q                       # the tests
.venv/bin/haanji selftest                 # the 44 scenarios
HAANJI_PRODUCT=on .venv/bin/haanji serve  # http://localhost:8090/talk
cd ../console && npm install && npm run dev
```

## 9. Where to change common things

| To change… | Edit… |
|---|---|
| A doctor, a price, the opening hours, the FAQ | The pack YAML in `packs/product/`, then run `research/harness/console_packs.py`. |
| What the agent says in a situation | `policy.py` (its line, through `self._p(key, default)`) and the language rows in `speak.py`. |
| How dates or times are understood | `nlu.py`, plus a test in `engine/tests/`. |
| What counts as an emergency | The pack's `guardrails.rules` (ids starting with `emergency.`) or `guardrails.py`. |
| The booking card | `_card()` in `server.py` (the data) and `bookingCard()` in `web/talk.html` (the look). |
| A console screen | The matching file in `console/src/pages/`, and its Hinglish strings in `console/src/hi/`. |
