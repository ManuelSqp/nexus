"""5.42: who's online, for everyone: the sidebar shows "● 3 online" and, on a click, who (their name, and the teams you
share with them). Online means Nexus is open and visible in a browser or the app in the last ONLINE_MIN minutes: an open
page asks every minute while it's in front, which also keeps you counted (the request updates your "last active").
Account › Profile › "Show others when I'm online" (on by default) hides you; you still see the others.
Admins see the same list (Overview keeps its count).

5.46: every team page shows the team's people with a green dot when they're online (team_online), and "Review now?"
sends the ones online a notification (and, with a Discord webhook for the team, a message there) to review together.

5.132.0: when the others were last online: the menu's list has "Last online" under the ones online now (the last
RECENT_DAYS days, at most RECENT_MAX people), and team pages show it next to the ones offline. Someone who hides being
online hides this too.

5.133.0: the lists show the account (login) name, not the in-game name; team pages add who someone plays as."""
from __future__ import annotations

from datetime import datetime, timezone

from flask import g, jsonify

ONLINE_MIN = 5
RECENT_DAYS = 30
RECENT_MAX = 15


def _seen(u) -> float:
    """last_seen as a timestamp (0: never or unreadable)."""
    try:
        return datetime.fromisoformat(u.last_seen).timestamp() if u.last_seen else 0.0
    except ValueError:
        return 0.0


def recent(store, me) -> list[dict]:
    """5.132.0: the accounts not online now that were in the last RECENT_DAYS days (the ones that show themselves),
    newest first: {name, teams you share, seen}."""
    now = datetime.now(timezone.utc).timestamp()
    on_cut, old_cut = now - ONLINE_MIN * 60, now - RECENT_DAYS * 86400
    mine = {t.id: t.name for t in store.teams_for_user(me.id)}
    out = []
    for u in store.users():
        seen = _seen(u)
        if u.id == me.id or u.disabled or hidden(u) or not (old_cut <= seen < on_cut):
            continue
        shared = sorted({mine[t.id] for t in store.teams_for_user(u.id) if t.id in mine})
        out.append({"name": u.username, "teams": shared, "seen": int(seen)})
    return sorted(out, key=lambda x: -x["seen"])[:RECENT_MAX]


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
        from .compare import linked_player
        pid = linked_player(store, me.id, u.id) if u.id != me.id and shared else None
        out.append({"name": u.username, "you": u.id == me.id, "teams": shared, "ago": ago,
                    "hidden": u.id == me.id and hidden(u), "playing": bool(playing(store, u.id)),
                    "compare": f"/compare?b={pid}" if pid else ""})                     # 5.113
    return sorted(out, key=lambda x: (not x["you"], x["name"].lower()))


PLAYING_S = 5 * 60          # 5.56: the app's last "VALORANT is running" counts this long


def playing(store, uid: int, now: float | None = None) -> dict | None:
    """5.56: {"match_at"} when the user's Nexus app said lately that VALORANT is running on his PC, else None."""
    import json
    import time
    try:
        d = json.loads(store.get(f"playing:{uid}") or "null")
    except ValueError:
        return None
    if not isinstance(d, dict) or not d.get("running") or (now or time.time()) - float(d.get("at") or 0) > PLAYING_S:
        return None
    return {"match_at": d.get("match_at")}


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
        seen = _seen(u)
        shows = u.id == me.id or not hidden(u)
        on = seen >= cut and shows
        pl = playing(store, u.id) if (u.id == me.id or not hidden(u)) else None    # 5.56: VALORANT running (the app)
        pid = next((m["pid"] for m in t.member_list if m.get("user_id") == u.id), None) if u.id != me.id else None
        out.append({"uid": u.id, "name": u.username, "plays": plays.get(u.id, ""), "online": on or bool(pl), "you": u.id == me.id,
                    "playing": bool(pl), "match_at": (pl or {}).get("match_at"),
                    "seen": int(seen) if shows else 0,                                      # 5.132.0: last online
                    "compare": f"/compare?b={pid}" if pid else ""})                      # 5.113
    # online first; then the offline ones by when they were last online (5.132.0), newest first
    return sorted(out, key=lambda x: (not x["online"], not x["you"], -x["seen"] if not x["online"] else 0,
                                      x["name"].lower()))


def register(app, store) -> None:
    @app.get("/api/online")
    def api_online():
        if g.user is None:
            return jsonify(error="login"), 401
        people = online(store, g.user)
        return jsonify(n=sum(1 for p in people if not p["hidden"]), people=people, minutes=ONLINE_MIN,
                       recent=recent(store, g.user), days=RECENT_DAYS)

    @app.post("/api/companion/playing")
    def api_companion_playing():
        """5.56: the Nexus app: VALORANT running on this PC or not (from when its log file was written)."""
        import json
        import time

        from flask import request
        if g.user is None:
            return jsonify(error="login"), 401
        b = request.get_json(silent=True) or {}
        ma = b.get("match_at")
        ma = float(ma) if isinstance(ma, (int, float)) and abs(time.time() - ma) < 86400 else None
        try:
            before = json.loads(store.get(f"playing:{g.user.id}") or "{}") or {}
        except ValueError:
            before = {}
        store.set(f"playing:{g.user.id}", json.dumps({"running": bool(b.get("running")), "match_at": ma, "at": time.time()}))
        # 5.57: a match just ended (a newer one started, or VALORANT closed): load your games now, so "take a break?"
        # and your stats don't wait for the night
        ended = before.get("match_at") and (ma != before.get("match_at") or not b.get("running"))
        pid = b.get("pid")
        queued = False
        if ended and isinstance(pid, int):
            p = store.profile(pid)
            sr = app.extensions["nexus"].get("stats")
            if p is not None and p.owner_id == g.user.id and sr is not None and not sr.busy(f"import:{pid}") \
                    and time.time() - float(store.get(f"autoimport:{pid}") or 0) > 600:
                store.set(f"autoimport:{pid}", str(time.time()))
                sr.submit_import(pid)
                queued = True
        return jsonify(ok=True, import_queued=queued)

    @app.get("/api/teams/<int:tid>/online")
    def api_team_online(tid: int):
        t = _team(tid)
        return jsonify(people=team_online(store, t, g.user), minutes=ONLINE_MIN, plan=plan_view(t))

    # ---------------------------------------------------------------- 5.51: "Review at 21:00?"
    def plan_key(tid: int, day=None) -> str:
        from datetime import date
        return f"reviewat:{tid}:{(day or date.today()).isoformat()}"

    def plan_of(tid: int, day=None) -> dict | None:
        import json
        try:
            p = json.loads(store.get(plan_key(tid, day)) or "null")
        except ValueError:
            return None
        return p if isinstance(p, dict) else None

    def plan_view(t) -> dict | None:
        p = plan_of(t.id)
        if p is None:
            return None
        names = {x["uid"]: x["name"] for x in team_online(store, t, g.user)}
        ans = p.get("answers") or {}
        return {"time": p["time"], "by": p.get("by", ""), "yes": [names.get(int(u), "?") for u, a in ans.items() if a == "yes"],
                "no": [names.get(int(u), "?") for u, a in ans.items() if a == "no"], "mine": ans.get(str(g.user.id))}

    def team_uids(t) -> list[int]:
        return [t.owner_id] + [u for u in store.team_roles(t.id) if u != t.owner_id]

    @app.post("/api/teams/<int:tid>/review-at")
    def api_review_at(tid: int):
        """A review later today: everyone of the team gets it (push), answers yes or no, and the yes get a reminder
        10 minutes before. One plan per team and day (a new one replaces it)."""
        import json
        import re as _re
        from flask import request, url_for

        from . import push
        t = _team(tid)
        tm = str((request.get_json(silent=True) or {}).get("time") or "")
        if not _re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", tm):
            return jsonify(error="A time like 21:00, please."), 400
        store.set(plan_key(tid), json.dumps({"time": tm, "by": g.user.label, "by_uid": g.user.id,
                                             "answers": {str(g.user.id): "yes"}, "reminded": False}))
        url = url_for("team_evening", tid=tid)
        sent = 0
        for uid in team_uids(t):
            if uid != g.user.id:
                try:
                    push.send(store, uid, f"Review at {tm}?", f"{g.user.label} plans a review today: {t.name}. Yes or no on the team page.",
                              url=f"/teams/{tid}", tag=f"review-at-{tid}", kind="review")
                    sent += 1
                except Exception:                            # noqa: BLE001
                    pass
        try:
            from ..discord import channel, post as dpost
            hook = channel(t.discord_info, "focus")
            if hook:
                base = (store.get("site_url") or request.host_url).rstrip("/")
                dpost(hook, f"🗓️ **{g.user.label}** plans a review today at **{tm}**: yes or no on {base}/teams/{tid}")
        except Exception:                                    # noqa: BLE001
            pass
        return jsonify(ok=True, plan=plan_view(t), url=url, sent=sent)

    @app.post("/api/teams/<int:tid>/review-at/answer")
    def api_review_at_answer(tid: int):
        import json
        from flask import request
        t = _team(tid)
        a = (request.get_json(silent=True) or {}).get("answer")
        p = plan_of(tid)
        if p is None or a not in ("yes", "no"):
            return jsonify(error="No review planned today."), 400
        p.setdefault("answers", {})[str(g.user.id)] = a
        store.set(plan_key(tid), json.dumps(p))
        return jsonify(ok=True, plan=plan_view(t))

    def review_at_tick(now=None) -> list[int]:
        """10 minutes before a planned review: a reminder to everyone who said yes."""
        import json
        from datetime import datetime as _dt

        from . import push
        now = now or _dt.now()
        done = []
        for t in store.all_teams():
            p = plan_of(t.id, now.date())
            if not p or p.get("reminded"):
                continue
            h, m = map(int, p["time"].split(":"))
            mins = (h * 60 + m) - (now.hour * 60 + now.minute)
            if not 0 <= mins <= 10:
                continue
            p["reminded"] = True
            store.set(plan_key(t.id, now.date()), json.dumps(p))
            for uid, a in (p.get("answers") or {}).items():
                if a == "yes":
                    push.send(store, int(uid), f"Review at {p['time']}", f"{t.name}: the review starts in {max(1, mins)} minutes.",
                              url=f"/teams/{t.id}/review-evening", tag=f"review-at-{t.id}", kind="review")
            done.append(t.id)
        return done
    app.extensions["nexus"].setdefault("ticks", []).append(review_at_tick)
    app.extensions["nexus"]["review_at_tick"] = review_at_tick
    app.extensions["nexus"]["review_plan"] = plan_view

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
