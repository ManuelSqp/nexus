"""5.13: tell the admins when something on the server breaks.

Every 5 minutes (with the other scheduled work) the health checks run (ops.checks: background work, disk space,
backups, the worker, match data, mail…). A check that's red twice in a row (so a short blip doesn't count) sends every
admin a notification (bell and push) and, when the mail server is set up and the admin has an email, an email. When it
turns green again, one more: "fixed". Never more than one message per check and problem.

On by default; Server › Health has the switch (Tell the admins when something breaks). 5.57: each admin can turn the
bell and push off for himself (Account › Notifications › Server problems); the email still goes out."""
from __future__ import annotations

import json
import time

from flask import flash, redirect, request, url_for

from . import mail

KEY = "alerts_state"


def enabled(store) -> bool:
    return store.get("alerts_on") != "0"


def tick(app, store, now: float | None = None) -> list[tuple[str, str]]:
    """-> [(check key, "broken" | "fixed")] sent this time."""
    if not enabled(store):
        return []
    now = now or time.time()
    items = {c["key"]: c for c in app.extensions["nexus"]["health_checks"]()}
    try:
        st = json.loads(store.get(KEY) or "{}")
    except ValueError:
        st = {}
    sent = []
    for key, c in items.items():
        s = st.get(key) or {}
        if c["state"] == "bad":
            s["bad"] = int(s.get("bad") or 0) + 1
            if s["bad"] >= 2 and not s.get("sent"):
                s["sent"], s["since"] = True, now
                _send(app, store, f"Nexus: {c['title']}", (c.get("detail") or "") + "\n\nServer › Health shows the details.")
                sent.append((key, "broken"))
        else:
            if s.get("sent"):
                _send(app, store, f"Nexus: fixed: {c['title']}",
                      f"This works again (it was broken for {max(1, int((now - float(s.get('since') or now)) // 60))} min).")
                sent.append((key, "fixed"))
            s = {}
        st[key] = s
    store.set(KEY, json.dumps({k: v for k, v in st.items() if v}))
    return sent


def _send(app, store, title: str, body: str) -> None:
    from . import push
    for u in store.users():
        if not u.is_admin or u.disabled:
            continue
        try:
            push.send(store, u.id, title, body[:200], url="/admin/health", tag="health", kind="admin")   # 5.57: switchable
        except Exception:                                   # noqa: BLE001
            app.logger.exception("alert push")
        if u.email and mail.configured(store):
            try:
                mail.send(store, u.email, title, body + "\n")
            except Exception as e:                          # noqa: BLE001 (the bell still has it)
                app.logger.warning("alert mail: %s", mail.describe(e))


def register(app, store, admin_required) -> None:
    app.extensions["nexus"].setdefault("ticks", []).append(lambda: tick(app, store))

    @app.post("/admin/health/alerts")
    @admin_required
    def health_alerts():
        store.set("alerts_on", "1" if request.form.get("on") else "0")
        flash("Admins get a message when something breaks." if request.form.get("on") else "No more messages about broken things.", "ok")
        return redirect(url_for("admin_health"))
