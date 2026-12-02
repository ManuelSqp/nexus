"""5.5: sending an email (only for "Forgot your password?" and the test in Settings), through the SMTP server set in
Settings › Email. Nothing else is sent by email."""
from __future__ import annotations

import smtplib
import ssl
from email.message import EmailMessage

KEYS = ("smtp_host", "smtp_port", "smtp_user", "smtp_password", "smtp_from", "smtp_security")
SECURITY = ("starttls", "ssl", "none")


def configured(store) -> bool:
    return bool((store.get("smtp_host") or "").strip() and (store.get("smtp_from") or "").strip())


def send(store, to: str, subject: str, body: str, timeout: float = 15.0) -> None:
    """Raises OSError / smtplib.SMTPException with what went wrong."""
    host = (store.get("smtp_host") or "").strip()
    if not host:
        raise smtplib.SMTPException("no mail server set (Settings › Email)")
    sec = store.get("smtp_security") or "starttls"
    try:
        port = int(store.get("smtp_port") or (465 if sec == "ssl" else 587))
    except ValueError:
        port = 587
    msg = EmailMessage()
    msg["From"] = (store.get("smtp_from") or "").strip()
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)
    ctx = ssl.create_default_context()
    if sec == "ssl":
        server = smtplib.SMTP_SSL(host, port, timeout=timeout, context=ctx)
    else:
        server = smtplib.SMTP(host, port, timeout=timeout)
    with server:
        if sec == "starttls":
            server.starttls(context=ctx)
        user = (store.get("smtp_user") or "").strip()
        if user:
            server.login(user, store.get("smtp_password") or "")
        server.send_message(msg)


def describe(e: Exception) -> str:
    if isinstance(e, smtplib.SMTPAuthenticationError):
        return "the mail server refused the username or password"
    if isinstance(e, (TimeoutError, ConnectionRefusedError)):
        return "the mail server didn't answer (host or port wrong, or blocked)"
    if isinstance(e, ssl.SSLError):
        return f"encryption failed ({e.reason or e}); try another security setting"
    return f"{e.__class__.__name__}: {str(e)[:160]}"
