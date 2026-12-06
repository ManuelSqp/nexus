"""5.42: who's online, for everyone: the sidebar shows "● 3 online" and, on a click, who (their name, and the teams you
share with them). Online means Nexus is open and visible in a browser or the app in the last ONLINE_MIN minutes: an open
page asks every minute while it's in front, which also keeps you counted (the request updates your "last active").
Account › Profile › "Show others when I'm online" (on by default) hides you; you still see the others.
Admins see the same list (Overview keeps its count)."""
from __future__ import annotations

from datetime import datetime, timezone

from flask import g, jsonify

ONLINE_MIN = 5


def hidden(u) -> bool:
    import json
    try:
        return bool(json.loads(u.prefs or "{}").get("hide_online"))
    except ValueError:
        return False


def online(store, me) -> list[dict]:
    """The accounts online now (the ones that show themselves, and you), you first, then by name."""
    now = datetime.now(timezone.utc)
    mine = {t.id: t.name for t in store.teams_for_user(me.id)}
    out = []
    for u in store.online_users(ONLINE_MIN):
        if u.id != me.id and hidden(u):
            continue
        try:
            ago = max(0, int((now - datetime.fromisoformat(u.last_seen)).total_seconds()))
        except ValueError:
            ago = 0
        shared = sorted({mine[t.id] for t in store.teams_for_user(u.id) if t.id in mine}) if u.id != me.id else []
        out.append({"name": u.label, "you": u.id == me.id, "teams": shared, "ago": ago,
                    "hidden": u.id == me.id and hidden(u)})
    return sorted(out, key=lambda x: (not x["you"], x["name"].lower()))


def register(app, store) -> None:
    @app.get("/api/online")
    def api_online():
        if g.user is None:
            return jsonify(error="login"), 401
        people = online(store, g.user)
        return jsonify(n=sum(1 for p in people if not p["hidden"]), people=people, minutes=ONLINE_MIN)
