"""Player tabs "Progress" (rank over time, week by week, did the weekly focus work, clutches and
retakes), "Quiz" (decisions from your own rounds) and
"Training" (aim fundamentals, a warm-up routine with a streak, teammates to learn from,
agents to learn with a learning path)."""
from __future__ import annotations

import json
import time
from datetime import date, timedelta

from flask import abort, flash, g, jsonify, redirect, render_template, request, url_for

from ..stats import progress as prog
from ..stats import records as rec
from ..stats import roles
from ..stats import training as tr
from ..stats.aggregate import by_map, filter_rows, local_meta
from .. import atomic



def register(app, store, sr, helpers: dict) -> None:
    view_profile, team_context, owner_rows = helpers["view_profile"], helpers["team_context"], helpers["owner_rows"]
    queue_arg, queues = helpers["queue_arg"], helpers["queues"]
    cache_dir = store.data_dir / "cache"

    def teams_of(pid: int) -> list:
        return [t for t in store.teams_for_user(g.user.id) if any(m["pid"] == pid for m in t.member_list)]

    def all_rows(pid: int) -> list[dict]:
        return sorted(sr.games(pid).rows(), key=lambda r: r.get("started_at", ""), reverse=True)

    # ------------------------------------------------------------------ progress
    @app.get("/profiles/<int:pid>/progress")
    def progress(pid: int):
        p, can_edit = view_profile(pid)
        roles.load(cache_dir)
        queue = queue_arg()
        rows = filter_rows(all_rows(pid), queue)
        weeks = prog.weekly(rows, 10)
        cards = []
        for k in prog.ORDER:
            vals = [w["values"][k] for w in weeks]
            present = [v for v in vals if v is not None]
            if not present:
                continue
            top = max(present) or 1
            lo = 0 if prog.METRICS[k][2] == "pct" else min(present) * 0.8
            bars = [{"h": None if v is None else max(0.04, (v - lo) / ((top - lo) or 1)), "v": prog.fmt(k, v),
                     "label": w["label"], "games": w["games"]} for v, w in zip(vals, weeks)]
            cards.append({"key": k, "label": prog.METRICS[k][0], "trend": prog.trend(rows, k), "bars": bars,
                          "fmt": lambda v, k=k: prog.fmt(k, v), "higher": prog.METRICS[k][3]})
        # did the weekly focus work? (every team this player is in, last 6 weeks)
        checks = []
        for t in teams_of(pid):
            d = sr.team_dir(t.id) / "focus"
            for f in sorted(d.glob("*.json"), reverse=True)[:6] if d.exists() else []:
                try:
                    data = json.loads(f.read_text())
                except ValueError:
                    continue
                fp = (data.get("players") or {}).get(str(pid))
                if not fp or not fp.get("focus"):
                    continue
                ck = prog.focus_check(rows, data.get("week") or f.stem, fp)
                if ck:
                    ck.update({f"{k}_s": prog.fmt(ck["metric"], ck[k]) for k in ("before", "now", "goal")})
                checks.append({"team": t.name, "week": data.get("week") or f.stem, "focus": fp["focus"], "check": ck})
        # clutches, retakes, post-plants
        full = [r for r in rows if r.get("source") == "full"]
        cl = {str(x): [0, 0] for x in range(1, 6)}
        rt, pp = [0, 0], [0, 0]
        for r in full:
            for x, (a, w) in (r.get("clutch") or {}).items():
                if x in cl:
                    cl[x][0] += a
                    cl[x][1] += w
            for key, acc in (("retake", rt), ("postplant", pp)):
                v = r.get(key) or [0, 0]
                acc[0] += v[0]
                acc[1] += v[1]
        v3 = sum(1 for r in full if "clutch" in r)
        # rank over time (competitive only, whatever queue tab is open)
        from ..stats import rank as rk
        pts, rank_src = rk.series(rk.RankStore(sr.rank_path(pid)).load(), all_rows(pid))
        def when_with_sleep(pid_: int, rows_: list[dict]):
            """5.71: the time-of-day analysis, and the opt-in sleep log next to it."""
            from .. import docstore
            from ..stats import sessions as ses
            w = ses.analyse(rows_)
            if w:
                wl = docstore.read(sr.games(pid_).path.parent / "wellness.json", {}) or {}
                w["by_sleep"] = ses.by_sleep(rows_, wl.get("sleep") or {}) if wl.get("on") and can_edit else None   # only you
            return w
        return render_template("progress.html", p=p, active_pid=pid, queue=queue, queues=queues, tab="progress",
                               can_edit=can_edit, weeks=weeks, cards=cards, checks=checks, clutch=cl, retake=rt,
                               postplant=pp, n_full=len(full), n_v3=v3, n=len(rows),
                               rank=rk.summary(pts), rank_chart=rk.chart(pts), rank_src=rank_src,
                               when=when_with_sleep(pid, rows),
                               reports={j.match_id: j.id for j in reversed(store.jobs(pid, 500)) if j.status == "done"} if can_edit else {},
                               util=util_weeks(p, rows),
                               goal=rec.goal_progress(rec.read_goal(sr.games(pid).path.parent), pts), tiers=rk.TIERS[3:],  # 5.54
                               records=player_records(pid), days=my_days(p, rows))

    def player_records(pid: int) -> list[dict]:
        from ..stats import drills as dr
        runs = dr.read_runs(sr.games(pid).path.parent)
        rng = [r for k, v in runs.items() if k.startswith("r-") and k != dr.DAILY_ID for r in v]
        return rec.player_records(all_rows(pid), runs.get(dr.DAILY_ID, []), rng)

    def my_days(p, rows) -> list[dict]:
        """5.54: Roles day by day for this one player (his role from his teams)."""
        from ..stats import roledays as rd
        assigned = next((m.get("roles", []) for t in teams_of(p.id) for m in t.member_list if m.get("pid") == p.id), [])
        return rd.days([{"label": p.name, "pid": p.id, "kind": "starter", "rows": rows, "assigned": assigned}], limit=10)

    @app.post("/profiles/<int:pid>/rank-goal")
    def rank_goal(pid: int):
        """5.54: the rank you aim for (and by when)."""
        p, can_edit = view_profile(pid)
        if not can_edit:
            abort(403)
        g_ = rec.save_goal(sr.games(pid).path.parent, request.form.get("tier", ""), request.form.get("by", ""))
        flash(f"Goal: {g_['tier']}." if g_ else "No rank goal.", "ok")
        return redirect(url_for("progress", pid=pid) + "#rank-goal")

    def util_weeks(p, rows) -> dict | None:
        """5.52: utility over the weeks: from every game, and from the reports with a replay file."""
        from ..stats import utilweek
        from .utilreports import report_utilities
        wk = utilweek.from_rows(rows)
        rp = utilweek.from_reports(report_utilities(store, p.id), p.name)
        if not any(w["games"] for w in wk) and not rp:
            return None
        return {"rows": wk, "reports": rp, "trend": utilweek.trend([w["per_round"] for w in wk]),
                "pre_trend": utilweek.trend([w["pre_pct"] for w in rp])}

    # ------------------------------------------------------------------ quiz
    @app.route("/profiles/<int:pid>/quiz", methods=["GET", "POST"])
    def quiz(pid: int):
        from ..stats.quiz import KINDS, by_kind
        p, can_edit = view_profile(pid)
        if request.method == "POST":
            if not can_edit:
                abort(403)
            from .models import picked
            sr.submit_quiz(pid, picked(store))
            return redirect(url_for("quiz", pid=pid))
        q = sr.read_quiz(pid)
        res = q.get("results") or []
        kinds = [{"kind": k, "label": KINDS.get(k, k), "right": v[0], "total": v[1]} for k, v in by_kind(res).items()]
        kinds.sort(key=lambda x: x["right"] / max(1, x["total"]))
        from ..stats import quizagain as qa                      # 5.145.0: the ones you got wrong come back
        again = qa.due(q)
        repeat = bool(again) and request.args.get("again") == "1"
        shown = {**q, "questions": again} if repeat else q
        return render_template("quiz.html", p=p, active_pid=pid, tab="quiz", can_edit=can_edit, q=shown, repeat=repeat,
                               again_n=len(again), again_all=len(q.get("again") or []), again_next=qa.next_day(q),
                               learned=int(q.get("learned") or 0), again_url=url_for("quiz_again", pid=pid),
                               status=sr.status(f"quiz:{pid}"), results=res[-10:], kinds=kinds,
                               best=max((r["score"] / r["of"] for r in res if r.get("of")), default=None),
                               result_url=url_for("quiz_result", pid=pid), rate_url=url_for("quiz_rate", pid=pid),
                               focus_url=url_for("own_focus", pid=pid), own=sr.read_own_focus(pid))

    @app.get("/api/profiles/<int:pid>/quiz/<qid>/replay")
    def quiz_replay(pid: int, qid: str):
        """4.22: the question's round on the playback (locked at the moment until answered), and what the coach
        said about that round in your report of the match."""
        p, can_edit = view_profile(pid)
        from ..stats import quizagain as qa
        stored = sr.read_quiz(pid)
        q = next((x for x in stored.get("questions") or [] if x.get("id") == qid), None) or qa.find(stored, qid)
        if q is None or "t_ms" not in q:
            return jsonify(error="no playback for this question"), 404
        fn = app.extensions["nexus"].get("playback")
        puuid = (sr.games(pid).load() or {}).get("puuid") or ""
        try:
            data = fn(q["match_id"], focus=puuid, only={int(q["round"])}, riot_id=(p.name, p.tag)) if fn else {"rounds": {}}
        except Exception:
            data = {"rounds": {}}
        if not data.get("map") or str(q["round"]) not in {str(k) for k in data["rounds"]}:
            return jsonify(error="no playback for this round"), 404
        from .roundpage import coach_said
        coach = coach_said(store, pid, q["match_id"], int(q["round"])) if can_edit else None
        return jsonify(replay=data, round=str(q["round"]), t=int(q["t_ms"]), coach=coach)

    @app.post("/api/profiles/<int:pid>/quiz/result")
    def quiz_result(pid: int):
        p, can_edit = view_profile(pid)
        if not can_edit:
            abort(403)
        body = request.get_json(silent=True)
        q = sr.read_quiz(pid)
        if not isinstance(body, dict) or not q.get("questions"):
            return jsonify(error="no quiz"), 400
        answers = body.get("answers")
        if not isinstance(answers, list) or len(answers) != len(q["questions"]):
            return jsonify(error="answers don't match the quiz"), 400
        per = [{"kind": qq.get("kind", "?"), "ok": isinstance(a, int) and not isinstance(a, bool) and a == qq["best"]}
               for a, qq in zip(answers, q["questions"])]
        score = sum(x["ok"] for x in per)
        q.setdefault("results", []).append({"t": time.time(), "created": q.get("created"), "score": score,
                                            "of": len(q["questions"]), "answers": per})
        q["results"] = q["results"][-60:]
        from ..stats import quizagain as qa
        back = qa.note(q, [x["ok"] for x in per])                # 5.145.0
        sr.save_quiz(pid, q)
        return jsonify(ok=True, score=score, of=len(q["questions"]), back=back)

    @app.post("/api/profiles/<int:pid>/quiz/again")
    def quiz_again(pid: int):
        """5.145.0: repeated questions answered: [{"id", "text"}] (text: the option picked, their order changes)."""
        from ..stats import quizagain as qa
        p, can_edit = view_profile(pid)
        if not can_edit:
            abort(403)
        body = request.get_json(silent=True)
        items = body.get("answers") if isinstance(body, dict) else None
        if not isinstance(items, list) or not all(isinstance(x, dict) for x in items):
            return jsonify(error="no answers"), 400
        q = sr.read_quiz(pid)
        due = {x["id"] for x in qa.due(q)}
        got = [r for x in items[:qa.PER_ROUND] if x.get("id") in due and (r := qa.answer(q, str(x["id"]), str(x.get("text") or "")))]
        sr.save_quiz(pid, q)
        return jsonify(ok=True, right=sum(r["ok"] for r in got), learned=sum(r["learned"] for r in got), of=len(got))

    @app.post("/api/profiles/<int:pid>/quiz/rate")
    def quiz_rate(pid: int):
        """good / unrealistic / obvious: shapes the next quiz."""
        from ..stats.quiz import RATINGS
        p, can_edit = view_profile(pid)
        if not can_edit:
            abort(403)
        body = request.get_json(silent=True) or {}
        q = sr.read_quiz(pid)
        qq = next((x for x in q.get("questions") or [] if x.get("id") == body.get("id")), None)
        if qq is None or body.get("rating") not in RATINGS:
            return jsonify(error="unknown question or rating"), 400
        qq["rating"] = body["rating"]
        bank = [b for b in q.get("bank") or [] if not (b.get("created") == q.get("created") and b.get("id") == qq["id"])]
        bank.append({"created": q.get("created"), "id": qq["id"], "kind": qq.get("kind"), "rating": body["rating"],
                     "question": qq["question"], "best_text": qq["options"][qq["best"]]})
        q["bank"] = bank[-40:]
        sr.save_quiz(pid, q)
        return jsonify(ok=True)

    @app.route("/api/profiles/<int:pid>/own-focus", methods=["POST", "DELETE"])
    def own_focus(pid: int):
        """Your own focus for this week, picked from a quiz question or a report line."""
        p, can_edit = view_profile(pid)
        if not can_edit:
            abort(403)
        if request.method == "DELETE":
            sr.set_own_focus(pid, None)
            return jsonify(ok=True)
        body = request.get_json(silent=True) or {}
        focus = str(body.get("focus") or "").strip()[:160]
        if not focus:
            return jsonify(error="focus is empty"), 400
        src = body.get("source") if body.get("source") in ("quiz", "report") else "own"
        sr.set_own_focus(pid, {"focus": focus, "why": str(body.get("why") or "").strip()[:400], "source": src,
                               "ref": str(body.get("ref") or "")[:80]})
        return jsonify(ok=True)

    # ------------------------------------------------------------------ training
    def streak_file(pid: int):
        return store.profile_dir(pid) / "stats" / "training.json"

    def streak(pid: int) -> dict:
        """5.79: every day with practice Nexus can see counts by itself (trainer, drills, KovaaK's, deathmatch,
        callouts, sound); "Done today" is only for what it can't see (the Range)."""
        try:
            ticked = set(json.loads(streak_file(pid).read_text()).get("done", []))
        except (OSError, ValueError):
            ticked = set()
        auto = set((app.extensions["nexus"]["practice_days"](pid) if "practice_days" in app.extensions["nexus"] else {}).keys())
        done = ticked | auto
        today = date.today()
        d = today if today.isoformat() in done else today - timedelta(days=1)
        n = 0
        while d.isoformat() in done:
            n += 1
            d -= timedelta(days=1)
        last14 = [{"day": (today - timedelta(days=i)).isoformat(), "done": (today - timedelta(days=i)).isoformat() in done,
                   "label": (today - timedelta(days=i)).strftime("%a %d.%m")} for i in range(13, -1, -1)]
        return {"streak": n, "today": today.isoformat() in done, "last14": last14, "total": len(done),
                "auto_today": today.isoformat() in auto, "ticked_today": today.isoformat() in ticked}

    @app.post("/profiles/<int:pid>/training/done")
    def training_done(pid: int):
        p, can_edit = view_profile(pid)
        if not can_edit:
            abort(403)
        f = streak_file(pid)
        try:
            data = json.loads(f.read_text())
        except (OSError, ValueError):
            data = {"done": []}
        today = date.today().isoformat()
        done = set(data.get("done", []))
        done.symmetric_difference_update({today})
        data["done"] = sorted(done)[-400:]
        f.parent.mkdir(parents=True, exist_ok=True)
        atomic.write_json(f, data)
        return redirect(url_for("training", pid=pid) + "#routine")

    def team_learning(t, pid: int, rows: list[dict]) -> dict | None:
        """This player's agents to learn in one team (from the roles), each with its learning path."""
        from ..stats.style import load_pros
        from ..stats.teamroles import team_roles
        c = team_context(t)
        members = [{"label": c["byid"][m["pid"]].name, "pid": m["pid"], "kind": m["kind"],
                    "rows": c["rows_by"][m["pid"]], "assigned": m.get("roles", [])} for m in c["members"]]
        if not members:
            return None
        maps = t.map_list or [m["map"] for m in by_map([r for rs in c["rows_by"].values() for r in rs])][:7]
        res = team_roles(members, local_meta(filter_rows(owner_rows(t.owner_id), t.queue)), maps)
        me = next((x for x in res["players"] if x["pid"] == pid), None)
        if not me:
            return None
        try:
            pros = load_pros(store.get("pros_yaml"))
        except Exception:
            pros = load_pros("")
        paths = [{**tr.learn_path(a["agent"], rows, maps, pros), "why": a["why"]} for a in me.get("learn_list") or []]
        profiles = {c["byid"][m["pid"]].name: tr.aim_profile(c["rows_by"][m["pid"]]) for m in c["members"]}
        return {"team": t, "role": me.get("role_for_agent"), "paths": paths,
                "refs": tr.team_refs(c["byid"][pid].name if pid in c["byid"] else "", profiles)}

    @app.get("/profiles/<int:pid>/training")
    def training(pid: int):
        p, can_edit = view_profile(pid)
        roles.load(cache_dir)
        rows = all_rows(pid)
        from ..stats.quiz import KINDS, by_kind
        a = tr.aim_profile(rows)
        diag = tr.diagnose(a) + tr.quiz_diag(by_kind(sr.read_quiz(pid).get("results") or []), KINDS)
        teams = [x for x in (team_learning(t, pid, rows) for t in teams_of(pid)) if x]
        return render_template("training.html", p=p, active_pid=pid, queue="all", queues=queues, tab="training",
                               can_edit=can_edit, a=a, diag=diag, routine=tr.routine(diag), st=streak(pid), teams=teams,
                               close_m=tr.CLOSE_M, long_m=tr.LONG_M, own=sr.read_own_focus(pid),
                               focus_url=url_for("own_focus", pid=pid))
