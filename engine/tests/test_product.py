"""Product mode: the server offers a multispeciality clinic and a coaching
institute (packs/product/), and on a demo server visitors book into a demo
twin of each, never into the shop itself. The research packs stay as they were."""
import os
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from haanji import server
from haanji.auth import AuthStore
from haanji.vertical import PACK_DIR, list_packs as research_packs, load_pack

CLINIC, COACHING = "smile_care_clinic", "pragati_classes"
OWNER = "9800000001"
PRODUCT_DIR = os.path.join(PACK_DIR, "product")
ENGINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(server, "auth", AuthStore(str(tmp_path / "auth.sqlite"), "test-secret"))
    monkeypatch.setattr(server, "AUTH_ENABLED", True)
    monkeypatch.setattr(server, "AUTH_DEV", True)
    monkeypatch.setattr(server, "PRODUCT", True)
    monkeypatch.setattr(server, "PUBLIC_SIMULATOR", True)
    monkeypatch.delenv("HAANJI_WA_TOKEN", raising=False)
    server._buckets.clear()
    server.auth.upsert_user(OWNER, "owner", ["*"], name="Owner")
    before = set(server._sessions)
    yield TestClient(server.app)
    # Calls left open would count against the engine's concurrent-call cap for
    # every later test in the run ("the desk is busy").
    for sid in set(server._sessions) - before:
        server._sessions.pop(sid, None)
    for key, sid in list(server._wa_sessions.items()):
        if sid not in server._sessions:
            server._wa_sessions.pop(key, None)


def owner(client):
    code = client.post("/api/auth/otp", json={"phone": OWNER}).json()["dev_code"]
    tok = client.post("/api/auth/verify", json={"phone": OWNER, "code": code}).json()["token"]
    return {"Authorization": f"Bearer {tok}"}


def test_the_product_packs_are_valid_and_kept_apart_from_the_research_corpus():
    assert CLINIC not in research_packs() and COACHING not in research_packs()
    clinic = load_pack(os.path.join(PRODUCT_DIR, f"{CLINIC}.yaml"))
    coaching = load_pack(os.path.join(PRODUCT_DIR, f"{COACHING}.yaml"))
    assert clinic.validate() == [] and coaching.validate() == []
    assert 10 <= len(clinic.staff) <= 15
    assert {d.name for d in clinic.departments} == {"Dental", "General Surgery", "General Physician",
                                                    "Paediatrics", "Orthopaedics", "Gynaecology"}
    assert {d.name for d in coaching.departments} == {"Class 10 Boards", "Class 11-12 Boards", "JEE", "NEET"}
    assert clinic.department_of("Dr Mehta").code == "GP"


@pytest.mark.parametrize("pack", [CLINIC, COACHING])
def test_every_product_scenario_reaches_its_outcome(pack):
    run = subprocess.run([sys.executable, "-m", "haanji.cli", "selftest", "--pack",
                          os.path.join(PRODUCT_DIR, f"{pack}.yaml"), "--speed", "200"],
                         cwd=ENGINE, capture_output=True, text=True, timeout=240)
    assert run.returncode == 0, run.stdout + run.stderr


def test_the_server_offers_only_the_product_and_its_demo_copies(client):
    st = client.get("/api/status").json()
    assert st["product"] is True
    assert set(st["packs"]) == {CLINIC, COACHING, CLINIC + "_demo", COACHING + "_demo"}
    assert set(st["public_demo_packs"]) == {CLINIC + "_demo", COACHING + "_demo"}
    assert "dental_clinic" not in st["packs"] and "salon_spa" not in st["packs"]


def test_a_visitor_books_into_the_demo_copy_and_the_shop_stays_clean(client):
    r = client.post("/api/sessions", json={"pack": CLINIC}).json()
    assert r["pack"] == CLINIC + "_demo" and r["business"].endswith("(Demo)")
    visitor = None                                   # the simulator page keeps the pass between messages
    for line in ["mujhe bukhar ke liye doctor dikhana hai", "kal subah ka time mil jayega", "haan ji wahi theek hai",
                 "mera naam Ravi Kumar hai number 9876501234", "haan confirm kar do"]:
        visitor = client.post("/api/wa/incoming", json={"pack": CLINIC, "phone": "9811144401", "text": line,
                                                        "visitor": visitor}).json()["visitor"]
    demo = server.runtime(CLINIC + "_demo").backend.bookings(CLINIC + "_demo")
    assert any(b.service == "general consultation" for b in demo)
    assert server.runtime(CLINIC).backend.bookings(CLINIC) == []


def test_the_owner_signed_in_still_writes_to_the_shop(client):
    hdr = owner(client)
    for line in ["beti ke liye JEE ki demo class chahiye", "kal shaam ka time mil jayega", "haan theek hai",
                 "Sita Rao 9811144402", "haan confirm kar do"]:
        client.post("/api/wa/incoming", json={"pack": COACHING, "phone": "9811144402", "text": line}, headers=hdr)
    assert any(b.service == "jee demo class" for b in server.runtime(COACHING).backend.bookings(COACHING))
    assert server.runtime(COACHING + "_demo").backend.bookings(COACHING + "_demo") == []


def test_a_demo_copy_follows_its_shop_and_cannot_be_edited(client):
    hdr = owner(client)
    got = client.get(f"/api/packs/{CLINIC}_demo", headers=hdr).json()
    assert got["parsed"]["pack"] == CLINIC
    r = client.put(f"/api/packs/{CLINIC}_demo", json={"yaml": got["yaml"].replace(f"pack: {CLINIC}", f"pack: {CLINIC}_demo")},
                   headers=hdr)
    assert r.status_code == 409


def test_the_call_page_lists_today_s_doctors_by_department(client):
    d = client.get(f"/api/packs/{CLINIC}/doctors").json()
    assert d["role"] == "doctor" and len(d["departments"]) == 6
    names = [p["name"] for g in d["departments"] for p in g["staff"]]
    assert len(names) == 13 and all(p["services"] for g in d["departments"] for p in g["staff"])
    gp = next(g for g in d["departments"] if g["code"] == "GP")
    assert {p["name"] for p in gp["staff"]} == {"Dr Mehta", "Dr Verma", "Dr Nair"}
    # each doctor's next free time is real: today, or the next open day (never "full" after closing)
    for p in (p for g in d["departments"] for p in g["staff"]):
        assert p["next_free"] and set(p["next_free"]) == {"date", "time"}
    assert client.get("/api/packs/no_such/doctors").status_code == 404


def test_a_web_call_shows_the_offered_doctors_then_a_booking_card(client):
    s = client.post("/api/sessions", json={"pack": CLINIC}).json()
    sid, cards = s["session_id"], []
    for line in ["mujhe bukhar ke liye doctor dikhana hai", "kal subah ka time mil jayega", "haan ji wahi theek hai",
                 "mera naam Ravi Kumar hai number 9876501299", "haan confirm kar do"]:
        r = client.post(f"/api/sessions/{sid}/utterance", json={"text": line})
        assert r.status_code == 200, r.text
        cards.append(r.json().get("card"))
    offered = next(c["offered"] for c in cards if c and c["offered"])
    assert offered[0]["department"] == "General Physician" and offered[0]["staff"].startswith("Dr ")
    booked = cards[-1]["booked"]
    assert booked["department"] == "General Physician" and booked["service"] == "general consultation"
    assert booked["receipt"] and isinstance(booked["ahead"], int)
    # what the patient needs on the day
    assert booked["name"] == "Ravi Kumar" and booked["phone"] == "…1299"
    assert booked["fee_inr"] == 400 and booked["duration_min"] == 15 and booked["token_code"] == "GP"
    assert booked["business"].startswith("Smile Care Clinic") and booked["rescheduled"] is False
    visit = booked["visit"]
    assert "Vijay Nagar" in visit["address"] and visit["map_query"] and visit["arrive_early_min"] == 10
    assert visit["bring"] and visit["payment"] and "confirmation code" in visit["change_note"]


def test_every_product_pack_says_what_to_bring_and_where_to_come():
    for path in sorted((Path(__file__).resolve().parents[2] / "packs" / "product").glob("*.yaml")):
        v = load_pack(str(path)).visit
        assert v.address and v.map_query and v.bring and v.change_note, path.name


def test_a_call_page_hears_only_a_person_taking_its_own_call(client):
    """The call page used to read the shop's whole event stream: every other
    caller's turns with sign-in off, a 401 (and no human replies) with it on."""
    mine, other = "a" * 16, "b" * 16
    human = {"seq": 1, "kind": "turn", "sid": mine, "human": True, "reply": "Main Priya, reception se.",
             "heard": "", "spans": [{"name": "x"}], "pack": CLINIC}
    assert server._for_caller(human, mine) == {"seq": 1, "kind": "turn", "at": None, "sid": mine,
                                               "human": True, "reply": "Main Priya, reception se."}
    assert server._for_caller({**human, "sid": other}, mine) is None                  # someone else's call
    assert server._for_caller({**human, "human": False}, mine) is None                # the agent's own turns
    assert server._for_caller({"kind": "session.takeover", "sid": mine, "seq": 2}, mine)["kind"] == "session.takeover"
    assert server._for_caller({"kind": "booking", "sid": mine, "seq": 3}, mine) is None
    assert client.get("/api/sessions/" + "c" * 16 + "/events").status_code == 404
    talk = client.get("/talk").text
    assert "api/events?pack" not in talk and '"/events"' in talk


def _book_and_get_code(client, phone):
    sid = client.post("/api/sessions", json={"pack": CLINIC}).json()["session_id"]
    last = None
    for line in ["mujhe bukhar ke liye doctor dikhana hai", "kal subah ka time mil jayega", "haan ji wahi theek hai",
                 f"mera naam Ravi Kumar hai number {phone}", "haan confirm kar do"]:
        last = client.post(f"/api/sessions/{sid}/utterance", json={"text": line}).json()
    return last["card"]["booked"]["receipt"]


def _ask_to_cancel(client, phone, code, answer):
    sid = client.post("/api/sessions", json={"pack": CLINIC}).json()["session_id"]
    for line in ["meri booking cancel karni hai", f"mera number {phone} hai", f"code {code}"]:
        r = client.post(f"/api/sessions/{sid}/utterance", json={"text": line}).json()
    assert "cancel kar dun" in r["reply"]
    return client.post(f"/api/sessions/{sid}/utterance", json={"text": answer}).json()


@pytest.mark.parametrize("answer,phone", [("haan cancel kar do", "9876501301"), ("cancel kar do", "9876501302"),
                                          ("haan", "9876501303")])
def test_saying_cancel_to_cancel_kar_dun_cancels(client, answer, phone):
    """"haan cancel kar do" used to read as a no (cancel is a no-word) and the
    caller was asked for a new time instead."""
    code = _book_and_get_code(client, phone)
    r = _ask_to_cancel(client, phone, code, answer)
    assert r["tools"] == ["cancel_appointment"] and "cancel kar di" in r["reply"]


@pytest.mark.parametrize("answer,phone", [("nahi", "9876501304"), ("nahi cancel mat karo", "9876501305")])
def test_a_no_to_cancel_kar_dun_keeps_the_booking(client, answer, phone):
    code = _book_and_get_code(client, phone)
    r = _ask_to_cancel(client, phone, code, answer)
    assert r["tools"] == [] and "waise hi rahegi" in r["reply"] and "Kaunsa din" not in r["reply"]


def _talk(client, lines, pack=CLINIC):
    sid = client.post("/api/sessions", json={"pack": pack}).json()["session_id"]
    return [client.post(f"/api/sessions/{sid}/utterance", json={"text": line}).json() for line in lines]


def test_a_second_booking_on_the_same_number_can_be_cancelled_by_its_code(client):
    first = _book_and_get_code(client, "9876501306")
    second = _book_and_get_code(client, "9876501306")
    r = _ask_to_cancel(client, "9876501306", second, "haan")
    assert r["tools"] == ["cancel_appointment"]
    # the first booking is still there, and its own code still works
    assert "cancel kar dun" in _talk(client, ["meri booking cancel karni hai", "mera number 9876501306 hai",
                                             f"code {first}"])[-1]["reply"]


def test_clinic_questions_get_their_own_answer_not_the_timings(client):
    """Matching on 'kya'/'hai' sent every question to the timings answer."""
    replies = {q: _talk(client, [q])[0]["reply"] for q in [
        "video call pe consultation hota hai kya", "ghar pe doctor aa sakte hain kya",
        "blood test karwana hai", "meri report dikhani hai", "clinic kab khulta hai"]}
    assert "video consultation nahi" in replies["video call pe consultation hota hai kya"]
    assert "ghar par visit nahi" in replies["ghar pe doctor aa sakte hain kya"]
    assert "sample collection" in replies["blood test karwana hai"]
    assert "follow-up" in replies["meri report dikhani hai"]
    assert "subah 9 se raat 8" in replies["clinic kab khulta hai"]


def test_a_doctor_who_does_not_work_here_is_said_so(client):
    r = _talk(client, ["Dr Sharma se milna hai"])[0]
    assert r["reply"].startswith("Dr Sharma hamare yahan nahi hain") and "General Physician" in r["reply"]
    assert _talk(client, ["Mr Khanna se baat karni hai"], COACHING)[0]["reply"].startswith("Mr Khanna hamare yahan nahi")


def test_asking_when_a_doctor_is_free_offers_that_doctors_slots(client):
    r = _talk(client, ["Dr Malhotra kal kab milenge"])[0]
    assert r["tools"] == ["check_availability"] and "Dr Malhotra ke saath" in r["reply"] and "Chalega" in r["reply"]


def test_a_callers_surname_never_changes_the_doctor(client):
    rs = _talk(client, ["bukhar ke liye dikhana hai", "kal shaam", "pehla", "Neha Joshi 9876544444"])
    assert "Dr Joshi" not in rs[-1]["reply"] and "general consultation" in rs[-1]["reply"]


def test_a_doctor_for_another_service_is_explained(client):
    rs = _talk(client, ["daant mein dard hai Dr Mehta se dikhana hai", "kal"])
    assert "Dr Mehta General Physician hain" in rs[-1]["reply"] and "Dr Sheikh" in rs[-1]["reply"]


def test_pata_nahi_is_not_a_goodbye_and_is_never_repaired(client):
    rs = _talk(client, ["appointment chahiye", "pata nahi"])
    assert rs[-1]["corrected"] == "pata nahi" and not rs[-1]["end_call"]
    assert "bukhar hai" in rs[-1]["reply"]                       # examples, not "milte hain"


def test_a_closed_day_offers_the_next_open_day(client):
    rs = _talk(client, ["sunday ko bachche ka teeka lagwana hai"])
    assert "band rehte hain" in rs[0]["reply"] and "Dr " in rs[0]["reply"] and "Chalega" in rs[0]["reply"]


def test_a_yes_to_a_slot_offer_in_an_answer_starts_the_booking(client):
    rs = _talk(client, ["video call pe consultation hota hai kya", "haan"])
    assert "Aur kuch puchna tha" not in rs[0]["reply"]              # one question at a time
    assert "Kis takleef" in rs[1]["reply"]


# ── the clinic-owner and professor review (2026-12-18) ──────────────────────
def test_an_emergency_says_108_first_and_never_promises_a_transfer(client):
    for line in ["papa ke seene mein bahut dard ho raha hai", "mummy ko saans nahi aa rahi", "dadi behosh ho gayi hain"]:
        r = _talk(client, [line])[0]
        assert r["reply"].startswith("Ye emergency lag rahi hai. Turant 108 par call kijiye"), line
        assert "line par rahiye" not in r["reply"] and "jod raha hoon" not in r["reply"]
        assert r["guard"].startswith("emergency.") and r["outcome"] == "HANDED_OFF"


def test_an_english_caller_is_answered_in_english(client):
    rs = _talk(client, ["I want to book an appointment for my son, he has fever", "tomorrow evening", "first one",
                        "Amit Shah 9876512345"])
    assert rs[0]["reply"] == "Sure. Which day shall I look at?"
    assert "Does that work?" in rs[1]["reply"] and "Dr " in rs[1]["reply"]
    assert rs[-1]["reply"].startswith("Let me read that back: child consultation") and "Shall I confirm?" in rs[-1]["reply"]
    assert "The fee is ₹500" in rs[-1]["reply"]
    assert rs[0]["reply"] != _talk(client, ["mujhe bukhar ke liye doctor dikhana hai"])[0]["reply"]   # Hinglish stays Hinglish


def test_the_read_back_says_the_fee_and_a_cancel_names_the_booking(client):
    rs = _talk(client, ["mujhe bukhar ke liye doctor dikhana hai", "kal subah ka time mil jayega", "haan ji wahi theek hai",
                        "mera naam Ravi Kumar hai number 9876501307"])
    assert "Fees 400 rupaye clinic par dena hoga" in rs[-1]["reply"]
    code = _book_and_get_code(client, "9876501308")
    rs = _talk(client, ["meri booking cancel karni hai", "mera number 9876501308 hai", f"code {code}"])
    assert "ke saath wali booking cancel kar dun" in rs[-1]["reply"] and "Dr " in rs[-1]["reply"]
    done = _talk(client, ["meri booking cancel karni hai", "mera number 9876501308 hai", f"code {code}", "haan"])[-1]
    assert done["outcome"] == "CANCELLED"


def test_whatsapp_confirmation_carries_the_card_and_no_greeting_mid_thread(client):
    replies, visitor = [], None                       # the simulator page keeps the pass between messages
    for line in ["mujhe daant mein dard hai dentist dikhana hai", "kal subah 10 baje mil jayega?", "Anita Rao", "haan"]:
        r = client.post("/api/wa/incoming", json={"pack": CLINIC, "phone": "9811144409", "text": line,
                                                  "visitor": visitor}).json()
        visitor = r["visitor"]
        replies += [x["text"] for x in r["replies"]]
    assert "message kiya?" in replies[0] and "call kiya?" not in replies[0]
    done = replies[-1]
    for part in ("Fees: ₹300", "Pata: ", "Map: https://www.google.com/maps/search/", "Saath laiye: ", "/verify?code="):
        assert part in done, part
    nxt = client.post("/api/wa/incoming", json={"pack": CLINIC, "phone": "9811144409", "text": "meri booking cancel karni hai",
                                                "visitor": visitor}).json()
    assert not any(x["text"].startswith("Haanji, Smile Care Clinic") for x in nxt["replies"])   # same thread: no new greeting


def test_the_verify_page_reads_the_booking_state_and_takes_a_typed_code(client):
    page = client.get("/verify").text
    assert 'id="codeform"' in page and "cancel_appointment" in page and "previous_booking_id" in page


def test_the_waiting_room_screen_says_when_the_clinic_opens(client):
    d = client.get("/api/queue/display", params={"pack": CLINIC}).json()
    assert "open_now" in d and (d["open_now"] or "opens" in d)


def test_an_english_question_gets_the_english_answer(client):
    assert _talk(client, ["where is the clinic?"])[0]["reply"].startswith("We are in Vijay Nagar")
    assert _talk(client, ["clinic kahan hai"])[0]["reply"].startswith("Hum Vijay Nagar mein hain")


def test_a_student_in_distress_hears_a_helpline_not_a_transfer(client):
    r = _talk(client, ["beta bahut tension mein hai, jeena nahi chahta"], COACHING)[0]
    assert "Tele-MANAS helpline 14416" in r["reply"] and "112" in r["reply"] and "line par rahiye" not in r["reply"]
    assert r["guard"] == "emergency.distress"


def test_a_name_and_number_after_an_offer_take_the_offered_slot(client):
    rs = _talk(client, ["bukhar ke liye dikhana hai", "kal subah", "Neha Sharma 9876512399"])
    assert "Chalega?" in rs[1]["reply"]
    assert rs[2]["reply"].startswith("Ek baar dohra deta hoon — general consultation")
