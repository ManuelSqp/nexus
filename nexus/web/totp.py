"""5.6: two-factor login with an authenticator app (TOTP, RFC 6238: 6 digits, 30 seconds, SHA-1, the kind Google
Authenticator, Microsoft Authenticator, Aegis, 1Password and Bitwarden all read).

The secret is made here, shown once as a QR code and as text, and kept in the users table. A code is accepted for the
30-second step before and after the current one (phone clocks drift) and never twice (the last used step is stored).
Ten backup codes, each usable once, are shown when two-factor is turned on; only their hashes are kept."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
import secrets
import struct
import time
from urllib.parse import quote

STEP = 30
DIGITS = 6
WINDOW = 1                     # steps before / after the current one that still count
BACKUP_N = 10
ISSUER = "Nexus"


def new_secret() -> str:
    """160 random bits, base32 without padding (what authenticator apps expect)."""
    return base64.b32encode(secrets.token_bytes(20)).decode().rstrip("=")


def _key(secret: str) -> bytes:
    s = re.sub(r"[\s-]", "", secret or "").upper()
    return base64.b32decode(s + "=" * (-len(s) % 8))


def code_at(secret: str, step: int) -> str:
    mac = hmac.new(_key(secret), struct.pack(">Q", step), hashlib.sha1).digest()
    off = mac[-1] & 0x0F
    n = struct.unpack(">I", mac[off:off + 4])[0] & 0x7FFFFFFF
    return str(n % 10 ** DIGITS).zfill(DIGITS)


def now_step(t: float | None = None) -> int:
    return int((time.time() if t is None else t) // STEP)


def check(secret: str, code: str, last_step: int = 0, t: float | None = None) -> int | None:
    """The step the code belongs to (store it as the last used one), or None (wrong, too old, or used already)."""
    c = re.sub(r"\D", "", code or "")
    if not secret or len(c) != DIGITS:
        return None
    cur = now_step(t)
    for s in range(cur - WINDOW, cur + WINDOW + 1):
        if s > last_step and hmac.compare_digest(code_at(secret, s), c):
            return s
    return None


def uri(secret: str, account: str) -> str:
    """otpauth:// link: what the QR code holds."""
    label = quote(f"{ISSUER}:{account}", safe=":@")
    return f"otpauth://totp/{label}?secret={secret}&issuer={quote(ISSUER)}&algorithm=SHA1&digits={DIGITS}&period={STEP}"


def qr_svg(text: str) -> str:
    """The QR code as inline SVG ('' when segno isn't installed: the page then shows the secret to type in)."""
    try:
        import segno
    except ImportError:
        return ""
    import io
    buf = io.BytesIO()
    segno.make(text, error="m").save(buf, kind="svg", scale=5, border=2, dark="#000", light="#fff",
                                     xmldecl=False, svgns=True)
    return buf.getvalue().decode()


def grouped(secret: str) -> str:
    """'ABCD EFGH …' to type in by hand."""
    return " ".join(secret[i:i + 4] for i in range(0, len(secret), 4))


# ---- backup codes -----------------------------------------------------------------------------------------------
def _norm(code: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (code or "").lower())


def _hash(code: str) -> str:
    return hashlib.sha256(_norm(code).encode()).hexdigest()


def new_backup() -> tuple[list[str], str]:
    """(the codes to show once, the JSON of their hashes to store)."""
    alphabet = "abcdefghjkmnpqrstuvwxyz23456789"
    codes = ["".join(secrets.choice(alphabet) for _ in range(4)) + "-" + "".join(secrets.choice(alphabet) for _ in range(4))
             for _ in range(BACKUP_N)]
    return codes, json.dumps([_hash(c) for c in codes])


def use_backup(stored: str, code: str) -> str | None:
    """The stored JSON without this code (it's used up), or None if it isn't one of them."""
    if len(_norm(code)) != 8:
        return None
    try:
        hashes = [h for h in json.loads(stored or "[]") if isinstance(h, str)]
    except ValueError:
        return None
    h = _hash(code)
    for x in hashes:
        if hmac.compare_digest(x, h):
            hashes.remove(x)
            return json.dumps(hashes)
    return None


def backup_left(stored: str) -> int:
    try:
        return len(json.loads(stored or "[]"))
    except ValueError:
        return 0
