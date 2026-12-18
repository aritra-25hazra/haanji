"""The dialogue policy: what the agent decides to do next.

This is deliberately a deterministic state machine rather than a prompt. Three
reasons, all of which matter for a system that takes real bookings:

* every decision is reproducible, so a regression in the demo is a bug and not
  a sampling accident;
* the policy is the thing the Pramaan Ledger audits, and an audit trail over a
  non-deterministic decision-maker is worth much less;
* it runs in microseconds, which is what leaves room in the latency budget for
  the parts that genuinely need a model.

A hosted language model can be dropped in behind :class:`MockLLM` without the
rest of the engine changing, because the policy already speaks in tool calls.
"""
from __future__ import annotations
import re
from typing import Any

from . import nlu
from .adapters import LLMTurn
from .backend.local import LocalBackend
from .models import ConversationContext, Outcome, ToolCall, ToolResult
from .speak import CALLER_LANG, phrase, rupees, spoken_date, spoken_time
from .vertical import Pack

GOODBYE = nlu.FAREWELL_WORDS
MORE_HELP = "Aur kuch puchna tha?"
PERIOD_WORD = {"morning": "subah", "afternoon": "dopahar", "evening": "shaam"}
_CODE = re.compile(r"\b([0-9A-Fa-f]{4})[\s-]?([0-9A-Fa-f]{4})\b")
# "Dr Sharma", "doctor Sharma", "Ms Rao": a person the caller asks for by name.
_HONORIFIC = re.compile(r"\b(dr\.?|doctor|mr\.?|ms\.?|mrs\.?|miss)\s+([a-z]+)\b", re.IGNORECASE)
_NOT_A_NAME = {"ko", "se", "ka", "ki", "ke", "sahab", "saheb", "sahib", "ji", "ne", "dikhana", "dikhani", "chahiye",
               "hai", "hain", "aaj", "kal", "wala", "wali", "sab", "kaun", "kaunse", "kaunsa", "milna", "please",
               "appointment", "booking", "the", "for", "kab", "kitne", "abhi", "available", "aap", "mujhe"}
# "Dr Mehta kab milenge / baithte hain / free hain": a question about a doctor's free time.
_WHEN_FREE = {"milenge", "milegi", "baithte", "baithti", "aate", "aati", "available", "free", "khaali", "kab"}
_UNSURE = {"pata", "maloom", "malum", "sure", "idea", "samajh"}
_WEEKDAY_WORDS = {"monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday",
                  "somvar", "somvaar", "mangalvar", "mangalvaar", "budhvar", "budhvaar", "guruvar", "guruvaar",
                  "shukravar", "shukravaar", "shanivar", "shanivaar", "ravivar", "ravivaar", "itvaar", "itwar"}
_HOURS_WORDS = {"timing", "timings", "hours", "baithte", "baithti", "tak"}
_PRICE = {"fees", "fee", "price", "charge", "charges", "kitni", "rate", "cost", "daam", "paisa", "paise"}
_FILLER = {"mujhe", "mera", "meri", "mere", "hai", "hain", "ke", "ka", "ki", "ko", "liye", "se", "aur", "bhi",
           "please", "ji", "i", "want", "to", "a", "an", "the", "for", "my", "need", "doctor", "dr"}


def _spoken_service(name: str | None) -> str:
    """'jee demo class' read back as 'JEE demo class'."""
    return re.sub(r"\b(jee|neet|cbse|icse|ib|rct|bp)\b", lambda m: m.group(1).upper(), name or "")


def _spoken_time(hhmm: str, lang: str = "hinglish") -> str:
    return spoken_time(hhmm, lang)


def _spoken_date(iso_or_token: str, backend: LocalBackend, lang: str = "hinglish") -> str:
    return spoken_date(iso_or_token, backend.today, backend.resolve_date, lang)


class DialoguePolicy:
    def __init__(self, pack: Pack, backend: LocalBackend, tenant_id: str):
        self.pack = pack
        self.backend = backend
        self.tenant_id = tenant_id
        self.aliases = pack.service_aliases()
        self.lang = pack.language

    def _p(self, key: str, default: str) -> str:
        return phrase(self.lang, key, default)

    # ------------------------------------------------------------------ setup
    def greeting(self, customer: dict | None = None) -> str:
        """The opening line. A returning caller is greeted by name — their
        number reached us with the call, so the lookup costs nothing."""
        if customer and customer.get("name"):
            first = str(customer["name"]).split()[0]
            base = self.pack.persona.greeting
            opener = base.split(".")[0] if "." in base else base
            line = f"{opener}. {first} ji, wapas swagat hai!"
            if customer.get("upcoming"):
                u = customer["upcoming"]                  # still to come: never "pichhli baar"
                line += " " + self._p("upcoming", "Aapki {when} {staff} ke saath booking hai.").format(
                    when=f"{_spoken_date(u['date'], self.backend, self.lang)} {_spoken_time(u['time'], self.lang)}",
                    staff=u["staff"])
            elif customer.get("last_service"):
                line += f" Pichhli baar {customer['last_service']} karaya tha."
            return self._with_ai_note(line + " Aaj kya madad karun?")
        return self._with_ai_note(self.pack.persona.greeting)

    def _with_ai_note(self, greeting: str) -> str:
        """The pack's greeting with its AI note after the first sentence, unless
        the greeting already says so or the pack switched the note off."""
        note = self._p("ai_note", self.pack.persona.ai_note) if self.pack.persona.ai_note else ""
        if not note or "AI" in greeting:
            return greeting
        first, dot, rest = greeting.partition(". ")
        return f"{first}. {note} {rest}".strip() if dot else f"{greeting} {note}"

    def closing(self) -> str:
        if CALLER_LANG.get() == "english" and self.lang == "hinglish":
            return phrase("english", "closing", self.pack.persona.closing)
        return self.pack.persona.closing

    # -------------------------------------------------------------- listening
    def _fresh_look(self, ctx: ConversationContext) -> None:
        """Something that decides the slot changed: forget the offered slots
        and any time we had already checked."""
        ctx.time = None
        ctx.last_offered_slots = []
        ctx.flags.pop("time_checked", None)
        ctx.flags.pop("party_plan", None)
        ctx.flags.pop("period_relaxed", None)

    def absorb(self, text: str, ctx: ConversationContext) -> None:
        """Fold whatever the caller just said into the state of the call."""
        service = nlu.match_service(text, self.aliases) or self._department_service(text)
        if service:
            if ctx.service and service != ctx.service:
                self._fresh_look(ctx)          # a different service needs a fresh look
            ctx.service = service
        w = nlu.words(text)
        if w & nlu.DATE_WORDS:
            ctx.flags["said_weekday"] = bool(w & _WEEKDAY_WORDS)
            new_date = nlu.normalise_date(text, ctx.date, self.backend.today)
            if new_date is None and nlu.date_unclear(text):
                ctx.flags["date_unclear"] = True
            if new_date != ctx.date:
                self._fresh_look(ctx)
                ctx.flags.pop("date_unclear", None)
            ctx.date = new_date
        if w & nlu.TIME_WORDS:
            spoken = nlu.normalise_time(text)
            if spoken:
                if spoken != ctx.time:
                    self._fresh_look(ctx)
                ctx.time = spoken              # the caller named a clock time: check that one
                ctx.period = None
            else:
                period = nlu.time_period(text)
                if period and period != ctx.period:
                    self._fresh_look(ctx)      # "shaam ko" after a morning offer: look again
                    ctx.period = period
        person = nlu.match_staff(text, self.pack.staff) or self._staff_variant(text)
        if person and self.pack.departments and not _HONORIFIC.search(text) and (
                nlu.extract_name(text) or nlu.extract_phone(text)
                or re.search(r"\b(naam|name)\b", ctx.last_agent_utterance or "", re.IGNORECASE)):
            person = None                      # "Rahul Verma 98765…" is the caller, not Dr Verma
        if person and self.pack.departments and ctx.service:
            spec = self.pack.service(ctx.service)
            if spec and spec.staff and person not in spec.staff:
                # Dr Mehta does not do dental checkups: say who does, once the slots come
                d = self.pack.department_of(person)
                ctx.flags["reschedule_lead"] = self._p("staff_not_for", "{person} {dept} hain; {service} {others} dekhte hain.").format(
                    person=person, dept=d.name if d else "", service=spec.name, others=" aur ".join(spec.staff))
                person = None
        if person and person != ctx.staff:
            ctx.staff = person
            ctx.last_offered_slots = []
            ctx.flags.pop("time_checked", None)
        party = nlu.party_size(text)
        if party and party != ctx.party_size:
            ctx.party_size = party
            ctx.last_offered_slots = []
            ctx.flags.pop("time_checked", None)
        name = nlu.extract_name(text)
        if name:
            ctx.customer_name = name
        phone = nlu.extract_phone(text)
        if phone:
            if ctx.customer_phone and phone != ctx.customer_phone:
                ctx.phone_verified = False     # a different number than the one the channel gave us
            ctx.customer_phone = phone
        elif nlu.phone_attempt(text) and (nlu.mentions_number(text)
                                          or "number" in (ctx.last_agent_utterance or "").lower()):
            ctx.flags["bad_phone"] = int(ctx.flags.get("bad_phone", 0)) + 1
            ctx.flags["bad_phone_now"] = True

    # ------------------------------------------------------------- deciding
    def plan(self, text: str, ctx: ConversationContext) -> LLMTurn:
        ctx.flags.pop("bad_phone_now", None)        # only this turn's digits may trigger step 2c
        # 0b. A booking is done and we asked "aur kuch?": a no (or thanks) ends the
        #     call; anything new starts from a clean slate. Decided before absorb(),
        #     so the utterance is folded into the call exactly once.
        if ctx.flags.get("asked_more") and not nlu.asks_identity(text):
            ctx.flags.pop("asked_more")
            w0 = nlu.words(text)
            new_request = (w0 & (nlu.QUESTION_WORDS | nlu.CANCEL_WORDS | nlu.RESCHEDULE_WORDS)) or \
                nlu.match_service(text, self.aliases) or self._wants_booking(w0, ctx)
            if not new_request:
                return LLMTurn(say=self.closing(), end_call=True)
            ctx.service = ctx.date = ctx.time = None
            ctx.last_offered_slots = []
            ctx.flags.pop("time_checked", None)
        self.absorb(text, ctx)
        w_in = nlu.words(text)
        ctx.flags["told_something"] = bool(w_in & (nlu.DATE_WORDS | nlu.TIME_WORDS) or nlu.extract_phone(text)
                                           or nlu.extract_name(text))
        low = text.lower()

        # We just asked "kis naam se booking karun?" — this reply is the name.
        if ctx.flags.get("asked_name") and not ctx.customer_name:
            name = nlu.bare_name(text)
            if name:
                ctx.customer_name = name

        # 0. "Aap insaan ho ya robot?" gets the truth, then the call goes on where it was.
        if nlu.asks_identity(text):
            line = self._p("ai_disclosure", "Main {business} ka AI assistant hoon. Chahein to aapko staff se jod sakta hoon."
                           ).format(business=self.pack.persona.business_name)
            if ctx.pending_confirmation:
                line += " " + self._p("yes_or_no", "Bas ek baar haan ya na keh dijiye, phir main confirm kar dunga.")
            return LLMTurn(say=line)

        # 1. An outstanding confirmation outranks everything else in the call.
        if ctx.pending_confirmation:
            # "cancel" is a no to a booking, but a yes to "cancel kar dun?"
            cancelling = ctx.pending_confirmation["action"] == "cancel_appointment"
            if nlu.is_affirmative(text) or (cancelling and nlu.agrees_to_cancel(text)):
                pending = ctx.pending_confirmation
                return LLMTurn(tool_calls=[ToolCall(pending["action"], dict(pending["args"]))],
                               needs_confirmation=True)
            if nlu.is_negative(text) and cancelling:
                ctx.pending_confirmation = None
                return LLMTurn(say=self._p("cancel_kept", "Theek hai, aapki booking waise hi rahegi. Aur kuch madad chahiye?"))
            if nlu.is_negative(text):
                ctx.pending_confirmation = None
                ctx.time = None
                ctx.last_offered_slots = []
                return LLMTurn(say=self._p("changed", "Theek hai, badal dete hain. Kaunsa din ya time chahiye?"))
            return LLMTurn(say=self._p("yes_or_no", "Bas ek baar haan ya na keh dijiye, phir main confirm kar dunga."))

        # 1b. We asked for the receipt code before touching an existing booking.
        if ctx.flags.get("await_code"):
            return self._identity_reply(text, ctx)

        # 2. A slot is on the table. "nahi" here is a rejection, never a goodbye.
        if ctx.last_offered_slots and not ctx.time:
            chosen = self._chosen_slot(text, ctx)
            if chosen:
                ctx.date, ctx.time, ctx.staff = chosen["date"], chosen["time"], chosen["staff"]
                if chosen.get("party"):
                    ctx.flags["party_plan"] = chosen["party"]
                ctx.flags["time_checked"] = True
                ctx.last_offered_slots = []
                return self._advance_booking(ctx)
            if self.pack.departments and not nlu.is_negative(text) and (nlu.extract_phone(text) or nlu.extract_name(text)):
                # "Neha 98765…" right after "Monday 10 baje chalega?": the details are the yes
                chosen = ctx.last_offered_slots[0]
                ctx.date, ctx.time, ctx.staff = chosen["date"], chosen["time"], chosen["staff"]
                ctx.flags["time_checked"] = True
                ctx.last_offered_slots = []
                return self._advance_booking(ctx)
            if nlu.is_negative(text) and not (nlu.words(text) & GOODBYE):
                ctx.last_offered_slots = []
                if ctx.period or ctx.date:   # absorb() found nothing new: ask instead of repeating
                    ctx.period = None
                return LLMTurn(say=self._p("ask_period", "Theek hai. Subah, dopahar ya shaam — kaunsa time theek rahega?"))

        # 2b. The caller is winding up.
        unsure = bool(self.pack.departments and ctx.flags.get("asked_service") and nlu.words(text) & _UNSURE)
        if nlu.is_farewell(text) and not ctx.flags.get("await_details") and not unsure:
            return LLMTurn(say=self.closing(), end_call=True)
        if unsure and not ctx.service:
            return self._advance_booking(ctx)      # "pata nahi": examples, then reception

        # 2c. Digits that are not a mobile number: say why, and stop after two tries.
        if ctx.flags.pop("bad_phone_now", None) and not ctx.customer_phone:
            if int(ctx.flags.get("bad_phone", 0)) >= 2:
                line = self._p("phone_give_up", "Number theek se nahi mil pa raha. Main aapki baat staff tak pahuncha deta hoon; "
                                                "aap isi number par WhatsApp bhi kar sakte hain.")
                return LLMTurn(tool_calls=[ToolCall("handoff", {"reason": "phone.invalid", "line": line})])
            return LLMTurn(say=self._p("phone_invalid", "Number 10 digit ka hona chahiye, 6, 7, 8 ya 9 se shuru. Dobara bata dijiye."))

        # 3. We asked for a name and number in order to leave a callback note.
        if ctx.flags.get("await_details") and ctx.customer_phone:
            ctx.flags.pop("await_details")
            args: dict[str, Any] = {
                "intent": ctx.flags.get("lead_intent", ctx.service or "enquiry"),
                "name": ctx.customer_name, "phone": ctx.customer_phone,
                "note": ctx.transcript(2)}
            if ctx.flags.pop("full_day", None):
                # They wanted a day that was full: the lead is also a place
                # on that day's waitlist, so a freed slot finds them first.
                args.update({"date": ctx.date, "service": ctx.service, "period": ctx.period})
            return LLMTurn(tool_calls=[ToolCall("capture_lead", args)])

        # 3b. "Mera number kab aayega?": today's token queue.
        if nlu.asks_queue(text) or ctx.flags.get("await_queue"):
            if not ctx.customer_phone:
                ctx.flags["await_queue"] = True
                return LLMTurn(say=self._p("ask_queue_number", "Zaroor. Jis number se token ya booking hai, wo bata dijiye."))
            ctx.flags.pop("await_queue", None)
            return LLMTurn(tool_calls=[ToolCall("queue_status", {"phone": ctx.customer_phone})])

        # 4. Cancellation.
        if nlu.words(text) & nlu.CANCEL_WORDS and not ctx.flags.get("await_details"):
            if not ctx.customer_phone:
                ctx.flags["await_cancel"] = True
                return LLMTurn(say=self._p("ask_booking_number", "Zaroor. Jis number se booking hui thi wo bata dijiye."))
            gate = self._identity_gate(ctx, "cancel")
            if gate is not None:
                return gate
            ctx.flags.pop("await_cancel", None)
            ctx.pending_confirmation = {"action": "cancel_appointment", "args": self._cancel_args(ctx)}
            return LLMTurn(say=self._cancel_question(ctx))
        if ctx.flags.get("await_cancel") and ctx.customer_phone:
            gate = self._identity_gate(ctx, "cancel")
            if gate is not None:
                return gate
            ctx.flags.pop("await_cancel", None)
            ctx.pending_confirmation = {"action": "cancel_appointment", "args": self._cancel_args(ctx)}
            return LLMTurn(say=self._cancel_question(ctx))

        # 4b. Rescheduling: find the booking, then run the ordinary slot flow
        #     with the write parked behind reschedule_appointment.
        wants_move = bool(w_all := nlu.words(text)) and bool(w_all & nlu.RESCHEDULE_WORDS) and \
            ("booking" in w_all or "appointment" in w_all or "slot" in w_all or "time" in w_all
             or ctx.flags.get("await_reschedule") or ctx.flags.get("reschedule_booking_id"))
        if (wants_move or ctx.flags.get("await_reschedule")) and not ctx.flags.get("reschedule_booking_id") \
                and not ctx.flags.get("await_details"):
            if not ctx.customer_phone:
                ctx.flags["await_reschedule"] = True
                return LLMTurn(say=self._p("ask_booking_number", "Zaroor. Jis number se booking hui thi wo bata dijiye."))
            gate = self._identity_gate(ctx, "reschedule")
            if gate is not None:
                return gate
            ctx.flags.pop("await_reschedule", None)
            booking = self.backend.find_booking(self.tenant_id, ctx.customer_phone, ctx.flags.get("identity_code"))
            if booking is None:
                return LLMTurn(say=self._p("no_booking", "Is number par koi booking nahi mili. Nayi booking kar dun?"))
            ctx.flags["reschedule_booking_id"] = booking.booking_id
            ctx.flags["reschedule_from"] = f"{booking.date} {booking.time}"
            ctx.service, ctx.staff = booking.service, booking.staff
            ctx.date, ctx.time, ctx.last_offered_slots = None, None, []
            if not ctx.customer_name:
                ctx.customer_name = booking.customer_name
            self.absorb(text, ctx)                     # the caller may have named the new day already
            when = f"{_spoken_date(booking.date, self.backend, self.lang)} {_spoken_time(booking.time, self.lang)}"
            lead = self._p("found_booking", "Aapki {when} ki {service} booking mili.").format(when=when, service=booking.service)
            nxt = self._advance_booking(ctx)
            if nxt.say:
                nxt.say = f"{lead} {nxt.say}"
            else:
                ctx.flags["reschedule_lead"] = lead      # said once the slots come back
            return nxt

        # 4c. An answer that offered a slot ("Clinic ka slot laga dun?"): yes books.
        if ctx.flags.pop("faq_offer", None) and nlu.is_affirmative(text) and not ctx.service:
            return self._advance_booking(ctx)

        # 5. Multi-department packs: a doctor who does not work here is said so,
        #    and "Dr Mehta aaj kab milenge" is answered with Dr Mehta's free times.
        if self.pack.departments:
            stranger = self._unknown_staff(text)
            if stranger and not ctx.staff:
                return LLMTurn(say=self._p("unknown_staff", "{name} hamare yahan nahi hain. {ask}").format(
                    name=stranger, ask=self._department_question()))
            w5 = nlu.words(text)
            if nlu.match_staff(text, self.pack.staff) and (w5 & nlu.QUESTION_WORDS or w5 & _WHEN_FREE) \
                    and not (w5 & _PRICE) and not ctx.time:
                if not ctx.date:
                    ctx.date = self.backend.today.isoformat()
                lead = self._p("staff_free_lead", "{staff} ke slot dekh liye.").format(staff=ctx.staff)
                if w5 & _HOURS_WORDS or re.search(r"\b(kab tak|kitne baje tak|till when|until when|what time)\b", text.lower()):
                    lead = self._p("staff_hours", "{staff} clinic khulne ke poore time baithte hain: {hours}.").format(
                        staff=ctx.staff, hours=self._hours_text())
                ctx.flags["reschedule_lead"] = lead
                return self._advance_booking(ctx)

        # 6. A question that is not a booking request.
        w = nlu.words(text)
        if (w & nlu.QUESTION_WORDS) and not self._wants_booking(w, ctx):
            return LLMTurn(tool_calls=[ToolCall("search_knowledge", {"query": text.strip()})])

        # 7. The booking path. In a multi-department pack, a want we have no
        #    service for ("blood test karwana hai", "report dikhani hai") is
        #    looked up first: the clinic's own answer beats "which doctor?".
        multi = bool(self.pack.departments)
        if self._wants_booking(w, ctx) or ctx.service or ctx.date or ctx.flags.get("date_unclear") \
                or (multi and (ctx.staff or ctx.flags.get("asked_service"))):
            if multi and not ctx.service and not ctx.staff and self._content(w):
                ctx.flags["svc_probe"] = True
                return LLMTurn(tool_calls=[ToolCall("search_knowledge", {"query": text.strip()})])
            return self._advance_booking(ctx)

        # 8. Nothing recognisable yet. A multi-department pack looks the words
        #    up, then asks which doctor, rather than a line that leads nowhere.
        if multi and self._content(w):
            ctx.flags["svc_probe"] = True
            return LLMTurn(tool_calls=[ToolCall("search_knowledge", {"query": text.strip()})])
        if w & nlu.QUESTION_WORDS:
            return LLMTurn(tool_calls=[ToolCall("search_knowledge", {"query": text.strip()})])
        return LLMTurn(say=self._p("generic_help", "Main appointment book kar sakta hoon ya jaankari de sakta hoon. "
                                                    "Aapko kya chahiye?"))

    # ------------------------------------------------------- after tool calls
    def after_tools(self, text: str, ctx: ConversationContext,
                    results: list[ToolResult]) -> LLMTurn:
        lead = ctx.flags.pop("reschedule_lead", None)
        turn = self._after_tools(text, ctx, results)
        if lead and turn.say:
            turn.say = f"{lead} {turn.say}"
        elif lead:                                     # another look first (the next day): say it then
            ctx.flags["reschedule_lead"] = f"{lead} {ctx.flags.get('reschedule_lead', '')}".strip()
        return turn

    def _after_tools(self, text: str, ctx: ConversationContext,
                     results: list[ToolResult]) -> LLMTurn:
        by_name = {r.name: r for r in results}

        if "book_appointment" in by_name:
            r = by_name["book_appointment"]
            ctx.pending_confirmation = None
            if r.ok:
                ctx.outcome = Outcome.BOOKED
                if ctx.flags.get("chat"):             # WhatsApp: the booking closes the chat
                    return LLMTurn(say=r.spoken)
                ctx.flags["asked_more"] = True        # once; the next "nahi" closes the call
                return LLMTurn(say=f"{r.spoken} {self._p('anything_else', 'Aur kuch madad chahiye?')}")
            ctx.time = None
            ctx.last_offered_slots = []
            return LLMTurn(say=r.spoken or self._p("booking_failed", "Wo slot abhi nahi ho paya, doosra dekh lete hain."))

        if "queue_status" in by_name:
            ctx.answered_questions += 1
            return LLMTurn(say=f"{by_name['queue_status'].spoken} {self._p('anything_else', 'Aur kuch madad chahiye?')}")

        if "reschedule_appointment" in by_name:
            r = by_name["reschedule_appointment"]
            ctx.pending_confirmation = None
            if r.ok:
                ctx.outcome = Outcome.RESCHEDULED
                ctx.flags.pop("reschedule_booking_id", None)
                return LLMTurn(say=f"{r.spoken} {self.closing()}", end_call=True)
            ctx.time = None
            ctx.last_offered_slots = []
            return LLMTurn(say=r.spoken or "Wo slot nahi ho paya, doosra dekh lete hain.")

        if "cancel_appointment" in by_name:
            r = by_name["cancel_appointment"]
            ctx.pending_confirmation = None
            ctx.outcome = Outcome.HANDED_OFF if not r.ok else Outcome.CANCELLED
            return LLMTurn(say=f"{r.spoken} {self.closing()}", end_call=r.ok)

        if "capture_lead" in by_name:
            ctx.outcome = Outcome.LEAD_CAPTURED
            return LLMTurn(say=f"{by_name['capture_lead'].spoken} {self.closing()}",
                           end_call=True)

        if "handoff" in by_name:
            ctx.outcome = Outcome.HANDED_OFF
            return LLMTurn(say=by_name["handoff"].spoken or "", end_call=True)

        if "refuse" in by_name:
            ctx.flags["refusals"] = int(ctx.flags.get("refusals", 0)) + 1
            return LLMTurn(say=by_name["refuse"].spoken or self.pack.guardrails.refusal_line)

        if "check_availability" in by_name:
            r = by_name["check_availability"]
            data = r.data or {}
            slots = data.get("slots", [])
            if data.get("past"):
                ctx.date = None
                self._fresh_look(ctx)
                return LLMTurn(say=self._p("past_day", "Wo din to nikal gaya. Kaunsa din dekhun?"))
            if data.get("requested"):
                # The caller named a time; we asked about that one exactly.
                if data.get("at_free") and slots and ctx.flags.get("days_ahead"):
                    # a later day than the one asked for: offer it, the caller says yes
                    ctx.time = None
                    ctx.last_offered_slots = slots[:1]
                    when = (f"{self._offer_day(slots[0]['date'], ctx).capitalize()} "
                            f"{_spoken_time(slots[0]['time'], self.lang)}")
                    return LLMTurn(say=self._p("offer", "{when} khaali hai, {staff} ke saath.").format(
                        when=when, staff=slots[0]["staff"]) + self._p("offer_ok", " Chalega?"))
                if data.get("at_free") and slots:
                    ctx.time, ctx.staff = slots[0]["time"], slots[0]["staff"]
                    if slots[0].get("party"):
                        ctx.flags["party_plan"] = slots[0]["party"]
                    ctx.flags["time_checked"] = True
                    nxt = self._advance_booking(ctx)
                    when = (f"{_spoken_date(slots[0]['date'], self.backend, self.lang).capitalize()} "
                            f"{_spoken_time(slots[0]['time'], self.lang)}")
                    free = self._p("slot_free", "{when} {staff} ke saath khaali hai.").format(when=when, staff=slots[0]["staff"])
                    if nxt.say:
                        nxt.say = f"{free} {nxt.say}"
                    return nxt
                alts = data.get("alternatives") or []
                asked_time = ctx.time
                ctx.time = None
                ctx.flags.pop("time_checked", None)
                at = _spoken_time(data["requested"], self.lang).capitalize()
                if not alts:
                    why = (self._p("closed_on", "{day} hum band rehte hain.").format(day=self._day_word(ctx)) if data.get("closed")
                           else self._p("no_slot_at_none_day", "{at} pe jagah nahi hai, aur {day} koi aur slot bhi khaali nahi.").format(
                               at=at, day=self._day_word(ctx)))
                    nxt = self._next_day(ctx, why[0].upper() + why[1:], keep_time=asked_time)
                    if nxt:
                        return nxt
                    ctx.flags["await_details"] = True
                    ctx.flags["lead_intent"] = ctx.service or "appointment"
                    ctx.flags["full_day"] = True
                    return LLMTurn(say=self._p("no_slot_at_none", "{at} pe jagah nahi hai, aur us din koi aur slot bhi khaali nahi.").format(at=at)
                                   + self._p("leave_details", " Aap apna naam aur number de dijiye, hum call karke time set kar denge."))
                ctx.last_offered_slots = alts
                alt = " ya ".join(_spoken_time(a["time"], self.lang) for a in alts[:2])
                return LLMTurn(say=self._p("no_slot_at", "{at} pe jagah nahi hai. {alt} chalega?").format(at=at, alt=alt))
            if not slots and ctx.period and not ctx.flags.get("period_relaxed"):
                # Nothing in the asked part of the day: look at the whole day once,
                # and say why the offer is not what they asked for.
                ctx.flags["period_relaxed"] = self._p(f"{ctx.period}_w", PERIOD_WORD[ctx.period])
                ctx.period = None
                return LLMTurn(tool_calls=[ToolCall("check_availability", self._avail_args(ctx))])
            if not slots:
                day = self._day_word(ctx)
                reason = (self._p("closed_on", "{day} hum band rehte hain.").format(day=day) if data.get("closed")
                          else self._p("closed_now", "Aaj clinic band ho chuka hai.") if self._closed_for_today(ctx)
                          else self._p("full_on", "{day} ke sab slot bhar gaye hain.").format(day=day))
                reason = reason[0].upper() + reason[1:]
                nxt = self._next_day(ctx, reason)
                if nxt:
                    return nxt
                ctx.flags["await_details"] = True
                ctx.flags["lead_intent"] = ctx.service or "appointment"
                if not data.get("closed") and ctx.date:
                    ctx.flags["full_day"] = True
                reason = (self._p("closed_day", "Us din hum band rehte hain.")
                          if data.get("closed")
                          else self._p("no_slots", "Us din sab slot bhar gaye hain."))
                return LLMTurn(say=reason + self._p(
                    "leave_details", " Aap apna naam aur number de dijiye, hum call "
                    "karke time set kar denge."))
            ctx.last_offered_slots = slots
            first = slots[0]
            when = (f"{self._offer_day(first['date'], ctx).capitalize()} "
                    f"{_spoken_time(first['time'], self.lang)}")
            line = self._p("offer", "{when} khaali hai, {staff} ke saath."
                           ).format(when=when, staff=first["staff"])
            if ctx.party_size > 1:
                line += self._p("party_for", " {n} logon ke liye").format(n=ctx.party_size) + "."
            if len(slots) > 1:
                if slots[1].get("staff") and slots[1]["staff"] != first["staff"]:
                    line += self._p("offer_alt_with", " Ya phir {alt}, {staff} ke saath.").format(
                        alt=_spoken_time(slots[1]["time"], self.lang), staff=slots[1]["staff"])
                else:
                    line += self._p("offer_alt", " Ya phir {alt}."
                                    ).format(alt=_spoken_time(slots[1]["time"], self.lang))
            relaxed = ctx.flags.pop("period_relaxed", None)
            if relaxed:
                said = self._p("period_relaxed", "{period} mein jagah nahi hai.").format(period=relaxed)
                line = said[0].upper() + said[1:] + " " + line
            return LLMTurn(say=line + self._p("offer_ok", " Chalega?"))

        if "search_knowledge" in by_name:
            r = by_name["search_knowledge"]
            hits = (r.data or {}).get("hits", [])
            if ctx.flags.pop("svc_probe", None) and not (hits and hits[0].get("score", 0) >= 2):
                return self._advance_booking(ctx)       # nothing known about it: ask which doctor
            if hits:
                ctx.answered_questions += 1
                answer = hits[0]["answer"]
                if CALLER_LANG.get() == "english":
                    answer = self.pack.knowledge_en.get(hits[0].get("question", ""), answer)
                if self.pack.departments and answer.rstrip().endswith("?"):
                    # the answer already asks ("Clinic ka slot laga dun?"): a yes books
                    ctx.flags["faq_offer"] = True
                    return LLMTurn(say=answer)
                return LLMTurn(say=f"{answer} "
                                   f"{self._p('more_help', MORE_HELP)}")
            if ctx.service:
                return LLMTurn(tool_calls=[ToolCall("quote_price", {"service": ctx.service})])
            ctx.flags["await_details"] = True
            ctx.flags["lead_intent"] = "enquiry"
            return LLMTurn(say=self._p("no_info", "Ye jaankari mere paas nahi hai. Naam aur number de dijiye, "
                                                   "team aapko call kar legi."))

        if "quote_price" in by_name:
            r = by_name["quote_price"]
            if r.ok:
                ctx.answered_questions += 1
            return LLMTurn(say=f"{r.spoken} {self._p('more_help', MORE_HELP)}")

        if "lookup_customer" in by_name:
            r = by_name["lookup_customer"]
            return LLMTurn(say=r.spoken or "Aapka naam aur number bata dijiye.")

        return LLMTurn(say=MORE_HELP)

    # ------------------------------------------------------------- internals
    def _avail_args(self, ctx: ConversationContext) -> dict[str, Any]:
        """Exactly what :func:`nlu.availability_args` derives from the same
        sentence, so a speculated availability can be claimed."""
        args: dict[str, Any] = {"service": ctx.service or "__default__", "date": ctx.date}
        if ctx.time:
            args["at"] = ctx.time
        elif ctx.period:
            args["period"] = ctx.period
        if ctx.staff:
            args["staff"] = ctx.staff
        if ctx.party_size > 1:
            args["party"] = ctx.party_size
        return args

    def _advance_booking(self, ctx: ConversationContext) -> LLMTurn:
        if not ctx.service and ctx.staff and self.pack.departments:
            # "Dr Mehta se milna hai": the doctor's own first service
            ctx.service = next((sv.name for sv in self.pack.services if ctx.staff in sv.staff), None)
        if not ctx.service and self.pack.departments:
            asked = int(ctx.flags.get("asked_service", 0)) + (0 if ctx.flags.get("told_something") and
                                                               ctx.flags.get("asked_service") else 1)
            ctx.flags["asked_service"] = max(asked, 1)
            if asked == 1:
                return LLMTurn(say=self._department_question())
            if asked == 2:
                return LLMTurn(say=self._p("ask_service_examples", self._examples()))
            # Three tries and still no doctor: a person at reception sorts it out.
            ctx.flags["lead_intent"] = "appointment"
            if ctx.customer_phone:
                return LLMTurn(tool_calls=[ToolCall("capture_lead", {
                    "intent": "appointment", "name": ctx.customer_name, "phone": ctx.customer_phone,
                    "note": ctx.transcript(3)})])
            ctx.flags["await_details"] = True
            return LLMTurn(say=self._p("ask_service_giveup", "Maaf kijiye, main theek se samajh nahi paaya. "
                                       "Apna naam aur number de dijiye, reception aapko call karke sahi time de degi."))
        if not ctx.service:
            names = ", ".join(self.pack.service_names[:3])
            return LLMTurn(say=self._p("ask_service",
                "Zaroor. Kaunsi service chahiye — {services}, ya kuch aur?"
                ).format(services=names))
        if not ctx.date:
            if ctx.flags.pop("date_unclear", None):
                return LLMTurn(say=self._p("ask_date", "Kaunsi tarikh ya kaunsa din? Jaise 'kal', 'somvar' ya '15 tarikh'."))
            return LLMTurn(say=self._p("ask_day", "Theek hai. Kis din ka time dekhun?"))
        if not ctx.time or not ctx.flags.get("time_checked"):
            # Either we need slots to offer, or the caller named a time and we
            # check that exact time before asking for their name and number.
            return LLMTurn(tool_calls=[ToolCall("check_availability", self._avail_args(ctx))])
        if not ctx.customer_phone:
            if ctx.customer_name:                       # never ask again for what we have
                return LLMTurn(say=self._p("ask_number", "{name} ji, bas aapka mobile number bata dijiye."
                                           ).format(name=ctx.customer_name.split()[0]))
            return LLMTurn(say=self._p("ask_name_number", "Bas aapka naam aur mobile number bata dijiye."))
        if not ctx.customer_name and not ctx.flags.get("asked_name"):
            # The channel already gave us the number (WhatsApp, a web call with
            # a known caller) — only the name is worth one extra turn.
            ctx.flags["asked_name"] = True
            return LLMTurn(say=self._p("ask_name", "Kis naam se booking karun?"))
        return self._ask_confirmation(ctx)

    # ------------------------------------------- multi-department packs only
    def _department_question(self) -> str:
        names = [d.name for d in self.pack.departments]
        listed = ", ".join(names[:-1]) + " ya " + names[-1] if len(names) > 1 else names[0]
        if self.pack.staff_role == "doctor":
            return self._p("ask_department_doctor", "Kis takleef ke liye dikhana hai? Hamare yahan {depts} ke doctor hain.").format(depts=listed)
        return self._p("ask_department", "Kis ke liye — {depts}?").format(depts=listed)

    def _examples(self) -> str:
        if self.pack.staff_role == "doctor":
            return self._p("examples_doctor", "Bas ek line mein takleef bata dijiye, jaise 'bukhar hai', 'daant mein dard hai' "
                                              "ya 'bachche ka teeka lagwana hai'.")
        names = ", ".join(f"'{d.name}'" for d in self.pack.departments[:3])
        return self._p("ask_service_examples_course", "Bas course ka naam bata dijiye, jaise {names}.").format(names=names)

    def _hours_text(self) -> str:
        """'Monday se Saturday subah 9 baje se raat 8 baje tak', from the pack's hours."""
        days = sorted(self.pack.hours)
        if not days:
            return ""
        names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
        first = self.pack.hours[days[0]]
        same = [d for d in days if self.pack.hours[d][:2] == first[:2]]
        span = (f"{names[same[0]]} {self._p('to_day', 'se')} {names[same[-1]]}" if len(same) > 1 and same == list(range(same[0], same[-1] + 1))
                else ", ".join(names[d] for d in same))
        text = self._p("hours_span", "{days} {open} se {close} tak").format(
            days=span, open=_spoken_time(first[0], self.lang), close=_spoken_time(first[1], self.lang))
        for d in days:
            if d not in same:
                o, c = self.pack.hours[d][:2]
                text += self._p("hours_more", "; {day} {open} se {close} tak").format(
                    day=names[d], open=_spoken_time(o, self.lang), close=_spoken_time(c, self.lang))
        return text

    def _offer_day(self, iso: str, ctx: ConversationContext) -> str:
        """A day we moved to on our own is named ("Monday"), never "parso"."""
        said = _spoken_date(iso, self.backend, self.lang)
        if ctx.flags.get("days_ahead") and said == self._p("day_after", "parso"):
            import datetime as _dt
            return _dt.date.fromisoformat(self.backend.resolve_date(iso)).strftime("%A")
        return said

    def _closed_for_today(self, ctx: ConversationContext) -> bool:
        """Asked about today after closing time (or on a day off)."""
        if not ctx.date or self.backend.resolve_date(ctx.date) != self.backend.today.isoformat():
            return False
        if getattr(self.backend, "_now", None) is None and getattr(self.backend, "_today", None) is not None:
            return False                          # a pinned day with no clock (tests, the benchmark)
        hours = self.pack.hours.get(self.backend.today.weekday())
        if not hours:
            return True
        now = self.backend.now()
        return now.hour * 60 + now.minute >= int(hours[1][:2]) * 60 + int(hours[1][3:5])

    def _cancel_question(self, ctx: ConversationContext, thanks: bool = False) -> str:
        """'Aapki kal subah 9 baje Dr Verma ke saath wali booking cancel kar dun?'"""
        pre = self._p("cancel_thanks", "Shukriya. ") if thanks else ""
        b = self.backend.find_booking(self.tenant_id, ctx.customer_phone, ctx.flags.get("identity_code")) \
            if ctx.customer_phone else None
        if b is None:
            return pre + self._p("cancel_ask_plain", "Aapki booking cancel kar dun? Haan ya na bol dijiye.")
        when = f"{_spoken_date(b.date, self.backend, self.lang)} {_spoken_time(b.time, self.lang)}"
        desc = self._p("cancel_booking_desc", "{when} {staff} ke saath wali").format(when=when, staff=b.staff)
        return pre + self._p("cancel_ask", "Aapki {booking} booking cancel kar dun? Haan ya na bol dijiye.").format(booking=desc)

    def _day_word(self, ctx: ConversationContext) -> str:
        """'aaj', 'kal', else the day's own name: "parso" for a Sunday the
        caller called Sunday was correct but unclear."""
        if not ctx.date:
            return "us din"
        import datetime as _dt
        iso = self.backend.resolve_date(ctx.date)
        if ctx.flags.get("said_weekday"):
            return _dt.date.fromisoformat(iso).strftime("%A")      # "Sunday" when they said Sunday
        if iso in (self.backend.today.isoformat(), (self.backend.today + _dt.timedelta(days=1)).isoformat()):
            return _spoken_date(ctx.date, self.backend, self.lang)
        return _dt.date.fromisoformat(iso).strftime("%A")

    @staticmethod
    def _content(w: set[str]) -> set[str]:
        """The words that could name what the caller wants."""
        return w - nlu.BOOKING_VERBS - nlu.YES_WORDS - nlu.NO_WORDS - nlu.DATE_WORDS - nlu.TIME_WORDS - _FILLER

    def _department_service(self, text: str) -> str | None:
        """'Paediatrics mein dikhana hai': the department's first service."""
        if not self.pack.departments:
            return None
        low = f" {text.lower()} "
        for d in self.pack.departments:
            if f" {d.name.lower()} " in low:
                return next((sv.name for sv in self.pack.services if set(sv.staff) & set(d.staff)), None)
        return None

    def _staff_variant(self, text: str) -> str | None:
        """'Banarji' for Dr Banerjee: the pack's own spelling variants of a name."""
        if not self.pack.departments:
            return None
        w = nlu.words(text)
        for person, forms in self.pack.variants.items():
            if person in self.pack.staff and any(f.lower() in w for f in forms):
                return person
        return None

    def _unknown_staff(self, text: str) -> str | None:
        """'Dr Sharma se milna hai' when no Dr Sharma works here."""
        m = _HONORIFIC.search(text)
        if not m or nlu.match_staff(text, self.pack.staff) or self._staff_variant(text):
            return None
        name = m.group(2)
        if name.lower() in _NOT_A_NAME or len(name) < 3:
            return None
        return f"{m.group(1).rstrip('.').title().replace('Doctor', 'Dr')} {name.title()}"

    def _next_day(self, ctx: ConversationContext, reason: str, keep_time: str | None = None) -> LLMTurn | None:
        """A full or closed day: look at the next ones (up to a week) instead
        of taking a callback straight away."""
        if not self.pack.departments or not ctx.date:
            return None
        tried = int(ctx.flags.get("days_ahead", 0))
        if tried >= 6:
            return None
        import datetime as _dt
        day = _dt.date.fromisoformat(self.backend.resolve_date(ctx.date)) + _dt.timedelta(days=1)
        ctx.flags["days_ahead"] = tried + 1
        period = ctx.period
        self._fresh_look(ctx)
        ctx.date, ctx.period = day.isoformat(), period
        if keep_time:
            ctx.time = keep_time
        if not ctx.flags.get("next_day_reason"):
            ctx.flags["next_day_reason"] = reason          # said once, before the offer
            ctx.flags["reschedule_lead"] = reason
        return LLMTurn(tool_calls=[ToolCall("check_availability", self._avail_args(ctx))])

    def ask_confirmation(self, ctx: ConversationContext, action: str,
                         args: dict[str, Any]) -> LLMTurn:
        """Park a write behind the caller's yes. Public so that a hosted model's
        request to book or cancel becomes the same read-back question the
        deterministic policy asks — the words the ledger will later bind the
        caller's reply to are never the model's own."""
        if action == "book_appointment":
            for field_name, key in (("service", "service"), ("date", "date"), ("time", "time"),
                                    ("staff", "staff"), ("customer_name", "customer_name"),
                                    ("customer_phone", "phone")):
                if args.get(key):
                    setattr(ctx, field_name, args[key])
            return self._ask_confirmation(ctx)
        if action == "cancel_appointment":
            if args.get("phone"):
                ctx.customer_phone = args["phone"]
            if not ctx.customer_phone:
                return LLMTurn(say=self._p("ask_booking_number", "Zaroor. Jis number se booking hui thi wo bata dijiye."))
            ctx.pending_confirmation = {"action": "cancel_appointment",
                                        "args": {"phone": ctx.customer_phone}}
            return LLMTurn(say=self._cancel_question(ctx),
                           needs_confirmation=True)
        raise ValueError(f"{action} does not take a confirmation")

    def _ask_confirmation(self, ctx: ConversationContext) -> LLMTurn:
        args: dict[str, Any] = {"service": ctx.service, "date": ctx.date, "time": ctx.time,
                                "customer_name": ctx.customer_name, "phone": ctx.customer_phone,
                                "staff": ctx.staff}
        action = "book_appointment"
        if ctx.flags.get("reschedule_booking_id"):
            action = "reschedule_appointment"
            args["booking_id"] = ctx.flags["reschedule_booking_id"]
            args["identity"] = self._identity(ctx)
        elif ctx.party_size > 1:
            args["party"] = ctx.party_size
            if ctx.flags.get("party_plan"):
                args["party_slots"] = ctx.flags["party_plan"]
        ctx.pending_confirmation = {"action": action, "args": args}
        what = _spoken_service(ctx.service)
        if ctx.party_size > 1:
            what += self._p("party_for", " {n} logon ke liye").format(n=ctx.party_size)
        spec = self.pack.service(ctx.service)
        fee = (self._p("fee", " Fees {fee} clinic par dena hoga.").format(fee=rupees(spec.price_inr))
               if self.pack.departments and spec and spec.price_inr and action == "book_appointment" else "")
        if self._p("confirm", ""):
            who = self._p("with", " {staff} er sathe").format(staff=ctx.staff) if ctx.staff else ""
            digits = self._p("digits", "").format(digits=" ".join(ctx.customer_phone[-4:])) if ctx.customer_phone else ""
            say = self._p("confirm", "").format(
                what=what,
                when=f"{_spoken_date(ctx.date, self.backend, self.lang)} "
                     f"{_spoken_time(ctx.time, self.lang)}",
                who=who, name=ctx.customer_name or "apnar", digits=digits, fee=fee)
        else:
            who = f" {ctx.staff} ke saath" if ctx.staff else ""
            digits = f", mobile ke aakhri ank {' '.join(ctx.customer_phone[-4:])}" if ctx.customer_phone else ""
            say = (f"Ek baar dohra deta hoon — {what}, "
                   f"{_spoken_date(ctx.date, self.backend)} {_spoken_time(ctx.time)}{who}, "
                   f"{ctx.customer_name or 'aapke'} naam se{digits}.{fee} Confirm kar dun?")
        return LLMTurn(say=say, needs_confirmation=True)

    # ------------------------------------------------- who is on the line
    def _cancel_args(self, ctx: ConversationContext) -> dict[str, Any]:
        args = {"phone": ctx.customer_phone, "identity": self._identity(ctx)}
        if ctx.flags.get("identity_code"):
            args["receipt_code"] = ctx.flags["identity_code"]      # the booking the caller proved
        return args

    @staticmethod
    def _identity(ctx: ConversationContext) -> str:
        if ctx.phone_verified:
            return "channel"                   # caller-id / WhatsApp sender
        if ctx.flags.get("identity_code"):
            return "receipt_code"              # they quoted the booking's receipt code
        return "unverified"

    def _identity_gate(self, ctx: ConversationContext, intent: str) -> LLMTurn | None:
        """Before an existing booking is cancelled or moved, the caller has to
        be its owner. A number the channel proved (phone caller-id, WhatsApp
        sender) is enough; a number typed into a web page is not, so there we
        ask for the receipt code the customer was given when they booked."""
        if ctx.phone_verified or ctx.flags.get("identity_code"):
            return None
        if self.backend.find_booking(self.tenant_id, ctx.customer_phone) is None:
            return None                        # nothing to protect; the ordinary "no booking" reply follows
        ctx.flags["await_code"] = intent
        return LLMTurn(say=self._p("ask_code", "Suraksha ke liye booking ka confirmation code bata dijiye (jaise 2504-7863)."))

    def _identity_reply(self, text: str, ctx: ConversationContext) -> LLMTurn:
        intent = ctx.flags.get("await_code")
        m = _CODE.search(text)
        code = (m.group(1) + m.group(2)).upper() if m else None
        booking = self.backend.find_booking(self.tenant_id, ctx.customer_phone, code) \
            if ctx.customer_phone and code else None
        if booking:
            ctx.flags.pop("await_code", None)
            ctx.flags["identity_code"] = code
            if intent == "cancel":
                ctx.pending_confirmation = {"action": "cancel_appointment",
                                            "args": {"phone": ctx.customer_phone, "identity": "receipt_code",
                                                     "receipt_code": booking.receipt_code}}
                return LLMTurn(say=self._cancel_question(ctx, thanks=True))
            ctx.flags["await_reschedule"] = True
            return self.plan(text, ctx)
        if nlu.is_negative(text) or nlu.is_farewell(text) or (m is None and ctx.flags.get("code_asked")):
            # No code to hand: the shop calls the number on the booking back.
            ctx.flags.pop("await_code", None)
            ctx.flags["await_details"] = True
            ctx.flags["lead_intent"] = f"{intent}_request"
            if ctx.customer_phone:
                return self.plan(text, ctx)
            return LLMTurn(say=self._p("code_not_found", "Is code par booking nahi mili. Naam aur number de dijiye, hum us number par call karke kar denge."))
        ctx.flags["code_asked"] = True
        return LLMTurn(say=self._p("code_not_found", "Is code par booking nahi mili. Naam aur number de dijiye, hum us number par call karke kar denge."))

    def _chosen_slot(self, text: str, ctx: ConversationContext) -> dict[str, Any] | None:
        w = nlu.words(text)
        asked = nlu.normalise_time(text) if w & nlu.TIME_WORDS else None
        if asked:
            for slot in ctx.last_offered_slots:
                if slot["time"] == asked:
                    return slot
            return None                        # a time we did not offer: look it up, do not guess
        if w & {"pehla", "pehli", "first", "wahi", "prothom", "pahila", "pahili"} and not (w & nlu.NO_WORDS):
            return ctx.last_offered_slots[0]
        if w & {"doosra", "dusra", "dusri", "second", "baad", "ditiyo", "dusre", "wala"} and len(ctx.last_offered_slots) > 1 \
                and not (w & nlu.NO_WORDS):
            return ctx.last_offered_slots[1]
        if nlu.is_affirmative(text) and not nlu.is_negative(text):
            return ctx.last_offered_slots[0]
        return None

    @staticmethod
    def _wants_booking(w: set[str], ctx: ConversationContext) -> bool:
        return bool(w & nlu.BOOKING_VERBS) or bool(ctx.service and ctx.date)

    @staticmethod
    def _is_goodbye(low: str) -> bool:
        return nlu.is_farewell(low)
