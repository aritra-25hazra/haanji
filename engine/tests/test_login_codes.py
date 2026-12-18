"""Sign-in and password-reset codes by email (Brevo's HTTPS API, or SMTP such as a Gmail App Password):
the mail goes out, the answer never reveals an account, codes are single-use,
throttled and expire, and a reset signs every device out."""
import json
import re
import smtplib

import pytest
from fastapi.testclient import TestClient

from haanji import mailer, server
from haanji.auth import AuthStore

OWNER, EMAIL, PASSWORD = "9800000001", "owner@clinic.test", "a-long-passphrase"


class FakeSMTP:
    sent: list = []

    def __init__(self, host, port, context=None, timeout=None):
        self.host, self.port = host, port

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def login(self, user, password):
        if password != "app-password":
            raise smtplib.SMTPAuthenticationError(535, b"bad credentials app-password-wrong")

    def send_message(self, msg):
        FakeSMTP.sent.append(msg)


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(server, "auth", AuthStore(str(tmp_path / "auth.sqlite"), "test-secret"))
    monkeypatch.setattr(server, "AUTH_ENABLED", True)
    monkeypatch.setattr(server, "AUTH_DEV", False)
    for k, v in {"HAANJI_SMTP_HOST": "smtp.test", "HAANJI_SMTP_PORT": "465", "HAANJI_SMTP_USER": "me@gmail.test",
                 "HAANJI_SMTP_PASSWORD": "app-password", "HAANJI_MAIL_FROM": "HaanJi <me@gmail.test>"}.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(smtplib, "SMTP_SSL", FakeSMTP)
    FakeSMTP.sent = []
    server._buckets.clear()
    server.auth.upsert_user(OWNER, "owner", ["*"], name="Owner")
    server.auth.set_password(OWNER, EMAIL, PASSWORD)
    yield TestClient(server.app)
    server._buckets.clear()


def code_from_last_mail() -> str:
    return re.search(r"\b(\d{6})\b", FakeSMTP.sent[-1]["Subject"]).group(1)


def test_a_sign_in_code_arrives_by_email_and_signs_in_once(client):
    assert client.post("/api/auth/email-code", json={"email": EMAIL}).json() == {"sent": True}
    msg = FakeSMTP.sent[-1]
    assert msg["To"] == EMAIL and "sign-in code" in msg["Subject"] and "5 minute" in msg.get_content()
    code = code_from_last_mail()
    r = client.post("/api/auth/email-verify", json={"email": EMAIL.upper(), "code": code})
    assert r.status_code == 200 and r.json()["token"]
    assert client.post("/api/auth/email-verify", json={"email": EMAIL, "code": code}).status_code == 401


def test_an_unknown_email_gets_the_same_answer_and_no_mail(client):
    assert client.post("/api/auth/email-code", json={"email": "nobody@clinic.test"}).json() == {"sent": True}
    assert FakeSMTP.sent == []


def test_codes_are_throttled_silently_and_wrong_guesses_lock(client):
    for _ in range(5):
        r = client.post("/api/auth/email-code", json={"email": EMAIL})
        assert r.status_code == 200 and r.json() == {"sent": True}       # a 429 would reveal the account
    assert len(FakeSMTP.sent) == 3
    good = code_from_last_mail()
    for _ in range(10):
        assert client.post("/api/auth/email-verify", json={"email": EMAIL, "code": "000000"}).status_code == 401
    assert client.post("/api/auth/email-verify", json={"email": EMAIL, "code": good}).status_code == 401  # locked


def test_a_reset_lifts_the_wrong_password_lock(client):
    for _ in range(10):
        client.post("/api/auth/login", json={"email": EMAIL, "password": "wrong-passphrase"})
    assert client.post("/api/auth/login", json={"email": EMAIL, "password": PASSWORD}).status_code == 429
    client.post("/api/auth/email-code", json={"email": EMAIL, "purpose": "reset"})
    assert client.post("/api/auth/reset", json={"email": EMAIL, "code": code_from_last_mail(),
                                                "password": "a-newer-passphrase"}).status_code == 200
    assert client.post("/api/auth/login", json={"email": EMAIL, "password": "a-newer-passphrase"}).status_code == 200


def test_a_reset_code_sets_a_new_password_and_signs_every_device_out(client):
    old = client.post("/api/auth/login", json={"email": EMAIL, "password": PASSWORD}).json()["token"]
    client.post("/api/auth/email-code", json={"email": EMAIL, "purpose": "reset"})
    assert "password reset" in FakeSMTP.sent[-1]["Subject"]
    code = code_from_last_mail()
    weak = client.post("/api/auth/reset", json={"email": EMAIL, "code": code, "password": "short"})
    assert weak.status_code == 422 and "at least 10" in weak.json()["detail"]
    ok = client.post("/api/auth/reset", json={"email": EMAIL, "code": code, "password": "a-newer-passphrase"})
    assert ok.status_code == 200
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {old}"}).status_code == 401
    assert client.post("/api/auth/login", json={"email": EMAIL, "password": "a-newer-passphrase"}).status_code == 200
    assert client.post("/api/auth/login", json={"email": EMAIL, "password": PASSWORD}).status_code == 401
    assert any(a["path"] == "/api/auth/reset" for a in server.auth.audit())


def test_a_login_code_cannot_reset_a_password(client):
    client.post("/api/auth/email-code", json={"email": EMAIL, "purpose": "login"})
    code = code_from_last_mail()
    r = client.post("/api/auth/reset", json={"email": EMAIL, "code": code, "password": "a-newer-passphrase"})
    assert r.status_code == 401


def test_without_mail_set_up_the_server_says_so(client, monkeypatch):
    monkeypatch.delenv("HAANJI_SMTP_HOST")
    r = client.post("/api/auth/email-code", json={"email": EMAIL})
    assert r.status_code == 409 and "HAANJI_SMTP" in r.json()["detail"]
    assert client.get("/api/status").json()["auth"]["email_codes"] is False


def test_a_failed_send_is_reported_without_the_password(client, monkeypatch):
    monkeypatch.setenv("HAANJI_SMTP_PASSWORD", "app-password-wrong")
    assert client.post("/api/auth/email-code", json={"email": EMAIL}).json() == {"sent": True}
    st = client.get("/api/status").json()["mail"]
    assert st["configured"] is True and st["last_send"]["ok"] is False
    assert "SMTPAuthenticationError" in st["last_send"]["error"] and "app-password-wrong" not in str(st)
    assert st["last_send"]["to"] == "o…@clinic.test"
    assert mailer.status()["last_send"]["ok"] is False


def test_a_reset_survives_a_restart_and_a_changed_environment_password_applies(tmp_path, monkeypatch):
    db = str(tmp_path / "boot.sqlite")
    monkeypatch.setattr(server, "AUTH_ENABLED", True)
    monkeypatch.setenv("HAANJI_OWNER_EMAIL", "boss@clinic.test")
    monkeypatch.setenv("HAANJI_OWNER_PASSWORD", "from-the-environment")

    def boot():                                       # what each restart does
        monkeypatch.setattr(server, "auth", AuthStore(db, "test-secret"))
        server.seed_owner()
        return server.auth

    a = boot()
    assert a.check_password("boss@clinic.test", "from-the-environment") is not None
    a.set_password(a.phone_for_email("boss@clinic.test"), "boss@clinic.test", "chosen-after-a-reset")
    a = boot()
    assert a.check_password("boss@clinic.test", "chosen-after-a-reset") is not None, "the restart undid the reset"
    assert a.check_password("boss@clinic.test", "from-the-environment") is None
    monkeypatch.setenv("HAANJI_OWNER_PASSWORD", "changed-in-render-on-purpose")
    a = boot()
    assert a.check_password("boss@clinic.test", "changed-in-render-on-purpose") is not None


def test_signing_in_right_after_a_reset_gives_a_token_that_works(tmp_path):
    a = AuthStore(str(tmp_path / "auth.sqlite"), "test-secret")
    a.upsert_user(OWNER, "owner", ["*"], name="Owner")
    t0 = 1_800_000_000.2
    a.revoke(OWNER, now=t0)                           # what a reset does
    old = a.token_for(a.user(OWNER), now=t0 - 0.1)
    new = a.token_for(a.user(OWNER), now=t0 + 0.5)    # the same second, just after
    assert a.verify_token(old, now=t0 + 1) is None
    assert a.verify_token(new, now=t0 + 1) is not None

@pytest.fixture
def brevo(client, monkeypatch):
    """Brevo's HTTPS API in place of SMTP (Render's free plan blocks SMTP ports)."""
    import httpx
    calls = []
    real = httpx.AsyncClient

    def answer(request):
        calls.append(request)
        if request.headers["api-key"] != "xkeysib-good":
            return httpx.Response(401, json={"code": "unauthorized", "message": "Key not found"})
        return httpx.Response(201, json={"messageId": "<1@brevo>"})

    monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(answer), **kw))
    monkeypatch.setenv("HAANJI_BREVO_API_KEY", "xkeysib-good")
    return calls


def test_brevo_carries_the_code_when_its_key_is_set(client, brevo):
    assert client.post("/api/auth/email-code", json={"email": EMAIL}).json() == {"sent": True}
    assert FakeSMTP.sent == [] and len(brevo) == 1
    req = brevo[0]
    body = json.loads(req.content)
    assert str(req.url) == mailer.BREVO_URL and req.headers["api-key"] == "xkeysib-good"
    assert body["sender"] == {"name": "HaanJi", "email": "me@gmail.test"} and body["to"] == [{"email": EMAIL}]
    code = re.search(r"\b(\d{6})\b", body["subject"]).group(1)
    assert "5 minute" in body["textContent"]
    assert client.post("/api/auth/email-verify", json={"email": EMAIL, "code": code}).status_code == 200
    st = client.get("/api/status").json()["mail"]
    assert st["via"] == "brevo" and st["last_send"]["ok"] is True


def test_a_brevo_failure_is_reported_without_the_key(client, brevo, monkeypatch):
    monkeypatch.setenv("HAANJI_BREVO_API_KEY", "xkeysib-wrong")
    client.post("/api/auth/email-code", json={"email": EMAIL})
    st = client.get("/api/status").json()["mail"]
    assert st["last_send"]["ok"] is False and "401" in st["last_send"]["error"]
    assert "xkeysib-wrong" not in str(st)


def test_brevo_needs_a_sender_address(client, brevo, monkeypatch):
    monkeypatch.delenv("HAANJI_MAIL_FROM")
    assert mailer.status()["via"] == "smtp"                    # SMTP is still set in this fixture
    for k in ("HAANJI_SMTP_HOST", "HAANJI_SMTP_USER", "HAANJI_SMTP_PASSWORD"):
        monkeypatch.delenv(k)
    assert mailer.configured() is False
    assert client.post("/api/auth/email-code", json={"email": EMAIL}).status_code == 409
