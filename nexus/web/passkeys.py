"""5.14: passkeys: log in with Windows Hello, a fingerprint or Face ID, a phone or a security key.

Account › Passkeys adds one (the browser asks for your fingerprint or PIN) and lists them, with *Remove*. On the login
page, *Log in with a passkey* asks the browser which one to use: no username, no password, no two-factor code (the
passkey is the second factor itself: something you have, unlocked by something you are or know). Passkeys can't be
phished: they only work on this site's address.

The address comes from Settings › Discord app › site address (`site_url`) when it's set, else from the request; a
passkey made on one address doesn't work on another. Uses py_webauthn."""
from __future__ import annotations

import base64
import json
import time
from urllib.parse import urlparse

from flask import flash, g, jsonify, redirect, render_template, request, session, url_for

from .security import note_login, public_origin, record
from .store import now

CHALLENGE_S = 300


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).decode().rstrip("=")


def _unb64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def site(store) -> tuple[str, list[str]]:
    """(rp_id, origins): the host name passkeys belong to and the addresses accepted for it. 5.16.3: the address the
    browser shows (https behind the reverse proxy), not the plain-http one the proxy talks to Nexus with."""
    here = public_origin()
    u = urlparse(here)
    # 5.16.5: always the https address of the host the passkey belongs to, whatever the proxy says. Safe: only a page
    # really on that host can make the browser sign for it (the browser sets the origin, the authenticator the host).
    origins = [here] + ([f"https://{u.hostname}"] if u.hostname and here != f"https://{u.hostname}" else [])
    saved = (store.get("site_url") or "").strip().rstrip("/")
    if saved and urlparse(saved).hostname == u.hostname and saved not in origins:
        origins.append(saved)
    return (u.hostname or "localhost"), origins


def _why(e: Exception) -> str:
    """What to tell the person when a new passkey doesn't check out (5.16.4: a fixed sentence, never the exception's
    own text; the details are in the server log)."""
    text = str(e).lower()
    if "origin" in text or "rp id" in text or "rp_id" in text:
        return ("The browser's answer didn't check out: the passkey was made for a different address. Open Nexus at "
                "its normal https address and try again.")
    if "challenge" in text:
        return "The browser's answer didn't check out: it took too long or was sent twice. Try again."
    if "verification" in text or "presence" in text:
        return "The browser's answer didn't check out: the fingerprint, face or PIN step was skipped. Try again."
    return "The browser's answer didn't check out. Try again; the server log (journalctl -u nexus) has the details."


def keys_of(store, uid: int) -> list[dict]:
    return [dict(r) for r in store._all("SELECT id, cred_id, name, created, last_used FROM passkeys WHERE user_id = ? "
                                         "ORDER BY created", (uid,))]


def register(app, store, log_in) -> None:
    import webauthn
    from webauthn.helpers.structs import (AuthenticatorSelectionCriteria, PublicKeyCredentialDescriptor,
                                          ResidentKeyRequirement, UserVerificationRequirement)

    @app.post("/account/passkeys/options")
    def passkey_add_options():
        rp_id, _origin = site(store)
        opts = webauthn.generate_registration_options(
            rp_id=rp_id, rp_name="Nexus", user_id=str(g.user.id).encode(), user_name=g.user.username,
            user_display_name=g.user.label,
            exclude_credentials=[PublicKeyCredentialDescriptor(id=_unb64(k["cred_id"])) for k in keys_of(store, g.user.id)],
            authenticator_selection=AuthenticatorSelectionCriteria(resident_key=ResidentKeyRequirement.REQUIRED,
                                                                   user_verification=UserVerificationRequirement.PREFERRED))
        session["pk_add"] = {"c": _b64(opts.challenge), "at": time.time()}
        return app.response_class(webauthn.options_to_json(opts), mimetype="application/json")

    @app.post("/account/passkeys")
    def passkey_add():
        st = session.pop("pk_add", None)
        if not st or time.time() - st["at"] > CHALLENGE_S:
            return jsonify(error="That took too long: try again."), 400
        rp_id, origin = site(store)
        body = request.get_json(silent=True) or {}
        try:
            v = webauthn.verify_registration_response(credential=json.dumps(body.get("credential") or {}),
                                                      expected_challenge=_unb64(st["c"]), expected_origin=origin,
                                                      expected_rp_id=rp_id)
        except Exception as e:                               # noqa: BLE001 (any malformed answer)
            app.logger.warning("passkey registration: %s (rp %s, origins %s)", e, rp_id, origin)
            return jsonify(error=_why(e)), 400
        name = " ".join(str(body.get("name") or "Passkey").split())[:60] or "Passkey"
        store._exec("INSERT INTO passkeys(user_id, cred_id, public_key, sign_count, name, created) VALUES(?, ?, ?, ?, ?, ?)",
                    (g.user.id, _b64(v.credential_id), v.credential_public_key, v.sign_count, name, now()))
        record(store, "2fa_on", g.user, detail=f"passkey added: {name}")
        return jsonify(ok=True)

    @app.post("/account/passkeys/<int:kid>/remove")
    def passkey_remove(kid: int):
        store._exec("DELETE FROM passkeys WHERE id = ? AND user_id = ?", (kid, g.user.id))
        record(store, "2fa_off", g.user, detail="passkey removed")
        flash("Passkey removed.", "ok")
        return redirect(url_for("account") + "#passkeys")

    @app.post("/login/passkey/options")
    def passkey_login_options():
        rp_id, _origin = site(store)
        opts = webauthn.generate_authentication_options(rp_id=rp_id,
                                                        user_verification=UserVerificationRequirement.PREFERRED)
        session["pk_login"] = {"c": _b64(opts.challenge), "at": time.time()}
        return app.response_class(webauthn.options_to_json(opts), mimetype="application/json")

    @app.post("/login/passkey")
    def passkey_login():
        st = session.pop("pk_login", None)
        if not st or time.time() - st["at"] > CHALLENGE_S:
            return jsonify(error="That took too long: try again."), 400
        cred = (request.get_json(silent=True) or {}).get("credential") or {}
        rows = store._all("SELECT * FROM passkeys WHERE cred_id = ?", (str(cred.get("id") or ""),))
        if not rows:
            record(store, "login_failed", None, "", "unknown passkey")
            return jsonify(error="This passkey isn't known here (removed, or made for another address)."), 401
        k = dict(rows[0])
        u = store.user(k["user_id"])
        rp_id, origin = site(store)
        try:
            v = webauthn.verify_authentication_response(credential=json.dumps(cred), expected_challenge=_unb64(st["c"]),
                                                        expected_rp_id=rp_id, expected_origin=origin,
                                                        credential_public_key=k["public_key"],
                                                        credential_current_sign_count=k["sign_count"])
        except Exception as e:                               # noqa: BLE001
            record(store, "login_failed", u, detail=f"passkey didn't check out ({e.__class__.__name__})")
            return jsonify(error="The passkey didn't check out."), 401
        if u is None or u.disabled:
            return jsonify(error="This account is disabled."), 403
        store._exec("UPDATE passkeys SET sign_count = ?, last_used = ? WHERE id = ?", (v.new_sign_count, now(), k["id"]))
        log_in(u)
        note_login(store, u, f"passkey ({k['name']})")
        return jsonify(ok=True, next=url_for("index"))

    @app.get("/account/passkeys")
    def passkeys_page():
        return render_template("passkeys.html", keys=keys_of(store, g.user.id))

    app.extensions["nexus"]["passkeys_of"] = lambda uid: keys_of(store, uid)
