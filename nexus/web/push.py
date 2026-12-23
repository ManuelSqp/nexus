"""Push notifications for the installed app (and desktop browsers): Web Push with VAPID keys.

The server makes its own key pair the first time it's needed (kept in the database, the private
key is never shown). Each browser / phone that turns notifications on stores a subscription;
messages go to all of a user's subscriptions, gone ones (404 / 410) are removed.

What is sent (each can be switched off per user under Account):
  report   a coaching report you started is done (or failed)
  match    match day: 90 minutes before the match time, with a link to the match screen
  practice 60 minutes before a practice session
  warmup   30 minutes before the match: your aim warm-up
  reminder the team's own reminders (4.92, Premier › Availability)
4.92: every message also lands in the bell (store.inbox), with or without a device that has push on; the Nexus app
for Windows shows the bell's new ones as Windows notifications (it can't do Web Push).
iOS shows them only for the app added to the home screen (iOS 16.4+); everything needs HTTPS.
"""
from __future__ import annotations

import json
import threading
from datetime import date, datetime

KINDS = {"report": ("Report ready", "When a coaching report you started is done or failed."),
         "match": ("Match day", "90 minutes before your match time, with a link to the match screen."),
         "practice": ("Practice", "60 minutes before a practice session, with what's on the plan."),
         "warmup": ("Warm-up", "30 minutes before your match: your aim warm-up."),
         "reminder": ("Team reminders", "The team's reminders for matches, practice and events (Premier › Availability)."),
         "challenge": ("Range challenge", "When a teammate beats your score in today's range challenge."),   # 5.50
         "strats": ("Strat changes", "When a teammate changes a strat for this week's map."),               # 5.51
         "review": ("Review plans", "When someone plans a review for later today, and 10 minutes before it."),   # 5.51
         "focus": ("Your focus", "After a match: whether you kept your focus, and the next one."),   # 5.144.0
         "polls": ("Polls and team rules", "When a teammate asks the team something or suggests a rule."),   # 5.149.0
         "break": ("Take a break?", "When tonight's games end on 2 losses or more in a row (after your games load)."),  # 5.57
         "roster": ("Opponent rosters", "When a team you scouted has a new player or lost one (after scouting them again)."),
         "maps": ("Map pool", "When maps leave or join the pool (a new act): what's on the old ones, what the new one needs."),
         "scrims": ("Scrim finder", "When a team asks for your scrim, or accepts yours (Find a scrim)."),   # 5.71
         "checkin": ("After a match", "A 2-minute check-in after a team match: who called, comms, mood, the worst habit."),   # 5.70
         "admin": ("Server problems", "Admins: when a health check turns red (server errors, failed reports, backups, the API key).")}


def available() -> bool:
    try:
        import pywebpush  # noqa: F401
        import py_vapid  # noqa: F401
        return True
    except Exception:
        return False


def keys(store) -> tuple[str, str]:
    """(public key for the browser, private key PEM); made once and kept in the settings."""
    pub, priv = store.get("push_vapid_public"), store.get("push_vapid_private")
    if pub and priv:
        return pub, priv
    from cryptography.hazmat.primitives import serialization
    from py_vapid import Vapid01, b64urlencode
    v = Vapid01()
    v.generate_keys()
    priv = v.private_pem().decode()
    raw = v.public_key.public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    pub = b64urlencode(raw)
    store.set("push_vapid_private", priv)
    store.set("push_vapid_public", pub)
    return pub, priv


def wants(user, kind: str) -> bool:
    try:
        prefs = json.loads(user.prefs or "{}")
    except ValueError:
        prefs = {}
    return bool((prefs.get("notify") or {}).get(kind, True))


def outside(endpoint: str) -> bool:
    """A push address on the internet. A name that can't be looked up right now is fine: sending fails by itself then."""
    import ipaddress
    import socket
    from urllib.parse import urlsplit
    try:
        u = urlsplit(endpoint)
        infos = socket.getaddrinfo(u.hostname or "", u.port or 443, proto=socket.IPPROTO_TCP)
    except (OSError, UnicodeError):
        return True
    except ValueError:
        return False
    return all(ipaddress.ip_address(i[4][0].split("%")[0]).is_global for i in infos)


def _send_one(store, sub: dict, payload: dict, priv: str, claim: str) -> bool:
    from py_vapid import Vapid01
    from pywebpush import WebPushException, webpush
    if not outside(sub["endpoint"]):
        return False
    try:
        webpush(subscription_info={"endpoint": sub["endpoint"], "keys": json.loads(sub["keys"] or "{}")},
                data=json.dumps(payload), vapid_private_key=Vapid01.from_pem(priv.encode()),
                vapid_claims={"sub": claim}, timeout=10, ttl=6 * 3600)
        return True
    except WebPushException as e:
        code = getattr(getattr(e, "response", None), "status_code", None)
        if code in (404, 410):                       # the browser dropped it: forget it
            store.remove_push_sub(sub["endpoint"])
        return False
    except Exception:
        return False


def quiet_hours(user) -> tuple[str, str] | None:
    """5.53: ("23:00", "08:00") when the user set quiet hours (Account › Notifications), else None."""
    try:
        q = (json.loads(user.prefs or "{}") or {}).get("quiet") or {}
    except ValueError:
        return None
    a, b = q.get("from"), q.get("to")
    ok = lambda x: isinstance(x, str) and len(x) == 5 and x[2] == ":" and x[:2].isdigit() and x[3:].isdigit()   # noqa: E731
    return (a, b) if ok(a) and ok(b) and a != b else None


def is_quiet(user, now: datetime | None = None) -> bool:
    """In the user's quiet hours now (they may run past midnight)."""
    q = quiet_hours(user)
    if q is None:
        return False
    t = (now or datetime.now()).strftime("%H:%M")
    a, b = q
    return a <= t < b if a < b else (t >= a or t < b)


def send(store, user_id: int, title: str, body: str, url: str = "/", tag: str = "", kind: str | None = None,
         wait: bool = False, actions: list[dict] | None = None, act: dict | None = None) -> int:
    """Put it in the user's bell, then send it to every device of theirs with push on. Returns the number of
    devices (sending runs in the background). 5.53: actions ([{action, title}]) are buttons on the notification;
    act ({url, …}) is where the service worker sends the button pressed. In the user's quiet hours it only goes to
    the bell."""
    u = store.user(user_id)
    if u is None or (kind and not wants(u, kind)):
        return 0
    if u.ui.get("lang", "en") != "en":
        from ..i18n import tr
        title, body = tr(title, u.ui["lang"]), tr(body, u.ui["lang"])
    try:
        store.add_inbox(user_id, title, body, url, kind or tag or "")
    except Exception:
        pass
    if not available() or (is_quiet(u) and tag != "test"):
        return 0
    subs = store.push_subs(user_id)
    if not subs:
        return 0
    _, priv = keys(store)
    claim = store.get("push_claim") or "mailto:Nexus@localhost"
    payload = {"title": title, "body": body, "url": url, "tag": tag or kind or "Nexus"}
    if actions:
        lang = u.ui.get("lang", "en")
        if lang != "en":
            from ..i18n import tr
            actions = [{**a, "title": tr(a["title"], lang)} for a in actions]
            act = {**(act or {}), **{k: tr(v, lang) for k, v in (act or {}).items() if k in ("ok", "fail")}}
        payload["actions"], payload["act"] = actions[:3], act or {}

    def run():
        for s in subs:
            _send_one(store, s, payload, priv, claim)
    if wait:
        run()
    else:
        threading.Thread(target=run, daemon=True, name="push").start()
    return len(subs)


def match_day_tick(store, match_window) -> list[int]:
    """Once per team and match day, when the match window opens: ping everyone who sees the team."""
    done = []
    today = date.today().isoformat()
    users = store.users()
    for t in store.all_teams():
        if not match_window(t):
            continue
        info = t.sync_info
        if (info.get("push") or {}).get("match_day") == today:
            continue
        info.setdefault("push", {})["match_day"] = today
        store.update_team(t.id, sync=info)
        for u in users:
            if any(x.id == t.id for x in store.teams_for_user(u.id)):
                send(store, u.id, f"Match day: {t.name}", "Your match is coming up. Open the match screen for the comp, plans and strats.",
                     url=f"/teams/{t.id}/match", tag=f"match-{t.id}", kind="match")
        done.append(t.id)
    return done
