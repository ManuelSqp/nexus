"""4.99: motivation and development. The role quiz (stats/rolequiz.py: your answers, your games, your team's open
roles), badges (stats/badges.py), the team's player cards, and the team's weekly letter (what happened, what's next,
also to Discord on Mondays)."""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, datetime, timedelta

from flask import flash, g, redirect, render_template, request, url_for

from ..stats import agentquiz as aq
from ..stats import badges as bd
from ..stats import drills as dr
from ..stats import lineups as lu
from ..stats import rolequiz as rq
from ..stats import teamroles as trl
from .aim import _read, _write

OPEN_ROLES = ["Entry", "Second entry", "Lurker", "Anchor", "Support", "IGL"]


def register(app, store, sr, view_profile, get_team) -> None:
    ext = app.extensions["nexus"]

    def sdir(pid: int):
        return sr.games(pid).path.parent

    def teams_of(pid: int) -> list:
        return [t for t in store.all_teams() if any(m.get("pid") == pid for m in t.member_list)]

    def agents_for(role: str) -> list[str]:
        out = []
        for cls in trl.ROLE_AGENTS.get(role, []):
            for a in trl.FALLBACK_AGENTS.get(cls, []):
                if a not in out:
                    out.append(a)
        return out[:6]

    def is_me(p) -> bool:
        """5.3.2: a quiz is taken by the player himself: his Nexus account is linked to him in a team, or his in-game
        name (Account) is this player's Riot ID. Others only see his result."""
        u = g.user
        if (u.display_name or "").strip().lower() == f"{p.name}#{p.tag}".lower():
            return True
        return any(m.get("pid") == p.id and m.get("user_id") == u.id for t in teams_of(p.id) for m in t.member_list)

    # ------------------------------------------------------------------ the role quiz
    @app.route("/profiles/<int:pid>/role-quiz", methods=["GET", "POST"])
    def role_quiz(pid: int):
        """4.99.1: one question at a time; the run (seed, answers so far) is kept until the last answer."""
        p, _can_edit = view_profile(pid)
        can_edit = is_me(p)
        f = sdir(pid) / "role_quiz.json"
        saved = _read(f, {})
        answers = saved.get("answers") or {}
        run = saved.get("run") if isinstance(saved.get("run"), dict) else None
        if request.method == "POST" and can_edit:
            act = request.form.get("act", "")
            if act == "start":
                saved["run"] = {"seed": rq.new_seed(), "answers": {}}
            elif act == "stop":
                saved.pop("run", None)
            elif run is not None and act == "back":
                ra = dict(run.get("answers") or {})
                if ra:
                    ra.pop(list(ra)[-1])
                run["answers"] = ra
            elif run is not None and act == "answer":
                ra = dict(run.get("answers") or {})
                q = rq.next_question(ra, run["seed"])
                chosen = []                                   # 5.1: one or more options
                for v in request.form.getlist("a"):
                    try:
                        chosen.append(int(v))
                    except ValueError:
                        pass
                chosen = rq.picks(chosen, len(q["a"])) if q is not None else []
                if q is not None and request.form.get("q") == q["id"] and chosen:
                    ra[q["id"]] = chosen if len(chosen) > 1 else chosen[0]
                run["answers"] = ra
                if rq.next_question(ra, run["seed"]) is None:            # that was the last one
                    _write(f, {"answers": ra, "at": datetime.now().isoformat(timespec="seconds")})
                    return redirect(url_for("role_quiz", pid=pid) + "#result")
            _write(f, saved)
            return redirect(url_for("role_quiz", pid=pid) + ("#quiz" if act in ("start", "answer", "back") else ""))
        res = None
        if answers and run is None:
            rows = sr.games(pid).rows()
            m = trl.metrics(rows)
            taken = {r for t in teams_of(pid) for mm in t.member_list if mm.get("pid") != pid for r in mm.get("roles", [])}
            open_roles = [r for r in OPEN_ROLES if r not in taken] if teams_of(pid) else []
            res = rq.result(answers, trl.scores(m), open_roles, m, agents_for)
            res["ask"] = url_for("ask_coach", pid=pid, q=rq.coach_question(res))
            res["describe"] = {r: trl.DESCRIPTION.get(r, "") for r in rq.ROLES}
        cur = None
        if run is not None and can_edit:
            ra = run.get("answers") or {}
            q = rq.next_question(ra, run["seed"])
            if q is not None:
                cur = {"q": q, "opts": rq.options(q, run["seed"]), "n": len(ra) + 1, "of": rq.TOTAL,
                       "pct": round(100 * len(ra) / rq.TOTAL)}
        return render_template("role_quiz.html", p=p, active_pid=pid, res=res, cur=cur, can_edit=can_edit,
                               total=rq.TOTAL, bank=len(rq.BANK))

    # ------------------------------------------------------------------ 5.3: the agent quiz
    def my_classes(pid: int) -> tuple[list[str], str, str | None]:
        """The agent roles to suggest from: (classes, where from, role). The team's Main / Also first (Roles page),
        else the role quiz's top role, else all of them."""
        for t in teams_of(pid):
            m = next((x for x in t.member_list if x.get("pid") == pid), None)
            allowed, _main, src = trl.class_plan(m or {})
            if allowed:
                return allowed, ("team" if src == "set" else "team role"), (m.get("roles") or [None])[0]
        saved = _read(sdir(pid) / "role_quiz.json", {})
        if saved.get("answers"):
            le = rq.lean(saved["answers"])
            top = max(le, key=le.get)
            return list(trl.ROLE_AGENTS.get(top, [])), "role quiz", top
        return [], "", None

    @app.route("/profiles/<int:pid>/agent-quiz", methods=["GET", "POST"])
    def agent_quiz(pid: int):
        p, _can_edit = view_profile(pid)
        can_edit = is_me(p)
        classes, src, role = my_classes(pid)
        f = sdir(pid) / "agent_quiz.json"
        saved = _read(f, {})
        answers = saved.get("answers") or {}
        run = saved.get("run") if isinstance(saved.get("run"), dict) else None
        if request.method == "POST" and can_edit:
            act = request.form.get("act", "")
            if act == "start":
                saved["run"] = {"seed": aq.new_seed(), "answers": {}}
            elif act == "stop":
                saved.pop("run", None)
            elif run is not None and act == "back":
                ra = dict(run.get("answers") or {})
                if ra:
                    ra.pop(list(ra)[-1])
                run["answers"] = ra
            elif run is not None and act == "answer":
                ra = dict(run.get("answers") or {})
                q = aq.next_question(ra, run["seed"], classes)
                chosen = []
                for v in request.form.getlist("a"):
                    try:
                        chosen.append(int(v))
                    except ValueError:
                        pass
                chosen = rq.picks(chosen, len(q["a"])) if q is not None else []
                if q is not None and request.form.get("q") == q["id"] and chosen:
                    ra[q["id"]] = chosen if len(chosen) > 1 else chosen[0]
                run["answers"] = ra
                if aq.next_question(ra, run["seed"], classes) is None:
                    _write(f, {"answers": ra, "at": datetime.now().isoformat(timespec="seconds")})
                    return redirect(url_for("agent_quiz", pid=pid) + "#result")
            _write(f, saved)
            return redirect(url_for("agent_quiz", pid=pid) + ("#quiz" if act in ("start", "answer", "back") else ""))
        from ..stats import roles as agent_roles
        agent_roles.load(store.data_dir / "cache")             # new agents from valorant-api.com
        res = None
        if answers and run is None:
            games: dict = {}
            for r in sr.games(pid).rows():
                g = games.setdefault(r["agent"], {"n": 0, "w": 0})
                g["n"] += 1
                g["w"] += 1 if r.get("won") else 0
            for g in games.values():
                g["wr"] = g["w"] / g["n"] if g["n"] else None
            res = aq.result(answers, classes, games)
            res["ask"] = url_for("ask_coach", pid=pid, q=aq.coach_question(res, role))
        cur = None
        if run is not None and can_edit:
            ra = run.get("answers") or {}
            q = aq.next_question(ra, run["seed"], classes)
            of = min(aq.TOTAL, len(aq.eligible(classes)))
            if q is not None:
                cur = {"q": q, "opts": aq.options(q, run["seed"]), "n": len(ra) + 1, "of": of,
                       "pct": round(100 * len(ra) / of)}
        return render_template("agent_quiz.html", p=p, active_pid=pid, res=res, cur=cur, can_edit=can_edit,
                               classes=classes, src=src, role=role, total=min(aq.TOTAL, len(aq.eligible(classes))))

    # ------------------------------------------------------------------ badges
    def counts(pid: int) -> dict:
        days = ext["practice_days"](pid) if "practice_days" in ext else {}
        st = ext["practice_streak"](pid) if "practice_streak" in ext else {"best": 0}
        base = sdir(pid)
        runs = dr.read_runs(base)
        try:
            goals = sum(1 for x in sr.goals(pid).load() if x.get("state") == "reached")
        except Exception:
            goals = 0
        evs = 0
        if "evenings" in ext:
            for t in teams_of(pid):
                evs += len(ext["evenings"](t.id))
        return {"streak": st.get("best", 0), "practice": len(days),
                "trainer": len(_read(base / "trainer.json", {}).get("runs", [])),
                "drills": sum(len(v or []) for v in runs.values()), "walk": bd.walked(runs),
                "lineups": len(lu.read(base)), "goals": goals, "games": len(sr.games(pid).rows()), "evenings": evs}

    def badges_of(pid: int, notify: bool = True) -> list[dict]:
        out = bd.badges(counts(pid))
        f = sdir(pid) / "badges.json"
        before = _read(f, {}).get("levels")
        levels = {b["id"]: b["level"] for b in out}
        if before is None:                                   # the first time: no flood of "new badge"
            _write(f, {"levels": levels})
            return out
        new = bd.new_ones(before, out)
        if new:
            _write(f, {"levels": levels})
            if notify:
                from . import push
                for b in new[:3]:
                    push.send(store, g.user.id, f"New badge: {b['name']} ({b['level']})", f"{b['n']} {b['what']}.",
                              url=url_for("badges_page", pid=pid), kind="report")
        return out
    ext["badges_of"] = badges_of

    @app.get("/profiles/<int:pid>/badges")
    def badges_page(pid: int):
        p, can_edit = view_profile(pid)
        return render_template("badges.html", p=p, active_pid=pid, badges=badges_of(pid, notify=can_edit))

    # ------------------------------------------------------------------ player cards
    def card(t, m: dict) -> dict:
        p = store.profile(m["pid"])
        rows = sr.games(m["pid"]).rows()
        by_agent: dict = defaultdict(lambda: [0, 0])
        by_map: dict = defaultdict(lambda: [0, 0])
        for r in rows:
            by_agent[r.get("agent") or "?"][0] += 1
            by_agent[r.get("agent") or "?"][1] += r.get("won") or 0
            by_map[r.get("map") or "?"][0] += 1
            by_map[r.get("map") or "?"][1] += r.get("won") or 0
        agents = [{"name": a, "games": v[0], "win": round(100 * v[1] / v[0])} for a, v in by_agent.items()]
        agents.sort(key=lambda x: -x["games"])
        maps = [{"name": k, "games": v[0], "win": round(100 * v[1] / v[0])} for k, v in by_map.items() if v[0] >= 3]
        maps.sort(key=lambda x: (-x["win"], -x["games"]))
        m_ = trl.metrics(rows)
        sc = trl.scores(m_)
        prim = sorted(((r, sc[r]["score"]) for r in trl.PRIMARY if r in sc), key=lambda x: -x[1])
        n = len(rows)
        k = sum(r.get("kills") or 0 for r in rows)
        d = sum(r.get("deaths") or 0 for r in rows)
        rnds = sum(r.get("rounds") or 0 for r in rows) or 1
        shots = [sum((r.get("shots") or [0, 0, 0])[i] for r in rows) for i in range(3)]
        try:
            bdg = ext["badges_of"](m["pid"], notify=False)
        except Exception:
            bdg = []
        role = (m.get("roles") or [None])[0]
        watch = []
        for key, label, _up in rq.WATCH.get(role or (prim[0][0] if prim else ""), []):
            v = m_.get(key)
            if v is not None:
                watch.append(f"{v:.2f} {label}" if key == "apr" else f"{v:.0%} {label}")
        return {"pid": m["pid"], "name": p.riot_id if p else "?", "kind": m.get("kind"), "roles": m.get("roles") or [],
                "games": n, "agents": agents[:3], "maps": maps[:3], "worst_map": maps[-1] if len(maps) > 3 else None,
                "acs": round(sum((r.get("acs") or 0) * (r.get("rounds") or 0) for r in rows) / rnds) if n else None,
                "kd": round(k / d, 2) if d else None, "hs": round(100 * shots[0] / sum(shots)) if sum(shots) else None,
                "strong": prim[:2], "weak": prim[-2:][::-1] if len(prim) > 3 else [], "watch": watch,
                "gold": sum(1 for b in bdg if b["level"] == "gold"), "silver": sum(1 for b in bdg if b["level"] == "silver")}

    @app.get("/teams/<int:tid>/cards")
    def team_cards(tid: int):
        t = get_team(tid)
        cards = [card(t, m) for m in t.member_list if store.profile(m["pid"])]
        return render_template("team_cards.html", t=t, tab="cards", premier_status=None, cards=cards)

    # ------------------------------------------------------------------ the team's letter
    def letter(t, today: date | None = None) -> dict:
        today = today or date.today()
        since = (today - timedelta(days=7)).isoformat()
        pj = ext.get("premier")
        played = [r for r in (pj.reviews(t.id) if pj else []) if (r.get("started_at") or "")[:10] >= since]
        evs = [e for e in (ext["evenings"](t.id) if "evenings" in ext else []) if (e.get("started_at") or "")[:10] >= since]
        tags = Counter(x for e in evs for r in e.get("rounds") or [] for x in r.get("tags") or [])
        prac = []
        for m in t.member_list:
            p = store.profile(m["pid"])
            if not p:
                continue
            days = ext["practice_days"](m["pid"]) if "practice_days" in ext else {}
            n = sum(1 for d in days if d >= since)
            st = ext["practice_streak"](m["pid"])["now"] if "practice_streak" in ext else 0
            prac.append({"name": p.riot_id.split("#")[0], "days": n, "streak": st})
        prac.sort(key=lambda x: -x["days"])
        ws = ext.get("week_strat")
        try:
            wstrat = ws(t) if ws else None
        except Exception:
            wstrat = None
        nxt = []
        if "avail_cols" in ext:
            cols = [c for c in ext["avail_cols"](t, None, 8) if c["kind"] != "practice" and (c["kind"] != "match" or c.get("ours"))]
            sums, _m, _ = ext["avail_sums"](t, cols[:4])
            nxt = [{"what": f"{s.get('what')} {s.get('label')}{(' ' + s['time']) if s.get('time') else ''}",
                    "map": s.get("map"), "yes": len(s.get("yes") or []), "unknown": [x["name"] for x in s.get("unknown") or []]}
                   for s in sums]
        from ..stats.matchreview import TAG_TEXT
        return {"week": today.isocalendar()[1], "played": played, "won": sum(1 for r in played if r.get("won")),
                "evenings": len(evs), "tags": [(TAG_TEXT.get(k, k), n) for k, n in tags.most_common(3)],
                "practice": prac, "strat": wstrat, "next": nxt}

    def letter_text(t, L: dict, link: str = "") -> str:
        out = [f"📬 **{t.name}: the week {L['week']}**"]
        if L["played"]:
            out.append(f"**Played:** {L['won']}–{len(L['played']) - L['won']} · " + ", ".join(
                f"{r.get('map')} {r.get('score')}" for r in L["played"][:6]))
        else:
            out.append("**Played:** no Premier match last week.")
        if L["evenings"]:
            out.append(f"**Reviewed:** {L['evenings']} evening{'s' if L['evenings'] != 1 else ''}"
                       + (": " + "; ".join(f"{a} ({n})" for a, n in L["tags"]) if L["tags"] else ""))
        if L["practice"]:
            out.append("**Practice (days):** " + ", ".join(f"{x['name']} {x['days']}" + (f" 🔥{x['streak']}" if x["streak"] >= 3 else "")
                                                         for x in L["practice"]))
        if L["strat"]:
            out.append(f"**Strat of the week:** {L['strat']['name']} ({L['strat']['map']})")
        for x in L["next"]:
            out.append(f"**{x['what']}**" + (f" on {x['map']}" if x.get("map") else "") + f": {x['yes']}/5"
                       + (f", no answer: {', '.join(x['unknown'])}" if x["unknown"] else ""))
        if link:
            out.append(link)
        return "\n".join(out)[:1900]

    def post_letter(t) -> None:
        site = (store.get("site_url") or "").rstrip("/")
        text = letter_text(t, letter(t), f"{site}/teams/{t.id}/letter" if site else "")
        send = ext.get("discord_send")
        if send and send(t, text):
            return
        url = t.discord_info.get("prep_url") or t.discord_info.get("focus_url")
        if not url:
            raise RuntimeError("Add a Discord webhook (or the bot) under the team's ⚙ Settings first.")
        from ..discord import post as dpost
        dpost(url, text)

    @app.get("/teams/<int:tid>/letter")
    def team_letter(tid: int):
        t = get_team(tid)
        return render_template("team_letter.html", t=t, tab="letter", premier_status=None, L=letter(t),
                               auto=bool(t.sync_info.get("letter_auto")))

    @app.post("/teams/<int:tid>/letter")
    def team_letter_post(tid: int):
        t = get_team(tid, manage=True)
        if request.form.get("action") == "auto":
            info = t.sync_info
            info["letter_auto"] = not info.get("letter_auto")
            store.update_team(tid, sync=info)
            flash("The letter goes to Discord every Monday at 10:00." if info["letter_auto"] else "No letter on Mondays.", "ok")
        else:
            try:
                post_letter(t)
                flash("Posted the letter to Discord.", "ok")
            except Exception as e:
                flash(f"Discord: {e}", "error")
        return redirect(url_for("team_letter", tid=tid))

    def tick_letter(now: datetime | None = None) -> list[int]:
        now = now or datetime.now()
        if now.weekday() != 0 or now.hour < 10:
            return []
        wk = now.strftime("%G-W%V")
        done = []
        for t in store.all_teams():
            info = t.sync_info
            if not info.get("letter_auto") or info.get("letter_week") == wk:
                continue
            info["letter_week"] = wk
            store.update_team(t.id, sync=info)
            try:
                with app.test_request_context(base_url=store.get("site_url") or "http://localhost"):
                    post_letter(t)
                done.append(t.id)
            except Exception:
                app.logger.exception("team letter")
        return done
    ext.setdefault("ticks", []).append(tick_letter)
    ext["team_letter"] = letter
