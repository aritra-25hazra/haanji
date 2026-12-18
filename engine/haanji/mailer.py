"""Email out: sign-in codes and password resets, through Brevo's HTTPS API or
over SMTP.

Render's free web services block outbound SMTP (ports 25, 465 and 587), so a
free deployment sends through Brevo (free plan: 300 emails a day) on port 443:

    HAANJI_BREVO_API_KEY  a Brevo API key (SMTP & API → API keys)
    HAANJI_MAIL_FROM      the sender, e.g. "HaanJi <you@gmail.com>"; required with
                          Brevo, and the address must be a verified Brevo sender

SMTP works anywhere outbound mail is allowed (a laptop, a paid instance); a
Gmail account with an App Password is enough:

    HAANJI_SMTP_HOST      smtp.gmail.com
    HAANJI_SMTP_PORT      465 (implicit TLS) or 587 (STARTTLS)
    HAANJI_SMTP_USER      the account
    HAANJI_SMTP_PASSWORD  its App Password (never the account password)
    HAANJI_MAIL_FROM      the sender shown; defaults to the user

With both set, Brevo is used. Nothing here logs or reports a secret: status()
says whether mail is set up, through which route, and how the last send went,
with the recipient masked.
"""
from __future__ import annotations
import asyncio
import datetime as dt
import os
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import parseaddr
from typing import Any

LAST_SEND: dict[str, Any] = {}
BREVO_URL = "https://api.brevo.com/v3/smtp/email"
NOT_SET_UP = "mail is not set up (HAANJI_BREVO_API_KEY and HAANJI_MAIL_FROM, or HAANJI_SMTP_*)"


def _env(name: str) -> str:
    return (os.environ.get(name) or "").strip()


def _sender() -> tuple[str, str]:
    """(display name, address) from HAANJI_MAIL_FROM."""
    name, addr = parseaddr(_env("HAANJI_MAIL_FROM"))
    return name, addr if "@" in addr else ""


def _brevo() -> bool:
    return bool(_env("HAANJI_BREVO_API_KEY") and _sender()[1])


def _smtp() -> bool:
    return bool(_env("HAANJI_SMTP_HOST") and _env("HAANJI_SMTP_USER") and _env("HAANJI_SMTP_PASSWORD"))


def configured() -> bool:
    return _brevo() or _smtp()


def _mask(addr: str) -> str:
    name, _, domain = addr.partition("@")
    return f"{name[:1]}…@{domain}" if domain else "…"


def status() -> dict[str, Any]:
    route = "brevo" if _brevo() else "smtp" if _smtp() else None
    return {"configured": configured(), "via": route, "last_send": dict(LAST_SEND) or None}


def _send_sync(to: str, subject: str, text: str) -> None:
    host, user, password = _env("HAANJI_SMTP_HOST"), _env("HAANJI_SMTP_USER"), _env("HAANJI_SMTP_PASSWORD")
    port = int(_env("HAANJI_SMTP_PORT") or 465)
    msg = EmailMessage()
    msg["From"] = _env("HAANJI_MAIL_FROM") or user
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(text)
    context = ssl.create_default_context()
    if port == 465:
        with smtplib.SMTP_SSL(host, port, context=context, timeout=15) as smtp:
            smtp.login(user, password)
            smtp.send_message(msg)
    else:
        with smtplib.SMTP(host, port, timeout=15) as smtp:
            smtp.starttls(context=context)
            smtp.login(user, password)
            smtp.send_message(msg)


class BrevoError(Exception):
    pass


async def _send_brevo(to: str, subject: str, text: str) -> None:
    import httpx
    name, addr = _sender()
    body = {"sender": {"name": name or "HaanJi", "email": addr}, "to": [{"email": to}],
            "subject": subject, "textContent": text}
    async with httpx.AsyncClient(timeout=15) as http:
        r = await http.post(BREVO_URL, json=body, headers={"api-key": _env("HAANJI_BREVO_API_KEY"),
                                                          "accept": "application/json"})
    if r.status_code >= 300:
        try:
            why = r.json().get("message") or r.text
        except ValueError:
            why = r.text
        raise BrevoError(f"HTTP {r.status_code} {why}")


async def send(to: str, subject: str, text: str) -> bool:
    """True when the provider accepted the message. A failure is remembered for
    /api/status (type and a short message, never a credential) and returns
    False; it never raises into a request."""
    import httpx
    when = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    if not configured():
        LAST_SEND.clear()
        LAST_SEND.update({"at": when, "to": _mask(to), "ok": False, "error": NOT_SET_UP})
        return False
    try:
        if _brevo():
            await _send_brevo(to, subject, text)
        else:
            await asyncio.to_thread(_send_sync, to, subject, text)
    except (smtplib.SMTPException, OSError, ssl.SSLError, httpx.HTTPError, BrevoError) as exc:
        message = str(exc)
        for secret in (_env("HAANJI_SMTP_PASSWORD"), _env("HAANJI_BREVO_API_KEY")):
            if secret:
                message = message.replace(secret, "…")
        LAST_SEND.clear()
        LAST_SEND.update({"at": when, "to": _mask(to), "ok": False, "error": f"{type(exc).__name__}: {message[:200]}"})
        return False
    LAST_SEND.clear()
    LAST_SEND.update({"at": when, "to": _mask(to), "ok": True})
    return True


def code_mail(code: str, purpose: str) -> tuple[str, str]:
    """The subject and body of a sign-in or reset code, in English and Hinglish."""
    what = "password reset" if purpose == "reset" else "sign-in"
    kya = "password reset" if purpose == "reset" else "login"
    subject = f"HaanJi {what} code: {code}"
    body = (f"Your HaanJi {what} code is {code}. It works for 5 minutes. Do not share it with anyone.\n\n"
            f"Aapka HaanJi {kya} code {code} hai. Yeh 5 minute tak chalega. Kisi ko mat batayein.\n\n"
            "If you did not ask for this code, you can ignore this email; your account is unchanged.\n")
    return subject, body
