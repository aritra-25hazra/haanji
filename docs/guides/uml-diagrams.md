# HaanJi UML diagrams

<p class="byline">Aritra Hazra · Prabhav Upadhyay · Anuj Uniyal · version 1.3 · 19 December 2026</p>

Examiners ask for these five diagrams most often. Each one is drawn from the real code, and the class and
method names are the ones in the files. Under each diagram: how to read it, and one line to say about it in a viva.

## 1. Use case diagram: who does what

```mermaid
flowchart LR
  P[/"Patient, student or parent"\]
  O[/"Clinic owner or receptionist"\]
  V[/"Anyone with a receipt code"\]
  subgraph HaanJi
    direction TB
    U1(["Book an appointment"])
    U2(["Ask a question: fees, timings, address"])
    U3(["Cancel or reschedule a booking"])
    U4(["Ask 'mera number kab aayega'"])
    U5(["Report an emergency"])
    U6(["See Today's calls and bookings"])
    U7(["Run the token queue"])
    U8(["Take over a live call"])
    U9(["Verify a receipt"])
  end
  P --- U1 & U2 & U3 & U4 & U5
  O --- U6 & U7 & U8
  V --- U9
  U5 -. "alerts as URGENT" .-> U6
  U1 -. "creates a receipt" .-> U9
```

**How to read it.** The shapes on the left are the actors, the people outside the system. The rounded boxes inside "HaanJi" are the things they can do with it. A dotted arrow means one use case leads to another. An emergency shows up on the owner's Today screen as URGENT, and every booking creates a receipt anyone can verify.

**Say in the viva:** "There are three actors: the caller, the owner, and anyone holding a receipt code. The caller never needs an account."

## 2. Deployment diagram: where it runs

```mermaid
flowchart TB
  subgraph Users
    B[Browser: /talk, /whatsapp, /verify]
    W[WhatsApp app]
    Ph[Phone call]
    OB[Owner's browser]
  end
  subgraph Vercel
    C[Console: React + TypeScript<br/>haanji-kappa.vercel.app]
  end
  subgraph Render
    E[Engine: Python FastAPI in Docker<br/>haanji-engine.onrender.com]
  end
  N[(Neon Postgres<br/>bookings, calls, receipts)]
  M[Meta WhatsApp / Twilio]
  BR[Brevo: email codes]
  G[Gemini: help bot]
  GH[GitHub: CI and daily<br/>transparency log]
  OB --> C
  C -- "/engine/* rewrite" --> E
  B --> E
  W --> M --> E
  Ph -. "Twilio / Exotel stream (ready, not connected)" .-> E
  E --> N
  E --> BR
  E --> G
  E -- "daily Merkle root" --> GH
```

**How to read it.** The boxes are machines or services, and the arrows show who calls whom. The owner's console runs on Vercel and forwards every `/engine/...` request to the engine on Render. The engine is the only part that touches the database and the outside services. The phone line is drawn dotted because the code is ready but no number is connected.

**Say in the viva:** "Two deployable parts, the console and the engine, plus a managed Postgres. Everything else is a vendor reached through one adapter each."

## 3. Class diagram: the core of a call

```mermaid
classDiagram
  class CallSession {
    +ctx: ConversationContext
    +open(phone, verified)
    +handle_text_turn(text)
    +handle_utterance(utterance)
    +finish() CallReport
  }
  class DialoguePolicy {
    +absorb(text, ctx)
    +plan(text, ctx) LLMTurn
    +after_tools(text, ctx, results) LLMTurn
    +greeting(customer) str
  }
  class ConversationContext {
    +service, date, time, staff
    +customer_name, customer_phone
    +pending_confirmation
    +outcome: Outcome
  }
  class BhashaBridge {
    +hints() list
    +correct(transcript) CorrectedTranscript
  }
  class TenantLexicon
  class Guard {
    +check(text) Verdict
  }
  class SpeculationEngine {
    +on_partial(partial, ctx)
    +on_write()
  }
  class IntentPredictor
  class ToolRegistry {
    +register(tool)
    +execute(name, args)
    +is_read_only(name) bool
  }
  class Tool
  class LocalBackend {
    +availability(...)
    +book(...) Booking
    +cancel(tenant, booking_id)
    +find_booking(tenant, phone, code)
    +search_knowledge(tenant, query)
  }
  class Ledger {
    +append(...) Receipt
    +receipts(tenant) list
    +by_code(tenant, code) Receipt
  }
  class Receipt
  class ConfirmationProof
  class Pack {
    +services, staff, departments, hours, visit
    +service(name)
    +department_of(person)
  }
  class TokenQueue {
    +check_in(booking_id)
    +call_next(staff)
    +display()
    +position(phone)
  }
  CallSession *-- ConversationContext
  CallSession --> DialoguePolicy
  CallSession --> BhashaBridge
  CallSession --> Guard
  CallSession --> SpeculationEngine
  CallSession --> ToolRegistry
  BhashaBridge --> TenantLexicon
  SpeculationEngine --> IntentPredictor
  ToolRegistry o-- Tool
  Tool --> LocalBackend
  Tool --> Ledger
  Ledger --> Receipt
  Receipt --> ConfirmationProof
  DialoguePolicy --> Pack
  DialoguePolicy --> LocalBackend
  TokenQueue --> LocalBackend
```

**How to read it.** Each box is a class: its name, then a few of its fields and methods. A filled diamond (`*--`) means "is made of and lives with": a call owns its context. A hollow diamond (`o--`) means "holds a collection of": the registry holds tools. A plain arrow means "uses". `CallSession` (in `pipeline.py`) sits in the middle and uses the three contributions: `BhashaBridge`, `SpeculationEngine`, and `Ledger` (through the tools).

**Say in the viva:** "One `CallSession` per call. The policy decides, the tools act, and only the ledger can let a write through."

## 4. Sequence diagram: booking an appointment

```mermaid
sequenceDiagram
  actor Caller
  participant S as CallSession
  participant B as BhashaBridge
  participant G as Guard
  participant P as DialoguePolicy
  participant T as Tools
  participant L as Ledger
  participant D as Database
  Caller->>S: "kal subah ka time mil jayega"
  S->>B: correct(words)
  B-->>S: corrected text
  S->>G: check(text)
  G-->>S: ALLOW
  S->>P: plan(text)
  P-->>S: call check_availability
  S->>T: check_availability(service, kal, morning)
  T->>D: free slots?
  D-->>T: 9:00 Dr Mehta, 9:15 Dr Mehta
  T-->>P: result
  P-->>Caller: "Kal subah 9 baje khaali hai, Dr Mehta ke saath. Chalega?"
  Caller->>S: name and number
  P-->>Caller: read-back with the fee, "Confirm kar dun?"
  Caller->>S: "haan"
  S->>T: book_appointment(...)
  T->>L: seal(action, question, caller's "haan")
  L-->>T: receipt, code 6174-4393
  T->>D: write the booking
  T-->>Caller: "Ho gaya … Confirmation code 6174-4393"
```

**How to read it.** Time runs from top to bottom. Each vertical line is one part of the system, a solid arrow is a call, and a dashed arrow is the answer. Two things to point at. The guard runs before the policy, so an emergency never reaches the booking logic. The booking is written only after the ledger has sealed the receipt with the caller's "haan".

**Say in the viva:** "Nothing is written to the database until the ledger holds the caller's yes to the exact read-back."

## 5. Activity diagram: what the agent does with one sentence

```mermaid
flowchart TD
  A(["The caller says one sentence"]) --> B["Bhasha corrects the shop's words"]
  B --> C{"An emergency?"}
  C -- yes --> C1["Say: call 108 or go to the nearest hospital.<br/>Mark URGENT and tell the owner. End the call."]
  C -- no --> D{"Medicine or diagnosis?"}
  D -- yes --> D1["Refuse politely, offer a slot"]
  D -- no --> E{"Waiting for a yes?"}
  E -- "haan" --> E1["Seal the receipt, then book or cancel.<br/>Give the confirmation code."]
  E -- "nahi" --> E2["Ask for another time"]
  E -- no --> F{"Cancel or reschedule?"}
  F -- yes --> F1["Ask the number, then the code.<br/>Read the booking back."]
  F -- no --> G{"A question?"}
  G -- yes --> G1["Answer from the shop's FAQ"]
  G -- no --> H{"Do we know the service, the day,<br/>the slot, the name and number?"}
  H -- "something missing" --> H1["Ask only for what is missing.<br/>No slot that day: offer the next open day."]
  H -- "all known" --> H2["Read back service, day, time, doctor, fee.<br/>Ask: Confirm kar dun?"]
```

**How to read it.** Start at the top: every sentence the caller says follows the arrows down to exactly one action, and the agent then waits for the next sentence. A diamond is a decision, and a rectangle is an action. Safety comes first (emergency, then refusals), then a pending yes/no, then cancelling, questions, and finally the booking steps. Each step asks only for what is still missing. This is the order of `DialoguePolicy.plan` in `policy.py`.

**Say in the viva:** "The policy is a fixed order of checks, so the same sentence in the same state always gets the same reply. That makes every bug reproducible."
