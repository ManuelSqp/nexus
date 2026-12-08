"""5.68: the team together: a welcome tour for new players (stats/teamwelcome.py), the private goal pool
(stats/goalpool.py) and shared notes per opponent (stats/oppnotes.py). Files under data/teams/<tid>/."""
from __future__ import annotations

import json
import re
import secrets
import threading
import time
from pathlib import Path

from flask import abort, flash, g, redirect, render_template, request, url_for

from ..stats import goalpool as gp
from ..stats import oppnotes as on
from ..stats import teamwelcome as tw

_lock = threading.Lock()


def _read(p: Path, default):
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError):
        return default


def _write(p: Path, data) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False))
    tmp.replace(p)


def register(app, store, sr, get_team) -> None:
    ext = app.extensions["nexus"]

    def tdir(tid: int) -> Path:
        return sr.team_dir(tid)

    def me_label() -> str:
        return g.user.display_name or g.user.username

    # ------------------------------------------------------------------ the welcome tour (35)
    def welcome_ctx(t, uid: int) -> dict:
        ticks = _read(tdir(t.id) / "welcome.json", {})
        strats = [s for s in store.strats(t.id) if not t.map_list or s.get("map") in t.map_list][:tw.MAX_STRATS]
        steps = tw.steps(list(t.map_list), strats)
        return {"steps": steps, "done": set(ticks.get(str(uid)) or []), "ticks": ticks}

    @app.route("/teams/<int:tid>/welcome", methods=["GET", "POST"])
    def team_welcome(tid: int):
        t = get_team(tid)
        if request.method == "POST":
            sid = request.form.get("step", "")
            with _lock:
                c = welcome_ctx(t, g.user.id)
                ids = {s["id"] for s in c["steps"]}
                if sid not in ids:
                    abort(400)
                mine = set(c["ticks"].get(str(g.user.id)) or [])
                if not tw.open_step(c["steps"], mine, sid):
                    flash("Do the tour first: it shows you where everything is.", "error")
                    return redirect(url_for("team_welcome", tid=tid))
                mine ^= {sid}
                c["ticks"][str(g.user.id)] = sorted(mine & ids)
                _write(tdir(tid) / "welcome.json", c["ticks"])
            return redirect(url_for("team_welcome", tid=tid) + f"#{sid}")
        c = welcome_ctx(t, g.user.id)
        prog = tw.progress(c["steps"], c["done"])
        everyone = []
        if g.team_owner:                                  # the owner sees how far each one is
            for uid, ids in c["ticks"].items():
                u = store.user(int(uid)) if uid.isdigit() else None
                if u:
                    everyone.append({"name": u.display_name or u.username, **tw.progress(c["steps"], set(ids))})
        pid = next((p.id for p in store.profiles(g.user.id)), None)
        return render_template("team_welcome.html", t=t, tab="welcome", steps=c["steps"], done=c["done"], prog=prog,
                               everyone=everyone, pid=pid, page_title="Welcome to the team",
                               tour_done=tw.tour_done(c["steps"], c["done"]))

    # ------------------------------------------------------------------ the goal pool (39)
    def goals_file(tid: int) -> Path:
        return tdir(tid) / "goals.json"

    @app.route("/teams/<int:tid>/goals", methods=["GET", "POST"])
    def team_goals(tid: int):
        t = get_team(tid)
        if request.method == "POST":
            act = request.form.get("act", "add")
            with _lock:
                items = _read(goals_file(tid), [])
                if act == "add":
                    text = gp.clean(request.form.get("text", ""))
                    kind = request.form.get("kind") if request.form.get("kind") in gp.KINDS else "team"
                    if not text:
                        flash("Write the goal first.", "error")
                    elif len(gp.mine(items, g.user.id)) >= gp.MAX_PER_USER:
                        flash("15 goals at most: tick or remove an old one.", "error")
                    else:
                        items.append({"id": secrets.token_hex(4), "uid": g.user.id, "text": text, "kind": kind,
                                      "done": False, "at": time.time()})
                        flash("Added to the pool. Nobody sees that it's yours.", "ok")
                else:
                    it = next((x for x in items if x.get("id") == request.form.get("id") and x.get("uid") == g.user.id), None)
                    if it is None:
                        abort(404)
                    if act == "done":
                        it["done"] = not it.get("done")
                    elif act == "remove":
                        items.remove(it)
                    else:
                        abort(400)
                _write(goals_file(tid), items)
            return redirect(url_for("team_goals", tid=tid))
        items = _read(goals_file(tid), [])
        return render_template("team_goals.html", t=t, tab="goals", pool=gp.pool(items), mine=gp.mine(items, g.user.id),
                               writers=len({x.get("uid") for x in items}), page_title="Goals", season=season_view(t))

    # ------------------------------------------------------------------ 5.88: season goals, looked at every 5 games
    def games_together(t) -> list[tuple[str, bool]]:
        fn = app.extensions["nexus"].get("team_data")
        if not fn:
            return []
        try:
            items = fn(t)["matches"]
        except Exception:                                   # noqa: BLE001
            return []
        out = [(str(getattr(m, "started_at", "") or ""), sum(1 for r in m.rounds if r.winning_team == tm) * 2 > len(m.rounds))
               for m, tm in items]
        return sorted(out)

    def season_view(t) -> dict:
        info = t.sync_info
        sg = info.get("season_goals") or {"goals": [], "checks": []}
        games = games_together(t)
        since = sg.get("since") or ""
        played = [w for at, w in games if at >= since] if since else []
        last_n = (sg["checks"][-1]["games"] if sg.get("checks") else 0)
        due = bool(sg.get("goals")) and len(played) - last_n >= 5
        recent = played[last_n:]
        mine = {}
        tally: dict[str, dict[str, int]] = {}
        if sg.get("checks"):
            votes = sg["checks"][-1].get("votes") or {}
            mine = votes.get(str(g.user.id)) or {}
            # counted here, not in the template: Jinja's map(attribute=...) reads an all-digit goal id ("482913",
            # about 1 in 16 of token_hex(3)) as a list index, and those goals then showed 0 votes
            for x in sg.get("goals") or []:
                vs = [v.get(x["id"]) for v in votes.values()]
                tally[x["id"]] = {"up": vs.count(1), "down": vs.count(-1)}
        return {"goals": sg.get("goals") or [], "checks": sg.get("checks") or [], "played": len(played),
                "won": sum(played), "due": due, "recent": f"{sum(recent)}–{len(recent) - sum(recent)}", "mine": mine,
                "next_in": max(0, 5 - (len(played) - last_n)), "tally": tally}

    @app.post("/teams/<int:tid>/season-goals")
    def team_season_goals(tid: int):
        t = get_team(tid)
        info = t.sync_info
        sg = info.setdefault("season_goals", {"goals": [], "checks": []})
        act = request.form.get("act")
        if act in ("add", "remove"):
            if t.owner_id != g.user.id:
                abort(403)
            if act == "add":
                text = " ".join((request.form.get("text") or "").split())[:160]
                if text and len(sg["goals"]) < 5:
                    if not sg["goals"]:
                        sg["since"] = time.strftime("%Y-%m-%d")
                    sg["goals"].append({"id": secrets.token_hex(3), "text": text})
            else:
                sg["goals"] = [x for x in sg["goals"] if x["id"] != request.form.get("id")]
        elif act == "check":                        # everyone: on track or not, per goal, every 5 games
            v = season_view(t)
            if not v["due"] and not sg.get("checks"):
                abort(400)
            if v["due"]:
                sg.setdefault("checks", []).append({"at": time.strftime("%Y-%m-%d"), "games": v["played"], "record": v["recent"], "votes": {}})
            votes = {x["id"]: (1 if request.form.get(f"g_{x['id']}") == "1" else -1) for x in sg["goals"]
                     if request.form.get(f"g_{x['id']}") in ("1", "-1")}
            sg["checks"][-1]["votes"][str(g.user.id)] = votes
            sg["checks"] = sg["checks"][-30:]
        else:
            abort(400)
        store.update_team(tid, sync=info)
        return redirect(url_for("team_goals", tid=tid) + "#season")

    # ------------------------------------------------------------------ 5.91: the trophy shelf, the season report
    TROPHY_ICONS = ["🏆", "🥇", "🥈", "🥉", "🎖️", "⭐", "🔥", "💎"]

    @app.route("/teams/<int:tid>/trophies", methods=["GET", "POST"])
    def team_trophies(tid: int):
        t = get_team(tid)
        info = t.sync_info
        items = info.get("trophies") or []
        if request.method == "POST":
            if t.owner_id != g.user.id:
                abort(403)
            if request.form.get("act") == "remove":
                items = [x for x in items if x["id"] != request.form.get("id")]
            else:
                title = " ".join((request.form.get("title") or "").split())[:80]
                if title and len(items) < 60:
                    when = (request.form.get("at") or "")[:10]
                    items.append({"id": secrets.token_hex(3), "title": title, "place": " ".join((request.form.get("place") or "").split())[:40],
                                  "at": when if re.fullmatch(r"\d{4}-\d{2}-\d{2}", when) else time.strftime("%Y-%m-%d"),
                                  "icon": request.form.get("icon") if request.form.get("icon") in TROPHY_ICONS else "🏆",
                                  "note": " ".join((request.form.get("note") or "").split())[:200]})
            info["trophies"] = sorted(items, key=lambda x: x["at"], reverse=True)
            store.update_team(tid, sync=info)
            return redirect(url_for("team_trophies", tid=tid))
        auto = [x for x in (info.get("timeline") or []) if x.get("icon") in ("🏆", "🎉", "⭐", "🥇")][-12:]
        return render_template("team_trophies.html", t=t, tab="trophies", items=items, auto=auto[::-1], icons=TROPHY_ICONS,
                               page_title="Trophies")

    @app.get("/teams/<int:tid>/season-report")
    def team_season_report(tid: int):
        """A printable page for the season: record, goals, trophies, everyone's numbers, the story. Print to PDF."""
        t = get_team(tid)
        sv = season_view(t)
        since = (t.sync_info.get("season_goals") or {}).get("since") or ""
        if not since:
            from datetime import date as _d, timedelta as _td
            since = (_d.today() - _td(weeks=12)).isoformat()
        games = [(at, w) for at, w in games_together(t) if at >= since]
        cards, summary = app.extensions["nexus"]["team_recap"](t, since) if "team_recap" in app.extensions["nexus"] else ([], None)
        tl = sorted((x for x in (t.sync_info.get("timeline") or []) if str(x.get("at", "")) >= since), key=lambda x: x["at"], reverse=True)[:20]
        trophies = [x for x in (t.sync_info.get("trophies") or []) if x["at"] >= since]
        return render_template("team_season_report.html", t=t, tab="recap", since=since, games=len(games),
                               won=sum(1 for _, w in games if w), season=sv, cards=cards, summary=summary, timeline=tl,
                               trophies=trophies, made=time.strftime("%Y-%m-%d"), page_title="Season report")

    # ------------------------------------------------------------------ 5.88: the call library
    @app.route("/teams/<int:tid>/calls", methods=["GET", "POST"])
    def team_calls(tid: int):
        from ..stats import calls as cl
        t = get_team(tid)
        info = t.sync_info
        c = info.get("calls") or {"items": [], "hidden": []}
        if request.method == "POST":
            act = request.form.get("act")
            if act == "add":
                if not cl.add(c["items"], request.form.get("text", ""), request.form.get("means", ""), request.form.get("map", ""), g.user.id):
                    flash("Write the call first (80 calls at most).", "error")
            elif act == "remove":
                cid = request.form.get("id", "")
                if cid.startswith("s"):
                    c["hidden"] = sorted(set(c["hidden"]) | {cid})
                else:
                    c["items"] = [x for x in c["items"] if not (x["id"] == cid and (x.get("uid") == g.user.id or t.owner_id == g.user.id))]
            elif act == "restore":
                c["hidden"] = []
            info["calls"] = c
            store.update_team(tid, sync=info)
            return redirect(url_for("team_calls", tid=tid, map=request.args.get("map", "")))
        maps = list(t.map_list) or ["Abyss", "Ascent", "Bind", "Breeze", "Corrode", "Fracture", "Haven", "Icebox", "Lotus", "Pearl", "Split", "Sunset"]
        sel = request.args.get("map", "") if request.args.get("map", "") in maps else ""
        return render_template("team_calls.html", t=t, tab="calls", calls=cl.view(c["items"], c["hidden"], sel), maps=maps,
                               sel=sel, hidden=len(c["hidden"]), page_title="Calls")

    # ------------------------------------------------------------------ 5.76: the month, duties, streaks, milestones
    def people_of(t) -> list[tuple[int, str]]:
        out = []
        for m in t.member_list:
            if m.get("kind", "starter") != "starter":
                continue
            p = store.profile(m["pid"])
            if p:
                out.append((m["pid"], p.name))
        return out

    @app.route("/teams/<int:tid>/month", methods=["GET", "POST"])
    def team_month(tid: int):
        import datetime as _dt
        from ..stats import teamlife as tl
        t = get_team(tid)
        if request.method == "POST":
            info = t.sync_info
            act = request.form.get("act")
            if act == "duties":
                if not g.team_owner:
                    abort(403)
                info["duties"] = [x.strip()[:40] for x in request.form.get("duties", "").splitlines() if x.strip()][:tl.DUTIES_MAX]
            elif act == "life":
                if not g.team_owner:
                    abort(403)
                info["life_off"] = not request.form.get("on")
                info["posts_off"] = sorted(set(info.get("posts_off") or []) - {"life"} | ({"life"} if info["life_off"] else set()))
            elif act == "birthday":
                try:
                    pid = int(request.form.get("pid", ""))
                except ValueError:
                    abort(400)
                m = next((x for x in t.member_list if x["pid"] == pid), None)
                p = store.profile(pid) if m else None
                if p is None or not (g.team_owner or p.owner_id == g.user.id or m.get("user_id") == g.user.id):
                    abort(403)
                b = tl.clean_birthday(request.form.get("birthday", ""))
                bd = info.setdefault("birthdays", {})
                if b:
                    bd[str(pid)] = b
                else:
                    bd.pop(str(pid), None)
            else:
                abort(400)
            store.update_team(tid, sync=info)
            return redirect(url_for("team_month", tid=tid, m=request.args.get("m", "")))
        today = _dt.date.today()
        try:
            y, mo = (int(x) for x in (request.args.get("m") or today.strftime("%Y-%m")).split("-"))
            _dt.date(y, mo, 1)
        except ValueError:
            y, mo = today.year, today.month
        first = _dt.date(y, mo, 1)
        start = first - _dt.timedelta(days=first.weekday())
        cols = ext["avail_cols"](t, start, 42) if "avail_cols" in ext else []
        names = dict(people_of(t))
        for pid, b in (t.sync_info.get("birthdays") or {}).items():
            try:
                bd = _dt.date(y, int(b[:2]), int(b[3:]))
            except ValueError:
                continue
            for yy in (y - 1, y, y + 1):
                try:
                    d = bd.replace(year=yy)
                except ValueError:
                    continue
                if start <= d < start + _dt.timedelta(days=42):
                    cols.append({"date": d.isoformat(), "kind": "birthday", "what": f"🎂 {names.get(int(pid), '?')}", "time": ""})
        for a in t.sync_info.get("away") or []:                       # 5.82: away days
            d = max(_dt.date.fromisoformat(a["from"]), start)
            while d <= min(_dt.date.fromisoformat(a["to"]), start + _dt.timedelta(days=41)):
                cols.append({"date": d.isoformat(), "kind": "away", "what": f"🏖 {names.get(a['pid'], '?')}", "time": ""})
                d += _dt.timedelta(days=1)
        prev = (first - _dt.timedelta(days=1)).strftime("%Y-%m")
        nxt = (first + _dt.timedelta(days=32)).strftime("%Y-%m")
        return render_template("team_month.html", t=t, tab="month", weeks=tl.month_grid(y, mo, cols), title=first.strftime("%B %Y"),
                               prev=prev, nxt=nxt, duties=t.sync_info.get("duties") or [],
                               this_week=tl.duties_for(t.sync_info.get("duties") or [], people_of(t), today),
                               people=people_of(t), birthdays=t.sync_info.get("birthdays") or {}, page_title="Month",
                               away=[dict(a, name=names.get(a["pid"], "?"), can=g.team_owner or is_mine(t, a["pid"])) for a in t.sync_info.get("away") or []
                                     if a["to"] >= today.isoformat()],
                               kudos=list(reversed((t.sync_info.get("kudos") or [])[-12:])), names=names,
                               mine_pids=[pid for pid, _n in people_of(t) if is_mine(t, pid)])

    life_last = [0.0]

    def life_tick(now=None, force: bool = False) -> list[str]:
        """Streak messages, milestones and birthdays to the team's Discord (once each). 5.78: every 30 minutes at
        most (it reads every member's games)."""
        import datetime as _dt
        if not force and time.time() - life_last[0] < 1800:
            return []
        life_last[0] = time.time()
        from ..discord import post as dpost
        from ..stats import teambadges as tb
        from ..stats import teamlife as tl
        today = _dt.date.today()
        sent = []
        for t in store.all_teams():
            url = t.discord_info.get("prep_url") or t.discord_info.get("focus_url")
            quiet = not url or t.sync_info.get("life_off") or "life" in (t.sync_info.get("posts_off") or [])
            if quiet and not t.member_list:
                continue
            info = t.sync_info
            rows = {}
            for m in t.member_list:
                try:
                    rows[m["pid"]] = sr.games(m["pid"]).rows()
                except Exception:                       # noqa: BLE001
                    rows[m["pid"]] = []
            games = tb.together(rows, 3)
            results = [bool(x["won"]) for x in games]
            msgs = []
            seen = int(info.get("life_seen") or 0)
            if seen and len(results) > seen:
                m1 = tl.streak_message(t.name, results, results[:seen])
                if m1:
                    msgs.append(m1)
            pw = sum(1 for r in (ext["premier"].reviews(t.id) if ext.get("premier") else []) if r.get("won"))
            if seen:
                ms = tl.milestones(len(results), seen, pw, int(info.get("life_premier") or 0))
                msgs += [f"**{t.name}**: {x}" for x in ms]
                info["timeline"] = (info.get("timeline") or [])[-199:] + [{"at": today.isoformat(), "icon": "🏅", "what": x} for x in ms]   # 5.82
            if info.get("life_bday") != today.isoformat():
                ppl = [(n, (info.get("birthdays") or {}).get(str(pid), "")) for pid, n in people_of(t)]
                for n in tl.birthdays_today(ppl, today):
                    msgs.append(f"🎂 Happy birthday, **{n}**! From {t.name}.")
                info["life_bday"] = today.isoformat()
            info["life_seen"], info["life_premier"] = len(results), pw
            store.update_team(t.id, sync=info)
            for x in ([] if quiet else msgs):                 # 5.82: the timeline gets milestones even without Discord
                try:
                    dpost(url, x)
                    sent.append(x)
                except Exception:                       # noqa: BLE001
                    app.logger.exception("team life to Discord")
        return sent
    ext.setdefault("ticks", []).append(life_tick)
    ext["life_tick"] = life_tick

    # ------------------------------------------------------------------ 5.82: kudos, feedback, away, the timeline
    # ------------------------------------------------------------------ 5.88: thumbs and a word on strats and comps
    def rate_of(t, key: str) -> dict:
        r = (t.sync_info.get("ratings") or {}).get(key) or {}
        names = {}
        out = {"key": key, "up": 0, "down": 0, "mine": 0, "notes": []}
        for uid, x in r.items():
            v = int(x.get("v") or 0)
            if v:
                out["up" if v > 0 else "down"] += 1
            if str(g.user.id) == uid:
                out["mine"] = v
            if x.get("c"):
                if uid not in names:
                    u = store.user(int(uid))
                    names[uid] = (u.display_name or u.username) if u else "?"
                out["notes"].append({"who": names[uid], "text": x["c"], "v": v})
        return out
    app.jinja_env.globals["rate_of"] = rate_of

    @app.post("/teams/<int:tid>/rate")
    def team_rate(tid: int):
        from .urls import safe_next
        t = get_team(tid)
        key = (request.form.get("key") or "")[:80]
        if not re.fullmatch(r"(strat:\d+|comp:[A-Za-z ]{2,20})", key):
            abort(400)
        try:
            v = max(-1, min(1, int(request.form.get("v", "0"))))
        except ValueError:
            v = 0
        info = t.sync_info
        rs = info.setdefault("ratings", {})
        mine = rs.setdefault(key, {}).get(str(g.user.id)) or {}
        if v == mine.get("v") and "c" not in request.form:        # the same thumb again: take it back
            v = 0
        c = (request.form.get("c") if "c" in request.form else mine.get("c", "")) or ""
        rs[key][str(g.user.id)] = {"v": v, "c": " ".join(c.split())[:300], "at": time.time()}
        if not v and not rs[key][str(g.user.id)]["c"]:
            rs[key].pop(str(g.user.id))
        store.update_team(tid, sync=info)
        return redirect(safe_next(request.form.get("back"), url_for("team_strats", tid=tid)))

    def is_mine(t, pid: int) -> bool:
        m = next((x for x in t.member_list if x["pid"] == pid), None)
        if m is None:
            return False
        if m.get("user_id"):                          # linked to an account: that account's player only
            return int(m["user_id"]) == g.user.id
        p = store.profile(pid)
        return bool(p and p.owner_id == g.user.id)

    def pid_user(t, pid: int) -> int | None:
        m = next((x for x in t.member_list if x["pid"] == pid), None)
        if m and m.get("user_id"):
            return int(m["user_id"])
        p = store.profile(pid)
        return p.owner_id if p else None

    @app.post("/teams/<int:tid>/kudos")
    def team_kudos(tid: int):
        from . import push
        t = get_team(tid)
        try:
            pid = int(request.form.get("pid", ""))
        except ValueError:
            abort(400)
        text = " ".join(request.form.get("text", "").split())[:140]
        if not text or not any(x["pid"] == pid for x in t.member_list) or is_mine(t, pid):
            abort(400)
        info = t.sync_info
        info["kudos"] = (info.get("kudos") or [])[-199:] + [{"pid": pid, "from": me_label(), "text": text, "at": time.time()}]
        store.update_team(tid, sync=info)
        uid = pid_user(t, pid)
        if uid:
            push.send(store, uid, f"Kudos from {me_label()}", text, url=f"/teams/{tid}/month#kudos", tag=f"kudos-{tid}", kind="checkin")
        flash("Sent.", "ok")
        from .urls import safe_next
        return redirect(safe_next(request.form.get("back"), url_for("team_month", tid=tid) + "#kudos"))

    def kudos_for(pid: int, days: int = 14) -> list[dict]:
        since = time.time() - days * 86400
        out = []
        for t in store.teams_for_user(g.user.id):
            out += [dict(k, team=t.name) for k in t.sync_info.get("kudos") or [] if k["pid"] == pid and k["at"] >= since]
        return sorted(out, key=lambda k: -k["at"])[:5]
    ext["kudos_for"] = kudos_for

    def fb_file(tid: int) -> Path:
        return tdir(tid) / "feedback.json"

    @app.route("/teams/<int:tid>/feedback", methods=["GET", "POST"])
    def team_feedback(tid: int):
        """Once a month, each player leaves one anonymous tip for each teammate; you see only the tips for you."""
        import datetime as _dt
        t = get_team(tid)
        month = _dt.date.today().strftime("%Y-%m")
        if request.method == "POST":
            try:
                pid = int(request.form.get("pid", ""))
            except ValueError:
                abort(400)
            text = " ".join(request.form.get("tip", "").split())[:280]
            if not text or not any(x["pid"] == pid for x in t.member_list) or is_mine(t, pid):
                abort(400)
            with _lock:
                d = _read(fb_file(tid), {})
                mo = d.setdefault(month, {"tips": {}, "given": {}})
                given = mo["given"].setdefault(str(g.user.id), [])
                if pid in given:
                    flash("You already left a tip for him this month.", "error")
                else:
                    given.append(pid)
                    mo["tips"].setdefault(str(pid), []).append(text)
                    d = dict(sorted(d.items())[-12:])
                    _write(fb_file(tid), d)
                    flash("Sent, without your name.", "ok")
            return redirect(url_for("team_feedback", tid=tid))
        d = _read(fb_file(tid), {})
        mine = [x["pid"] for x in t.member_list if is_mine(t, x["pid"])]
        names = {x["pid"]: (store.profile(x["pid"]).name if store.profile(x["pid"]) else "?") for x in t.member_list}
        for_me = [(m, [tip for pid in mine for tip in (d.get(m) or {}).get("tips", {}).get(str(pid), [])]) for m in sorted(d, reverse=True)[:4]]
        given = (d.get(month) or {}).get("given", {}).get(str(g.user.id), [])
        return render_template("team_feedback.html", t=t, tab="feedback", month=month, for_me=[x for x in for_me if x[1]],
                               mates=[(pid, n) for pid, n in names.items() if pid not in mine], given=given, page_title="Feedback")

    @app.post("/teams/<int:tid>/away")
    def team_away(tid: int):
        """Days a player can't play (holidays, exams): shown on Month and Availability."""
        import datetime as _dt
        t = get_team(tid)
        info = t.sync_info
        away = list(info.get("away") or [])
        if request.form.get("act") == "remove":
            x = next((a for a in away if a["id"] == request.form.get("id")), None)
            if x is None or not (g.team_owner or is_mine(t, x["pid"])):
                abort(404)
            away.remove(x)
        else:
            try:
                pid = int(request.form.get("pid", ""))
                a, b = _dt.date.fromisoformat(request.form.get("from", "")), _dt.date.fromisoformat(request.form.get("to", ""))
            except ValueError:
                abort(400)
            if not (g.team_owner or is_mine(t, pid)) or b < a or (b - a).days > 120:
                abort(400)
            away = [x for x in away if x["to"] >= _dt.date.today().isoformat()][-99:]
            away.append({"id": secrets.token_hex(4), "pid": pid, "from": a.isoformat(), "to": b.isoformat(),
                         "note": request.form.get("note", "").strip()[:60]})
        info["away"] = away
        store.update_team(tid, sync=info)
        return redirect(url_for("team_month", tid=tid) + "#away")

    def away_on(t, day: str) -> list[dict]:
        return [a for a in t.sync_info.get("away") or [] if a["from"] <= day <= a["to"]]
    ext["away_on"] = away_on

    @app.get("/teams/<int:tid>/timeline")
    def team_timeline(tid: int):
        """The team's story: founded, roster changes, milestones, clips of the week, stages."""
        t = get_team(tid)
        ev = [{"at": t.created_at[:10], "icon": "🌱", "what": "Team made in Nexus", "who": t.name}]
        for r in store.team_log(tid, "roster", 500):
            ev.append({"at": str(r.get("at") or r.get("created_at") or "")[:10], "icon": "👥", "what": r.get("what", ""), "who": r.get("who")})
        for x in t.sync_info.get("timeline") or []:
            ev.append(x)
        for w in t.sync_info.get("clip_winners") or []:
            ev.append({"at": w.get("week", ""), "icon": "🎬", "what": f"Clip of the week: {w.get('by')}, {w.get('map')}"})
        ev = sorted([e for e in ev if e.get("at")], key=lambda e: e["at"], reverse=True)
        return render_template("team_timeline.html", t=t, tab="timeline", events=ev[:300], page_title="Timeline")

    # ------------------------------------------------------------------ 5.81: the agent pool, map of the month
    @app.get("/teams/<int:tid>/agents")
    def team_agent_pool(tid: int):
        from ..stats import deeper as dp
        t = get_team(tid)
        ps = []
        for m in t.member_list:
            p = store.profile(m["pid"])
            if p:
                try:
                    ps.append((p.name, sr.games(p.id).rows()))
                except Exception:                       # noqa: BLE001
                    ps.append((p.name, []))
        return render_template("team_agents.html", t=t, tab="agents", pool=dp.agent_pool(ps), page_title="Agent pool")

    @app.post("/teams/<int:tid>/month-map")
    def team_month_map(tid: int):
        import datetime as _dt
        t = get_team(tid, manage=True)
        m = request.form.get("map", "")
        if m and m not in t.map_list:
            abort(400)
        info = t.sync_info
        info["month_map"] = {"month": _dt.date.today().strftime("%Y-%m"), "map": m} if m else {}
        store.update_team(tid, sync=info)
        return redirect(url_for("team_practice", tid=tid) + "#month-map")

    def month_map(t) -> str:
        import datetime as _dt
        mm = t.sync_info.get("month_map") or {}
        return mm.get("map", "") if mm.get("month") == _dt.date.today().strftime("%Y-%m") else ""
    ext["month_map"] = month_map

    # ------------------------------------------------------------------ 5.74: clip of the week
    @app.route("/teams/<int:tid>/clips", methods=["GET", "POST"])
    def team_clips(tid: int):
        import datetime as _dt
        from ..stats import clipvote as cv
        t = get_team(tid)
        today = _dt.date.today()
        wk = cv.week_key(today)
        clips = ext["team_clips_of"](t, cv.week_start(today)) if "team_clips_of" in ext else []
        if request.method == "POST":
            cid = request.form.get("clip", "")
            if cid not in {c["id"] for c in clips}:
                abort(400)
            info = t.sync_info
            info.setdefault("clip_votes", {}).setdefault(wk, {})[str(g.user.id)] = cid
            info["clip_votes"] = dict(sorted(info["clip_votes"].items())[-8:])
            store.update_team(tid, sync=info)
            return redirect(url_for("team_clips", tid=tid))
        votes = (t.sync_info.get("clip_votes") or {}).get(wk) or {}
        n = dict(cv.tally(votes))
        last = (t.sync_info.get("clip_winners") or [])[-4:][::-1]
        return render_template("team_clips.html", t=t, tab="clips", clips=clips, votes=n, mine=votes.get(str(g.user.id)),
                               last=last, page_title="Clip of the week")

    def clip_tick(now: float | None = None) -> list[int]:
        """Mondays: last week's winner to #clips (once per week and team)."""
        import datetime as _dt
        from ..discord import DiscordError, channel, post_file
        from ..stats import clipvote as cv
        today = _dt.date.fromtimestamp(now or time.time())
        if today.weekday() != 0:
            return []
        prev = today - _dt.timedelta(days=7)
        wk = cv.week_key(prev)
        done = []
        for t in store.all_teams():
            info = t.sync_info
            votes = (info.get("clip_votes") or {}).get(wk) or {}
            if "clip" in (info.get("posts_off") or []):
                votes = {}
            if not votes or any(w.get("week") == wk for w in info.get("clip_winners") or []):
                continue
            clips = [c for c in ext["team_clips_of"](t, cv.week_start(prev)) if c["at"] < cv.week_start(today)]
            win = cv.winner(votes, clips)
            if win is None:
                continue
            info.setdefault("clip_winners", []).append({"week": wk, **{k: win[k] for k in ("id", "mid", "by", "note", "map", "round", "votes")}})
            info["clip_winners"] = info["clip_winners"][-20:]
            store.update_team(t.id, sync=info)
            url = channel(t.discord_info, "clip")
            if url:
                try:
                    p = ext["clip_path"](win["mid"], win["id"], win["ext"])
                    post_file(url, f"🏆 **Clip of the week** ({win['votes']} votes): {win['by']}, {win['map']} round {win['round'] + 1}"
                              + (f": {win['note']}" if win["note"] else ""), f"clip-of-the-week.{win['ext']}", p.read_bytes(),
                              content_type=f"video/{win['ext']}")
                except (DiscordError, OSError):
                    app.logger.exception("clip of the week to Discord")
            done.append(t.id)
        return done
    ext.setdefault("ticks", []).append(clip_tick)
    ext["clip_tick"] = clip_tick

    # ------------------------------------------------------------------ 5.72: export and import a team
    @app.get("/teams/<int:tid>/export")
    def team_export(tid: int):
        from .. import __version__
        from ..stats import teamexport as tx
        t = get_team(tid, owner_only=True)
        riot = {}
        for m in t.member_list:
            p = store.profile(m["pid"])
            if p:
                riot[m["pid"]] = f"{p.name}#{p.tag}"
        strats = [s for x in store.strats(tid) if (s := store.strat(x["id"]))]
        files = {f: _read(tdir(tid) / f, None) for f in tx.FILES}
        data = tx.pack({"name": t.name, "maps": t.map_list, "meta": t.meta, "queue": t.queue, "premier": t.premier_info,
                        "comp_method": t.comp_method, "sync": t.sync_info}, t.member_list, riot, strats, store.lineups(tid),
                       {k: v for k, v in files.items() if v is not None}, __version__)
        r = app.response_class(json.dumps(data, ensure_ascii=False), mimetype="application/json")
        safe = "".join(c for c in t.name if c.isalnum() or c in "-_ ")[:40].strip().replace(" ", "-") or "team"
        r.headers["Content-Disposition"] = f'attachment; filename="nexus-team-{safe}.json"'
        return r

    @app.post("/teams/import")
    def team_import_file():
        from ..stats import teamexport as tx
        f = request.files.get("file")
        try:
            d = json.loads((f.read(20 * 1024 * 1024 + 1) if f else b"").decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            d = None
        err = tx.check(d)
        if err:
            flash(err, "error")
            return redirect(url_for("teams"))
        tm = d["team"]
        tid = store.create_team(g.user.id, str(tm["name"]).strip()[:60])
        mine = {f"{p.name}#{p.tag}".lower(): p.id for p in store.profiles(g.user.id)}
        pid_of, members = {}, []
        for m in d.get("members") or []:
            rid = tx.split_riot(m.get("riot_id"))
            if rid is None:
                continue
            key = f"{rid[0]}#{rid[1]}".lower()
            pid = mine.get(key) or store.create_profile(g.user.id, rid[0], rid[1])
            mine[key] = pid
            pid_of[str(m.get("riot_id"))] = pid
            members.append({**{k: v for k, v in m.items() if k != "riot_id"}, "pid": pid})
        sync = {k: v for k, v in (tm.get("sync") or {}).items() if k not in tx.SYNC_DROP}
        extra = {"queue": str(tm["queue"])[:20]} if tm.get("queue") else {}
        if tm.get("comp_method") in ("rules", "stats"):
            extra["comp_method"] = tm["comp_method"]
        store.update_team(tid, members=members, maps=[x for x in tm.get("maps") or [] if isinstance(x, str)][:12],
                          meta=str(tm.get("meta") or ""), sync=sync,
                          premier=tm.get("premier") if isinstance(tm.get("premier"), dict) else {}, **extra)
        for s in (d.get("strats") or [])[:tx.MAX_STRATS]:
            if isinstance(s, dict) and s.get("map") and s.get("name"):
                store.create_strat(tid, g.user.id, str(s["map"])[:24], str(s.get("side") or "attack")[:10], str(s["name"]),
                                   s.get("data") if isinstance(s.get("data"), dict) else {})
        for x in (d.get("lineups") or [])[:tx.MAX_LINEUPS]:
            if isinstance(x, dict) and x.get("map") and x.get("agent") and x.get("title"):
                store.add_lineup(tid, g.user.id, **{k: str(x.get(k) or "")[:500] for k in ("map", "agent", "ability", "side", "site", "title", "url", "notes")})
        files = d.get("files") or {}
        ck = files.get("checkins.json")
        if isinstance(ck, dict):
            files["checkins.json"] = {mid: {str(pid_of[r]): a for r, a in ans.items() if r in pid_of} for mid, ans in ck.items() if isinstance(ans, dict)}
        for name in tx.FILES:
            if name in files and isinstance(files[name], (dict, list)):
                _write(tdir(tid) / name, files[name])
        flash(f"Team imported: {len(members)} players, {len(d.get('strats') or [])} strats, {len(d.get('lineups') or [])} lineups. "
              "Connect Discord and Google again under Team settings.", "ok")
        return redirect(url_for("team_settings", tid=tid))

    # ------------------------------------------------------------------ 5.72: the mood going down
    def mood_tick(now: float | None = None) -> list[int]:
        """Once a week at most: a gentle note to the team's owner when the check-ins' mood fell two weeks in a row."""
        import datetime as _dt
        from . import push
        from ..stats import checkins as ck
        now = now or time.time()
        wk = _dt.date.fromtimestamp(now).isocalendar()[:2]
        done = []
        for t in store.all_teams():
            info = t.sync_info
            if info.get("mood_alert") == list(wk):
                continue
            weeks = ck.weekly(ck.load(sr.team_dir(t.id)), now=now)
            if not ck.mood_dropping(weeks):
                continue
            ms = [w["mood"] for w in weeks if w["mood"] is not None][-3:]
            push.send(store, t.owner_id, f"{t.name}: the mood is going down",
                      f"The check-ins' mood went {' → '.join(str(m) for m in ms)} over three weeks. Maybe talk about it, or take a lighter week.",
                      url=f"/teams/{t.id}/checkin#mood-trend", tag=f"mood-{t.id}", kind="checkin")
            info["mood_alert"] = list(wk)
            store.update_team(t.id, sync=info)
            done.append(t.id)
        return done
    ext.setdefault("ticks", []).append(mood_tick)
    ext["mood_tick"] = mood_tick

    # ------------------------------------------------------------------ notes per opponent (32)
    def notes_file(tid: int) -> Path:
        return tdir(tid) / "opponent_notes.json"

    def opp_notes(tid: int, team_id: str) -> list[dict]:
        return _read(notes_file(tid), {}).get(team_id) or []
    ext["opp_notes"] = opp_notes

    def search_notes(t):
        """5.77: the notes on opponents in Ctrl+K."""
        names = {k: v.get("name", k) for k, v in ((ext["premier"].scout_index(t.id).get("teams") or {}) if ext.get("premier") else {}).items()}
        for team_id, notes in _read(notes_file(t.id), {}).items():
            for n in notes[:30]:
                yield ("note", n["text"][:80], url_for("team_scouted", tid=t.id, team_id=team_id) + "#opp-notes",
                       f"{names.get(team_id, 'opponent')} · {t.name}")
    ext.setdefault("search_extra", []).append(lambda t: list(search_notes(t)))

    @app.post("/teams/<int:tid>/premier/team/<team_id>/notes")
    def team_opp_notes(tid: int, team_id: str):
        get_team(tid)
        if not on.TEAM_ID.match(team_id):
            abort(404)
        act = request.form.get("act", "add")
        with _lock:
            data = _read(notes_file(tid), {})
            notes = data.setdefault(team_id, [])
            if act == "add":
                if not on.add(notes, secrets.token_hex(5), g.user.id, me_label(), request.form.get("text", ""), time.time(),
                              request.form.get("parent") or None):
                    flash("Write the note first.", "error")
            elif act == "remove":
                if not on.remove(notes, request.form.get("id", ""), g.user.id, bool(g.team_owner)):
                    abort(404)
            else:
                abort(400)
            if not notes:
                data.pop(team_id, None)
            _write(notes_file(tid), data)
        return redirect(url_for("team_scouted", tid=tid, team_id=team_id) + "#opp-notes")
