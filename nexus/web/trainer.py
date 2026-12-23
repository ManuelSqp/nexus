"""Practice › Aim trainer and Practice › Mouse & monitor (per player). The pages do the work in the browser
(static/trainer.js, static/gearcheck.js); the server keeps the scores and the settings (stats/trainer.py) and
ticks off the warm-up or training on the Aim page when a whole one was played.

4.71: VALORANT's own sens, crosshair and keys from the Nexus app (POST /api/companion/players/<pid>/game-settings,
stats/gamesettings.py): kept in trainer.json "game"; while "follow_game" is on (the default) a change in the game
is taken over into the trainer's setup and the user's keys."""
from __future__ import annotations

import random
import time
from datetime import date, datetime
from pathlib import Path

from flask import abort, flash, g, jsonify, redirect, render_template, request, url_for

from ..stats import aim as am
from ..stats import aim_insights as ai
from ..stats import lastday as ld
from ..stats import psa
from ..stats import smartsession as sm
from ..stats import trainingeffect as te
from ..stats import sandbox as sbx
from ..stats import trainer as tr
from ..stats import drills as dr
from ..stats import gamesettings as gs
from .aim import MAX_LOG, _lock, _read, _write
from .drills import keys_file, read_keys

# 4.55: the keys the aim trainer uses (your keys from Aim on maps; the labels for what they do here)
TRAINER_KEYS = [["shoot", "Shoot"], ["next", "Start, go on, next scenario"], ["restart", "Play it again"],
                ["full", "Full screen"]]


def trainer_data(sr, pid: int) -> dict:
    return _read(sr.games(pid).path.parent / "trainer.json", {})


def sens_chart(rec: dict, w: int = 560, h: int = 200) -> dict:
    """The sens finder's chart as SVG coordinates: every test as a dot, the fitted curve, the recommendation."""
    xs = [p["sens"] for p in rec["points"]] + [c[0] for c in rec["curve"]]
    ys = [p["y"] for p in rec["points"]] + [c[1] for c in rec["curve"]]
    x0, x1 = min(xs), max(xs)
    y0, y1 = min(ys), max(ys)
    x1 = x1 if x1 > x0 else x0 + 0.01
    y1 = y1 if y1 > y0 else y0 + 0.01
    pad = 28

    def X(v):
        return round(pad + (v - x0) / (x1 - x0) * (w - 2 * pad), 1)

    def Y(v):
        return round(h - pad - (v - y0) / (y1 - y0) * (h - 2 * pad), 1)
    ticks = sorted({round(x0, 2), round((x0 + x1) / 2, 2), round(x1, 2)})
    return {"w": w, "h": h, "dots": [{"x": X(p["sens"]), "y": Y(p["y"]), "sens": p["sens"], "q": p["y"], "d": p.get("d", ""),
                                      "mode": tr.MODES.get(p.get("mode"), "")} for p in rec["points"]],
            "curve": " ".join(f"{X(a)},{Y(b)}" for a, b in rec["curve"]),
            "rec": X(rec["sens"]), "band": (X(rec["low"]), X(rec["high"])), "ticks": [(X(v), v) for v in ticks],
            "base": h - pad}


def register(app, store, sr, view_profile, filter_rows, known_maps: list[str] = ()) -> None:
    def path(pid: int) -> Path:
        return sr.games(pid).path.parent / "trainer.json"

    def aim_path(pid: int) -> Path:
        return sr.games(pid).path.parent / "aim.json"

    def can_save(p, can_edit: bool) -> bool:
        """The owner of the player, or the person the player is (a teammate who linked themselves)."""
        if can_edit:
            return True
        return any(m["pid"] == p.id and m.get("user_id") == g.user.id
                   for t in store.teams_for_user(g.user.id) for m in t.member_list)

    # ---- 4.33: the sandbox. Your scenarios and your teams' (data/sandbox/user-<uid>.json, teams/<tid>/sandbox.json)
    def sb_path(scope: str) -> Path:
        if scope.startswith("team:"):
            return store.data_dir / "teams" / scope[5:] / "sandbox.json"
        return store.data_dir / "sandbox" / f"user-{int(g.user.id)}.json"

    def my_teams() -> dict:
        return {t.id: t for t in store.teams_for_user(g.user.id)}

    def customs() -> list[dict]:
        """Every sandbox scenario this user can play: their own, then their teams'."""
        out = [dict(x, scope="me") for x in _read(sb_path("me"), {}).get("items", [])]
        for tid, t in my_teams().items():
            out += [dict(x, scope=f"team:{tid}", tid=tid, team=t.name) for x in _read(sb_path(f"team:{tid}"), {}).get("items", [])]
        return out

    def extra_of(cs: list[dict]) -> dict:
        return {c["id"]: {"name": c["name"], "kind": c["kind"], "skill": c.get("skill", ""), "level": c.get("level", 2),
                          "focus": [], "group": "sandbox"} for c in cs}

    def plans(pid: int, runs: list[dict], setup: dict) -> dict:
        need = am.needs(filter_rows(sr.games(pid).rows(), "everything"))
        out = {k: tr.plan(k, need, runs) for k in tr.PLANS}
        focus = ai.focus_plan(ai.build(runs, setup)["findings"])
        if focus:
            out["focus"] = focus
        return out

    pb_sent: dict = {}

    def pb_post(pid: int, run: dict, res: dict) -> int:
        """A new personal best in the trainer: one line in each of the player's teams' channel (3 a day at most)."""
        from ..discord import post as dpost
        p = store.profile(pid)
        name = (tr.SCENARIOS.get(run["s"]) or {}).get("name")
        if not p or not name:
            return 0
        day = date.today().isoformat()
        if pb_sent.get((pid, day), 0) >= 3:
            return 0
        sent = 0
        for t in store.all_teams():
            if not any(m.get("pid") == pid for m in t.member_list):
                continue
            url = t.discord_info.get("prep_url") or t.discord_info.get("focus_url")
            if not url or "pb" in (t.sync_info.get("posts_off") or []):
                continue
            try:
                dpost(url, f"🎯 **{p.name}**: new best on {name}: **{round(run['score'])}** (before: {round(res['best_before'])})")
                sent += 1
            except Exception:                                 # noqa: BLE001
                app.logger.exception("personal best post")
        if sent:
            pb_sent[(pid, day)] = pb_sent.get((pid, day), 0) + 1
        return sent
    app.extensions["nexus"]["pb_post"] = pb_post

    @app.post("/profiles/<int:pid>/trainer/move")
    def trainer_move(pid: int):
        """5.70: move this player's trainer runs, sens finder and KovaaK's scores to another player of yours."""
        from ..stats import aimmove as amv
        p = store.profile(pid)
        try:
            to = int(request.form.get("to", ""))
        except ValueError:
            abort(400)
        q = store.profile(to)
        if p is None or q is None or p.owner_id != g.user.id or q.owner_id != g.user.id or to == pid:
            abort(403)
        with _lock:
            st, dt_ = _read(path(pid), {}), _read(path(to), {})
            sa, da = _read(aim_path(pid), {}), _read(aim_path(to), {})
            n = amv.merge_lists(st, dt_, amv.TRAINER_LISTS) + amv.merge_lists(sa, da, amv.AIM_LISTS)
            for pth, data in ((path(to), dt_), (aim_path(to), da), (path(pid), st), (aim_path(pid), sa)):
                _write(pth, data)
        flash(f"Moved {n} to {q.name}#{q.tag}." if n else "Nothing to move.", "ok")
        return redirect(url_for("trainer", pid=to))

    @app.get("/profiles/<int:pid>/trainer")
    def trainer(pid: int):
        p, can_edit = view_profile(pid)
        d = _read(path(pid), {})
        runs = d.get("runs", [])
        setup = d.get("setup", {})
        start = request.args.get("plan")
        play = request.args.get("play")
        last = d.get("sens_last", 0) if d.get("sens_last", 0) in tr.SENS_LAST else 0     # 5.135.0
        all_ss, all_nr = d.get("sensfind", []), (runs if d.get("sens_normal") else None)
        use_ss, use_nr = tr.pick_last(all_ss, all_nr, last)
        rec = tr.recommend(use_ss, runs=use_nr)                                           # 4.69.1
        rec_since = None
        if rec:                                               # 5.134.0: "unchanged since …"
            key = (pid, last, len(all_ss), all_ss[-1].get("t") if all_ss else 0, None if all_nr is None else len(all_nr),
                   all_nr[-1].get("t") if all_nr else 0, date.today().isoformat())
            rec_since = tr.since(all_ss, all_nr, key=key, last=last)
        pl = plans(pid, runs, setup)
        if start == "prep":                                   # 4.94: map prep is on the real map now
            return redirect(url_for("aim_prep", pid=pid, map=request.args.get("map", "")))
        cs = customs()
        extra = extra_of(cs)
        skill_plans = {f"skill_{k}_{m}": tr.plan_skill(k, m, runs, extra) for k in tr.SKILLS for m in tr.SESSION_MINUTES}
        quick = tr.quick_plans(runs, extra)                   # 5.87: short on time, before ranked, the micro drill
        skill_plans.update(quick)
        if request.args.get("mix"):                           # 5.81: your own routine from several skills
            try:
                mins = int(request.args.get("min", "15"))
            except ValueError:
                mins = 15
            mx = tr.plan_mix(request.args.get("mix", "").split(","), mins, runs, extra)
            if mx:
                skill_plans["mix"] = mx
                start = "mix"
        # 5.136.0: one Start button (stats/smartsession.py) and the high-score mode
        length = sm.suggest_minutes(d.get("smart", []))
        rows = filter_rows(sr.games(pid).rows(), "everything")
        not_helping = {x["id"] for x in te.check(runs, rows)["skills"] if x["verdict"] in ("no_link", "worse")}
        need = am.needs(rows)
        lengths = sorted({length["minutes"], *sm.MINUTES})
        for m in lengths:
            skill_plans[f"smart_{m}"] = sm.plan(runs, m, setup.get("goal", "normal"), need, extra, not_helping)
        skill_plans["push"] = sm.push(runs)
        from ..pipeline import load_match_from_file            # 5.138.0: a warm-up from the last day's mistakes
        puuid = sr.games(pid).load().get("puuid") or ""
        lastday = ld.analyse(rows, store.data_dir / "cache", puuid, load_match_from_file) if puuid else None
        lp = ld.plan(lastday, runs, setup.get("goal", "normal"))
        if lp:
            skill_plans["yesterday"] = lp
        show = te.overview(runs, rows)
        csum = {x["id"]: x for x in tr.summary(runs, extra) if x["id"] in extra}
        sandbox = {"types": {k: {"label": v["label"], "kind": v["kind"], "about": v["about"],      # lists: the page keeps the order
                                 "params": [[pk, *pv] for pk, pv in v["params"].items()]} for k, v in sbx.TYPES.items()},
                   "order": list(sbx.TYPES),
                   "items": [dict(sbx.to_page(c), code=sbx.code(c), mine=c["uid"] == g.user.id,
                                  can_edit=c["uid"] == g.user.id or (c.get("tid") and my_teams()[c["tid"]].owner_id == g.user.id),
                                  team=c.get("team", ""), best=(csum.get(c["id"]) or {}).get("best"),
                                  runs=(csum.get(c["id"]) or {}).get("runs", 0)) for c in cs],
                   "teams": [{"id": t.id, "name": t.name} for t in my_teams().values()],
                   "save": url_for("trainer_sandbox_save", pid=pid), "skills": [[k, v["name"]] for k, v in tr.SKILLS.items()],
                   "skill_names": {k: v["name"] for k, v in tr.SKILLS.items()}}
        from ..stats import aimmove as amv
        movable = None                                        # 5.70: runs on another of your players? move them
        if p.owner_id == g.user.id:
            others = [x for x in store.profiles(g.user.id) if x.id != pid]
            c = amv.counts(d, _read(aim_path(pid), {}))
            if others and any(c.values()):
                movable = {"to": [(x.id, f"{x.name}#{x.tag}") for x in others], **c}
        since_txt = None
        if rec_since:
            def _day(t):
                return datetime.fromtimestamp(t).strftime("%d.%m.%Y")
            days = (date.today() - datetime.fromtimestamp(rec_since["since"]).date()).days
            since_txt = {"date": _day(rec_since["since"]), "days": days, "before": rec_since["before"],
                         "last_test": _day(rec_since["last_test"]) if rec_since["last_test"] else None}
        return render_template("trainer.html", p=p, active_pid=pid, can_save=can_save(p, can_edit), angles=None, movable=movable,
                               rec_since=since_txt, psa=(felt := psa.summary(d.get("psa", []))), psa_vs=psa.compare(felt, rec), psa_steps=psa.STEPS, psa_now=psa.live_view(d.get("psa_live")),
                               smart=skill_plans[f"smart_{length['minutes']}"], length=length, lengths=lengths,
                               lastday=lastday if lp else None, show=show, show_chart=te.overview_chart(show), te=te,
                               goals=sm.GOAL_NAMES, goal_values=sm.GOALS, push=skill_plans["push"],
                               all_plans={**pl, **skill_plans}, quick=quick,
                               skills=tr.skill_ratings(runs, extra), skill_plans=skill_plans, minutes=tr.SESSION_MINUTES,
                               skills_meta=[(k, v["name"]) for k, v in tr.SKILLS.items()],
                               sandbox=sandbox,
                               groups=tr.GROUPS, part_names=tr.PARTS, rec=rec, sens_normal=bool(d.get("sens_normal")),
                               retest=tr.retest(rec["part_info"]) if rec else [],
                               sens_last=last, sens_last_choices=tr.SENS_LAST,
                               sens_total=sum(1 for x in all_ss if time.time() - x.get("t", 0) <= tr.SENS_KEEP_DAYS * 86400),
                               sens_runs=sum(1 for r in runs if "sens" in r), step=tr.sens_step(setup.get("sens"), rec["sens"], rec["low"], rec["high"]) if rec else None,
                               chart=sens_chart(rec) if rec else None,
                               scenarios=tr.scenario_list(), summary=tr.summary(runs), plans=pl, levels=tr.LEVELS,
                               start=start if start in pl or start in skill_plans else "",
                               play=play if play in tr.SCENARIOS or play in extra else "", setup=setup, numbers=tr.numbers(setup),
                               target_presets=tr.TARGET_PRESETS, target_defaults=tr.TARGET_DEFAULTS,
                               n_runs=len(runs), today=sum(1 for r in runs if r.get("d") == date.today().isoformat()),
                               keys=read_keys(store.data_dir, g.user.id), key_defaults=dr.default_keys(),
                               key_actions=TRAINER_KEYS, game=d.get("game"), follow_game=d.get("follow_game", True),
                               game_diff=gs.changes(d["game"], setup, read_keys(store.data_dir, g.user.id)) if d.get("game") else [])

    # ---- 4.71: VALORANT's own settings
    def take_game(pid: int, uid: int, gm: dict | None = None, force: bool = False) -> dict:
        """New settings from the game (gm), or the kept ones again (force: "Use the game's"). Taken over when they
        changed and the player follows the game, or when forced. -> {changed: [...], applied}."""
        with _lock:
            d = _read(path(pid), {})
            old = d.get("game") or {}
            gm = gm if gm is not None else old
            if not gm:
                return {"changed": [], "applied": False}
            keys = read_keys(store.data_dir, uid)
            setup = d.get("setup", {})
            dig = gs.digest(gm)
            diff = gs.changes(gm, setup, keys)
            new = dig != old.get("digest")
            applied = bool(diff) and (force or (new and d.get("follow_game", True)))
            d["game"] = {k: gm.get(k) for k in ("sens", "crosshair", "crosshair_name", "profiles", "crosshairs", "keys", "custom_keys", "skipped", "source",
                                                "enemy_color", "enemy_color_raw", "minimap")}
            d["game"].update(digest=dig, at=gm.get("at", time.time()) if gm is old else time.time())
            if applied:
                setup, new_keys = gs.apply(gm, setup, keys)
                setup["t"] = time.time()
                d["setup"] = setup
                _write(keys_file(store.data_dir, uid), new_keys)
            _write(path(pid), d)
        return {"changed": diff if (new or applied) else [], "applied": applied}

    @app.post("/api/companion/players/<int:pid>/game-settings")
    def companion_game_settings(pid: int):
        p = store.profile(pid)
        if p is None or p.owner_id != g.user.id:
            abort(404)
        raw = gs.clean(request.get_json(silent=True))
        if raw is None:
            return jsonify(error="No VALORANT settings in that."), 400
        gm = gs.read(raw)
        gm["source"] = raw["source"]
        trying = psa.live_view(_read(path(pid), {}).get("psa_live"))   # 5.162.0: a sens you only try out isn't a change
        if (gm.get("sens") is not None or gm.get("crosshair")) and not trying:      # 5.56: sens and crosshair over time
            from ..stats import setupchanges as sc
            sc.note(sr.games(pid).path.parent, gm.get("sens"), gm.get("crosshair"), gm.get("crosshair_name", ""))
        return jsonify(**take_game(pid, g.user.id, gm))

    @app.post("/profiles/<int:pid>/trainer/game")
    def trainer_game(pid: int):
        p, can_edit = view_profile(pid)
        if not can_save(p, can_edit):
            abort(403)
        if request.form.get("do") == "take":
            take_game(pid, g.user.id, force=True)
        else:
            with _lock:
                d = _read(path(pid), {})
                d["follow_game"] = request.form.get("on") == "1"
                _write(path(pid), d)
            if d["follow_game"]:
                take_game(pid, g.user.id, force=True)
        return redirect(url_for("trainer", pid=pid))

    @app.get("/profiles/<int:pid>/trainer/insights")
    def aim_insights(pid: int):
        p, can_edit = view_profile(pid)
        d = _read(path(pid), {})
        runs = d.get("runs", [])
        setup = d.get("setup", {})
        res = ai.build(runs, setup)
        names = {k: v["name"] for k, v in tr.SCENARIOS.items()}
        trends = [s for s in tr.summary(runs) if s["runs"] >= 2]
        effect = te.check(runs, filter_rows(sr.games(pid).rows(), "everything"))
        from ..stats import setupchanges as sc                             # 5.56: your games around each change
        changes = sc.effects(sc.read(sr.games(pid).path.parent), filter_rows(sr.games(pid).rows(), "everything"))
        return render_template("aim_insights.html", p=p, active_pid=pid, can_save=can_save(p, can_edit), setup=setup,
                               ins=res, names=names, trends=trends, grips=tr.GRIPS, days=ai.DAYS, n_runs=len(runs),
                               effect=effect, te=te, changes=changes[:8])

    @app.route("/profiles/<int:pid>/strafe", methods=["GET", "POST"])
    def strafe_drill(pid: int):
        """5.71: the counter-strafe drill (stats/strafe.py); a session's summary is kept in aim.json "strafe"."""
        from ..stats import strafe as sf
        p, can_edit = view_profile(pid)
        if request.method == "POST":
            if not can_save(p, can_edit):
                abort(403)
            shots = sf.clean((request.get_json(silent=True) or {}).get("shots") or [])
            if len(shots) < 5:
                abort(400)
            s = sf.summary(shots)
            with _lock:
                a = _read(aim_path(pid), {})
                a["strafe"] = (a.get("strafe") or [])[-(sf.MAX_KEEP - 1):] + [{**s, "t": int(time.time()), "d": date.today().isoformat()}]
                _write(aim_path(pid), a)
            return jsonify(ok=True, **s)
        hist = (_read(aim_path(pid), {}).get("strafe") or [])[-10:]
        return render_template("strafe.html", p=p, active_pid=pid, can_save=can_save(p, can_edit), hist=hist[::-1],
                               shots=sf.SHOTS, accurate=sf.ACCURATE, slow=sf.SLOW_MS)

    @app.route("/profiles/<int:pid>/peek", methods=["GET", "POST"])
    def peek_drill(pid: int):
        """5.81: the peek timing drill (stats/peek.py); each session's summary in aim.json "peek"."""
        from ..stats import peek as pk
        p, can_edit = view_profile(pid)
        if request.method == "POST":
            if not can_save(p, can_edit):
                abort(403)
            peeks = pk.clean((request.get_json(silent=True) or {}).get("peeks") or [])
            if len(peeks) < 3:
                abort(400)
            s = pk.summary(peeks)
            with _lock:
                a = _read(aim_path(pid), {})
                a["peek"] = (a.get("peek") or [])[-(pk.MAX_KEEP - 1):] + [{**s, "t": int(time.time()), "d": date.today().isoformat()}]
                _write(aim_path(pid), a)
            return jsonify(ok=True, **s)
        hist = (_read(aim_path(pid), {}).get("peek") or [])[-10:]
        return render_template("peek.html", p=p, active_pid=pid, can_save=can_save(p, can_edit), hist=hist[::-1],
                               react=pk.REACT, bonus=pk.WIDE_BONUS, peeks=pk.PEEKS)

    @app.get("/profiles/<int:pid>/gear")
    def gear_check(pid: int):
        p, can_edit = view_profile(pid)
        setup = _read(path(pid), {}).get("setup", {})
        return render_template("gear.html", p=p, active_pid=pid, can_save=can_save(p, can_edit), setup=setup,
                               numbers=tr.numbers(setup), yaw=tr.VALORANT_YAW)

    def tick_off(pid: int, kind: str, total) -> None:
        """Today's warm-up, training or focus is done: on the Aim page (hold _lock)."""
        rid = f"t-{kind}"
        a = _read(aim_path(pid), {})
        log = a.setdefault("log", [])
        today = date.today().isoformat()
        log[:] = [x for x in log if not (x.get("date") == today and x.get("routine") == rid)]
        log.append({"date": today, "routine": rid, "name": f"Nexus trainer {tr.PLANS.get(kind, 'Focus').lower()}",
                    "score": total, "t": time.time()})
        del log[:-MAX_LOG]
        _write(aim_path(pid), a)

    @app.post("/profiles/<int:pid>/trainer/session")
    def trainer_session(pid: int):
        """5.136.0: a smart session ended (all of it, stopped when fading, or stopped early): how it went, so the next
        one gets the right length. At least half of it ticks off today's training on the Aim page."""
        p, can_edit = view_profile(pid)
        if not can_save(p, can_edit):
            abort(403)
        b = request.get_json(silent=True) or {}
        x = sm.clean_session(b)
        if x is None:
            return jsonify(error="That session doesn't add up."), 400
        with _lock:
            d = _read(path(pid), {})
            log = d.setdefault("smart", [])
            log.append(x)
            del log[:-sm.KEEP_SESSIONS]
            _write(path(pid), d)
            if x["n"] * 2 >= x["of"]:
                tick_off(pid, "training", tr._num(b.get("score"), 0, 10**6, 0))
        return jsonify(ok=True, next=sm.suggest_minutes(log))

    @app.post("/profiles/<int:pid>/trainer/runs")
    def trainer_run(pid: int):
        p, can_edit = view_profile(pid)
        if not can_save(p, can_edit):
            abort(403)
        b = request.get_json(silent=True) or {}
        extra = extra_of(customs())
        run = tr.clean_run(b, extra)
        if run is None:
            return jsonify(error="That run doesn't add up."), 400
        at = b.get("offline_at")                              # 5.84: played offline, sent later: its own day
        if isinstance(at, (int, float)) and time.time() - 7 * 86400 < at / 1000 <= time.time():
            run["t"] = round(at / 1000, 3)
            run["d"] = datetime.fromtimestamp(at / 1000).date().isoformat()
        with _lock:
            d = _read(path(pid), {})
            res = tr.add_run(d, run)
            _write(path(pid), d)
            if res.get("is_best") and res.get("best_before") is not None:      # 5.89: a new best, to the team's Discord
                pb_post(pid, run, res)
            kind = b.get("plan_done")
            if kind in tr.PLANS or kind == "focus":                 # a whole warm-up or training: ticked off on the Aim page
                tick_off(pid, kind, tr._num(b.get("plan_score"), 0, 10**6, 0))
        row = next((x for x in tr.summary(d["runs"], extra) if x["id"] == run["s"]), {"best": None, "runs": 0})
        return jsonify(ok=True, **res, best=row["best"], runs=row["runs"])

    @app.post("/profiles/<int:pid>/trainer/sens")
    def trainer_sens(pid: int):
        p, can_edit = view_profile(pid)
        if not can_save(p, can_edit):
            abort(403)
        session = tr.clean_sens_session(request.get_json(silent=True) or {})
        if session is None:
            return jsonify(error="That sens test doesn't add up."), 400
        with _lock:
            d = _read(path(pid), {})
            ss = d.setdefault("sensfind", [])
            ss.append(session)
            del ss[:-tr.MAX_SESSIONS]
            _write(path(pid), d)
        last = d.get("sens_last", 0) if d.get("sens_last", 0) in tr.SENS_LAST else 0     # 5.135.0
        rec = tr.recommend(*tr.pick_last(ss, d.get("runs", []) if d.get("sens_normal") else None, last))
        this = tr.recommend([session])
        return jsonify(ok=True, this=this["sens"] if this else None, sens=rec["sens"], low=rec["low"], high=rec["high"],
                       edge=rec["edge"], sessions=rec["sessions"], sure=rec["sure"], parts=this["parts"] if this else {},
                       range=tr.sens_range(session), unclear=tr._unclear(session))          # 5.137.0

    def measured(d: dict) -> dict | None:
        last = d.get("sens_last", 0) if d.get("sens_last", 0) in tr.SENS_LAST else 0
        return tr.recommend(*tr.pick_last(d.get("sensfind", []), d.get("runs", []) if d.get("sens_normal") else None, last))

    def keep_psa(d: dict, res: dict) -> None:
        xs = d.setdefault("psa", [])
        xs.append(res)
        del xs[:-psa.MAX_RESULTS]

    @app.get("/profiles/<int:pid>/trainer/psa")
    def psa_live(pid: int):
        """5.162.0: the PSA method in VALORANT itself: Nexus gives the two values, you type them in and pick."""
        p, can_edit = view_profile(pid)
        if not can_save(p, can_edit):
            abort(403)
        d = _read(path(pid), {})
        done = d["psa"][-1] if request.args.get("done") and d.get("psa") else None
        rec = measured(d) if done else None
        start = tr.clean_setup({"sens": request.args.get("base", type=float)}).get("sens")   # 5.164.0: from the swipe test
        return render_template("psa_live.html", p=p, active_pid=pid, v=psa.live_view(d.get("psa_live")), done=done, rec=rec,
                               vs=psa.compare(done, rec), base=start or d.get("setup", {}).get("sens") or 0.4, start=start, dpi=d.get("setup", {}).get("dpi"))

    @app.post("/profiles/<int:pid>/trainer/psa/live")
    def psa_live_act(pid: int):
        p, can_edit = view_profile(pid)
        if not can_save(p, can_edit):
            abort(403)
        do, first, res = request.form.get("do", ""), random.choice(("low", "high")), None
        with _lock:
            d = _read(path(pid), {})
            if do == "start":
                live = psa.live_start(request.form.get("base", type=float), first)
                if live is None:
                    abort(400)
                d["psa_live"] = live
            elif do == "stop":
                d.pop("psa_live", None)
            elif psa.live_view(d.get("psa_live")):
                res = psa.live_pick(d["psa_live"], do, request.form.get("step", 0, type=int), first)
                if res:
                    keep_psa(d, res)
                    del d["psa_live"]
            _write(path(pid), d)
        if do == "stop":
            return redirect(url_for("trainer", pid=pid) + "#psa")
        return redirect(url_for("psa_live", pid=pid, done=1 if res else None))

    @app.post("/profiles/<int:pid>/trainer/psa")
    def trainer_psa(pid: int):
        """5.162.0: a finished PSA test (stats/psa.py), the sens finder by feel."""
        p, can_edit = view_profile(pid)
        if not can_save(p, can_edit):
            abort(403)
        res = psa.clean(request.get_json(silent=True))
        if res is None:
            return jsonify(error="That sens test doesn't add up."), 400
        with _lock:
            d = _read(path(pid), {})
            keep_psa(d, res)
            _write(path(pid), d)
        felt, rec = psa.summary(d["psa"]), measured(d)
        return jsonify(ok=True, this=res["sens"], aim=res.get("aim"), sens=felt["sens"], n=felt["n"],
                       measured=rec["sens"] if rec else None, compare=psa.compare({"sens": res["sens"]}, rec))

    @app.post("/profiles/<int:pid>/trainer/sens-normal")
    def trainer_sens_normal(pid: int):
        """4.69.1: let normal scenarios (played at different sens values) count for the perfect sens, or not."""
        p, can_edit = view_profile(pid)
        if not can_save(p, can_edit):
            abort(403)
        with _lock:
            d = _read(path(pid), {})
            d["sens_normal"] = request.form.get("on") == "1"
            _write(path(pid), d)
        return redirect(url_for("trainer", pid=pid) + "#sens")

    @app.post("/profiles/<int:pid>/trainer/sens-last")
    def trainer_sens_last(pid: int):
        """5.135.0: how many of the latest sens tests count for the result (0: all of the last 90 days)."""
        p, can_edit = view_profile(pid)
        if not can_save(p, can_edit):
            abort(403)
        n = request.form.get("n", type=int)
        if n not in tr.SENS_LAST:
            abort(400)
        with _lock:
            d = _read(path(pid), {})
            d["sens_last"] = n
            _write(path(pid), d)
        return redirect(url_for("trainer", pid=pid) + "#sens")

    @app.post("/profiles/<int:pid>/trainer/setup")
    def trainer_setup(pid: int):
        p, can_edit = view_profile(pid)
        if not can_save(p, can_edit):
            abort(403)
        new = tr.clean_setup(request.get_json(silent=True) or {})
        if not new:
            return jsonify(error="Nothing to save."), 400
        with _lock:
            d = _read(path(pid), {})
            setup = d.setdefault("setup", {})
            setup.update(new)
            setup["t"] = time.time()
            _write(path(pid), d)
        return jsonify(ok=True, setup=setup, numbers=tr.numbers(setup))


    # ---- 4.33: sandbox saves and removals (from the trainer page; the scenario belongs to the user or a team)
    def sb_scope(scope: str) -> str:
        if scope.startswith("team:") and scope[5:].isdigit() and int(scope[5:]) in my_teams():
            return scope
        if scope not in ("", "me"):
            abort(403)
        return "me"

    def sb_can_change(item: dict, scope: str) -> bool:
        if item["uid"] == g.user.id:
            return True
        return scope.startswith("team:") and my_teams()[int(scope[5:])].owner_id == g.user.id

    @app.post("/profiles/<int:pid>/trainer/sandbox")
    def trainer_sandbox_save(pid: int):
        view_profile(pid)
        b = request.get_json(silent=True) or {}
        if b.get("code"):
            sc, err = sbx.decode(b["code"])
        else:
            sc, err = sbx.clean(b)
        if sc is None:
            return jsonify(error=err), 400
        scope = sb_scope(str(b.get("scope") or "me"))
        if b.get("dry"):                                   # "Try it": checked and built, not saved
            item = dict(sc, id="c_try", uid=g.user.id, by="")
            return jsonify(ok=True, item=dict(sbx.to_page(item), code=sbx.code(item), scope=scope))
        sid = str(b.get("id") or "")
        old_scope = sb_scope(str(b.get("from") or scope)) if sid else scope
        with _lock:
            if sid and old_scope != scope:            # moved (e.g. shared with a team): out of the old place
                od = _read(sb_path(old_scope), {})
                it = next((x for x in od.get("items", []) if x["id"] == sid), None)
                if it is None or not sb_can_change(it, old_scope):
                    abort(404)
                od["items"] = [x for x in od["items"] if x["id"] != sid]
                _write(sb_path(old_scope), od)
                sid_keep, sid = sid, ""
            else:
                sid_keep = ""
            d = _read(sb_path(scope), {})
            if sid:
                it = next((x for x in d.get("items", []) if x["id"] == sid), None)
                if it is None or not sb_can_change(it, scope):
                    abort(404)
            elif len(d.get("items", [])) >= sbx.MAX_ITEMS:
                return jsonify(error=f"That list already has {sbx.MAX_ITEMS} scenarios: remove one first."), 400
            item = sbx.add(d, sc, g.user.id, g.user.display_name or g.user.username, sid)
            if sid_keep:                                 # keep its id, so its runs stay with it
                item["id"] = sid_keep
            _write(sb_path(scope), d)
        return jsonify(ok=True, item=dict(sbx.to_page(item), code=sbx.code(item), scope=scope))

    @app.post("/profiles/<int:pid>/trainer/sandbox/<sid>/delete")
    def trainer_sandbox_delete(pid: int, sid: str):
        view_profile(pid)
        scope = sb_scope(str((request.get_json(silent=True) or {}).get("scope") or "me"))
        with _lock:
            d = _read(sb_path(scope), {})
            it = next((x for x in d.get("items", []) if x["id"] == sid), None)
            if it is None or not sb_can_change(it, scope):
                abort(404)
            d["items"] = [x for x in d["items"] if x["id"] != sid]
            _write(sb_path(scope), d)
        return jsonify(ok=True)
