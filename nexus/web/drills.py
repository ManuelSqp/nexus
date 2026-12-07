"""4.51: Practice › Aim on maps (per player): your deaths as aim drills on the real maps (stats/drills.py).

/profiles/<pid>/aim/maps lists them (one card per spot); /profiles/<pid>/aim/drill/<id> plays one (static/drill.js
in the 3D map of map3d.js, with the animated agents and guns of 4.50); the runs go to data/profiles/<pid>/stats/
drills.json. The drills of a match are worked out once in the background (it needs the replay lined up, line of
sight and callouts: a few seconds per match) and kept in data/drills/<match id>.json.

Your keys (Settings in a drill, or the Keys button on the list): per user in data/aim/keys-<uid>.json.

4.52: general drills on the map's real spots: /profiles/<pid>/aim/play/<mode>/<map>/<spot> (hold an angle, attacking,
tracking, clear a site); the spots come from the fights in all replays of the map (stats/drills.py spots()).
4.54: entry (first onto a site), retake (the spike is down, you come in), post-plant (you hold, they retake).
5.20: the Creator: your own spots on a real map (/profiles/<pid>/aim/create: boxes, walls, enemies with a role, where
you stand), played as drills (/profiles/<pid>/aim/custom/<id>); stats/myspots.py keeps them."""
from __future__ import annotations

import datetime
import json
import logging
import re
import secrets
import threading
import time
from collections import Counter
from pathlib import Path

from flask import abort, flash, g, jsonify, redirect, render_template, request, url_for

from .. import replayfile
from ..stats import drillchart as dch
from ..stats import drillgoals as dg
from ..stats import drills as dr
from ..stats import lineups as lu
from ..stats import kits
from ..stats import map3d as m3
from ..stats import myspots as ms
from .aim import _lock, _read, _write
from .replays import match_brief, replays_dir

log = logging.getLogger(__name__)
MATCHES = {"10": 10, "30": 30, "all": 400}     # "From" on the page: the last this-many matches with a replay
SPOT_MATCHES = 60                               # 4.52: the spots of a map come from its last this-many replays
MODES = ("hold", "attack", "track", "clear", "entry", "retake", "postplant", "place")   # 4.77: place    # 4.54: entry, retake, post-plant
GENERAL_ID = re.compile(r"^g-(" + "|".join(MODES) + r")-[0-9a-f]{10}$")
LINEUP_ID = re.compile(r"^l-[0-9a-f]{10}$")          # 4.81: a map's lineup practice (stats/lineups.py drill_id)
QUEUE_G = re.compile(r"^g-(" + "|".join(MODES) + r")-([0-9a-f]{10})@([A-Za-z' ]{2,24})$")   # 4.67: a general drill in a queue
QUEUE_X = re.compile(r"^(walk|lineup)@([A-Za-z' ]{2,24})$")   # 4.94: walk a map, a map's lineups, in a queue
WALK_ID = re.compile(r"^w-[0-9a-f]{10}$")                    # 4.94: walking a map (stats/drills.py walk_id)
RANGE_ID = re.compile(r"^r-[0-9a-f]{10}$")                   # 5.26: the practice range (stats/drills.py range_id)
WALK_REPS = 8
PEEKS = ("wide", "jiggle", "crouch", "jump", "two", "strafe", "rush")   # 5.19: strafe (ADAD at the corner), rush
DIFFS = {"easy": 0.9, "medium": 0.6, "hard": 0.42, "pro": 0.3}   # the enemies' reaction time (s)
DEFAULT_REPS = {"hold": 20, "attack": 5, "track": 1, "clear": 3, "entry": 5, "retake": 5, "postplant": 10, "place": 5}
LISTS = {"hold": "angles", "attack": "angles", "track": "angles", "clear": "sites", "entry": "sites",
         "retake": "retakes", "postplant": "retakes", "place": "sites"}      # which of a map's spots each kind of drill is played on
FOES = (1, 2, 3)                                # entry, retake, post-plant: how many enemies (2 by default)
UTIL_MODES = ("hold", "attack", "entry", "retake", "postplant")   # 4.56: the enemies use their utility


def keys_file(data_dir, uid: int) -> Path:
    return Path(data_dir) / "aim" / f"keys-{int(uid)}.json"


def goal_of(goals: list[dict], drill_id: str) -> dict | None:
    """4.73: the goal to draw on a drill's chart: its open one, else the last one reached."""
    mine = [x for x in goals if x.get("drill") == drill_id]
    return next((x for x in mine if not x.get("reached")), None) or (mine[-1] if mine else None)


def read_keys(data_dir, uid: int) -> dict:
    d = _read(keys_file(data_dir, uid), {})
    return dr.clean_keys(d) if d else dr.default_keys()


def register(app, store, sr, view_profile) -> None:
    from .replayview import UTIL_COL as COLS
    data_dir = Path(store.data_dir)
    jobs: dict[int, dict] = {}                  # pid -> {"running", "done", "total"}
    jobs_lock = threading.Lock()

    def ctx_of(mid: str, region: str):
        return app.extensions["nexus"]["replay_ctx"](mid, region)

    def stats_dir(pid: int) -> Path:
        return sr.games(pid).path.parent

    def my_agent(pid: int) -> str:
        """5.23: the agent this player played most (the drills draw its first-person arms), "" without matches."""
        try:
            n = Counter(r.get("agent") for r in sr.games(pid).rows() if r.get("agent"))
        except Exception:
            return ""
        return n.most_common(1)[0][0] if n else ""

    def my_matches(p, limit: int) -> list[str]:
        """Match ids with a replay that this player played in, newest first."""
        have = set(replayfile.stored(replays_dir(store)))
        try:
            rows = list(sr.games(p.id).rows())
        except Exception:
            rows = []
        started: dict[str, str] = {}
        for r in rows:
            mid = (r.get("match_id") or "").lower()
            if mid in have:
                started[mid] = r.get("started_at") or ""
        for mid in have - set(started):          # Customs and others the stats import doesn't have
            b = match_brief(store, mid, p.riot_id)
            if b and b.get("played"):
                started[mid] = b.get("started_at") or ""
        return sorted(started, key=lambda m: started[m], reverse=True)[:limit]

    def signature(mid: str, map_name: str) -> str:
        f = replayfile.data_file(replays_dir(store), mid)
        try:
            st = f.stat()
            rep = f"{st.st_size}:{int(st.st_mtime)}"
        except OSError:
            rep = "?"
        game = app.extensions["nexus"].get("game")
        meta = game.meta(map_name) if game is not None and map_name else None
        return f"{rep}:{(meta or {}).get('hash', '')}"

    def drills_for(mid: str, p) -> list[dict] | None:
        """This player's drills in a match (from the cache, or None: not worked out yet)."""
        brief = match_brief(store, mid, p.riot_id) or {}
        cached = dr.read_cached(data_dir, mid, signature(mid, brief.get("map") or ""))
        if cached is None:
            return None
        return cached.get(p.riot_id.lower(), [])

    def build(mid: str, p) -> None:
        """Works out the drills of every player of the match (kept by Riot ID: a teammate's page finds his)."""
        c = ctx_of(mid, p.region)
        if c is None:
            dr.write_cached(data_dir, mid, signature(mid, ""), {})
            return
        by = dr.drills_of(c)
        players = {f"{pl.name}#{pl.tag}".lower(): by.get(q, []) for q, pl in c.match.players.items()}
        dr.write_cached(data_dir, mid, signature(mid, c.match.map_name), players, dr.fights_of(c), c.match.map_name)

    def start_job(p, mids: list[str]) -> None:
        with jobs_lock:
            j = jobs.get(p.id)
            if j and j.get("running"):
                return
            j = jobs[p.id] = {"running": True, "done": 0, "total": len(mids)}

        def run():
            try:
                for mid in mids:
                    try:
                        build(mid, p)
                    except Exception:
                        log.exception("aim drills of %s", mid)
                        dr.write_cached(data_dir, mid, "error", {})
                    j["done"] += 1
            finally:
                j["running"] = False
        threading.Thread(target=run, name="nexus-drills", daemon=True).start()

    def card(s: dict, pid: int) -> dict:
        d = s["drill"]
        return {**{k: d[k] for k in ("id", "map", "where", "kwhere", "killer_name", "killer_agent", "weapon", "his",
                                     "first", "unseen", "open_to", "started", "round")},
                "count": s["count"], "ids": s["ids"], "best": s["best"], "beaten": s["beaten"], "played": s["played"],
                "url": url_for("aim_drill", pid=pid, drill_id=d["id"])}

    def collect(p, limit: int) -> tuple[list[dict], list[str], list[str]]:
        """-> (drills, matches still to work out, matches whose map isn't built from the game's files)"""
        out, todo, no_map = [], [], []
        game = app.extensions["nexus"].get("game")
        for mid in my_matches(p, limit):
            brief = match_brief(store, mid, p.riot_id) or {}
            if game is None or not game.meta(brief.get("map") or ""):
                no_map.append(brief.get("map") or "?")
                continue
            got = drills_for(mid, p)
            if got is None:
                todo.append(mid)
            else:
                out += got
        return out, todo, no_map

    @app.get("/profiles/<int:pid>/aim/maps")
    def aim_maps(pid: int):
        p, can_edit = view_profile(pid)
        boot = {"api": url_for("aim_drills_api", pid=pid), "keys": read_keys(data_dir, g.user.id),
                "actions": [[a, lbl] for a, (lbl, _d) in dr.ACTIONS.items()], "defaults": dr.default_keys(),
                "keys_api": url_for("aim_keys"), "pid": pid,
                # 4.52: the general drills
                "spots_api": url_for("aim_spots_api", pid=pid),
                "play": url_for("aim_play", pid=pid, mode="MODE", map_name="MAP", sid="SID"),
                "guns": list(dr.GUNS), "diffs": list(DIFFS), "peeks": list(PEEKS), "reps": DEFAULT_REPS,
                "foes": list(FOES), "util_modes": list(UTIL_MODES),
                "skills": [[k, v[0]] for k, v in dr.SKILLS.items()], "fight": list(dr.FIGHT_MODES),   # 5.19
                "suggest_api": url_for("aim_suggest_api", pid=pid), "match": request.args.get("match", "")[:80],
                "agents": {k: {s: v["name"] for s, v in kits.kit(k).items()} for k in sorted(kits.KITS)}}
        runs_all = dr.read_runs(stats_dir(pid))
        week = dr.weekly(runs_all)                                # 4.65: your week
        from ..stats import drillgoals as dg                      # 4.70: your drill goals
        goals = dg.sync(stats_dir(pid), runs_all)
        goal_ideas = dg.suggest(week, goals) if can_edit else []
        for x in goals:
            x["drill_url"] = drill_link(pid, x["drill"], x.get("map"))
        for d in week["better"] + week["worse"]:
            d["url"] = drill_link(pid, d["id"], d["map"])
        return render_template("aim_maps.html", p=p, active_pid=pid, can_edit=can_edit, boot=boot, week=week,
                               goals=goals, goal_ideas=goal_ideas, goal_fmt=dg.fmt,
                               match_teams=match_teams(p), prep=prep_maps(p),
                               range_roles=dr.RANGE_ROLES, range_secs=dr.RANGE_SECS, range_bots=dr.RANGE_BOTS,
                               sidearms=dr.SIDEARMS, daily=daily_board(p), role_drills=role_drills(p))

    def role_drills(p) -> dict | None:
        """5.55: the drills for the player's team role: the one set on Roles, else the one his games fit best."""
        role = None
        for t in store.teams_for_user(g.user.id):
            m = next((m for m in t.member_list if m.get("pid") == p.id), None)
            if m:
                role = next((r for r in m.get("roles") or [] if r in dr.ROLE_DRILLS), None)
                if role:
                    break
        src = "set on Roles"
        if role is None:
            from ..stats.teamroles import metrics, scores
            sc = scores(metrics(app.extensions["nexus"]["stats"].games(p.id).rows()))
            cand = [r for r in dr.ROLE_DRILLS if r in sc and r != "Operator"]
            if not cand:
                return None
            role = max(cand, key=lambda r: sc[r]["score"])
            src = "what your games fit best"
        return {"role": role, "src": src, "drills": [{"tab": a, "name": b, "why": c} for a, b, c in dr.ROLE_DRILLS[role]]}

    @app.get("/api/profiles/<int:pid>/aim/drills")
    def aim_drills_api(pid: int):
        p, _e = view_profile(pid)
        limit = MATCHES.get(request.args.get("from", "10"), 10)
        drills, todo, no_map = collect(p, limit)
        if todo:
            start_job(p, todo)
        runs = dr.read_runs(stats_dir(pid))
        spots = dr.group(drills, runs)
        maps = sorted({d["map"] for d in drills})
        j = jobs.get(p.id) or {}
        return jsonify(spots=[card(s, pid) for s in spots], deaths=len(drills), maps=maps,
                       pending=len(todo), working=bool(j.get("running")), no_map=sorted(set(no_map)))

    def find_drill(p, drill_id: str) -> dict | None:
        mid = drill_id.rsplit("-", 2)[0]
        if not mid or len(drill_id) > 80:
            return None
        got = drills_for(mid, p)
        if got is None:
            build(mid, p)
            got = drills_for(mid, p) or []
        return next((d for d in got if d["id"] == drill_id), None)

    @app.get("/profiles/<int:pid>/aim/drill/<drill_id>")
    def aim_drill(pid: int, drill_id: str):
        p, can_edit = view_profile(pid)
        d = find_drill(p, drill_id)
        if d is None:
            abort(404)
        setup = _read(stats_dir(pid) / "trainer.json", {}).get("setup", {})
        runs = dr.read_runs(stats_dir(pid)).get(drill_id, [])
        nxt = queue_of(drill_id)
        ext = app.extensions["nexus"]
        boot = {"map": d["map"], "api": "/api/maps3d/", "drill": d, "pid": pid, "replay": False, "mode": "death",
                "round_api": f"/api/replay/{d['mid']}/round/{d['round']}?pid={pid}",
                "runs_api": url_for("aim_drill_runs", pid=pid, drill_id=drill_id), "can_save": can_edit,
                "sens": setup.get("sens") or 0.4, "dpi": setup.get("dpi") or 800, "scale": setup.get("scale") or 1, "targets": setup.get("targets") or {}, "crosshair": setup.get("crosshair"),
                "keys": read_keys(data_dir, g.user.id), "actions": [[a, lbl] for a, (lbl, _d) in dr.ACTIONS.items()],
                "keys_api": url_for("aim_keys"), "defaults": dr.default_keys(), "gun": dr.gun(d["my_weapon"]), "his_gun": dr.gun(d["weapon"]),
                "guns": {n: dr.gun(n) for n in dr.GUNS}, "gun_stats": {n: dr.gun(n) for n in dr.GUNS}, "hp": dr.HP, "history": dr.summary(runs),
                "chart": dch.chart(runs, "death", goal_of(dg.read(stats_dir(pid)), drill_id)),
                "list": url_for("aim_maps", pid=pid), "queue": nxt, "next": item_url(pid, nxt), "step": step(nxt),
                "util_col": COLS,
                "watch": url_for("replay_view", pid=pid, match_id=d["mid"]) + f"?round={d['round']}",
                "agents": ext.get("agents_boot", dict)(), "my_agent": my_agent(pid),
                **ext.get("motion_boot", lambda: {"anims": None, "guns": {}})()}
        return render_template("drill_view.html", p=p, active_pid=pid, d=d, boot=boot)

    @app.post("/api/profiles/<int:pid>/aim/drill/<drill_id>/runs")
    def aim_drill_runs(pid: int, drill_id: str):
        p, can_edit = view_profile(pid)
        if not can_edit:
            abort(403)
        g_id = GENERAL_ID.match(drill_id)
        l_id = LINEUP_ID.match(drill_id)
        w_id = WALK_ID.match(drill_id)
        c_id = ms.DRILL_ID.match(drill_id)                  # 5.20: one of your own spots
        r_id = RANGE_ID.match(drill_id)                     # 5.26: the practice range
        if c_id and ms.get(stats_dir(pid), c_id.group(1)) is None:
            abort(404)
        if not g_id and not l_id and not w_id and not c_id and not r_id and find_drill(p, drill_id) is None:
            abort(404)
        body = request.get_json(silent=True) or {}
        if l_id and isinstance(body, dict):
            body["kind"] = "lineup"
        if w_id and isinstance(body, dict):
            body["kind"] = "walk"
        if c_id and isinstance(body, dict):
            body["kind"] = "custom"
        if r_id and isinstance(body, dict):
            body["kind"] = "range"
        run = dr.clean_run(body)
        if run is None:
            return jsonify(error="That's no run."), 400
        if g_id:
            run["kind"] = g_id.group(1)
        with _lock:
            data = dr.add_run(stats_dir(pid), drill_id, run)
        if r_id:                                              # 5.50: the session from above, challenges, the daily
            rep = dr.clean_replay(body.get("replay"))
            if rep is not None:
                det = run.get("detail") or {}
                dr.save_replay(stats_dir(pid), run["at"], rep, drill_id, int(det.get("kills", 0)), int(det.get("deaths", 0)))
            code = str(body.get("challenge") or "")
            if code and dr.challenge_id(code.upper()) == drill_id:
                challenge_score(code, p, run)
            if drill_id == dr.DAILY_ID:
                try:
                    daily_beaten(p, run)
                except Exception:                              # noqa: BLE001 (a push never stops a save)
                    pass
        return jsonify(ok=True, history=dr.summary(data.get(drill_id, []), run["kind"]),
                       chart=dch.chart(data.get(drill_id, []), run["kind"], goal_of(dg.read(stats_dir(pid)), drill_id)))

    # ---------------------------------------------------------------- 4.67: drills in a row (the warm-up)
    def queue_of(current: str) -> list[str]:
        """?queue=: the drills still to come (death drill ids, or general ones as g-<mode>-<spot>@<map>)."""
        out = []
        for x in (request.args.get("queue") or "").split(",")[:40]:
            x = x.strip()
            if x and x != current and (QUEUE_G.match(x) or QUEUE_X.match(x) or re.fullmatch(r"[A-Za-z0-9_-]{1,80}", x)) and x not in out:
                out.append(x)
        return out

    def step(rest: list[str]) -> str:
        """"2/5" in a warm-up (?wt= the number of drills in it)."""
        try:
            total = int(request.args.get("wt") or 0)
        except ValueError:
            return ""
        return f"{total - len(rest)}/{total}" if 0 < total <= 40 and len(rest) < total else ""

    def item_url(pid: int, items: list[str], total: int | None = None) -> str:
        """The page of the first drill in items, with the rest as its queue."""
        if not items:
            return ""
        total = total or request.args.get("wt", type=int)
        q = {"queue": ",".join(items[1:])} if items[1:] else {}
        if total:
            q["wt"] = total
        x = QUEUE_X.match(items[0])
        if x:                                                     # 4.94: walk the map / the map's lineups
            if x.group(1) == "walk":
                return url_for("aim_walk", pid=pid, map_name=x.group(2), **q)
            return url_for("aim_lineup_play", pid=pid, map_name=x.group(2), reps=5, **q)
        m = QUEUE_G.match(items[0])
        if m:
            mode, sid, name = m.groups()
            return url_for("aim_play", pid=pid, mode=mode, map_name=name, sid=sid, reps=dr.WARM_REPS[mode], **q)
        return url_for("aim_drill", pid=pid, drill_id=items[0], **q)

    def drill_link(pid: int, did: str, map_name: str | None) -> str:
        """The page of a drill by its id (a general drill needs its map)."""
        gm = GENERAL_ID.match(did)
        if gm:
            return url_for("aim_play", pid=pid, mode=gm.group(1), map_name=map_name, sid=did.rsplit("-", 1)[1]) if map_name else ""
        cm = ms.DRILL_ID.match(did)                         # 5.20: one of your own spots
        if cm:
            return url_for("aim_custom", pid=pid, sid=cm.group(1))
        return url_for("aim_drill", pid=pid, drill_id=did)

    @app.post("/profiles/<int:pid>/aim/goals")
    def aim_goals(pid: int):
        """4.70: add a drill goal (from a suggestion, the target and day changeable) or remove one."""
        from ..stats import drillgoals as dg
        p, can_edit = view_profile(pid)
        if not can_edit:
            abort(403)
        f = request.form
        if f.get("remove"):
            dg.remove(stats_dir(pid), f["remove"])
            flash("Goal removed.", "ok")
        else:
            try:
                g_ = dg.add(stats_dir(pid), f.get("drill", ""), f.get("kind", ""), f.get("target"), f.get("by"),
                            f.get("map", ""), f.get("where", ""), f.get("source", "you"))
                flash(f"New goal: {dg.text({**g_, 'label': f.get('label') or ''})}.", "ok")
            except ValueError as e:
                flash(f"Not saved: {e}.", "error")
        return redirect(url_for("aim_maps", pid=pid) + "#am-goals")

    @app.get("/profiles/<int:pid>/aim/warmup")
    def aim_warmup(pid: int):
        """4.67: the daily warm-up: what slipped this week, what your newest match points to, a tracking drill."""
        p, _e = view_profile(pid)
        if request.args.get("map"):                               # 4.68: a warm-up for a match on one map
            return match_warmup(p, request.args["map"], request.args.get("tid", type=int))
        runs = dr.read_runs(stats_dir(pid))
        week = dr.weekly(runs)
        mid, name, items, sp = newest_suggest(p)
        by = map_matches()
        if sp is None and by:                                    # no suggestions: your most played map
            name = max(by, key=lambda m: len(by[m]))
            sp, _pending = map_spots(p, name, by[name], False)
        track = None
        if sp and sp.get("angles"):                              # the angle you tracked least
            a = min(sp["angles"], key=lambda a: (len(runs.get(f"g-track-{a['id']}", [])), -a.get("count", 0)))
            track = (a["id"], name)
        fallback = []
        if sp:
            fallback = [dr.token("hold", a["id"], name) for a in sp.get("angles", [])[:3]]
            fallback += [dr.token("retake", r["id"], name) for r in sp.get("retakes", [])[:1]]
        q = dr.warmup(week, items, name or "", track, fallback)
        if not q:
            flash("Nothing to warm up with yet: Nexus needs your replays to make drills on the maps (Replays).", "error")
            return redirect(url_for("aim_maps", pid=pid))
        return redirect(item_url(pid, q, len(q)))

    def match_teams(p) -> list[dict]:
        """4.68: the player's teams with this Premier week's map (and the scouted team picked on their comps
        page): [{tid, team, map, vs}] for the match warm-up."""
        from flask import session
        from .stats_views import week_map_of
        by = map_matches()
        pj = app.extensions["nexus"].get("premier")
        out = []
        for t in store.all_teams():
            if not any(m.get("pid") == p.id for m in t.member_list):
                continue
            m = week_map_of(app, t)
            name = next((x for x in by if m and x.lower() == m.lower()), None)
            if not name:
                continue
            vs = (session.get("compvs") or {}).get(str(t.id))
            vt = ((pj.scout_index(t.id).get("teams") or {}).get(vs) if pj and vs else None) or None
            out.append({"tid": t.id, "team": t.name, "map": name, "vs": vt.get("name") if vt else None})
        return out

    def match_warmup(p, map_name: str, tid: int | None):
        from flask import session
        by = map_matches()
        name = next((x for x in by if x.lower() == map_name.lower()), None)
        if name is None:
            flash(f"No drills on {map_name} yet: Nexus needs your replays on it (Replays).", "error")
            return redirect(url_for("aim_maps", pid=p.id))
        sp, _pending = map_spots(p, name, by[name], False)
        their = weak = None
        pj = app.extensions["nexus"].get("premier")
        t = store.team(tid) if tid else None
        if pj and t and any(m.get("pid") == p.id for m in t.member_list):
            vs = (session.get("compvs") or {}).get(str(t.id))
            if vs:
                their, weak = dr.opponent_sites(pj.scouted(t.id, vs), name)
        q = dr.match_warmup(sp, name, their, weak)
        if not q:
            flash(f"No drills on {name} yet: Nexus needs more of your replays on it.", "error")
            return redirect(url_for("aim_maps", pid=p.id))
        return redirect(item_url(p.id, q, len(q)))

    def newest_suggest(p) -> tuple[str, str, list, dict | None]:
        """The newest match whose drills are worked out: (match, map, suggestions, spots of the map)."""
        by = map_matches()
        for mid in my_matches(p, 8):
            brief = match_brief(store, mid, p.riot_id) or {}
            name = brief.get("map") or ""
            fights = dr.read_fights(data_dir, mid, signature(mid, name)) if name else None
            if fights is None or name not in by:
                continue
            sp, _pending = map_spots(p, name, by[name], False)
            return mid, name, dr.suggest(p.riot_id, fights, sp), sp
        return "", "", [], None

    # ---------------------------------------------------------------- 4.52: general drills on the map's real spots
    def map_matches() -> dict[str, list[str]]:
        game = app.extensions["nexus"].get("game")
        if game is None:
            return {}
        try:
            by = m3.replays_by_map(replays_dir(store), game.map_of)
        except Exception:
            return {}
        return {m: ids for m, ids in by.items() if game.meta(m)}

    def map_spots(p, name: str, mids: list[str], build_missing: bool) -> tuple[dict, int]:
        fights, todo = [], []
        for mid in sorted(mids)[-SPOT_MATCHES:]:
            got = dr.read_fights(data_dir, mid, signature(mid, name))
            if got is None:
                todo.append(mid)
            else:
                fights += got
        if todo and build_missing:
            start_job(p, todo)
        return dict(dr.spots(name, fights), fights=len(fights)), len(todo)

    @app.get("/api/profiles/<int:pid>/aim/spots")
    def aim_spots_api(pid: int):
        p, _e = view_profile(pid)
        by = map_matches()
        maps = sorted(by, key=lambda m: (-len(by[m]), m))
        name = request.args.get("map") or (maps[0] if maps else "")
        if name not in by:
            return jsonify(maps=[{"name": m, "matches": len(by[m])} for m in maps], map="", angles=[], sites=[],
                           retakes=[], fights=0, pending=0, working=False)
        sp, pending = map_spots(p, name, by[name], True)
        runs = dr.read_runs(stats_dir(pid))
        goals = dg.read(stats_dir(pid))
        for lst in ("angles", "sites", "retakes"):
            for a in sp[lst]:
                sm = {k: dr.summary(runs.get(f"g-{k}-{a['id']}", []), k) for k in MODES if LISTS[k] == lst}
                a["best"] = {k: v["best"] for k, v in sm.items()}
                a["trend"] = {k: v["medians"][-12:] for k, v in sm.items() if v["medians"]}     # 4.59
                # 4.73: the sessions as a chart, with the goal on that drill
                a["chart"] = {k: c for k in sm if (c := dch.chart(runs.get(f"g-{k}-{a['id']}", []), k,
                                                                 goal_of(goals, f"g-{k}-{a['id']}")))}
        j = jobs.get(p.id) or {}
        return jsonify(maps=[{"name": m, "matches": len(by[m])} for m in maps], map=name, pending=pending,
                       working=bool(j.get("running")), **sp)

    @app.get("/api/profiles/<int:pid>/aim/suggest")
    def aim_suggest_api(pid: int):
        """4.59: the drills a match points to (?match=, else the newest one whose drills are worked out)."""
        p, _e = view_profile(pid)
        want = (request.args.get("match") or "").lower()
        mids = [want] if want else my_matches(p, 8)
        for mid in mids:
            brief = match_brief(store, mid, p.riot_id) or {}
            name = brief.get("map") or ""
            fights = dr.read_fights(data_dir, mid, signature(mid, name)) if name else None
            if fights is None:
                if want and name:
                    start_job(p, [mid])
                    return jsonify(match=mid, map=name, pending=True, items=[])
                continue
            by = map_matches()
            if name not in by:
                continue
            sp, _pending = map_spots(p, name, by[name], False)
            items = dr.suggest(p.riot_id, fights, sp)
            return jsonify(match=mid, map=name, pending=False, started=brief.get("started_at") or "",
                           score=brief.get("score") or "", items=items)
        return jsonify(match="", map="", pending=False, items=[])

    @app.get("/profiles/<int:pid>/aim/play/<mode>/<map_name>/<sid>")
    def aim_play(pid: int, mode: str, map_name: str, sid: str):
        p, can_edit = view_profile(pid)
        if mode not in MODES or not sid.isalnum() or len(sid) > 20:
            abort(404)
        by = map_matches()
        name = next((m for m in by if m.lower() == map_name.lower()), None)
        if name is None:
            abort(404)
        sp, _pending = map_spots(p, name, by[name], False)
        spot = next((a for a in sp[LISTS[mode]] if a["id"] == sid), None)
        if spot is None:
            abort(404)
        a = request.args
        styles = [x for x in (a.get("styles") or "wide,jiggle,crouch").split(",") if x in PEEKS] or ["wide"]
        diff = a.get("diff") if a.get("diff") in DIFFS else "medium"
        # 5.19: they shoot back at this skill (none: the classic drill, they get you after their reaction time)
        skill = a.get("skill") if mode in dr.FIGHT_MODES and a.get("skill") in dr.SKILLS else ""
        gun_name = a.get("gun") if a.get("gun") in dr.GUNS else "Vandal"
        try:
            reps = max(1, min(40, int(a.get("reps") or DEFAULT_REPS[mode])))
        except ValueError:
            reps = DEFAULT_REPS[mode]
        try:
            foes = int(a.get("foes") or 2)
        except ValueError:
            foes = 2
        foes = foes if foes in FOES else 2
        util = mode in UTIL_MODES and a.get("util", "1") != "0"     # 4.56: their utility from your replays
        agent = a.get("agent") if mode in UTIL_MODES and a.get("agent") in kits.KITS else ""   # 4.58: your abilities
        did = f"g-{mode}-{sid}"
        setup = _read(stats_dir(pid) / "trainer.json", {}).get("setup", {})
        runs = dr.read_runs(stats_dir(pid)).get(did, [])
        ext = app.extensions["nexus"]
        def frm(a: str, b: str) -> str:
            return a if a == b else f"{a} from {b}"
        title = {"hold": f"Hold: {frm(spot['az'], spot['dz'])}", "attack": f"Take: {frm(spot['dz'], spot['az'])}",
                 "track": f"Tracking at {spot['az']}", "clear": f"Clear: {frm(spot['dz'], spot['az'])}",
                 "entry": f"Entry: {frm(spot['dz'], spot['az'])}", "retake": f"Retake {spot['dz']}",
                 "postplant": f"Post-plant {spot['dz']}", "place": f"Crosshair placement: {frm(spot['dz'], spot['az'])}"}[mode]
        boot = {"map": name, "api": "/api/maps3d/", "pid": pid, "mode": mode, "spot": spot, "title": title,
                "drill": {"id": did, "map": name, "mode": mode, "where": spot["dz"]},
                "opts": {"styles": styles, "diff": diff, "reps": reps, "react": dr.SKILLS[skill][1] if skill else DIFFS[diff],
                         "skill": skill, "skill_name": dr.SKILLS[skill][0] if skill else "", "foes": foes, "util": util,
                         "agent": agent, "kit": kits.kit(agent) if agent else None,
                         "spike": dr.SPIKE_S, "defuse": dr.DEFUSE_S},
                "runs_api": url_for("aim_drill_runs", pid=pid, drill_id=did), "can_save": can_edit,
                "sens": setup.get("sens") or 0.4, "dpi": setup.get("dpi") or 800, "scale": setup.get("scale") or 1, "targets": setup.get("targets") or {}, "crosshair": setup.get("crosshair"),
                "keys": read_keys(data_dir, g.user.id), "actions": [[k, lbl] for k, (lbl, _d) in dr.ACTIONS.items()],
                "keys_api": url_for("aim_keys"), "defaults": dr.default_keys(), "gun": dr.gun(gun_name),
                "guns": {n: dr.gun(n) for n in dr.GUNS}, "gun_stats": {n: dr.gun(n) for n in dr.GUNS}, "hp": dr.HP, "history": dr.summary(runs, mode),
                "chart": dch.chart(runs, mode, goal_of(dg.read(stats_dir(pid)), did)),
                "list": url_for("aim_maps", pid=pid) + f"#{mode}", "util_col": COLS,
                "queue": queue_of(dr.token(mode, sid, name)), "next": item_url(pid, queue_of(dr.token(mode, sid, name))),
                "step": step(queue_of(dr.token(mode, sid, name))),
                "agents": ext.get("agents_boot", dict)(), "my_agent": my_agent(pid),
                **ext.get("motion_boot", lambda: {"anims": None, "guns": {}})()}
        return render_template("drill_view.html", p=p, active_pid=pid, d={"map": name, "where": title}, boot=boot)

    # ---- 4.81: lineups (stats/lineups.py)
    def lineup_maps() -> dict[str, list[str]]:
        return map_matches()

    def lineup3d(pid: int, map_name: str) -> dict:
        """4.83, for the match screen: the 3D map name for a map (None: no 3D view of it yet) and the player's lineups
        there ({agent, ability key, id})."""
        try:
            name = next((m for m in lineup_maps() if m.lower() == (map_name or "").lower()), None)
        except Exception:
            name = None
        have = [{"id": x["id"], "agent": x["agent"], "ability": x["ability"]} for x in lu.read(stats_dir(pid)) if x["map"] == name] if name else []
        return {"map": name, "have": have}
    app.extensions["nexus"]["lineup3d"] = lineup3d

    def start_of(p, name: str, mids: list[str]) -> list | None:
        """Where recording starts on a map: the start of an attackers' route onto a site, else a held angle."""
        sp, _pending = map_spots(p, name, mids, False)
        for s in sp.get("sites") or []:
            r = s.get("route") or []
            if r:
                return [r[0][0], r[0][1], r[0][2], 0.0]
        for a in sp.get("angles") or []:
            if a.get("hold"):
                return [*a["hold"], a.get("hold_yaw", 0.0)]
        return None

    def strat_ideas(p, have: list[dict]) -> list[dict]:
        """The abilities your teams' strat books draw that you have no lineup for."""
        from ..maps import MapRegistry
        reg = MapRegistry(data_dir / "cache")
        strats, near_of = [], {}
        for t in store.all_teams():
            if not any(m.get("pid") == p.id for m in t.member_list):
                continue
            for row in store.strats(t.id):
                full = store.strat(row["id"]) or {}
                strats.append({"name": row["name"], "map": row["map"], "data": full.get("data") or {}})

        def near(map_name):
            if map_name not in near_of:
                try:
                    mi = reg.get(name=map_name)
                except Exception:
                    mi = None
                pts = [(c.label, *mi.to_uv(c.x, c.y)) for c in mi.callouts] if mi else []
                near_of[map_name] = pts
            pts = near_of[map_name]
            return lambda x, y: (min(pts, key=lambda c: (c[1] - x / 1000) ** 2 + (c[2] - y / 1000) ** 2)[0] if pts else "")
        out = []
        for s in strats:
            out += lu.from_strats([s], have, near(s["map"]))
        return out[:30]

    @app.get("/profiles/<int:pid>/aim/lineups")
    def aim_lineups(pid: int):
        p, can_edit = view_profile(pid)
        xs = lu.read(stats_dir(pid))
        by_map: dict[str, list] = {}
        for x in xs:
            by_map.setdefault(x["map"], []).append(x)
        runs = dr.read_runs(stats_dir(pid))
        best = {m: dr.summary(runs.get(lu.drill_id(m), []), "lineup").get("best") for m in by_map}
        maps = sorted(lineup_maps())
        return render_template("aim_lineups.html", p=p, active_pid=pid, can_edit=can_edit, by_map=by_map, best=best,
                               maps=maps, agents=sorted(kits.KITS) or [], ideas=strat_ideas(p, xs) if can_edit else [],
                               keys=lu.KEYS)

    @app.get("/profiles/<int:pid>/aim/lineups/record")
    def aim_lineup_record(pid: int):
        """The record form (a map picked in a list) -> the map's page in record mode."""
        a = request.args
        return redirect(url_for("aim_lineup_play", pid=pid, map_name=a.get("map") or "x", record=1, agent=a.get("agent", ""),
                                ability=a.get("ability", ""), name=a.get("name", "")))

    @app.get("/profiles/<int:pid>/aim/lineups/<map_name>")
    def aim_lineup_play(pid: int, map_name: str):
        p, can_edit = view_profile(pid)
        by = lineup_maps()
        name = next((m for m in by if m.lower() == map_name.lower()), None)
        if name is None:
            abort(404)
        a = request.args
        record = None
        if a.get("record") == "1":
            if not can_edit:
                abort(403)
            record = {"name": (a.get("name") or "").strip()[:60] or "Lineup", "agent": (a.get("agent") or "")[:30],
                      "ability": a.get("ability") if a.get("ability") in lu.KEYS else ""}
        xs = [x for x in lu.read(stats_dir(pid)) if x["map"] == name]
        ids = [i for i in (a.get("ids") or "").split(",") if i]
        if ids:
            xs = [x for x in xs if x["id"] in ids]
        if not record and not xs:
            abort(404)
        start = start_of(p, name, by[name])
        if start is None and (record or not xs):
            abort(404)
        did = lu.drill_id(name)
        setup = _read(stats_dir(pid) / "trainer.json", {}).get("setup", {})
        runs = dr.read_runs(stats_dir(pid)).get(did, [])
        ext = app.extensions["nexus"]
        try:
            reps = max(1, min(40, int(a.get("reps") or max(5, len(xs)))))
        except ValueError:
            reps = max(5, len(xs))
        title = f"Record a lineup: {record['name']}" if record else f"Lineups on {name}"
        boot = {"map": name, "api": "/api/maps3d/", "pid": pid, "mode": "lineup", "spot": None, "title": title,
                "drill": {"id": did, "map": name, "mode": "lineup", "where": "Lineups"},
                "opts": {"reps": 99 if record else reps, "react": 0.3, "foes": 0},
                "lineups": xs, "record": record, "start": start or [*xs[0]["stand"], xs[0]["yaw"]],
                "lineups_api": url_for("aim_lineup_save", pid=pid),
                "runs_api": url_for("aim_drill_runs", pid=pid, drill_id=did), "can_save": can_edit and not record,
                "sens": setup.get("sens") or 0.4, "dpi": setup.get("dpi") or 800, "scale": setup.get("scale") or 1, "targets": setup.get("targets") or {}, "crosshair": setup.get("crosshair"),
                "keys": read_keys(data_dir, g.user.id), "actions": [[k, lbl] for k, (lbl, _d) in dr.ACTIONS.items()],
                "keys_api": url_for("aim_keys"), "defaults": dr.default_keys(), "gun": dr.gun("Classic"),
                "guns": {n: dr.gun(n) for n in dr.GUNS}, "gun_stats": {n: dr.gun(n) for n in dr.GUNS}, "hp": dr.HP, "history": dr.summary(runs, "lineup"),
                "chart": dch.chart(runs, "lineup", goal_of(dg.read(stats_dir(pid)), did)),
                "list": url_for("aim_lineups", pid=pid), "util_col": COLS,
                "queue": queue_of(f"lineup@{name}"), "next": item_url(pid, queue_of(f"lineup@{name}")),   # 4.94: in map prep
                "step": step(queue_of(f"lineup@{name}")),
                "agents": ext.get("agents_boot", dict)(), "my_agent": my_agent(pid),
                **ext.get("motion_boot", lambda: {"anims": None, "guns": {}})()}
        return render_template("drill_view.html", p=p, active_pid=pid, d={"map": name, "where": title}, boot=boot)

    # ---- 4.94: map prep on the real map: walk the map's callouts, then its spots and your lineups there
    def real_map(name: str) -> str | None:
        """The map's own name if Nexus knows it (the game's files, replays, valorant-api.com), else None."""
        if not re.fullmatch(r"[A-Za-z' ]{2,24}", name or ""):
            return None
        hit = next((m for m in map_matches() if m.lower() == name.lower()), None)
        if hit:
            return hit
        try:
            from ..maps import MapRegistry
            mi = MapRegistry(data_dir / "cache").get(name=name)
            return mi.name if mi is not None and mi.callouts else None
        except Exception:
            return None

    @app.get("/profiles/<int:pid>/aim/walk/<map_name>")
    def aim_walk(pid: int, map_name: str):
        p, can_edit = view_profile(pid)
        name = real_map(map_name)
        if name is None:
            abort(404)
        did = dr.walk_id(name)
        setup = _read(stats_dir(pid) / "trainer.json", {}).get("setup", {})
        runs = dr.read_runs(stats_dir(pid)).get(did, [])
        ext = app.extensions["nexus"]
        try:
            reps = max(3, min(20, int(request.args.get("reps") or WALK_REPS)))
        except ValueError:
            reps = WALK_REPS
        title = "Walk the map"
        me = f"walk@{name}"
        boot = {"map": name, "api": "/api/maps3d/", "pid": pid, "mode": "walk", "spot": None, "title": title,
                "drill": {"id": did, "map": name, "mode": "walk", "where": "Callouts"},
                "opts": {"reps": reps, "react": 0.3, "foes": 0}, "start": None,
                "runs_api": url_for("aim_drill_runs", pid=pid, drill_id=did), "can_save": can_edit,
                "sens": setup.get("sens") or 0.4, "dpi": setup.get("dpi") or 800, "scale": setup.get("scale") or 1, "targets": setup.get("targets") or {}, "crosshair": setup.get("crosshair"),
                "keys": read_keys(data_dir, g.user.id), "actions": [[k, lbl] for k, (lbl, _d) in dr.ACTIONS.items()],
                "keys_api": url_for("aim_keys"), "defaults": dr.default_keys(), "gun": dr.gun("Classic"),
                "guns": {n: dr.gun(n) for n in dr.GUNS}, "gun_stats": {n: dr.gun(n) for n in dr.GUNS}, "hp": dr.HP, "history": dr.summary(runs, "walk"),
                "chart": dch.chart(runs, "walk", goal_of(dg.read(stats_dir(pid)), did)),
                "list": url_for("aim_maps", pid=pid) + "#am-prep", "util_col": COLS,
                "queue": queue_of(me), "next": item_url(pid, queue_of(me)), "step": step(queue_of(me)),
                "agents": ext.get("agents_boot", dict)(), "my_agent": my_agent(pid),
                **ext.get("motion_boot", lambda: {"anims": None, "guns": {}})()}
        return render_template("drill_view.html", p=p, active_pid=pid, d={"map": name, "where": title}, boot=boot)

    # ---- 5.26: the practice range: walk a map, enemies keep coming
    @app.get("/profiles/<int:pid>/aim/range/<map_name>")
    def aim_range(pid: int, map_name: str):
        p, can_edit = view_profile(pid)
        name = real_map(map_name)
        if name is None:
            abort(404)
        return range_page(p, can_edit, name, dr.range_opts(request.args), dr.range_id(name), "Practice range")

    @app.get("/profiles/<int:pid>/aim/daily")
    def aim_daily(pid: int):
        """5.47: today's range challenge: the day's map, the same settings and random numbers for everyone; 5.50: the
        gun of the day, and ?watch=<pid>-<replay> shows a teammate's run from above before you start."""
        p, can_edit = view_profile(pid)
        dy = dr.daily(map_matches(), datetime.date.today())
        if dy is None:
            flash("No map with a 3D view yet: the daily challenge needs replay files of a map first.", "error")
            return redirect(url_for("aim_maps", pid=pid) + "#am-range")
        extra = {}
        w = re.fullmatch(r"(\d{1,9})-(\d{1,12})", request.args.get("watch") or "")
        if w and int(w.group(1)) in team_pids():
            q = store.profile(int(w.group(1)))
            if q is not None and dr.read_replay(stats_dir(q.id), w.group(2)):
                extra["watch_run"] = {"name": q.name, "url": url_for("aim_range_replay", pid=q.id, rid=w.group(2))}
        return range_page(p, can_edit, dy["map"], {**dr.DAILY, "gun": dy["gun"]}, dy["id"], "Today's range challenge",
                          seed=dy["seed"], extra=extra)

    def team_pids() -> set[int]:
        """Your players and every player of your teams."""
        pids = {x.id for x in store.profiles(g.user.id)}
        for t in store.teams_for_user(g.user.id):
            pids |= {m.get("pid") for m in t.member_list if m.get("pid") and m.get("kind") != "removed"}
        return pids

    def day_start(day: datetime.date) -> float:
        return datetime.datetime.combine(day, datetime.time()).timestamp()

    def daily_rows(pids, day: datetime.date, me: int | None = None) -> list[dict]:
        """The best session of each player on a day's challenge (with its replay, when kept), best first."""
        a, b = day_start(day), day_start(day + datetime.timedelta(days=1))
        rows = []
        for q in pids:
            pr = store.profile(q)
            if pr is None:
                continue
            runs = [r for r in dr.read_runs(stats_dir(q)).get(dr.DAILY_ID, []) if a <= r.get("at", 0) < b]
            sc = dr.daily_score(runs)
            if sc:
                rid = str(sc["at"]) if dr.read_replay(stats_dir(q), str(sc["at"])) else None
                rows.append({**sc, "name": pr.name, "pid": q, "you": q == me, "replay": rid})
        rows.sort(key=lambda x: (-x["kills"], x["deaths"], x["ttk"] or 99))
        return rows

    def daily_board(p) -> dict | None:
        """5.47: today's challenge and the best session of each of your players and your teams' players today;
        5.50: your streak, the winners of the last days, and a link to watch each run from above."""
        today = datetime.date.today()
        dy = dr.daily(map_matches(), today)
        if dy is None:
            return None
        pids = team_pids()
        rows = daily_rows(pids, today, p.id)
        for r in rows:
            if r["replay"]:
                r["watch"] = url_for("aim_daily", pid=p.id, watch=f"{r['pid']}-{r['replay']}")
        past = []
        for i in range(1, 8):
            d = today - datetime.timedelta(days=i)
            top = daily_rows(pids, d, p.id)
            if top:
                past.append({"day": d, "map": (dr.daily(map_matches(), d) or {}).get("map", ""), "winner": top[0], "players": len(top)})
        streak = dr.daily_streak(dr.read_runs(stats_dir(p.id)).get(dr.DAILY_ID, []), today)
        return {**dy, "rows": rows, "url": url_for("aim_daily", pid=p.id), "past": past, "streak": streak}

    def range_page(p, can_edit: bool, name: str, o: dict, did: str, title: str, seed: int | None = None,
                   extra: dict | None = None):
        pid = p.id
        runs = dr.read_runs(stats_dir(pid)).get(did, [])
        sk = o["skill"]
        seed = seed or (secrets.randbelow(2 ** 31 - 2) + 1)    # 5.50: every session can be sent as a challenge
        opts = {"reps": 1, "bots": o["bots"], "roles": o["roles"], "secs": o["secs"], "foes": o["bots"], "skill": sk,
                "skill_name": dr.SKILLS[sk][0] if sk else "", "react": dr.SKILLS[sk][1] if sk else 0.3, "diff": "medium",
                "strict": o.get("strict", False), "seed": seed}
        mine = [r for r in dr.list_replays(stats_dir(pid), name)][:6] if can_edit else []
        boot = drill_boot(pid, name, "range", did, title, opts, o["gun"], can_edit, runs,
                          {"sidearm": dr.gun(o["side"]), "start": None, "list": url_for("aim_maps", pid=pid) + "#am-range",
                           "history": dr.summary(runs, "range"),
                           "chart": dch.chart(runs, "range", goal_of(dg.read(stats_dir(pid)), did)),
                           # 5.50: earlier sessions to watch again, where you die on this map, challenge a friend
                           "replays": [{**r, "url": url_for("aim_range_replay", pid=pid, rid=r["id"])} for r in mine],
                           "deaths_all": dr.range_marks(stats_dir(pid), name) if can_edit else [],
                           "challenge_api": url_for("aim_challenge_new", pid=pid) if can_edit else "",
                           "range_opts": {"bots": o["bots"], "roles": o["roles"], "secs": o["secs"], "skill": sk,
                                          "gun": o["gun"], "side": o["side"], "strict": bool(o.get("strict"))},
                           **(extra or {})})
        return render_template("drill_view.html", p=p, active_pid=pid, d={"map": name, "where": title}, boot=boot)

    @app.get("/api/profiles/<int:pid>/aim/range-replays/<rid>")
    def aim_range_replay(pid: int, rid: str):
        """5.50: a kept range session from above (yours, or a teammate's)."""
        if pid not in team_pids():
            view_profile(pid)
        rep = dr.read_replay(stats_dir(pid), rid)
        if rep is None:
            abort(404)
        return jsonify(rep)

    # ---------------------------------------------------------------- 5.50: challenge a friend
    def challenge(code: str) -> dict | None:
        code = (code or "").strip().upper()
        if not re.fullmatch(r"[A-Z2-9]{6}", code):
            return None
        try:
            c = json.loads(store.get(f"rchal:{code}") or "null")
        except ValueError:
            return None
        return {**c, "code": code} if isinstance(c, dict) else None

    @app.post("/api/profiles/<int:pid>/aim/challenge")
    def aim_challenge_new(pid: int):
        """A code for the session you just played: the same map, settings and enemies (seed) for whoever enters it."""
        p, can_edit = view_profile(pid)
        if not can_edit:
            abort(403)
        b = request.get_json(silent=True) or {}
        name = real_map(str(b.get("map") or ""))
        seed = b.get("seed")
        if name is None or not isinstance(seed, int) or not 0 < seed < 2 ** 31:
            return jsonify(error="That's no range session."), 400
        raw = b.get("opts") if isinstance(b.get("opts"), dict) else {}
        o = dr.range_opts({k: ("1" if v is True else "" if v is False else ",".join(map(str, v)) if isinstance(v, list) else str(v))
                           for k, v in raw.items() if k in ("bots", "roles", "secs", "skill", "gun", "side", "strict")})
        for _i in range(20):
            code = "".join(secrets.choice(dr.CHALLENGE_ALPHABET) for _ in range(6))
            if not store.get(f"rchal:{code}"):
                break
        store.set(f"rchal:{code}", json.dumps({"map": name, "seed": seed, "opts": {k: o[k] for k in ("bots", "roles", "secs", "skill", "gun", "side", "strict")},
                                               "by": p.name, "by_pid": p.id, "at": int(time.time()), "scores": []}))
        return jsonify(code=code, url=url_for("aim_challenge", pid=pid, code=code, _external=True))

    @app.get("/profiles/<int:pid>/aim/challenge")
    def aim_challenge_enter(pid: int):
        view_profile(pid)
        c = challenge(request.args.get("code") or "")
        if c is None:
            flash("No challenge with that code.", "error")
            return redirect(url_for("aim_maps", pid=pid) + "#am-range")
        return redirect(url_for("aim_challenge", pid=pid, code=c["code"]))

    @app.get("/profiles/<int:pid>/aim/challenge/<code>")
    def aim_challenge(pid: int, code: str):
        p, can_edit = view_profile(pid)
        c = challenge(code)
        if c is None or real_map(c["map"]) is None:
            abort(404)
        o = {**dr.DAILY, **c["opts"]}
        return range_page(p, can_edit, c["map"], o, dr.challenge_id(c["code"]), f"Challenge {c['code']}", seed=c["seed"],
                          extra={"challenge": {"code": c["code"], "by": c["by"], "scores": c.get("scores", [])}})

    def challenge_score(code: str, p, run: dict) -> None:
        """Keeps a player's best session of a challenge (most kills, then fewest deaths)."""
        c = challenge(code)
        if c is None:
            return
        sc = dr.daily_score([run])
        if not sc:
            return
        scores = [x for x in c.get("scores", []) if x.get("pid") != p.id]
        old = next((x for x in c.get("scores", []) if x.get("pid") == p.id), None)
        new = {"pid": p.id, "name": p.name, "kills": sc["kills"], "deaths": sc["deaths"], "ttk": sc["ttk"], "at": sc["at"]}
        if old and (old["kills"], -old["deaths"]) >= (new["kills"], -new["deaths"]):
            new = old
        scores.append(new)
        scores.sort(key=lambda x: (-x["kills"], x["deaths"], x["ttk"] or 99))
        store.set(f"rchal:{c['code']}", json.dumps({k: v for k, v in c.items() if k != "code"} | {"scores": scores[:50]}))

    def daily_beaten(p, run: dict) -> int:
        """5.50: a push to each teammate whose best today this session just beat (once a day per teammate)."""
        from . import push
        sc = dr.daily_score([run])
        if not sc:
            return 0
        today = datetime.date.today()
        sent = 0
        for t in store.teams_for_user(g.user.id):
            for m in t.member_list:
                uid, q = m.get("user_id"), m.get("pid")
                if not uid or uid == g.user.id or not q or q == p.id or m.get("kind") == "removed":
                    continue
                theirs = daily_rows([q], today)
                if not theirs:
                    continue
                a = theirs[0]
                if (sc["kills"], -sc["deaths"]) <= (a["kills"], -a["deaths"]):
                    continue
                key = f"dailybeat:{today.isoformat()}:{uid}"
                if store.get(key):
                    continue
                store.set(key, "1")
                push.send(store, uid, f"{p.name} beat your score today",
                          f"Today's range challenge: {sc['kills']} kills against your {a['kills']}.",
                          url=f"/profiles/{q}/aim/daily", tag="daily-challenge", kind="challenge")
                sent += 1
        return sent

    # ---------------------------------------------------------------- 5.50: the day's winner on Discord
    def daily_tick(now: datetime.datetime | None = None) -> list[int]:
        """From 21:30: the day's best of each team in the challenge, posted once to the team's Discord."""
        from ..discord import DiscordError, channel, post
        now = now or datetime.datetime.now()
        if (now.hour, now.minute) < (21, 30):
            return []
        today = now.date()
        dy = dr.daily(map_matches(), today)
        if dy is None:
            return []
        done = []
        for t in store.all_teams():
            url = channel(t.discord_info, "focus")
            key = f"dailypost:{t.id}:{today.isoformat()}"
            if not url or store.get(key):
                continue
            pids = {m.get("pid") for m in t.member_list if m.get("pid") and m.get("kind") != "removed"}
            rows = daily_rows(pids, today)
            if not rows:
                continue
            store.set(key, "1")
            medals = ["🥇", "🥈", "🥉"]
            lines = [f"{medals[i] if i < 3 else f'{i + 1}.'} **{r['name']}**: {r['kills']} kills, {r['deaths']} deaths"
                     + (f", {r['ttk']:.2f} s to kill" if r.get("ttk") is not None else "") for i, r in enumerate(rows[:8])]
            try:
                post(url, content=f"🎯 **Today's range challenge** ({dy['map']}, {dy['gun']}):\n" + "\n".join(lines))
                done.append(t.id)
            except DiscordError:
                pass
        return done
    app.extensions["nexus"].setdefault("ticks", []).append(daily_tick)
    app.extensions["nexus"]["daily_rows"] = daily_rows

    def playlist_url(pid: int, items: list[str]) -> tuple[str, int]:
        """5.67: a coach's playlist as a warm-up queue for one player: "mine5" is his worst deaths of his last 5
        matches (the drills he died to most), "walk@Map"/"lineup@Map" as they are. -> (the first drill's page, count)"""
        p = store.profile(pid)
        out: list[str] = []
        for x in items:
            if x == "mine5" and p is not None:
                got, _todo, _nomap = collect(p, 5)
                for s in sorted(got, key=lambda s: -(s.get("count") or 0)):
                    did = (s.get("drill") or {}).get("id")
                    if did and did not in out and len([o for o in out if "@" not in o]) < 5:
                        out.append(did)
            elif QUEUE_X.match(x) and x not in out:
                out.append(x)
        return (item_url(pid, out, len(out)) if out else ""), len(out)
    app.extensions["nexus"]["playlist_url"] = playlist_url
    app.extensions["nexus"]["map_matches"] = map_matches          # 5.53: for the API
    app.extensions["nexus"]["daily_tick"] = daily_tick

    @app.get("/profiles/<int:pid>/aim/prep")
    def aim_prep(pid: int):
        """Map prep before a match, on the real map (?map=): walk its callouts, hold its angles, enter its site, a
        retake and a post-plant from your replays on it, then your lineups there; one after the other."""
        p, _e = view_profile(pid)
        name = real_map(request.args.get("map") or "")
        if name is None:
            flash("Pick a map for the map prep.", "error")
            return redirect(url_for("aim_maps", pid=pid) + "#am-prep")
        by = map_matches()
        sp = map_spots(p, name, by[name], False)[0] if name in by else None
        has_lu = any(x["map"] == name for x in lu.read(stats_dir(pid)))
        q = dr.map_prep(sp, name, has_lu)
        return redirect(item_url(pid, q, len(q)))

    def prep_maps(p) -> list[dict]:
        """The maps for map prep: this week's Premier map of your teams first, then the ones you have replays of."""
        out, seen = [], set()
        for mt in match_teams(p):
            if mt["map"] not in seen:
                out.append({"map": mt["map"], "why": f"{mt['team']}: this week"})
                seen.add(mt["map"])
        by = map_matches()
        for m in sorted(by, key=lambda m: (-len(by[m]), m)):
            if m not in seen:
                out.append({"map": m, "why": f"{len(by[m])} replays"})
                seen.add(m)
        for t in store.all_teams():                               # the rest of your teams' map pools: walking only
            if any(x.get("pid") == p.id for x in t.member_list):
                for m in t.map_list:
                    if m not in seen and real_map(m):
                        out.append({"map": m, "why": "map pool"})
                        seen.add(m)
        return out
    app.extensions["nexus"]["prep_maps"] = prep_maps

    @app.post("/api/profiles/<int:pid>/aim/lineups")
    def aim_lineup_save(pid: int):
        p, can_edit = view_profile(pid)
        if not can_edit:
            abort(403)
        body = request.get_json(silent=True)
        x = lu.clean(body, list(lineup_maps()))
        if x is None:
            return jsonify(error="That's no lineup."), 400
        lid = str(body.get("id") or "")
        with _lock:
            lid = lu.save(stats_dir(pid), x, lid if lu.ID.match(lid) else "")
        return jsonify(ok=True, id=lid)

    @app.post("/profiles/<int:pid>/aim/lineups/<lid>/delete")
    def aim_lineup_delete(pid: int, lid: str):
        p, can_edit = view_profile(pid)
        if not can_edit:
            abort(403)
        with _lock:
            gone = lu.delete(stats_dir(pid), lid)
        flash("Lineup deleted." if gone else "No such lineup.", "ok" if gone else "error")
        return redirect(url_for("aim_lineups", pid=pid))

    # ---- 5.20: the Creator (stats/myspots.py): your own spots, built in the 3D map and played as drills
    def drill_boot(pid: int, name: str, mode: str, did: str, title: str, opts: dict, gun_name: str, can_edit: bool,
                   runs: list, extra: dict) -> dict:
        setup = _read(stats_dir(pid) / "trainer.json", {}).get("setup", {})
        ext = app.extensions["nexus"]
        return {"map": name, "api": "/api/maps3d/", "pid": pid, "mode": mode, "spot": None, "title": title,
                "drill": {"id": did, "map": name, "mode": mode, "where": title}, "opts": opts,
                "runs_api": url_for("aim_drill_runs", pid=pid, drill_id=did), "can_save": can_edit,
                "sens": setup.get("sens") or 0.4, "dpi": setup.get("dpi") or 800, "scale": setup.get("scale") or 1,
                "targets": setup.get("targets") or {}, "crosshair": setup.get("crosshair"), "keys": read_keys(data_dir, g.user.id),
                "actions": [[k, lbl] for k, (lbl, _d) in dr.ACTIONS.items()], "keys_api": url_for("aim_keys"),
                "defaults": dr.default_keys(), "gun": dr.gun(gun_name), "guns": {n: dr.gun(n) for n in dr.GUNS}, "gun_stats": {n: dr.gun(n) for n in dr.GUNS}, "hp": dr.HP,
                "history": dr.summary(runs, "custom"), "chart": dch.chart(runs, "custom", goal_of(dg.read(stats_dir(pid)), did)),
                "list": url_for("aim_create", pid=pid), "util_col": COLS, "queue": [], "next": "", "step": "",
                "agents": ext.get("agents_boot", dict)(), "my_agent": my_agent(pid), **ext.get("motion_boot", lambda: {"anims": None, "guns": {}})(), **extra}

    @app.get("/profiles/<int:pid>/aim/create")
    def aim_create(pid: int):
        p, can_edit = view_profile(pid)
        runs = dr.read_runs(stats_dir(pid))
        xs = ms.read(stats_dir(pid))
        codes = ms.codes_for(data_dir, pid) if can_edit else {}
        for x in xs:
            x["what"] = ms.summary(x)
            x["best"] = dr.summary(runs.get(ms.drill_id(x["id"]), []), "custom").get("best")
            x["code"] = ms.show_code(codes.get(x["id"], ""))           # 5.25
        return render_template("aim_create.html", p=p, active_pid=pid, can_edit=can_edit, spots=xs,
                               maps=sorted(lineup_maps()), skills=[[k, v[0]] for k, v in dr.SKILLS.items()],
                               guns=list(dr.GUNS), max_bots=ms.MAX_BOTS, max_boxes=ms.MAX_BOXES)

    @app.get("/profiles/<int:pid>/aim/create/new")
    def aim_create_new(pid: int):
        """The new-spot form (a map picked in a list) -> the editor on that map."""
        return redirect(url_for("aim_create_map", pid=pid, map_name=request.args.get("map") or "x"))

    @app.get("/profiles/<int:pid>/aim/create/<map_name>")
    def aim_create_map(pid: int, map_name: str):
        p, can_edit = view_profile(pid)
        if not can_edit:
            abort(403)
        by = lineup_maps()
        name = next((m for m in by if m.lower() == map_name.lower()), None)
        if name is None:
            abort(404)
        spot = ms.get(stats_dir(pid), request.args.get("id", ""))
        if spot is not None and spot["map"] != name:
            abort(404)
        start = [*spot["stand"], spot["yaw"]] if spot else start_of(p, name, by[name])
        if start is None:
            abort(404)
        title = f"Creator: {spot['name']}" if spot else "Creator"
        boot = drill_boot(pid, name, "create", "create", title, {"reps": 1, "react": 0.3, "foes": 0}, "Vandal", False, [],
                          {"start": start, "myspot": spot, "save_api": url_for("aim_myspot_save", pid=pid),
                           "play": url_for("aim_custom", pid=pid, sid="SID"), "roles": list(ms.ROLES),
                           "max_bots": ms.MAX_BOTS, "max_boxes": ms.MAX_BOXES})
        return render_template("drill_view.html", p=p, active_pid=pid, d={"map": name, "where": title}, boot=boot)

    @app.post("/api/profiles/<int:pid>/aim/myspots")
    def aim_myspot_save(pid: int):
        p, can_edit = view_profile(pid)
        if not can_edit:
            abort(403)
        body = request.get_json(silent=True)
        x = ms.clean(body, list(lineup_maps()))
        if x is None:
            return jsonify(error="That's no spot: it needs at least one enemy (and at most "
                                 f"{ms.MAX_BOTS} enemies, {ms.MAX_BOXES} boxes)."), 400
        sid = str(body.get("id") or "")
        with _lock:
            sid = ms.save(stats_dir(pid), x, sid if ms.ID.match(sid) and ms.get(stats_dir(pid), sid) else "")
            ms.refresh(data_dir, pid, sid, x)          # 5.25: a shared spot's code gives the new version
        return jsonify(ok=True, id=sid, play=url_for("aim_custom", pid=pid, sid=sid))

    @app.post("/profiles/<int:pid>/aim/myspots/<sid>/delete")
    def aim_myspot_delete(pid: int, sid: str):
        p, can_edit = view_profile(pid)
        if not can_edit:
            abort(403)
        with _lock:
            gone = ms.delete(stats_dir(pid), sid)
            ms.unshare(data_dir, pid=pid, sid=sid)          # 5.25: its code goes too
        flash("Spot deleted." if gone else "No such spot.", "ok" if gone else "error")
        return redirect(url_for("aim_create", pid=pid))

    # 5.25: share a spot with a code, add a friend's spot from theirs
    code_tries: dict[int, list[float]] = {}

    @app.post("/profiles/<int:pid>/aim/myspots/<sid>/share")
    def aim_myspot_share(pid: int, sid: str):
        p, can_edit = view_profile(pid)
        spot = ms.get(stats_dir(pid), sid) if can_edit else None
        if spot is None:
            abort(404)
        with _lock:
            code = ms.share(data_dir, g.user.id, g.user.label, pid, sid, spot)
        flash(f"Code for {spot['name']}: {ms.show_code(code)}. Anyone on this server can add it to their spots.", "ok")
        return redirect(url_for("aim_create", pid=pid) + f"#spot-{sid}")

    @app.post("/profiles/<int:pid>/aim/myspots/<sid>/unshare")
    def aim_myspot_unshare(pid: int, sid: str):
        p, can_edit = view_profile(pid)
        if not can_edit:
            abort(403)
        with _lock:
            ms.unshare(data_dir, pid=pid, sid=sid)
        flash("That code doesn't work any more. Spots others already added stay theirs.", "ok")
        return redirect(url_for("aim_create", pid=pid) + f"#spot-{sid}")

    @app.post("/profiles/<int:pid>/aim/myspots/import")
    def aim_myspot_import(pid: int):
        p, can_edit = view_profile(pid)
        if not can_edit:
            abort(403)
        now = time.time()
        tries = [t for t in code_tries.get(g.user.id, []) if now - t < 600]
        if len(tries) >= 20:                           # wrong codes: 20 per 10 minutes, so codes can't be guessed
            flash("Too many wrong codes. Try again in a few minutes.", "error")
            return redirect(url_for("aim_create", pid=pid))
        code = request.form.get("code", "")
        rec = ms.by_code(data_dir, code)
        x = ms.clean(rec.get("spot"), list(lineup_maps())) if rec else None
        if x is None:
            code_tries[g.user.id] = tries + [now]
            flash("No spot has that code (or its map has no 3D view here)." if ms.norm_code(code)
                  else "A code has 8 letters and numbers, like ABCD-EFGH.", "error")
            return redirect(url_for("aim_create", pid=pid))
        by = str(rec.get("by") or "")
        if by and rec.get("uid") != g.user.id:
            x["name"] = f"{x['name']} (from {by})"[:60]
        with _lock:
            if len(ms.read(stats_dir(pid))) >= ms.MAX:
                flash(f"You have {ms.MAX} spots already. Delete one first.", "error")
                return redirect(url_for("aim_create", pid=pid))
            sid = ms.save(stats_dir(pid), x)
        flash(f"Added {x['name']}.", "ok")
        return redirect(url_for("aim_create", pid=pid) + f"#spot-{sid}")

    @app.get("/profiles/<int:pid>/aim/custom/<sid>")
    def aim_custom(pid: int, sid: str):
        p, can_edit = view_profile(pid)
        spot = ms.get(stats_dir(pid), sid)
        if spot is None or spot["map"] not in lineup_maps():
            abort(404)
        a = request.args
        skill = a.get("skill", "gold") if a.get("skill", "gold") in dr.SKILLS else ""
        gun_name = a.get("gun") if a.get("gun") in dr.GUNS else "Vandal"
        try:
            reps = max(1, min(40, int(a.get("reps") or 10)))
        except ValueError:
            reps = 10
        did = ms.drill_id(sid)
        runs = dr.read_runs(stats_dir(pid)).get(did, [])
        opts = {"reps": reps, "react": dr.SKILLS[skill][1] if skill else DIFFS["medium"], "skill": skill,
                "skill_name": dr.SKILLS[skill][0] if skill else "", "foes": len(spot["bots"]), "diff": "medium"}
        boot = drill_boot(pid, spot["map"], "custom", did, spot["name"], opts, gun_name, can_edit, runs,
                          {"myspot": spot, "edit": url_for("aim_create_map", pid=pid, map_name=spot["map"], id=sid) if can_edit else ""})
        return render_template("drill_view.html", p=p, active_pid=pid, d={"map": spot["map"], "where": spot["name"]}, boot=boot)

    # ---------------------------------------------------------------- 5.58: your real clutches as drills
    CLUTCH_MATCHES = 12
    CLUTCH_BUDGET_S = 4.0

    def clutches_of(mid: str, p) -> dict | None:
        """The 1vX situations of one match with a replay (each round), kept in clutches.json by the replay's date."""
        from ..stats import clutches as cl
        ext = app.extensions["nexus"]
        try:
            stamp = replayfile.data_file(replays_dir(store), mid).stat().st_mtime_ns
        except (OSError, replayfile.ReplayError):
            return None
        cache = cl.read_cache(stats_dir(p.id))
        hit = cache.get(mid)
        if hit and hit.get("stamp") == stamp:
            return hit
        ctx = ext["replay_ctx"](mid, p.region) if ext.get("replay_ctx") else None
        if ctx is None:
            return None
        me = ext["replay_me"](ctx, p)
        players = ctx.players(me)
        me_i = next((x["i"] for x in players if x["me"]), None)
        rounds = ctx.rounds(me)
        out = []
        if me_i is not None:
            for r in rounds:
                if not r["has"]:
                    continue
                try:
                    rv = ctx.round_view(r["i"])
                except Exception:                         # noqa: BLE001 (one round's data never stops the rest)
                    log.exception("clutch: round %s of %s", r["i"], mid)
                    continue
                sit = cl.situation(rv, players, me_i) if rv else None
                if sit:
                    out.append({**sit, "round": r["i"], "n": r["n"], "won": r["won"], "score": r["score"], "side": r["side"]})
        res = {"stamp": stamp, "at": time.time(), "map": ctx.match.map_name, "started": ctx.match.started_at or "",
               "clutches": out}
        cache[mid] = res
        cl.write_cache(stats_dir(p.id), cache)
        return res

    @app.get("/profiles/<int:pid>/aim/clutches")
    def aim_clutches(pid: int):
        """5.58: the rounds you were last alive against one or more enemies, from your replays; each one plays as a
        drill (one of your own spots: you where you stood, them where they were)."""
        from ..stats import clutches as cl
        p, can_edit = view_profile(pid)
        mids = my_matches(p, CLUTCH_MATCHES)
        cached = cl.read_cache(stats_dir(pid))
        t0 = time.time()
        rows, left = [], 0
        maps3d = {m.lower(): m for m in lineup_maps()}
        for mid in mids:
            if mid not in cached and time.time() - t0 > CLUTCH_BUDGET_S:
                left += 1
                continue
            try:
                res = clutches_of(mid, p)
            except Exception:                             # noqa: BLE001
                log.exception("clutches of %s", mid)
                res = None
            if not res:
                continue
            for c in res["clutches"]:
                rows.append({**c, "mid": mid, "map": res["map"], "started": res["started"],
                             "playable": res["map"].lower() in maps3d})
        rows.sort(key=lambda c: (c["started"], c["round"]), reverse=True)
        won = sum(1 for c in rows if c["won"])
        by_x: dict[int, list[int]] = {}
        for c in rows:
            by_x.setdefault(c["x"], [0, 0])
            by_x[c["x"]][0] += 1
            by_x[c["x"]][1] += 1 if c["won"] else 0
        return render_template("aim_clutches.html", p=p, active_pid=pid, can_edit=can_edit, rows=rows, left=left,
                               matches=len(mids), won=won, by_x=sorted(by_x.items()))

    @app.post("/profiles/<int:pid>/aim/clutches/<mid>/<int:rnd>")
    def aim_clutch_play(pid: int, mid: str, rnd: int):
        from ..stats import clutches as cl
        p, can_edit = view_profile(pid)
        if not can_edit:
            abort(403)
        mid = mid.lower()
        if mid not in my_matches(p, 400):
            abort(404)
        res = clutches_of(mid, p)
        sit = next((c for c in (res or {}).get("clutches", []) if c["round"] == rnd), None)
        maps3d = {m.lower(): m for m in lineup_maps()}
        if sit is None or res["map"].lower() not in maps3d:
            abort(404)
        name = cl.name_of(sit, maps3d[res["map"].lower()], sit["n"], sit["won"])
        spot = ms.clean(cl.spot_of(sit, maps3d[res["map"].lower()], name), list(maps3d.values()))
        if spot is None:
            abort(404)
        have = next((x for x in ms.read(stats_dir(pid)) if x.get("src") == f"{mid}:{rnd}"), None)
        if have is not None:
            sid = have["id"]
        else:
            with _lock:
                sid = ms.save(stats_dir(pid), {**spot, "src": f"{mid}:{rnd}"})
        return redirect(url_for("aim_custom", pid=pid, sid=sid, skill=request.form.get("skill", "gold")))

    @app.route("/api/aim/keys", methods=["GET", "POST"])
    def aim_keys():
        if request.method == "GET":
            return jsonify(keys=read_keys(data_dir, g.user.id), defaults=dr.default_keys())
        keys = dr.clean_keys(request.get_json(silent=True) or {})
        with _lock:
            _write(keys_file(data_dir, g.user.id), keys)
        return jsonify(ok=True, keys=keys, clashes=dr.clashes(keys))
