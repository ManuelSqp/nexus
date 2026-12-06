"""5.42: who's online, for everyone: the sidebar shows "● 3 online" and, on a click, who (their name, and the teams you
share with them). Online means Nexus is open and visible in a browser or the app in the last ONLINE_MIN minutes: an open
page asks every minute while it's in front, which also keeps you counted (the request updates your "last active").
Account › Profile › "Show others when I'm online" (on by default) hides you; you still see the others.
Admins see the same list (Overview keeps its count).

5.46: every team page shows the team's people with a green dot when they're online (team_online), and "Review now?"
sends the ones online a notification (and, with a Discord webhook for the team, a message there) to review together."""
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


def team_online(store, t, me) -> list[dict]:
    """5.46: the team's accounts (owner and everyone it's shared with) with who they play as, online or not; someone
    who hides being online counts as offline (for the others)."""
    cut = datetime.now(timezone.utc).timestamp() - ONLINE_MIN * 60
    uids = [t.owner_id] + [u for u in store.team_roles(t.id) if u != t.owner_id]
    plays = {}
    for m in t.member_list:
        if m.get("user_id"):
            p = store.profile(m.get("pid"))
            if p is not None:
                plays[m["user_id"]] = p.name
    out = []
    for uid in uids:
        u = store.user(uid)
        if u is None or u.disabled:
            continue
        try:
            seen = datetime.fromisoformat(u.last_seen).timestamp() if u.last_seen else 0
        except ValueError:
            seen = 0
        on = seen >= cut and (u.id == me.id or not hidden(u))
        out.append({"uid": u.id, "name": u.label, "plays": plays.get(u.id, ""), "online": on, "you": u.id == me.id})
    return sorted(out, key=lambda x: (not x["online"], not x["you"], x["name"].lower()))


def register(app, store) -> None:
    @app.get("/api/online")
    def api_online():
        if g.user is None:
            return jsonify(error="login"), 401
        people = online(store, g.user)
        return jsonify(n=sum(1 for p in people if not p["hidden"]), people=people, minutes=ONLINE_MIN)

    @app.get("/api/teams/<int:tid>/online")
    def api_team_online(tid: int):
        t = _team(tid)
        return jsonify(people=team_online(store, t, g.user), minutes=ONLINE_MIN)

    @app.post("/api/teams/<int:tid>/review-now")
    def api_review_now(tid: int):
        """5.46: "Review now?": a notification to the team's people online now (not you), and the team's Discord."""
        import time
        t = _team(tid)
        key = f"reviewnow:{tid}"
        try:
            last = float(store.get(key) or 0)
        except ValueError:
            last = 0
        if time.time() - last < 300:
            return jsonify(error="Someone just asked: wait a few minutes before asking again."), 429
        store.set(key, str(time.time()))
        from flask import url_for

        from . import push
        url = url_for("team_evening", tid=tid)
        sent = 0
        for p in team_online(store, t, g.user):
            if p["online"] and not p["you"]:
                try:
                    push.send(store, p["uid"], "Review now?", f"{g.user.label} wants to review together: {t.name}",
                              url=url, tag=f"review-now-{tid}", kind="report")
                    sent += 1
                except Exception:                            # noqa: BLE001
                    pass
        posted = False
        try:
            from ..discord import channel, post as dpost
            hook = channel(t.discord_info, "focus")
            if hook:
                from flask import request
                base = (store.get("site_url") or request.host_url).rstrip("/")
                dpost(hook, f"🔎 **{g.user.label}** wants to review together now" + (f": {base}{url}" if base else "."))
                posted = True
        except Exception:                                    # noqa: BLE001
            pass
        return jsonify(sent=sent, discord=posted)

    def _team(tid: int):
        from flask import abort
        if g.user is None:
            abort(401)
        t = store.team(tid)
        if t is None or not (t.owner_id == g.user.id or store.has_team_access(tid, g.user.id) or g.user.is_admin):
            abort(404)
        return t
