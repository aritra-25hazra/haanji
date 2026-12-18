/** The engine's JSON, exactly as /engine/api/* returns it (docs/console-api.md). */

export interface Status {
  name: string;
  version: string;
  default_pack: string;
  packs: string[];
  console_url?: string;
  public_url?: string;
  whatsapp?: {
    configured: boolean; number: string | null; last_send?: { delivery?: { status?: string; code?: number | string } };
    /** meta (WhatsApp Cloud API) or twilio (the Sandbox until Meta verifies the business). */
    provider?: "meta" | "twilio" | "none"; join_code?: string | null; join_link?: string | null; sandbox?: boolean;
  };
  digest?: { owner_configured: boolean; hour_ist: number };
  /** Sign-in: whether it is on, and whether 'Continue with Google' is offered. */
  auth?: { enabled: boolean; google?: boolean; email_codes?: boolean };
  /** A public server with sign-in off: the console's destructive operations are refused (403). */
  demo_readonly?: boolean;
  google?: { configured: boolean; connected: string[] };
  phone?: { configured: boolean; number: string | null };
  privacy?: { retention_days: number; consent: boolean };
  backup?: { s3: boolean; restore_from: boolean };
  /** The WhatsApp number a buyer can message for a demo (HAANJI_SALES_WHATSAPP). */
  sales_whatsapp?: string | null;
  /** Who answers calls: the built-in rules, or a hosted model (no secrets). */
  dialogue?: { provider: "rules" | "gemini" | "claude" | string; model: string | null };
  /** Where the records live: a database that survives restarts, or the server's own disk. */
  storage?: "postgres" | "local" | string;
}

export interface PrivacyRequest {
  request_id: string;
  kind: "export" | "erase" | string;
  status: "DONE" | "PENDING" | "ERASED" | "REJECTED" | string;
  shown: string;
  requested_at: string;
  decided_at: string | null;
  result: Record<string, number | boolean>;
}

export type Role = "owner" | "staff";

export interface User {
  phone: string;
  role: Role | string;
  packs: string[];
  name: string;
  email?: string | null;
}

export interface DraftRequest {
  business_name: string;
  business_type: string;
  language: string;
  agent_name: string;
  staff_role?: string;
  greeting?: string;
  closing?: string;
  staff: string[];
  hours: Record<string, [string, string] | null>;
  services: { name: string; duration_min: number; price_inr: number | null; staff: string[]; aliases: string[] }[];
  places: string[];
}

export interface Draft {
  pack_id: string;
  yaml: string;
  problems: string[];
  exists: boolean;
}

export interface Insights {
  tenant_id: string;
  generated_at: string;
  calls_total: number;
  calls_today: number;
  calls_yesterday?: number;
  outcomes: Record<string, number>;
  by_hour: { hour: string; calls: number; booked: number }[];
  bookings_confirmed: number;
  /** made by today's calls and cancelled since (engine 1.3+) */
  bookings_cancelled?: number;
  revenue_booked_inr: number;
  leads_open: number;
  missed_calls: { total: number; recovered: number };
  corrections_total: number;
  speculation: { started: number; hits: number; hit_rate: number };
  cost: { ai_per_call_inr: number; receptionist_per_call_inr: number };
  insights: string[];
}

/** How a call ended. REFUSED (1.1): the agent declined and the caller went no further. */
export type Outcome =
  | "BOOKED" | "RESCHEDULED" | "FAQ_ANSWERED" | "LEAD_CAPTURED" | "HANDED_OFF"
  | "REFUSED" | "ABANDONED" | "CANCELLED" | "IN_PROGRESS";

export const OUTCOMES: Outcome[] = [
  "BOOKED", "RESCHEDULED", "FAQ_ANSWERED", "LEAD_CAPTURED", "HANDED_OFF", "REFUSED", "ABANDONED", "CANCELLED", "IN_PROGRESS",
];

/** One row of the engine's `calls` table. */
export interface CallRow {
  call_id: string;
  tenant_id?: string;
  channel: string;
  phone: string | null;
  started_at: string;
  ended_at?: string | null;
  outcome: string | null;
  corrections: number;
  spec_started?: number;
  spec_hits: number;
  latency_p50: number | null;
  turns_json: string;
  receipts_json: string;
}

export interface Correction {
  from_token: string;
  to_surface: string;
  asr_confidence: number;
  ngram?: number;
  key?: string;
  to_key?: string;
}

/** One element of `turns_json`. */
export interface Turn {
  heard: string;
  corrected: string;
  said: string;
  tools: string[];
  speculation_hits: string[];
  guard: string | null;
  latency_ms: number | null;
  interrupted: boolean;
  corrections: Correction[];
  spans?: Span[];
}

export interface Span {
  name: string;
  ms: number;
  speculated?: boolean;
  ok?: boolean;
  detail?: string;
}

export interface Ops {
  pack: string;
  calls: number;
  turns: number;
  slo: { target_ms: number; p50: number; p90: number; p95: number; max: number; within: number; tool_turn_p90: number };
  histogram: { bucket: string; turns: number }[];
  spans: { name: string; n: number; p50: number; p90: number }[];
  speculation: { started: number; hits: number; wasted: number };
  counters: { rate_limited: number; auth_denied: number; unconfirmed_refused: number; adapter_fallbacks: number; events: number };
  live_sessions: number;
  uptime_s: number;
  providers: { stt: string; llm: string; tts: string };
  latest_call: { call_id: string; started_at: string; outcome: string | null; turns: Turn[] } | null;
}

export interface ExportReceipt {
  seq: number;
  action: string;
  action_args: string;
  short_code?: string;
  transcript_excerpt?: string;
  [key: string]: unknown;
}

export interface Export {
  tenant_id: string;
  algorithm: string;
  public_key: string;
  exported_at: string;
  receipts: ExportReceipt[];
}

export interface VerdictRow { seq: number; action: string; code: string; ok: boolean | null; reason: string | null }
export interface Verdict { ok: boolean; checked: number; firstBrokenSeq: number | null; reason: string | null; rows: VerdictRow[] }

export interface LexEntry {
  surface: string;
  entry_type: "SERVICE" | "STAFF" | "PLACE" | "BRAND" | "PHRASE";
  variants: string[];
  keys: string[];
  weight: number;
}
export interface Lexicon {
  pack: string;
  version: number;
  entries: LexEntry[];
  probe?: { text: string; key: string; matches: string[] };
}

export interface PackSummary {
  pack_id: string;
  display_name: string;
  version: number;
  language: string;
  services: number;
  staff: number;
  scenarios: number;
  issues: string[];
}

export interface Digest {
  pack: string;
  text: string;
  to: string | null;
  whatsapp_configured: boolean;
  hour_ist: number;
}

export interface Anchor {
  tenant_id: string;
  day: string;
  first_seq: number;
  last_seq: number;
  merkle_root: string;
  signature: string;
}

export interface Anchors {
  tenant_id: string;
  public_key: string;
  anchors: Anchor[];
  pending_days: string[];
}

export interface LiveEvent {
  seq: number;
  kind: "session.started" | "partial" | "turn" | "session.ended" | "session.takeover" | "session.handback" | string;
  at: string;
  sid?: string;
  pack?: string;
  channel?: string;
  phone?: string | null;
  greeting?: string;
  text?: string;
  heard?: string;
  corrected?: string;
  reply?: string;
  corrections?: { from_token: string; to_surface: string }[];
  tools?: string[];
  speculation_hits?: string[];
  receipts?: string[] | number;
  guard?: string;
  latency_ms?: number;
  outcome?: string | null;
  call_id?: string;
  turns?: number;
  human?: boolean;
  awaiting_human?: boolean;
  by?: string;
}

export interface CustomerRecord {
  pack: string;
  phone: string;
  bookings: { booking_id: string; service: string; date: string; time: string; status: string }[];
  leads: unknown[];
  calls: { call_id: string; started_at: string; outcome: string | null }[];
  whatsapp_messages: number;
  receipts: { code: string; action: string; occurred_at: string; pii_readable: boolean }[];
  erased: boolean;
}

export interface LiveSession {
  sid: string;
  pack: string;
  channel: string;
  phone: string | null;
  human: boolean;
  turns: number;
  last_caller: string;
  idle_s: number;
}

// ── phase G: the receptionist's desk ────────────────────────────────────────

export type BookingStatus = "CONFIRMED" | "CANCELLED" | "NO_SHOW" | "COMPLETED";
/** The `status=` filter: one status, or everything. */
export type BookingFilter = BookingStatus | "ALL";

/** One row of GET /api/bookings. Staff see `phone` masked ("…3210"). */
export interface Booking {
  booking_id: string;
  service: string;
  staff: string;
  date: string;              // YYYY-MM-DD
  time: string;              // HH:MM
  duration_min: number;
  customer_name: string;
  phone: string;
  status: BookingStatus;
  receipt_code: string;
  created_at: string;
  paid: boolean;
  deposit_inr: number;
  payment_link: string | null;
  reminder_sent_at: string | null;
}

/** One row per number, GET /api/customers. */
export interface Customer {
  phone: string;
  name: string;
  last_service: string | null;
  last_visit: string | null;
  visits: number;
  bookings: number;
  no_shows: number;
}

/** GET/PUT /api/settings — the pack's knobs, defaults filled in. */
export interface Settings {
  reminders_on: boolean;
  reminder_hour_ist: number;
  reminder_day_before: boolean;
  deposit_inr: number;
  waitlist_on: boolean;
  digest_hour_ist: number;
  language_script: "latin" | "devanagari" | string;
  /** The language of the owner's evening digest. */
  owner_language?: "hi" | "en" | string;
  receptionist_monthly_inr?: number;
  receptionist_calls_per_month?: number;
}

export type WaitlistStatus = "WAITING" | "OFFERED" | "BOOKED" | "EXPIRED";

export interface WaitlistEntry {
  entry_id: string;
  phone: string;
  name: string;
  service: string;
  date: string;
  period: string;
  created_at: string;
  offered_at: string | null;
  status: WaitlistStatus;
}

export type PaymentStatus = "CREATED" | "PAID" | "FAILED" | "EXPIRED";

export interface Payment {
  payment_id: string;
  booking_id: string;
  amount_inr: number;
  status: PaymentStatus;
  link: string;
  created_at: string;
  paid_at: string | null;
  /** The caller's number (masked for staff) and the booking's receipt code, when the engine sends them. */
  phone?: string | null;
  receipt_code?: string | null;
}

// ── the token queue (engine/haanji/token_queue.py) ─────────────────────────
export interface QueueToken {
  token_id: string; label: string; staff: string; department: string | null; number: number;
  kind: "booked" | "walkin"; booking_id: string | null; service: string | null;
  name: string | null; phone: string | null; status: "waiting" | "serving" | "done" | "no_show";
  created_at: string; called_at: string | null; done_at: string | null;
}
export interface QueueLine {
  staff: string; department: string | null; code: string; serving: QueueToken | null;
  waiting: QueueToken[]; done: number; no_show: number; avg_minutes: number;
}
export interface QueueView { day: string; lines: QueueLine[]; to_check_in: Booking[]; as_of?: { day: string; time: string } }
