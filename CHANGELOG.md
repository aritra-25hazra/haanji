# Changelog

All notable changes to HaanJi. Dates are when the work reached `main`.

## Unreleased

* **Reminders are checked hourly, not every 15 minutes.** Each check wakes
  the serverless database, which then stays up for 5 minutes; on 19 Dec the
  Neon free project ran out of its monthly compute and the engine could not
  start. A same-day reminder's 2-hour window still catches every booking.

## 1.3.1 — 2026-12-19 (review fixes, English, safety, study guides)

* **Three more self-reviews (19 Dec), as a patient, an owner and a professor.**
  * **A student in distress** ("jeena nahi chahta", "bahut tension") hears
    the Tele-MANAS helpline (14416, free, 24 hours) and 112, is asked not to
    be left alone, and the counsellor is alerted. The rule is now
    `emergency.distress` (URGENT); a pack rule's own line is spoken for an
    escalation. The coaching pack no longer promises "line par rahiye".
  * **English FAQ answers:** pack FAQs carry `a_en`, and English tags such as
    "where", "cost" and "when". "Where is the clinic?" is answered in English.
  * **The details are the yes:** a name and number given right after an
    offer take the offered slot. A closed day with a named time says
    "closed", not "not free". "JEE demo class" is read back in capitals, and
    "evening" mid-sentence in lower case.
* **Study guides** in `docs/guides/`: viva questions and answers from the
  basics, a code guide (what is where), and five UML diagrams, as Markdown and
  PDF (`build_pdfs.py`). The viva kit's counts were brought up to date.

### Earlier the same night: the booking card, the patient-style review and the Chrome client/teacher report

* **After a clinic-owner and professor review (2026-12-18).** All 26 findings
  were worked through; each fix has a test.
  * **Emergencies:** "seene mein dard", "saans nahi aa rahi", "behosh" and a
    child's high fever say *call 108 or go to the nearest hospital* first, at
    any hour. A transfer is never promised; when the clinic is closed the
    caller hears so and the owner gets an urgent callback. The clinic's rules
    are `emergency.*`, so the owner's Today lists the call as URGENT on top,
    and the phone notification says "URGENT: emergency call".
  * **The caller's language:** a caller who writes English gets the booking
    in English: offers, the read-back, the confirmation, cancelling. Hinglish
    callers are unchanged; the clinic's FAQ answers stay in Hinglish.
  * **Booking state:** a cancelled or moved booking's receipt page says
    "This booking was cancelled" and links the cancel receipt. `/verify` has
    a box for a typed code. Cancelling reads the booking back ("kal subah
    9 baje Dr Verma ke saath wali booking cancel kar dun?"), and a cancel is
    its own outcome, CANCELLED.
  * **Answers to the question asked:** a doctor's hours come before their
    free times; after closing time "today" is closed, not "full". Each offer
    names its doctor. The read-back says the fee. A day the caller named
    ("Sunday") is said by name, and so is a day we moved to.
  * **WhatsApp:** the confirmation carries the card's details (fee, arrive-by
    and token, address, map, what to bring, how to change it). The receipt
    link is on the console's own address. The greeting says "message kiya" and
    "Ye chat record ke liye save hoti hai", and no second greeting comes
    mid-thread. A returning customer with a booking still to come hears about
    that booking, not "pichhli baar".
  * **The card:** one language per card (packs give `visit.hi`). Coaching
    cards say Student and teacher, and service names read "JEE demo class".
  * **Owner screens:** "Active bookings" with the number cancelled since and
    a note on why call outcomes differ. "Right now" lists only calls still
    going. Leaving the sample asks for a sign-in and says why. The Queue page
    says demo changes are off. The waiting-room screen says when the clinic
    opens. The sample shop's "last service" matches its calendar.
  * **Links:** `/talk`, `/verify`, `/whatsapp`, `/my-data` and `/transparency`
    on the console's address redirect to the engine. The WhatsApp simulator is
    linked from the landing page and the top bar.
  * **Phone and accessibility:** during a call on a phone, the `/talk` header
    folds away. There is a skip link on every console page; the "Full call"
    links name their time; the chart legend is dark text.
  * **Numbers:** the README's noise table is generated from `results.json`
    (it had drifted by 0.1 to 0.02 points from the landing). The landing puts
    the Whisper pilot (33.8% → 29.2%) beside the synthetic headline. `/how`
    says "names, services and places in sentences" and links the public CI
    run of the scenarios. The test badge links CI.

* **The clinic and coaching receptionist, after a patient-style review.**
  Real questions that went wrong, each now with a test:
  * English: "an appointment for my son, he has fever" looped on the dental
    list; the clinic pack now knows English and "bete ko / my son" words,
    and a sentence's commas no longer hide a service.
  * "Which service?" in a multi-department pack names the departments, then
    gives examples, then takes a callback for reception; never a loop.
  * Questions matched answers on "kya" and "hai": "video call pe
    consultation hota hai kya" got the timings. The knowledge search now
    matches whole words and skips words every question shares; the clinic
    has answers for video consultations, home visits, blood tests and
    reports.
  * A caller's surname ("Rahul Verma") changed the doctor to Dr Verma and
    booked a dental checkup with a physician. A name never picks the doctor
    now, and a doctor who does not offer the service is explained ("Dr Mehta
    General Physician hain; dental checkup Dr Sheikh aur Dr Iyer dekhte hain").
  * "Dr Sharma se milna hai" for a doctor who does not work there says so;
    "Dr Malhotra kal kab milenge" offers Dr Malhotra's free times.
  * A full or closed day offers the next open day (up to a week) instead of
    a callback, and says "aaj" or the day's name instead of "us din".
  * Typed "pata nahi" was repaired to "dressing nahi" (patti) and ended the
    call; everyday Hinglish and the shop's own FAQ words are never repaired.
  * A number holding two bookings could cancel or move only the first; the
    receipt code now picks the booking it belongs to.
  * These apply to packs with departments; the ten research packs behave
    exactly as before (selftest 44/44, benchmark outcomes unchanged).
* **Queue screen on a phone:** the header wraps; the language switch was cut off.
* **REPORT.pdf** cover says version 1.3.
* **"Haan cancel kar do" cancels.** At "Aapki booking cancel kar dun?", the
  word "cancel" counted as a no, so the caller was asked for a new time
  instead. Now "cancel" agrees there, and a no keeps the booking ("waise hi
  rahegi") instead of starting a reschedule.
* **A booking card with what a patient needs on the day.** On `/talk` the
  card now shows the confirmation code, the full date with the end time, the
  patient's name and masked number, the fee and how to pay, when to arrive and
  the token's department code, the queue ahead, the address with a map link,
  what to bring, the service's preparation note, and how to change or cancel.
  "Add to calendar" downloads an .ics entry (IST, a reminder two hours before)
  and "See the receipt" opens `/verify`. Packs gain an optional `visit` block
  (address, map, arrive early, bring, payment, change note); both product
  packs fill it.
* **Email codes on Render's free plan.** Render's free web services block
  outbound SMTP, so Gmail SMTP could never send there. The mailer now sends
  through Brevo's HTTPS API when `HAANJI_BREVO_API_KEY` and `HAANJI_MAIL_FROM`
  are set (free plan: 300 emails a day); SMTP stays for a laptop or a paid
  instance. `/api/status` → `mail.via` names the route. Setup in
  [docs/console-auth.md](docs/console-auth.md).

## 1.3.0 — 2026-12-18 (clinics and coaching, sign-in and security)

### Dependencies (2026-12-18)

* **Console: `npm audit` finds 0 vulnerabilities.** react-router 7.18.8,
  vite 8.4.4, vitest 4.1.12 and patched transitive dev tools (cross-spawn,
  minimatch, semver) clear 12 advisories, among them a high one in
  react-router and a critical one in vite's dev server. See
  [docs/security.md](docs/security.md).

### Clinics and coaching (on main 2026-11-19)

* **The product is for clinics and coaching institutes.** Two product packs in
  `packs/product/`: Smile Care Clinic (dental, general surgery, general
  physician, paediatrics, orthopaedics, gynaecology; 13 doctors) and Pragati
  Classes (Class 10 and 11–12 boards — CBSE, ICSE, IB — JEE, NEET). Packs gain
  optional `departments`. `HAANJI_PRODUCT=on` offers only these; the ten packs
  in `packs/` stay the research corpus (every REPORT number unchanged).
* **Demo copies.** On a demo server with sign-in on, visitors book into a
  "(Demo)" copy of each shop; the shop's own calendar stays clean.
* **Token queue.** Check-in, walk-ins (to the shortest line), Next patient,
  no-show; tokens like `GP-07`; a waiting-room screen at `/queue` (no names);
  "mera number kab aayega" answered with the token, people ahead and a rough
  wait. Console: a Queue page and Check in on today's calendar bookings.
* **Doctors on /talk.** Today's doctors by department before the call; the
  offered slots with each doctor's department; a booking card with the doctor,
  time and appointments before it.
* **Audit fixes.** Sealed days are explicitly UTC days (today was resealed by
  India's date, so between midnight and 05:30 IST a booking stayed out of the
  anchor); a Content-Security-Policy on the engine's pages and the console; a
  visible no-mic note and a better Indian voice on /talk; Google sign-in
  offered for a forgotten password; no side stripes, no bounce, a quieter
  sample mark; REPORT cover 1.2, class diagram matching the code, the trust
  model and what the latency figures include; the unused Java control plane
  removed (CI and CodeQL jobs too).

### Sign-in, WhatsApp and security (on main 2026-11-20)

* **Sign-in codes by email and a password reset** over SMTP (a Gmail App
  Password). The answer is the same, and as quick, for any email; a reset
  signs every device out.
* **Two-step sign-in** with an authenticator app (RFC 6238): a QR in
  Settings, eight one-time recovery codes, and every first step (password,
  email code, WhatsApp code, Google) stops at a five-minute single-use ticket.
* **Real WhatsApp through the Twilio Sandbox** until Meta verifies the
  business: `/wa/twilio` (Twilio's signature required), every send through
  Twilio while Meta is not set up, the join phrase, button and QR on
  `/whatsapp`; on a demo server real messages and calls land in the "(Demo)"
  shop.
* **Security review.** The token secret survives deploys (kept in the auth
  database); the live feed opens with a one-use ticket instead of the token in
  its URL; a tighter rate limit on sign-in; a 10-character password policy;
  a test that lists every public write route with its reason; the Meta webhook
  refuses unsigned deliveries on any public server; secrets in URLs are hidden
  in the access log. [docs/security.md](docs/security.md) has the threat model,
  the controls and the dependency audit.
* **Re-audit fixes.**
  * The owner's password from the environment no longer overwrites a reset at every restart.
  * Removing a user clears their two-step, and `HAANJI_2FA_RESET` lets a locked-out owner back in.
  * A demo copy never sends real WhatsApp to a typed number; this covers receipts, reminders, waitlist offers and staff replies.
  * The WhatsApp-code sign-in explains the Sandbox's 24-hour rule.
  * A token issued in the same second as a sign-out-everywhere (a reset, then signing in at once) no longer counts as revoked: `iat` is kept to the millisecond. The browser check found this.
* **Exotel readiness.** A runbook and test-call checklist,
  [docs/phone-exotel.md](docs/phone-exotel.md); phone docs name the product
  packs.
* **Repository and scan (2026-11-20).**
  * The front page has a banner, an at-a-glance table, the tech it is built with, and a contents line.
  * A security policy, issue and pull-request templates, and a code of conduct.
  * The full Apache-2.0 text, so GitHub names the licence.
  * Team names are spelled as the team writes them, and no university or personal details appear.
  * A full-history secret scan found no key. Code scanning led to five fixes:
    * pack ids from URLs;
    * a `pack` query parameter is never opened as a file path;
    * a length limit on static file names;
    * no internals in the Google Calendar error;
    * an escaped payment page.

    See [docs/security.md](docs/security.md).

## 1.2.0 — 2026-11-19 (phase 1, phase 2, step D and the owner-ready audit)

### Owner-ready audit (branch audit/owner-ready, 2026-11-18)
* **Say who answers.** The header and Ops say "AI: built-in rules" or the
  hosted model; `/api/status` carries `dialogue` and `storage`.
* **Owner screens in plain words.** Settings speaks to the owner; setting
  names live only under "Technical details".
* **Sign in like a business.** Email + password for the owner and staff
  (salted scrypt, a lockout after ten wrong tries, `haanji set-password`,
  `HAANJI_OWNER_EMAIL` / `_PASSWORD`), and Sign in with Google for an email
  already given to an owner or staff member. "Try the demo" needs no account.
* **Data survives a redeploy.** Postgres (Neon) in production: a dropped
  connection is reopened, a lone read ends its transaction, the schema is set
  per transaction. `render.yaml` leaves `HAANJI_AUTH` to the dashboard
  (`sync: false`), so a push cannot turn sign-in off.
* **A landing of its own.** Site bar, screenshot, who it is for, plans with
  features ("Price on request"), FAQ, footer; the engine pages are an "Admin"
  menu for the owner only; a phone menu below 1100px; `1 call`, not `1 calls`.
* **The demo works with sign-in on.** On a demo server (`HAANJI_DEMO`) a
  visitor can use the WhatsApp simulator and its missed-call button and reads
  back only their own chat through a signed pass; nothing reaches a real
  WhatsApp. `/talk` offers the pack's own lines (`/api/packs/{id}/lines`).
* **Waiting looks like the page.** While the free server wakes, each page
  shows its own skeleton and a seconds count; the login carries the HaanJi
  name; the simulator says plainly that Meta's test number cannot reply yet.

### WhatsApp and step D
* `/api/status` keeps the last send's error and Meta's delivery report (never
  the token); replies leave from the number the customer wrote to; a number
  typed on the public demo is never messaged.
* **Step D, measured:** the dialogue policy and Gemini 3.5 Flash-Lite on all
  44 scenarios (REPORT §7). The ablation prints the expected calls and cost
  first, and a paid run needs `--yes`.

### Phase 2 (branch phase2/platform)
* **Demo reset**: on demand with the operator's token, nightly at an IST hour; the old chain archived whole.
* **Today means today**: the dashboard and the evening digest count only India's today, under the same names; the digest in the owner's language.
* **Data rights**: a customer's own My data page (WhatsApp code; download, or ask for erasure), the owner's approval in Settings, a log that keeps only a hash, backups pruned past retention.
* **Sign-in**: devices the owner can see and end, idle sign-out after 14 days, refresh while in use, an activity log.
* **Phone**: one bridge for Twilio and Exotel AgentStream (Indian numbers), with a G.711 codec.
* **PostgreSQL**: `HAANJI_DATABASE_URL`, `haanji db-copy`, the suite run on Postgres in CI; SQLite stays the default.

### Phase 1 review (branch phase1/demo-fixes)
* **English by default, Hindi on a switch.** Every console screen and engine
  page reads English first; EN / हिं switches to the Hinglish the product
  always used (remembered per browser, `?lang=hi` in a link). The agent still
  speaks the shop's language. A test checks every string has its Hindi.
* **Help assistant.** A "Help" button on every console page and the landing
  page answers questions about HaanJi and the console: Claude or Gemini (the
  person picks) when their keys are set, a built-in FAQ otherwise. Short
  history, capped replies, a per-client rate limit and a daily cap.
* **A front door and How it works.** The console's `/` says what HaanJi does,
  the three ideas with the benchmark's numbers (copied from
  research/results.json by a script, with a test) and plans without prices;
  `/how` walks one call and shows the measured table, and runs the shop's
  scenarios on the live engine.
* **Sample mode with no dead ends**, consistent sample data, India's time
  everywhere, the agent's behaviour fixes (says it is an AI, keeps details,
  reads back the number, no transfer promised after hours) and the owner
  screens (plain outcome names, filters, a customer drawer, a week grid).

### For the shop that is deciding, the owner, and the caller
* **Landing page for a buyer.** "Customer ki call se aapke calendar tak" walks
  one real booking through three real screens (the WhatsApp chat, the
  customer's receipt, the owner's day); then who it is for (10 packs, 7
  languages), the engine's numbers with their conditions stated (simulated
  recognition noise, not live calls), privacy as the code enforces it, how to
  start, and six questions answered from what the code does. "Free pilot
  maango" opens WhatsApp with the number in `HAANJI_SALES_WHATSAPP` and is
  hidden when it is unset. Eyebrow labels gone; the phone nav keeps Demo and
  the ask.
* **/verify for the customer.** A confirmation link now opens "Aapki booking
  ka सबूत" with the receipt first, the day as "Somvaar, 16 Nov 2026", the time
  as "10:30 subah" and the confirmation time in IST (it showed UTC); the
  ledger tools fold below.
* **Console for the owner.** Five daily tabs and an "Engine" menu; "Inhe wapas
  call karo"; a first-run checklist; React Bits where motion carries state
  (live feed, receipt codes, sign-in, onboarding steps), loaded lazily.
* Accessibility: axe finds no serious or critical issue on 15 pages at 1440
  and 390 px; contrast, small targets (24 px checkboxes, links) and line
  lengths fixed; `.webp`/`.png` served with their media types.
* **Premium pass.** Skeletons shaped like the page instead of "Loading…";
  Calls and Customers become labelled cards on a phone; outcomes, table
  headers and the engine's errors read in Hinglish; "Sample din dekho" shows
  an empty shop a full day, watermarked SAMPLE; text selection, caret,
  scrollbar and tabular numbers themed; the current tab scrolls into view.
* **Fonts from this server.** The four families (latin, latin-ext for ₹,
  devanagari; 186 kB in all, each file fetched only when a page needs it) are
  self-hosted with their OFL notices, cached for a year; no visitor IP goes
  to Google Fonts.
* **Brand and pages.** Favicon on every page, a 1200×630 share image with
  Open Graph and Twitter tags, and `/privacy`, which reads the retention days
  and consent line from the server it runs on.
* **Tests no longer fail at the weekend.** Server tests booked "kal" and
  "parso" on the live clock, and the packs close on Sunday: 17 failed on a
  Saturday. On Friday to Sunday the tests' today is now the Thursday before
  (`wall_today()` in the backend; `@pytest.mark.real_today` opts out).

### Public demo
* **Strangers no longer see whole phone numbers.** With sign-in off on a public
  server, calls, bookings, customers, the waitlist and payments show only the
  last four digits; the calendar feed's secret URL and the per-number privacy
  record answer 403; the WhatsApp simulator stops listing other people's
  threads. Real WhatsApp numbers reach the demo once it is connected, which is
  why this matters now.
* **The landing page quoted the 1.0 benchmark** (31.6% → 1.1%, 239 → 137 ms,
  45.5%) and called itself v0.4.0. It now shows `research/results.json`
  (30.8% → 0.96%, 270 → 172 ms, 46.3%) and v1.1.0, and `readme_sync.py --check`
  fails CI if either drifts again.
* Console: "Calls kaise khatam huin" said "1 calls" with no calls; empty charts
  and a "100% SLO" on zero turns are now a plain empty line. Pack Studio opens
  the pack chosen in the header instead of repeating the Packs table. UI copy
  lost its slogans, a joke, and most em dashes.

### Talk page
* **A 3D counter** above the engine cards (three.js 0.170.0, vendored, loaded
  only when WebGL2 is available): the shop's own signboard hangs over a painted
  counter; Bhasha repairs are sign plates that turn round from what was heard
  to what was read; speculation is a race between the caller's sentence and
  the tool's answer to the "sawaal" line; each receipt is a slip a rubber
  stamp comes down on, chained to the last. Toon-shaded in the Signboard
  palette, framed by projecting its corners, paused off-screen, still under
  reduced motion, switchable off (remembered), aria-hidden: the cards remain
  the record.
* **"Ye boliye"**: the pack's own booking scenario as one-tap lines, said word
  by word as partial transcripts so speculation can hit exactly as it does
  from the microphone.
* Fixed: a deposit link was appended to an element that did not exist, which
  threw and skipped the end-of-call handling; on phones the collapsed engine
  sheet covered the end of the transcript; small text in the bubbles is now
  AA contrast and the transcript is keyboard-scrollable (axe: no violations).

## 1.1.0 — 2026-10-29 (phase G, from the review of the same day)

A whole-project review found the engine understanding scripted callers and
mishearing real ones, and a set of security holes in front of a real shop.
This release fixes what it found, each with a test that reproduces the old
behaviour, and adds the operations a shop pays a receptionist for.

### Dialogue
* Hindi/Bengali/Marathi fractions and number words ("saade das" → 10:30,
  "paune gyarah" → 10:45, "dhai" → 14:30); numeric dates ("15 tarikh",
  "3 november", "do din baad"); an unclear day is asked about, never
  silently "tomorrow".
* A part-of-day request ("kal shaam ko", "tomorrow afternoon") gets slots in
  that part of the day; "nahi, shaam ko" looks again instead of repeating the
  offer; "nahi parso" changes the day instead of ending the call.
* A time the caller names is checked exactly before any details are asked,
  with alternatives when it is taken or out of hours.
* The named doctor is the one booked; a group ("mujhe aur meri wife ko") is
  booked together under one receipt; "pehla / doosra" pick an offered slot.
* Phone numbers are read in one breath, never glued across words; names are
  not grammar.
* A refusal (advice, promise, discount) is spoken in the pack's refusal line
  and the call goes on (`REFUSED` outcome, ledgered `refuse`); it no longer
  tells a discount question it has an emergency. "Dawai ki dukaan" is not a
  prescription request. Packs may add `guardrails.rules` and `disable`
  built-ins.
* Cancelling or moving a booking from the web page needs the booking's
  receipt code; a channel-vouched number (caller-id, WhatsApp sender) does
  not. Receipts record `identity`.

### Operations
* **Reminders** the evening before (per-pack hour, template or text); "1"
  confirms, "2" cancels through the ledger with the reminder as the question.
* **Deposits**: `deposit_inr` puts a payment link in every confirmation
  (Razorpay Payment Links, or a one-click mock page); paid deposits are sealed
  as `payment_received`.
* **Waitlist**: a full day's caller joins the waitlist; a cancellation offers
  the freed slot to the first waiting person on WhatsApp; "haan" books it.
* **Console API** (`docs/console-api.md`): bookings by range with cancel /
  no-show / completed sealed as staff actions, customers, per-pack settings,
  waitlist, payments, backup download, `POST /api/auth/logout`.
* **Backups**: consistent SQLite backups as one tar.gz, nightly to
  S3-compatible storage, restore on boot into an empty data directory,
  `haanji backup` / `restore`.
* **Audio in receipts**: the phone channel's confirmation proof carries the
  SHA-256 of the caller's reply audio; `HAANJI_CONFIRMATION_AUDIO_DIR` keeps
  the clip.
* Missed-call outreach is actually sent when a WhatsApp number is connected;
  WhatsApp sends report delivery and use approved templates when configured;
  an undelivered login code is a 503.

### Security
* Privacy erasure requires a whole ten-digit number and matches exactly (the
  1.0 endpoint could wipe a tenant); vault subjects are per tenant;
  `secure_delete` on the vault.
* "No `?pack=`" no longer means "any pack"; live sessions and events filter
  by the user's packs; takeover routes resolve the session's pack.
* `/api/ops`, the WhatsApp simulator, `/api/record`, `/api/study` are behind
  sign-in when it is on; `/metrics` takes `HAANJI_METRICS_TOKEN` or a staff
  token; `/api/status` no longer discloses the data directory.
* OTP: 3 codes per 15 minutes per number, a 15-minute lock after 10 wrong
  guesses across codes; tokens are revocable (logout, removal) and carry the
  user's current role; `?token=` is accepted only by the SSE route.
* Request bodies are capped (1 MB; 26 MB for recordings); the channel is an
  enum; `max_concurrent_calls` is enforced; idle sessions are collected.
* Twilio: the signed URL is rebuilt from the public URL behind the proxy,
  uvicorn trusts forwarded headers on Render, a one-time ticket authenticates
  the media socket; a public server refuses unsigned vendor webhooks.
* `LocalBackend.today` is live (IST), the past cannot be booked; demo
  customers are seeded only in demo mode; signing keys can be encrypted at
  rest (`HAANJI_LEDGER_KEY_SECRET`); receipt codes are indexed; web push runs
  off the event loop with a timeout; `print` became logging.

### Repository
* The Java control plane moved to `experimental/`; the compose stack is the
  engine, the console, Prometheus and Grafana, with the engine's data on a
  volume.
* `docs/operations.md`, `docs/console-api.md`; the WhatsApp, phone, auth,
  privacy and Pramaan docs describe the new knobs.

## 1.0.0 — 2026-10-21

The release that goes with the project report and the paper draft. Every
number in `research/REPORT.md` is reproducible from this tag.

### Engine
* **Merged-token repair.** A long, low-confidence token that the lexicon cannot
  explain as a whole is split where both halves are known words and one of
  them is a catalogue word ("subhahroot" → "subah root"), then repaired by the
  ordinary rule. Measured on the real-recogniser pilot (REPORT §4.9).
* **Calibrated confidence gate.** `haanji.bhasha.calibration` fits a
  per-recogniser threshold from (heard, truth) pairs by Youden's J, with the
  ROC and AUC recorded; the engine can load `research/calibration.json`. The
  measurement says Whisper's word probabilities are weakly informative and the
  default gate stays at 0.85 (REPORT §4.10).
* **Recogniser biasing in the pilot pipeline.** `research/collect/transcribe.py
  --bias` passes the pack vocabulary to Whisper as its initial prompt; this
  halves entity error before any repair (REPORT §4.11).
* **Rescheduling.** "Meri booking parso shift kar do": the booking is found by
  phone number, re-slotted through the ordinary confirmation flow and sealed as
  one receipt that names the previous booking; outcome `RESCHEDULED`.
* **Human takeover.** Staff take a live web, WhatsApp or phone call from the
  agent in the console, reply in their own words (spoken on the line, sent on
  WhatsApp or shown in the browser), and hand it back; every human turn is
  recorded as such.
* **Web push.** VAPID keys generated beside the data; owners subscribe from the
  console and are buzzed on a booking, a reschedule, a callback or a handoff.
* **Devanagari input.** A recogniser running in Hindi mode may send Hindi
  script; the engine transliterates before the pipeline.
* **Learned predictor harness.** `research/harness/predictor_fit.py` logs
  partials, fits a logistic predictor with leave-one-pack-out validation and
  benchmarks it against the hand-set weights (REPORT §5.4). The hand-set
  weights stay the default.

### Console
* Live panel with takeover and hand-back, a reply box for the human turn, a
  *Notifications on* button; installable (web-app manifest, service worker).

### Release engineering
* `CITATION.cff` and `.zenodo.json`; PyPI packaging with trusted publishing
  (`.github/workflows/publish.yml`); a documentation site built with MkDocs
  (`.github/workflows/pages.yml`); the paper in LaTeX (`research/paper-latex/`).

## 0.4.0 — 2026-10-15

The platform and the examiner's items.

* **Research.** Evaluation report with confidence intervals over five seeds;
  real-recogniser pipeline and the synthetic-speech pilot that found and fixed
  the open confidence gate; classic-key baselines with McNemar tests; per-rule
  ablation; noise learned from Whisper on the public Gram Vaani corpus; cost
  and load measurements; the IEEE-style paper draft; the viva kit.
* **Trust.** Daily signed Merkle anchors and a public transparency page;
  property-based tests of the ledger; a per-customer encrypted vault with
  crypto-shredding, access and erasure endpoints (DPDP).
* **Platform.** Opt-in sign-in with WhatsApp one-time codes and per-pack scope;
  live call feed over server-sent events; onboarding wizard; Prometheus
  metrics, per-turn spans and an ops page; iCalendar feeds and Google Calendar;
  a Twilio Media Streams bridge with Deepgram and ElevenLabs; the owner's
  evening digest; receipt links in every WhatsApp reply; CodeQL, secret
  scanning, dependency audits and an SBOM on every push; Codespaces.
* **Languages.** Marathinglish pack (Pune) beside Hinglish and Benglish.
* **Dialogue.** A hosted-model adapter (Claude) behind the same boundary as the
  deterministic policy, with the ledger's guarantee preserved by construction.
* **Demo pages** redesigned in the Signboard direction; WhatsApp channel taken
  live.

## 0.3.0 — 2026-10-07

The engine, the console and the Java core API compile and boot from a clean
checkout; the console is hosted on Vercel and the engine on Render.

## 0.1.0 – 0.2.0 — 2026-09

Bhasha Bridge, Speculative Turn Execution and the Pramaan Ledger as a Python
engine with mock providers, five vertical packs, the benchmark harness and the
first measured results.
