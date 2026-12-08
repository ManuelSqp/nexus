"""Team › Practice › Review evening: go through one match round by round together.

Whoever starts the evening hosts it: the host moves from round to round and everyone who follows the host
jumps along (the page asks the server every few seconds). Everyone marks his own rounds; the summary at the
end goes to the practice plan and, if the owner wants, to Discord.

Files: data/teams/<tid>/evenings/<id>.json (facts, marks, state), <id>.replay.json (the minimap replay,
made the first time someone opens it) and (4.93) <id>.review.json (the match analysis: timeline, first deaths, trades,
ultimates, clutches; stats/matchreview.py).

4.74 (the scrim review): the comp you played against your comp for the map, where each kill was, and per round the
strat you ran (anyone picks it) against the utility used (stats/evening.py comp_check, strat_util, util_check)."""
from __future__ import annotations

import json
import re
import secrets
import threading
import time
from datetime import datetime
from pathlib import Path

from flask import abort, flash, g, jsonify, redirect, render_template, request, send_file, url_for

from .. import docstore
from .. import pipeline
from ..parse import parse_match
from ..discord import channel as _channel
from ..stats import econreview
from ..stats import evening as ev_stats
from ..stats import matchreview
from ..stats import prepresult

SID_RE = re.compile(r"[0-9a-f]{10}")
EXTRA = (".replay.json", ".review.json")          # the files next to an evening's own
PRESENT_S = 20                   # someone counts as "here" this long after his last refresh
MAX_NOTE = 200
REPLAY_V = 2                     # 4.18: the replay file's positions and utility when there is one
MAX_EVENINGS = 60
_lock = threading.RLock()
_present: dict[tuple[int, str], dict[str, float]] = {}


def _write(path: Path, data) -> None:
    docstore.write(path, data)                       # 5.12: the database, not a loose file


def _read(path: Path):
    return docstore.read(path, None)


def register(app, store, sr, get_team) -> None:
    cache = store.data_dir / "cache"

    def edir(tid: int) -> Path:
        return sr.team_dir(tid) / "evenings"

    def load(tid: int, sid: str) -> dict:
        if not SID_RE.fullmatch(sid or ""):
            abort(404)
        ev = _read(edir(tid) / f"{sid}.json")
        if not ev:
            abort(404)
        return ev

    def save(tid: int, ev: dict) -> None:
        ev["updated"] = time.time()
        _write(edir(tid) / f"{ev['id']}.json", ev)

    def evenings(tid: int) -> list[dict]:
        d = edir(tid)
        out = [x for x in (_read(p) for p in d.glob("*.json") if not p.name.endswith(EXTRA)) if x] if d.exists() else []
        return sorted(out, key=lambda e: e.get("created", 0), reverse=True)

    def member_puuids(t) -> dict[str, int]:
        """puuid -> pid of every team member (starters and subs)."""
        out = {}
        for m in t.member_list:
            pu = m.get("puuid") or (sr.games(m["pid"]).load() or {}).get("puuid")
            if pu:
                out[pu] = m["pid"]
        return out
    app.extensions["nexus"]["member_puuids"] = member_puuids

    def candidates(t, limit: int = 20) -> list[dict]:
        """Matches two or more of you played together (newest first), from everyone's games, plus Premier reviews."""
        seen: dict[str, dict] = {}
        for m in t.member_list:
            p = store.profile(m["pid"])
            if not p:
                continue
            for r in sr.games(m["pid"]).rows()[:80]:
                mid = r.get("match_id")
                if not mid or not pipeline.valid_match_id(mid):
                    continue
                e = seen.setdefault(mid, {"match_id": mid, "map": r.get("map"), "started_at": r.get("started_at") or "",
                                          "won": bool(r.get("won")), "score": (r.get("score") or "").replace("-", "–"),
                                          "queue": r.get("queue") or "", "who": []})
                e["who"].append(p.name)
        pj = app.extensions["nexus"].get("premier")
        reviewed = {r["match_id"]: r for r in pj.reviews(t.id)} if pj else {}
        for mid, r in reviewed.items():
            e = seen.setdefault(mid, {"match_id": mid, "map": r.get("map"), "started_at": r.get("started_at") or "",
                                      "won": bool(r.get("won")), "score": r.get("score") or "", "queue": "premier", "who": []})
            e["review"] = True
            e["opponent"] = r.get("opponent")
        out = [e for e in seen.values() if (len(e["who"]) >= 2 or e.get("review")) and (cache / "matches" / f"{e['match_id']}.json").exists()]
        out.sort(key=lambda e: e["started_at"], reverse=True)
        return out[:limit]

    def my_player(t, ev: dict) -> str:
        """The player in the match this user most likely is (his team member's puuid, else his Riot ID)."""
        names = {p["puuid"]: p["name"] for p in ev["players"]}
        for m in t.member_list:
            if m.get("user_id") == g.user.id and m.get("puuid") in names:
                return names[m["puuid"]]
        dn = (g.user.display_name or "").split("#")[0].lower()
        return next((p["name"] for p in ev["players"] if p["name"].lower() == dn), "")

    def review_of(t, ev: dict) -> dict | None:
        """4.93: the match analysis (worked out once from the match data, kept next to the evening) and how this
        evening compares with the team's last three. None if the match data is gone."""
        p = edir(t.id) / f"{ev['id']}.review.json"
        rv = _read(p)
        if rv is None or rv.get("v") != matchreview.V:
            raw = _read(cache / "matches" / f"{ev.get('match_id')}.json")
            if not raw:
                return None
            try:
                m = parse_match(raw)
                from ..maps import MapRegistry
                try:
                    mi = MapRegistry(cache).get(m.map_id, m.map_name)
                except Exception:
                    mi = None
                rv = matchreview.analyse(m, ev["side_team"], mi.area if mi and mi.callouts else None)
            except Exception:
                app.logger.exception("match review")
                return None
            _write(p, rv)
        older = [e for e in evenings(t.id) if e.get("created", 0) < ev.get("created", 0) and e.get("id") != ev["id"]][:3]

        def lab(e: dict) -> str:
            sa = e.get("started_at") or ""
            return f"{e.get('map') or '?'} {e.get('score') or ''}".strip() + (f" {sa[8:10]}.{sa[5:7]}." if len(sa) >= 10 else "")
        rv = dict(rv)
        rv["compare"] = matchreview.compare({"label": "This one", "rounds": ev.get("rounds") or []},
                                            [{"label": lab(e), "rounds": e.get("rounds") or []} for e in older]) if older else None
        return rv

    def plan_with(summary: dict, rv: dict | None) -> dict:
        """4.93: the analysis' practice items after the ones from the marks (none twice, six at most)."""
        if rv:
            have = {x["title"] for x in summary["plan"]}
            summary["plan"] = (summary["plan"] + [x for x in matchreview.plan_items(rv) if x["title"] not in have])[:6]
        return summary

    def can_host(t, ev: dict) -> bool:
        return bool(g.team_owner or ev.get("host_id") == g.user.id)

    def here(tid: int, sid: str) -> list[str]:
        now = time.time()
        k = (tid, sid)
        with _lock:
            d = _present.setdefault(k, {})
            d[g.user.display_name or g.user.username] = now
            for name in [n for n, ts in d.items() if now - ts > PRESENT_S]:
                d.pop(name, None)
            return sorted(d)

    def pin_action(ev: dict, b: dict, act: str, host: bool) -> str | None:
        """Add or remove a note on the playback (pins.py): {round, t (ms), text, strokes} / {round, id}."""
        from . import pins as pn
        try:
            n = int(b.get("round"))
        except (TypeError, ValueError):
            return "unknown round"
        if not 1 <= n <= len(ev["rounds"]):
            return "unknown round"
        return pn.apply(ev.setdefault("pins", {}), b, act, n, g.user.display_name or g.user.username, g.user.id, host)

    def attend(tid: int, ev: dict) -> None:
        """5.51: whoever opens an evening while it runs counts as there (kept with the evening, for the attendance)."""
        if ev.get("finished") or str(g.user.id) in (ev.get("attended") or {}):
            return
        with _lock:
            path = edir(tid) / f"{ev['id']}.json"
            fresh = _read(path)
            if not fresh:
                return
            fresh.setdefault("attended", {})[str(g.user.id)] = g.user.display_name or g.user.username
            _write(path, fresh)
            ev["attended"] = fresh["attended"]

    def attendance(tid: int, weeks: int = 8) -> dict | None:
        """5.51: who came to the team's review evenings of the last `weeks` weeks: {evenings: [...], people: [...]}."""
        since = time.time() - weeks * 7 * 86400
        evs = sorted((e for e in evenings(tid) if e.get("created", 0) >= since), key=lambda e: e.get("created", 0))
        if not evs:
            return None
        names: dict[str, str] = {}
        for e in evs:
            names.update(e.get("attended") or {})
        people = []
        for uid, name in names.items():
            marks = [uid in (e.get("attended") or {}) for e in evs]
            people.append({"name": name, "marks": marks, "n": sum(marks)})
        people.sort(key=lambda p: (-p["n"], p["name"].lower()))
        return {"weeks": weeks, "people": people,
                "evenings": [{"day": datetime.fromtimestamp(e.get("created", 0)).strftime("%d.%m."), "map": e.get("map", ""),
                              "id": e["id"]} for e in evs]}
    app.extensions["nexus"]["attendance"] = attendance

    def agenda(t) -> list[dict]:
        """5.55: tonight's agenda, from the week: each starter's mistake that keeps coming back, roles that may fit
        better (day by day), what changed in the strat book and the playbook. -> [{what, items: [str]}]"""
        from ..analysis import findings as fnd
        from ..stats import roledays as rd
        from ..stats.aggregate import filter_rows
        out = []
        habits, roles_ = [], []
        for m in t.member_list:
            if m.get("kind") != "starter":
                continue
            p = store.profile(m.get("pid"))
            if p is None:
                continue
            rec = [x for x in fnd.recurring(store.profile_dir(p.id) / "notes" / "findings_history.json", top=3) if x["trend"] != "better"]
            if rec:
                x = rec[0]
                habits.append(f"{p.name}: {x['label']}" + (f" ({x['where']}, {x['map']})" if x.get("where") else f" ({x['map']})")
                              + f", {x['recent']} of the last matches")
            br = rd.by_role({"label": p.name, "pid": p.id, "rows": filter_rows(sr.games(p.id).rows(), t.queue),
                             "assigned": m.get("roles") or []})
            if br["verdict"]:
                v = br["verdict"]
                roles_.append(f"{p.name}: {v['role']} may fit better than {v['from']} "
                              f"(KAST {v['better']['kast']:.0%} instead of {v['now']['kast']:.0%})")
        if habits:
            out.append({"what": "What keeps coming back", "items": habits})
        if roles_:
            out.append({"what": "Roles to talk about", "items": roles_})
        week = time.time() - 7 * 86400
        log = [r for r in store.team_log(t.id, limit=200)
               if datetime.fromisoformat(r["at"]).timestamp() >= week and r["kind"] in ("strats", "playbook")]
        if log:
            seen, items = set(), []
            for r in log:
                k = (r["what"], r["detail"])
                if k in seen:
                    continue
                seen.add(k)
                items.append(f"{r['what']}: {r['detail']}" if r["detail"] else r["what"])
            out.append({"what": "Changed this week: go through it together", "items": items[:6]})
        return out

    def state(t, ev: dict) -> dict:
        attend(t.id, ev)
        return {"current": ev.get("current", 1), "host": ev.get("host"), "finished": bool(ev.get("finished")),
                "marks": ev.get("marks") or {}, "here": here(t.id, ev["id"]), "updated": ev.get("updated", 0),
                "planned": ev.get("planned") or "", "pins": ev.get("pins") or {}, "strats": ev.get("strats") or {}}

    def econ_of(t, match_id: str) -> dict | None:
        """4.76: a match's economy for the team (econreview), from the match in the cache; None without it."""
        if not pipeline.valid_match_id(match_id or ""):
            return None
        raw = _read(cache / "matches" / f"{match_id}.json")
        if not raw:
            return None
        try:
            m = parse_match(raw)
        except Exception:
            return None
        side = ev_stats.our_side(m, set(member_puuids(t)))
        return econreview.review(m, side) if side else None
    app.extensions["nexus"]["econ_review"] = econ_of

    def our_comp(tid: int, map_name: str) -> tuple[list[str], str]:
        """4.74: the team's comp for a map: the draft marked "our comp" (its agents in slot order) and its name."""
        for d in store.drafts(tid, map_name):
            data = d.get("data") or {}
            if data.get("status") == "main":
                return [x.get("agent") or "" for x in data.get("slots") or [] if isinstance(x, dict)], d.get("name") or ""
        return [], ""

    def prep_of(t, ev: dict) -> list[dict]:
        """4.84: the boards drafted against this evening's opponent (stats/prepresult.evening)."""
        from ..stats import prepresult
        ps = app.extensions["nexus"].get("prep_strats")
        if not ps or not ev.get("map"):
            return []
        opp_id = ev.get("opponent_id") or ""
        if not opp_id and ev.get("match_id"):
            pj = app.extensions["nexus"].get("premier")
            try:
                opp_id = ((pj.review(t.id, ev["match_id"]) if pj else None) or {}).get("opponent_id") or ""
            except Exception:
                opp_id = ""
        try:
            return prepresult.evening(ev, ps(t.id, ev["map"]), opp_id)
        except Exception:
            app.logger.exception("prep of an evening")
            return []

    def strat_list(tid: int, map_name: str, prep_ids: set | None = None) -> list[dict]:
        """4.74: the team's strats on the map with the utility each one draws (for the round's strat pick). 4.84:
        the boards drafted against this opponent first, marked."""
        out = []
        rates_of = app.extensions["nexus"].get("strat_rates")
        rates = rates_of(tid) if rates_of else {}           # 4.75: how each one did so far
        for row in store.strats(tid):
            if row["map"] != map_name:
                continue
            full = store.strat(row["id"]) or {}
            r = rates.get(row["id"])
            out.append({"id": row["id"], "name": row["name"], "side": row["side"],
                        "util": ev_stats.strat_util(full.get("data") or {}),
                        "rate": {"ran": r["ran"], "pct": r["pct"]} if r else None, "prep": row["id"] in (prep_ids or ())})
        out.sort(key=lambda x: not x["prep"])
        return out

    # ------------------------------------------------------------------ pages
    @app.route("/teams/<int:tid>/review-evening", methods=["GET", "POST"])
    def team_evening(tid: int):
        t = get_team(tid)
        if request.method == "POST":
            mid = request.form.get("match_id", "")
            if not pipeline.valid_match_id(mid):
                abort(400)
            raw = _read(cache / "matches" / f"{mid}.json")
            if not raw:
                flash("That match isn't loaded yet: update everyone's stats first.", "error")
                return redirect(url_for("team_evening", tid=tid))
            m = parse_match(raw)
            from ..maps import MapRegistry
            try:
                mi = MapRegistry(cache).get(m.map_id, m.map_name)
            except Exception:
                mi = None
            side = ev_stats.our_side(m, set(member_puuids(t)))
            if side is None:
                flash("Fewer than two of your team played in that match.", "error")
                return redirect(url_for("team_evening", tid=tid))
            other = m.other_team(side)
            rv = None
            pj = app.extensions["nexus"].get("premier")
            if pj:
                rv = pj.review(tid, mid)
            ours, theirs = m.team_rounds_won.get(side, 0), m.team_rounds_won.get(other, 0)
            ev = {"id": secrets.token_hex(5), "match_id": m.match_id or mid, "map": m.map_name, "started_at": m.started_at,
                  "queue": m.queue, "won": ours > theirs, "score": f"{ours}–{theirs}", "side_team": side,
                  "opponent": (rv or {}).get("opponent") or "their team", "opponent_id": (rv or {}).get("opponent_id") or "",
                  "players": [{"name": p.name, "agent": p.agent, "puuid": p.puuid} for p in m.players_on(side)],
                  "rounds": ev_stats.round_facts(m, side, mi.area if mi and mi.callouts else None), "marks": {}, "current": 1,
                  "host_id": g.user.id, "host": g.user.display_name or g.user.username, "created": time.time(),
                  "finished": False}
            ev["key"] = ev_stats.key_rounds(ev["rounds"])
            ev["econ"] = econreview.review(m, side)               # 4.76: money against the buys
            plan, plan_name = our_comp(tid, m.map_name)           # 4.74: your comp against the plan
            ev["comp"] = ev_stats.comp_check([p["agent"] for p in ev["players"]], plan)
            if ev["comp"]:
                ev["comp"]["name"] = plan_name
            ev["strats"] = {}
            ev["current"] = 1
            save(tid, ev)
            old = evenings(tid)[MAX_EVENINGS:]           # keep the newest ones
            for x in old:
                for suffix in (".json",) + EXTRA:
                    (edir(tid) / f"{x['id']}{suffix}").unlink(missing_ok=True)
            return redirect(url_for("team_evening_session", tid=tid, sid=ev["id"]))
        pre = request.args.get("match", "")
        return render_template("team_evening.html", t=t, tab="evening", premier_status=None, evenings=evenings(tid)[:12],
                               attendance=attendance(tid), agenda=agenda(t), habits=habits_of(tid),
                               round_notes=sorted(((app.extensions["nexus"].get("round_notes") or (lambda _t: {}))(tid)).items(), reverse=True)[:5],
                               matches=candidates(t), pre=pre if pipeline.valid_match_id(pre) else "")

    def habits_of(tid: int) -> list:
        """5.70: the worst habits from the check-ins after matches: a starting point for the evening."""
        from ..stats import checkins as ck
        return ck.habits(ck.load(sr.team_dir(tid)), limit=8)

    @app.get("/teams/<int:tid>/review-evening/<sid>")
    def team_evening_session(tid: int, sid: str):
        t = get_team(tid)
        ev = load(tid, sid)
        if "econ" not in ev:                                  # 4.76: an evening from before: worked out now
            ev = {**ev, "econ": econ_of(t, ev.get("match_id"))}
        rv = review_of(t, ev)                                 # 4.93: timeline, first deaths, trades, ults, clutches
        summary = plan_with(ev_stats.summarize(ev), rv)
        prep = prep_of(t, ev)                                 # 4.84
        summary["prep"] = prepresult.lines(prep)
        return render_template("team_evening_session.html", t=t, tab="evening", premier_status=None, ev=ev, rv=rv,
                               me=my_player(t, ev), host=can_host(t, ev), summary=summary, marks=ev_stats.MARKS,
                               boot=json.dumps({"state": state(t, ev), "rounds": ev["rounds"], "key": ev.get("key") or [],
                                                "players": ev["players"], "me": my_player(t, ev), "host": can_host(t, ev),
                                                "api": url_for("team_evening_api", tid=tid, sid=sid),
                                                "replay": url_for("team_evening_replay", tid=tid, sid=sid),
                                                "uid": g.user.id, "map": ev.get("map") or "",
                                                "to_strat": url_for("strat_from_replay", tid=tid),
                                                "moment": url_for("team_evening_moment", tid=tid, sid=sid)
                                                if _channel(t.discord_info, "review") else "",
                                                "opponent": ev.get("opponent") or "",
                                                "replay_js": url_for("replay_js"),
                                                "summary": url_for("team_evening_summary", tid=tid, sid=sid), "marks": ev_stats.MARKS,
                                                "agent_icon": url_for("agent_icon", name="__A__"),
                                                "comp": ev.get("comp"), "strat_list": strat_list(tid, ev.get("map") or "", {x["id"] for x in prep}),
                                                "econ": ev["econ"], "timeline": (rv or {}).get("timeline") or {}}).replace("</", "<\\/"),
                               discord=bool(_channel(t.discord_info, "review")))

    @app.get("/teams/<int:tid>/review-evening/<sid>/summary")
    def team_evening_summary(tid: int, sid: str):
        """Just the summary block, so it stays current while people mark."""
        t = get_team(tid)
        ev = load(tid, sid)
        if "econ" not in ev:
            ev = {**ev, "econ": econ_of(t, ev.get("match_id"))}
        summary = plan_with(ev_stats.summarize(ev), review_of(t, ev))
        summary["prep"] = prepresult.lines(prep_of(t, ev))    # 4.84
        return render_template("_evening_summary.html", t=t, ev=ev, host=can_host(t, ev), summary=summary,
                               discord=bool(_channel(t.discord_info, "review")))

    @app.get("/api/teams/<int:tid>/review-evening/<sid>")
    def team_evening_state(tid: int, sid: str):
        t = get_team(tid)
        return jsonify(state(t, load(tid, sid)))

    @app.post("/api/teams/<int:tid>/review-evening/<sid>")
    def team_evening_api(tid: int, sid: str):
        t = get_team(tid)
        b = request.get_json(silent=True) or {}
        act = b.get("action")
        with _lock:
            ev = load(tid, sid)
            n_max = len(ev["rounds"])
            if act == "mark":
                try:
                    n = int(b.get("round"))
                except (TypeError, ValueError):
                    return jsonify(error="unknown round"), 400
                player = str(b.get("player") or "")
                if not 1 <= n <= n_max or player not in {p["name"] for p in ev["players"]}:
                    return jsonify(error="unknown round or player"), 400
                mark = b.get("mark")
                by = ev.setdefault("marks", {}).setdefault(str(n), {})
                if mark in (None, "", "none"):
                    by.pop(player, None)
                    if not by:
                        ev["marks"].pop(str(n), None)
                elif mark in ev_stats.MARKS:
                    by[player] = {"m": mark, "note": str(b.get("note") or "").strip()[:MAX_NOTE],
                                  "by": g.user.display_name or g.user.username}
                else:
                    return jsonify(error="unknown mark"), 400
            elif act in ("pin", "unpin"):
                err = pin_action(ev, b, act, can_host(t, ev))
                if err:
                    return jsonify(error=err), 400 if err != "not yours" else 403
            elif act == "strat":                      # 4.74: the strat this round was (anyone in the team)
                try:
                    n = int(b.get("round"))
                except (TypeError, ValueError):
                    return jsonify(error="unknown round"), 400
                sid_ = b.get("strat")
                if not 1 <= n <= n_max:
                    return jsonify(error="unknown round"), 400
                picks = ev.setdefault("strats", {})
                if sid_ in (None, "", 0):
                    picks.pop(str(n), None)
                else:
                    ok = {x["id"]: x for x in store.strats(tid) if x["map"] == ev.get("map")}
                    if not isinstance(sid_, int) or sid_ not in ok:
                        return jsonify(error="unknown strat"), 400
                    picks[str(n)] = sid_
            elif act == "goto":
                if not can_host(t, ev):
                    return jsonify(error="only the host moves everyone"), 403
                try:
                    ev["current"] = max(1, min(n_max, int(b.get("round"))))
                except (TypeError, ValueError):
                    return jsonify(error="unknown round"), 400
            elif act in ("finish", "reopen"):
                if not can_host(t, ev):
                    return jsonify(error="only the host ends the evening"), 403
                ev["finished"] = act == "finish"
            elif act == "host":                       # take over as host (the owner, or when the host left)
                if not (g.team_owner or (ev.get("host") not in here(tid, sid))):
                    return jsonify(error="the host is still here"), 403
                ev["host_id"], ev["host"] = g.user.id, g.user.display_name or g.user.username
            else:
                return jsonify(error="unknown action"), 400
            save(tid, ev)
        return jsonify(state(t, ev))

    @app.post("/api/teams/<int:tid>/review-evening/<sid>/moment")
    def team_evening_moment(tid: int, sid: str):
        """4.20: a moment of the playback (the picture the page made) to the team's Discord."""
        from .report_tools import post_moment
        t = get_team(tid)
        ev = load(tid, sid)
        url = _channel(t.discord_info, "review")
        if not url:
            return jsonify(error="no Discord webhook for reviews set for this team"), 400
        return post_moment(url, f"{ev.get('map') or ''} {ev.get('score') or ''} vs {ev.get('opponent') or 'them'}".strip())

    @app.post("/teams/<int:tid>/review-evening/<sid>/plan")
    def team_evening_plan(tid: int, sid: str):
        """The summary's practice items into this week's practice plan (next practice day)."""
        t = get_team(tid)
        with _lock:
            ev = load(tid, sid)
            if not can_host(t, ev):
                abort(403)
            items = plan_with(ev_stats.summarize(ev), review_of(t, ev))["plan"]
            if not items:
                flash("Nothing to add yet: mark a few rounds first.", "error")
                return redirect(url_for("team_evening_session", tid=tid, sid=sid) + "#summary")
            ev["plan_items"] = items
            from ..stats.weekly import week_id
            ev["planned"] = week_id()
            ev["planned_at"] = time.time()
            save(tid, ev)
        add = app.extensions["nexus"].get("practice_add")
        n = add(t, ev) if add else 0
        flash(f"Added {n} item{'s' if n != 1 else ''} to this week's practice plan." if n else
              "Saved: the items go into the next practice plan (no practice day left this week).", "ok")
        return redirect(url_for("team_practice", tid=tid))

    @app.post("/teams/<int:tid>/review-evening/<sid>/post")
    def team_evening_post(tid: int, sid: str):
        t = get_team(tid, manage=True)
        ev = load(tid, sid)
        from ..discord import channel, post as dpost
        url = channel(t.discord_info, "review") or channel(t.discord_info, "focus")
        try:
            if not url:
                raise RuntimeError("Add a Discord webhook under Team settings first.")
            summary = ev_stats.summarize(ev)
            summary["prep"] = prepresult.lines(prep_of(t, ev))    # 4.84
            dpost(url, ev_stats.discord_text(ev, summary, t.name))
            flash("Posted the summary to Discord.", "ok")
        except Exception as e:
            flash(f"Not posted: {e}", "error")
        return redirect(url_for("team_evening_session", tid=tid, sid=sid) + "#summary")

    @app.post("/teams/<int:tid>/review-evening/<sid>/delete")
    def team_evening_delete(tid: int, sid: str):
        t = get_team(tid)
        ev = load(tid, sid)
        if not can_host(t, ev):
            abort(403)
        for suffix in (".json",) + EXTRA:
            (edir(tid) / f"{sid}{suffix}").unlink(missing_ok=True)
        flash("Review evening deleted.", "ok")
        return redirect(url_for("team_evening", tid=tid))

    @app.get("/teams/<int:tid>/review-evening/<sid>/replay.json")
    def team_evening_replay(tid: int, sid: str):
        """The minimap replay of every round (made once, then read from the file)."""
        get_team(tid)
        ev = load(tid, sid)
        p = edir(tid) / f"{sid}.replay.json"
        data = _read(p)
        if data is None or data.get("v") != REPLAY_V:
            data = build_replay_data(ev)
            _write(p, data)
        resp = jsonify(data)
        resp.headers["Cache-Control"] = "private, max-age=3600"
        return resp

    def build_replay_data(ev: dict) -> dict:
        return playback(ev["match_id"], side_team=ev["side_team"])

    def playback(match_id: str, focus: str = "", side_team: str = "", only: set[int] | None = None,
                 riot_id: tuple[str, str] | None = None) -> dict:
        """The round playback data of a match (positions, kills, utility; the replay file's when there is one).
        focus: the player shown as "you" (else: nobody, the first of side_team is the point of view);
        only: these round numbers. 4.22: also used by the quiz."""
        from ..analysis.view import calibrate
        from ..coach.replay import build_replay, map_meta, nav_grid
        from ..maps import MapRegistry
        raw = _read(cache / "matches" / f"{match_id}.json")
        if not raw:
            return {"map": None, "rounds": {}}
        m = parse_match(raw)
        reg = MapRegistry(cache)
        try:
            mi = reg.get(m.map_id, m.map_name)
        except Exception:
            mi = None
        if mi is None:
            return {"map": None, "rounds": {}}
        meta = map_meta(mi, reg, embed_image=False) or {}
        meta["image"] = url_for("map_image", name=mi.name)
        vm = calibrate(m)
        nav = nav_grid(mi, reg)
        if riot_id and focus not in m.players:                 # no puuid stored yet: find the player by Riot ID
            fp = m.find_player(*riot_id)
            focus = fp.puuid if fp else focus
        pov = focus if focus in m.players else next((p.puuid for p in m.players_on(side_team)), "")
        rep = replay_file(m, pov, mi)              # 4.18: everyone's positions and utility from the replay file
        rounds = {}
        for r in m.rounds:
            if only and r.number not in only:
                continue
            try:
                rp = build_replay(m, r, pov, mi, vm, (rep or {}).get("self_paths", {}).get(r.index), nav,
                                  (rep or {}).get("others", {}).get(r.index))
            except Exception:
                rp = None
            if rp:
                if not focus:
                    for x in rp["roster"].values():
                        x["you"] = False          # every viewer marks himself in the browser
                rounds[r.number] = rp
        agents = {p.agent: url_for("agent_icon", name=p.agent) for p in m.players.values()}
        from ..coach.replay import ABILITY_SLOT
        for o in (rep or {}).get("others", {}).values():
            for e in o.get("effects") or []:
                if e.get("agent") and e.get("slot") in ABILITY_SLOT:
                    agents[f"{e['agent']}|{e['slot']}"] = url_for("ability_icon", agent=e["agent"], slot=ABILITY_SLOT[e["slot"]])
        return {"v": REPLAY_V, "map": meta, "agents": agents, "better": {}, "rounds": rounds,
                "source": "replay file" if rep else ""}

    app.extensions["nexus"]["playback"] = playback

    def replay_file(m, focus: str, mi) -> dict | None:
        """The match's replay file (positions of all ten, casts, placed utility), or None."""
        from .. import replayfile
        from ..maps import AgentRegistry
        replays = store.data_dir / "replays"
        if not focus or not replayfile.has_replay(replays, m.match_id):
            return None
        try:
            names = {a["dev"]: a["name"] for a in AgentRegistry(cache).load() if a.get("dev")}
        except Exception:
            names = {}
        try:
            return replayfile.for_match(replays, cache / "vrf_work", replayfile.vrfkit_path(store.get("vrfkit_path") or ""), m, focus, mi,
                                        agent_names=names)
        except Exception:
            return None

    @app.get("/replay.js")
    def replay_js():
        return send_file(Path(__file__).resolve().parent.parent / "replay.js", mimetype="text/javascript", max_age=3600)

    app.extensions["nexus"]["evenings"] = evenings
