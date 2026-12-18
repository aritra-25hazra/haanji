# HaanJi viva: questions and answers

<p class="byline">Aritra Hazra · Prabhav Upadhyay · Anuj Uniyal · version 1.3 · 19 December 2026</p>

Read the answers aloud once; each is short enough to say in under half a minute. Numbers come from
`research/results.json` and `research/REPORT.md`. Where a number was measured on synthetic data,
the answer says so. Saying that plainly is safer in a viva than a bigger claim.

## Part 1. The basics

**1. What is HaanJi, in one sentence?**
An AI receptionist for Indian clinics and coaching institutes. It answers calls and WhatsApp in Hinglish, books the right doctor or class, runs the token queue at reception, and gives every booking a signed receipt.

**2. Who is it for?**
Small businesses that lose bookings because nobody picks up the phone: a neighbourhood clinic during lunch or a coaching institute on a Sunday. The product ships two example shops, Smile Care Clinic (6 departments, 13 doctors) and Pragati Classes (Class 10, Class 11–12, JEE, NEET).

**3. What problem does it solve?**
Three problems. Recognisers mishear the shop's own words (doctor names, services, localities). Callers hang up when the agent is slow. Nobody can prove later what the caller agreed to. HaanJi has one mechanism for each.

**4. What does "Hinglish" mean, and why does it matter?**
Hinglish is Hindi and English mixed, usually written in Roman letters ("kal subah ka time milega?"). General speech recognisers and chatbots are trained mostly on English. They break on words like "Bhawarkuan" or "rut kanal", and those are exactly the words a booking depends on.

**5. How does a patient use it?**
They call, message on WhatsApp, or open the web call page (`/talk`). For example: "mujhe bukhar ke liye doctor dikhana hai". HaanJi suggests a doctor and a slot, asks for a name and number, reads everything back with the fee, and books only after the caller says "haan". The caller gets a confirmation code and a receipt link.

**6. How does the owner use it?**
Through the console (`haanji-kappa.vercel.app`). It shows today's calls and bookings, the callback list (with emergencies marked URGENT on top), the calendar, the token queue, customers, the full transcript of each call, the receipt ledger and settings. The owner can also take over a live call.

**7. What are the three ideas the project is built on?**
- **Bhasha Bridge** repairs misheard shop words using a sound index built from the shop's catalogue.
- **Speculative Turn Execution** starts likely lookups while the caller is still speaking.
- **Pramaan Ledger** seals every booking as a signed, hash-chained receipt tied to the caller's own "yes".

**8. Is it just ChatGPT on a phone line?**
No. By default the dialogue runs on a deterministic policy: a rule-based state machine in `engine/haanji/policy.py`. A language model (Claude or Gemini) can be plugged in behind the same boundary. Even then it cannot write a booking without the caller's confirmed yes, which the ledger checks.

**9. What technologies did you use?**
- Engine: Python 3.11 and FastAPI; SQLite, or Postgres (Neon) in production.
- Console: React, TypeScript and Vite.
- Hosting: Render (engine, in Docker) and Vercel (console).
- Receipts: Ed25519 signatures with SHA-256 hash chains.
- Email: Brevo. WhatsApp: Meta and Twilio. Help bot: Gemini.
- Tests: pytest, Vitest and Playwright.

**10. Where is it running?**
The console is at `haanji-kappa.vercel.app` and the engine at `haanji-engine.onrender.com`. The code is at `github.com/aritra-25hazra/haanji`. Every push to `main` runs CI (tests, scenarios, security checks) and redeploys the engine.

## Part 2. Architecture

**11. Walk us through one call, end to end.**
1. Speech (or typed text) arrives on a channel.
2. Bhasha corrects shop words.
3. The guardrails check for emergencies and refusals.
4. The dialogue policy decides the next step and asks tools for data.
5. Speculation may already have the answer.
6. A booking goes through the ledger, which seals a receipt only after the caller's yes.
7. The reply is spoken or sent.

The turn controller that ties this together is `engine/haanji/pipeline.py`.

**12. What are the main parts of the engine?**
- `server.py` serves every channel on one port.
- `pipeline.py` runs a turn.
- `policy.py` decides what to say.
- `nlu.py` understands dates, times, names and yes/no.
- `bhasha/` repairs words, `speculation/` predicts, `pramaan/` seals receipts.
- `tools/builtin.py` holds the actions; `backend/local.py` holds the bookings.

**13. What is a "pack"?**
A YAML file that describes one business: services with prices and durations, staff, departments, opening hours, the agent's greeting and style, guardrails, an FAQ and test scenarios. A new business is a new pack, not new code (`engine/haanji/vertical.py`, `packs/`).

**14. Why are there ten packs plus two "product" packs?**
The ten packs in `packs/` are the research corpus: a salon, labs, clinics and coaching institutes in seven language mixes. Every number in the report was measured on them, so they are frozen. The two product packs in `packs/product/` are what the live demo sells. They have departments, a token queue and visit details.

**15. How does the console talk to the engine?**
Over HTTP. Vercel rewrites `/engine/*` on the console's address to the engine on Render. A server-sent event stream carries live call events. Sign-in uses tokens: email and password, Google, codes by email or WhatsApp, and optional two-step codes from an authenticator app.

**16. What is the database?**
In production, Postgres on Neon (`HAANJI_DATABASE_URL`). On a laptop, SQLite files. One module, `engine/haanji/db.py`, hides the difference, so both run the same code and both are tested in CI.

**17. What channels are supported?**
- The web call page (`/talk`, with the browser's microphone or typing).
- WhatsApp (Meta Cloud API, or the Twilio Sandbox), plus a simulator page.
- Phone lines through Twilio Media Streams or Exotel AgentStream. The code and tests are written, but no live phone number is connected for the demo.

**18. Why is the engine one big server file?**
`server.py` holds the HTTP routes for every channel and the owner API, so one process serves the whole demo. The logic lives in the modules it calls: policy, pipeline, tools, ledger and queue. Those are small and tested separately.

## Part 3. Bhasha Bridge (hearing the shop's words)

**19. What does Bhasha Bridge do?**
It builds a sound index of the shop's own words (services, doctors, places) when the pack loads. After the recogniser runs, it replaces a word only when two things are both true: the recogniser was unsure, and the word's sound key matches a shop word closely. For example, "rut kanal" becomes "root canal".

**20. How is the sound key different from Soundex?**
It follows Indian-English pronunciation: v/w, s/sh, dental and retroflex sounds, aspirated letters, long vowels, and a dropped "h". Soundex and Metaphone follow English pronunciation, and they merge too much or too little for Hinglish. All of these were compared on the same data (REPORT Tables 8–9).

**21. Why two conditions instead of one?**
A corrector that changes a word that was already right is worse than none. Requiring both low confidence and a sound match kept harmful corrections at 0 in the synthetic experiment.

**22. What are the headline numbers?**
On synthetic noise (30% of words corrupted, 6,990 sentences, 9,540 shop words), misheard shop words fell from 30.7% to 0.96%, with 0 harmful corrections.

On a real recogniser (Whisper, 300 recorded lines), the same repair took errors from 33.8% to 29.2%, about a tenth.

Putting the shop's vocabulary into Whisper's prompt halved errors to 15.1% before any repair.

**23. Why do the two numbers differ so much?**
The synthetic noise model was written by us, so it makes the kinds of mistakes the bridge was designed to fix. A real recogniser makes other mistakes too: it translates words, merges them, or is confidently wrong. The report shows both numbers and says the real-recogniser one is the one a clinic should expect today.

**24. Does it ever change people's names?**
No. When the agent has just asked for a name, nothing in the reply is repaired ("mera naam Wijay hai" stays Wijay). Everyday Hinglish words are also never repaired. A typed "pata nahi" was once turned into "dressing nahi"; that was fixed and is now a test.

**25. Does it work for other languages?**
The same rules work for Benglish (Kolkata), Marathinglish (Pune), Tanglish, Tenglish, Gujlish and Punglish packs. A language is a phrase table and a word list, not forked code (`engine/haanji/speak.py`).

## Part 4. Speculative Turn Execution (answering sooner)

**26. What is speculative turn execution?**
Branch prediction for a conversation. While the caller is still speaking, a small predictor guesses the read-only lookup the turn will need (for example, "which slots are free tomorrow morning") and starts it. When the turn finishes, the result is used only if the real request has exactly the same arguments.

**27. How do you make sure it never changes an answer?**
Four rules, each with a test:
- Only read-only tools are ever speculated.
- A result is used only for byte-identical arguments.
- Results expire after 4 seconds and can be used once.
- Any write cancels everything pending.

A test checks that the transcript is identical with speculation on and off.

**28. How much time does it save?**
In the benchmark, the median reply on read turns fell from 236 ms to 158 ms (32.7%), with a 46.3% hit rate. These are engine-side times measured with mock speech providers. A real recogniser and voice add one to two seconds that speculation does not remove.

**29. What does a wrong guess cost?**
A little wasted work, never a wrong answer. At most 2 speculations run at once and 3 per turn. A wasted one is a cheap database read.

## Part 5. Pramaan Ledger (proving what was agreed)

**30. What is in a receipt?**
- The action and its details (service, date, time, doctor).
- The agent's exact read-back question and the caller's exact reply, with timings.
- A SHA-256 hash of all this, chained to the previous receipt's hash.
- An Ed25519 signature.

Every day's receipts are also combined into a Merkle root.

**31. What does a receipt prove?**
That this exact booking was made after this exact question was answered with this exact reply, and that nothing in it changed afterwards. It does not prove the booking still stands. A later receipt can cancel or move it. That is why the receipt page now reads the rest of the chain and says "This booking was cancelled" when a later cancel receipt names it.

**32. How can a customer check a receipt without trusting you?**
The verify page (`/verify`) downloads the shop's receipts and public key. It rebuilds every hash and checks every signature in the customer's own browser. Editing any field locally marks that receipt BROKEN and every receipt after it.

**33. What stops the agent from booking without consent?**
The ledger refuses to seal a write that has no confirmation proof, and the write happens only with the seal. In every benchmark configuration, every seed and every attack, 0 unconfirmed writes were accepted.

**34. Why Ed25519?**
Small keys and signatures, fast, deterministic (no random nonce that can be reused by mistake), and easy to check in a browser with TweetNaCl.

**35. Personal data and an unchangeable ledger: isn't that a conflict with the DPDP Act?**
Names and numbers inside receipts are encrypted with a per-customer key kept outside the chain. To erase a customer, the key is deleted (crypto-shredding). The hashes and signatures still verify, but the personal fields can no longer be read (`engine/haanji/pramaan/vault.py`).

## Part 6. Conversation and safety

**36. Why a rule-based policy instead of an LLM?**
- Every decision is reproducible, so a mistake is a bug we can fix, not bad luck.
- The ledger can audit it.
- It runs in microseconds.

In our run the policy reached the expected outcome in 44 of 44 scenarios, and Gemini 3.5 Flash-Lite in 27 of 44.

**37. What happens in an emergency?**
Chest pain, breathing trouble, fainting, heavy bleeding or a child's high fever trigger an emergency rule. The first thing the caller hears is "call 108 or go to the nearest hospital", at any hour. A transfer is never promised. If the clinic is closed, the caller is told so and the owner gets an urgent callback. The call shows as URGENT at the top of the owner's screen, and the owner's phone gets an "URGENT" notification.

**38. What will the agent refuse to do?**
Diagnose, name or prescribe medicine, interpret reports, promise results, or quote prices outside the catalogue. It says so in the shop's own words and offers a slot, and the call continues (`engine/haanji/guardrails.py`, plus each pack's own rules).

**39. How does it understand dates and times like "saade das baje" or "parso shaam"?**
With a small deterministic parser in `nlu.py`. It covers relative days, weekday names, "15 tarikh", parts of the day and Hindi fractions ("sava", "saade", "paune"). Every phrasing that once went wrong became a test.

**40. Who is allowed to cancel a booking?**
Whoever the channel vouches for: the phone network's caller ID, or the WhatsApp sender. A number typed into the web page proves nothing, so there the agent asks for the booking's confirmation code. It reads the booking back ("kal subah 9 baje Dr Verma ke saath wali booking cancel kar dun?") and cancels only after a yes.

**41. Does it answer English callers in English?**
Yes. In the product packs, a caller who writes in English gets English: offers, the read-back with the fee, the confirmation, cancelling, and the shop's FAQ answers (each FAQ in the pack has an `a_en`). Hinglish callers are unchanged.

**42. What if the caller asks for a doctor who doesn't work there, or something the clinic doesn't offer?**
It says so ("Dr Sharma hamare yahan nahi hain") and lists the departments. If three answers in a row name no doctor, it takes the caller's name and number so reception can call back, instead of looping.

**43. Can a caller's surname confuse it?**
It used to. "Rahul Verma" once switched the booking to Dr Verma. Now a name never picks the doctor, and a doctor who does not offer the service is explained ("Dr Mehta General Physician hain; dental checkup Dr Sheikh aur Dr Iyer dekhte hain").

## Part 7. Product features

**44a. What if a student or parent sounds in distress?**
The coaching pack has its own emergency rule (`emergency.distress`). The reply gives the Tele-MANAS helpline (14416, free, 24 hours) and 112 if there is danger, asks them not to leave the student alone, and alerts the senior counsellor. It never promises a transfer.

**44. What does the token queue do?**
One queue per doctor per day. Reception checks patients in, adds walk-ins and calls the next patient. Tokens look like `GP-07`. A waiting-room TV page shows only tokens and doctors, never names or numbers, and says when the clinic opens if it is closed. Callers can ask "mera number kab aayega".

**45. What does the patient get after booking?**
A card on `/talk` and the same details on WhatsApp:
- the confirmation code, the date and time
- the fee and how to pay
- when to arrive and their token's department code
- the address with a map link, and what to bring
- how to change the booking
- a calendar file with a reminder, and the receipt link

**46. What does the owner see on "Today"?**
- Calls today.
- Active bookings and their value, plus how many were cancelled.
- Who needs a callback (urgent first), and missed calls recovered.
- Cost per call against a receptionist's cost, and words fixed by Bhasha.
- An hourly chart, plus a "Right now" panel of live calls with an "Answer yourself" button.

**47. How does sign-in work, and is it secure?**
- Email and password (at least 10 characters), Google, codes by email (sent through Brevo, because Render's free plan blocks SMTP) or WhatsApp, and optional authenticator-app two-step codes.
- Sign-in is rate-limited, and tokens can be revoked on every device.
- Sign-ins, resets and the owner's changes are written to an audit log.

**48. Is there a reminder?**
Yes. A WhatsApp reminder goes the evening before, and the patient can reply "2" to cancel. The reminder text is the question and the reply is the answer, so the cancellation is sealed in the ledger like any other.

## Part 8. Evaluation and honesty about numbers

**49. How did you test it?**
- More than 800 automated engine tests (unit, property and integration) and more than 900 console tests.
- 44 scripted call scenarios over ten packs in seven languages, plus 15 product scenarios.
- A noise experiment and a load test.
- A real-recogniser pilot.
- Browser checks for layout and accessibility.

CI runs the tests and scenarios on every push.

**50. Your team wrote the scenarios and they all pass. Isn't that circular?**
Partly, and the report says so: a harness written by the authors measures the authors' assumptions. To counter it, we review the project ourselves as a patient, an owner and a professor. Every phrasing that failed in those reviews (29 Oct, 18 Dec) became a test before it was fixed. The scripts are not a held-out set. Volunteer recordings and a user study are the planned held-out data.

**51. What is the single most important number?**
Zero: unconfirmed writes accepted, in every configuration, every seed and every attack.

**52. What does a call cost?**
The engine's cost model puts an AI-answered call at about ₹3 against about ₹9 for a part-time receptionist at the same volume. The model's rates are in `insights.py`, and the owner can change the salary figures in Settings.

**53. How does it scale?**
One process handled 50 concurrent scripted callers with no errors (p50 6 ms, p95 about 186 ms for a turn's HTTP round trip). At real scale, the vendors' speech round trips matter more than the engine.

**54. What are the threats to validity?**
- The noise model is ours.
- Latencies are engine-side.
- The callers are scripted.
- Few seeds.
- The real-recogniser pilot used synthetic voices, not real patients.

Each is written down in REPORT §8 with what was done about it.

## Part 9. Deployment and operations

**55. How is it deployed?**
The engine runs on Render from `render.yaml` (Docker), and every push to `main` redeploys it. The console is on Vercel. The database is Postgres on Neon. Secrets live only in the Render dashboard or a local `.env`, never in git; a secret scanner (gitleaks) runs in CI.

**56. What does the CI check?**
- Engine tests on SQLite and on Postgres, and the 44 scenarios.
- README numbers kept in step with the results.
- Console type-check, tests and build.
- CodeQL, a secret scan, and a dependency audit (`npm audit`, `pip-audit`).
- The documentation site build.

**57. What happens when a vendor is down?**
- The dialogue falls back to the deterministic policy.
- A failed receipt message or calendar push never blocks the call.
- WhatsApp retries are de-duplicated.
- The help bot falls back from Claude to Gemini to a built-in FAQ.

**58. The free server sleeps. Is that a problem?**
Render's free plan sleeps after 15 idle minutes, and the first visit then takes about 30–60 seconds. Scheduled pings help keep it awake. The console shows a "waking up" screen instead of an error.

## Part 10. Limitations and future work

**59. What doesn't work yet?**
- WhatsApp uses Meta's test number until the business is verified.
- No live phone number is connected.
- English covers booking and the FAQ; Hindi in Devanagari script is not yet a reply language.
- Payments are a mock until Razorpay keys are added.
- Prices on the plans page are "on request".
- There is no study yet with real patients.

**60. What would you do with six more months?**
- Real recordings and a user study.
- A recogniser that understands Hinglish natively.
- A speculation predictor trained on real calls.
- A live phone line measured end to end.
- Replies in Devanagari script, and more Indian languages in the product packs.
- A real payment provider.

## Part 11. The reviewer's hard questions

**61. Your headline is 30.7% → 0.96%, but the Whisper pilot shows about a tenth. Which should a clinic expect?**
The Whisper number, today: 33.8% → 29.2% on 300 recorded lines. The synthetic number shows what the repair can do when the recogniser's mistakes are sound-alike swaps. The real one shows those are only part of the mistakes. The bigger real gain came from giving the recogniser the shop's vocabulary up front, which halved errors to 15.1%. The landing page now shows both numbers.

**62. Speculation saves about 78 ms, but a real voice adds one to two seconds. Does it still matter?**
It saves 78 ms at the median on read turns, engine-side. On a real line that is a small part of the total, and we say so. It matters more as the speech layer gets faster, and it never changes an answer, so it is cheap to keep. The honest claim is "lower engine latency with no risk", not "a fast phone call".

**63. A cancelled booking showed "VALID … Appointment booked". What does a receipt prove?**
That the booking was made exactly as confirmed and has not been edited. It does not prove the booking still stands. The current state is read by following the chain: a later `cancel_appointment` or `reschedule_appointment` receipt names the booking. The receipt page now does this and shows "This booking was cancelled" with a link to the cancel receipt.

**64. The operator holds the signing key. What stops them re-signing a rewritten chain?**
Each day's Merkle root is signed and published outside the server, in a public transparency branch on GitHub, at 21:15 IST. A chain rewritten afterwards no longer matches the published roots, and anyone can check that. Before publication, the operator could rewrite that day's receipts, so publishing more often or with outside witnesses is the next step.

**65. Walk us through the emergency path. Why did the console once say "wants staff"?**
The clinic's chest-pain rule was named `clinic.chest`. The after-hours logic and the console's URGENT label only looked for rules named `emergency.*`, so the call got the normal transfer line and a grey label. The rules are now `emergency.chest`, `emergency.breathing` and `emergency.child_fever`. The first sentence is always 108 or the nearest hospital, and closed hours say so.

**66. Browsers don't give word confidence. What keeps a repair safe on typed or browser speech?**
For typed text, a word the shop's vocabulary or the common-word list already knows is marked confident and is never touched. Only unknown words can be repaired, and only to a close sound match. On Whisper we measured that the confidence gate added little; the sound-match condition and the guards carry the safety.

**67. Why rules rather than an LLM, and what may Claude decide when it is on?**
A model can choose words and which read-only tool to call. It cannot write: any booking or cancellation becomes the same read-back question the policy asks, and the ledger needs the caller's yes to that exact question. In the ablation the policy scored 44/44 and Gemini 27/44 (`research/llm_ablation.json`).

**68. An 8-character code shows a patient's name. Is that safe?**
The code is 8 hex characters, about 4.3 billion values. Public reads are rate-limited (600 GET requests a minute per client). The page shows only that booking. Erasing a customer deletes their key, so the name is gone even from old receipts. A longer code or a second factor would be the next step for a real clinic.

**69. Each idea exists elsewhere. What is new?**
The combination, and that each part is measured:
- a repair tied to the shop's own vocabulary with a stated no-harm rule;
- speculation that provably never changes an answer;
- a receipt that binds the caller's own words and refuses writes without them.

We found no product that does all three together for Indian small businesses (docs/competitors.md).

**70. Which part did each of you build?**
Answer from your own work. Each of you should prepare two or three sentences on the part you can explain in depth. The git history shows every change and its author.

## Part 12. Quick definitions

**71. Hash chain:** each record includes the hash of the one before, so changing any record breaks every later link.
**72. Merkle root:** one hash that summarises a whole day's receipts; publishing it pins the day.
**73. Ed25519:** a modern digital-signature scheme on an elliptic curve.
**74. Entity error rate:** how often the words that matter (service, doctor, place) are wrong. It is a better measure here than word error rate.
**75. p50 / p90:** the median and the 90th-percentile time.
**76. Crypto-shredding:** deleting the key that encrypted some data, so the data can never be read again.
**77. DPDP Act:** India's Digital Personal Data Protection Act, 2023.
**78. Deterministic policy:** the same input always gives the same decision.
