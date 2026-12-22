"""Team › Practice › Practice plan: this week's practice sessions, made from the team's habits,
the week's map, its strats and lineups, and the newest review. Anyone in the team can tick items off
and add their own; the owner sets days and time, makes it again and posts it to Discord."""
from __future__ import annotations

import json
import re
from datetime import date, datetime, timedelta

from flask import abort, flash, g, jsonify, redirect, render_template, request, url_for

from ..stats import habits as hb
from ..stats import practice as pr
from ..stats.weekly import week_id


def register(app, store, sr, get_team) -> None:
    def cfg_of(t) -> dict:
        c = dict(pr.DEFAULT)
        c.update((t.sync_info.get("practice") or {}))
        return c

    def path(tid: int, week: str):
        return sr.team_dir(tid) / "practice" / f"{week}.json"

    def read(tid: int, week: str) -> dict | None:
        try:
            return json.loads(path(tid, week).read_text())
        except (OSError, ValueError):
            return None

    def write(tid: int, plan: dict) -> None:
        p = path(tid, plan["week"])
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(plan, ensure_ascii=False))
        tmp.replace(p)

    def context(t) -> dict:
        from ..stats import losses as lo
        ext = app.extensions["nexus"]
        m = ext["week_map"](t) if "week_map" in ext and t.premier_info.get("tag") else None
        m = m or (list(t.map_list)[0] if t.map_list else None)
        strats = {"attack": [], "defense": []}
        for s in store.strats(t.id):
            if s["map"] == m and s["side"] in strats:
                strats[s["side"]].append(s["name"])
        lineups: dict[str, int] = {}
        for r in (store.lineups(t.id, m) if m else []):
            lineups[r["agent"]] = lineups.get(r["agent"], 0) + 1
        members, personal = {}, {}
        for mm in t.member_list:
            if mm.get("kind") != "starter":
                continue
            p = store.profile(mm["pid"])
            if not p:
                continue
            h = hb.track(sr.games(p.id).rows())
            members[p.name] = h
            personal[p.name] = [{"title": x["title"], "drill": x["drill"], "status": x["status_text"]} for x in h.get("problems", [])[:2]]
        review = None
        pj = ext.get("premier")
        if pj:
            rv = pj.reviews(t.id)
            if rv:
                r = rv[0]
                review = {"title": f"the {r.get('map', '')} review vs {r.get('opponent', '')}".replace("  ", " "),
                          "url": url_for("team_review_page", tid=t.id, match_id=r.get("match_id", ""))}
        f = sr.read_focus(t.id) or {}
        focus = any(v.get("focus") for v in (f.get("players") or {}).values())
        from .availability import DEFAULT_DAYS
        brief = t.sync_info.get("brief") or {}
        return {"map": m, "strats": strats, "lineups": lineups, "habits": pr.team_habits(members), "personal": personal,
                "review": review, "match_days": brief.get("days") or DEFAULT_DAYS, "focus": focus, "evening": evening_items(t),
                "warmup": (ext.get("aim") or {}).get("team_routine", lambda _t: None)(t), "drills": player_drills(t, m),
                "losses": lo.items(losses_cached(t))}

    def losses_of(t) -> dict | None:
        """5.151.0: what the last lost matches of three or more of you were lost on (stats/losses.py)."""
        from .. import timeline
        from ..analysis import findings as fnd
        from ..stats import losses as lo
        fn = app.extensions["nexus"].get("team_data")
        if not fn:
            return None
        found = lambda m, team: fnd.as_dicts(fnd.find(timeline.of(m), team))      # noqa: E731
        try:
            return lo.analyse(fn(t)["matches"], found)
        except Exception:                                    # noqa: BLE001 (the plan works without it)
            app.logger.exception("losses for the practice plan")
            return None

    def losses_cached(t) -> dict | None:
        tc = app.extensions["nexus"].get("team_cached")
        return tc("losses", t, None, lambda: losses_of(t)) if tc else losses_of(t)

    def add_losses(t) -> int:
        """Put the items from the last losses on this week's practice days still to come -> how many."""
        from ..stats import losses as lo
        plan = read(t.id, week_id()) or make(t, week_id())
        have = {it["title"] for d in plan["days"] for it in d["items"]}
        days = [d for d in plan["days"] if d["date"] >= date.today().isoformat()]
        n = 0
        for i, x in enumerate(x for x in lo.items(losses_cached(t)) if x["title"] not in have):
            if not days:
                break
            its = days[min(i, len(days) - 1)]["items"]
            its.insert(1 if its else 0, {"id": pr._id(), "kind": "loss", "title": x["title"], "detail": x["detail"], "minutes": x["minutes"],
                                         "who": "team", "link": "losses", "done": False})
            n += 1
        write(t.id, plan)
        return n

    def player_drills(t, m: str | None) -> list[dict]:
        """4.70: each starter's drill for the week: his open goal, else the drill that slipped most, else the match
        warm-up on the week's map, else the daily warm-up."""
        from urllib.parse import quote
        from ..stats import drillgoals as dg, drills as dr
        out = []
        for mm in t.member_list:
            if mm.get("kind") != "starter":
                continue
            p = store.profile(mm["pid"])
            if not p:
                continue
            sd_ = sr.games(p.id).path.parent
            runs_ = dr.read_runs(sd_)
            open_ = [x for x in dg.status(dg.read(sd_), runs_) if not x["reached"]]
            week = dr.weekly(runs_)
            base = f"/profiles/{p.id}/aim"
            if open_:
                x = open_[0]
                out.append({"pid": p.id, "name": p.name, "drill": x["drill"], "label": x["label"],
                            "why": f"his goal: {dg.text(x)}", "link": base + "/maps#am-goals"})
            elif week["worse"]:
                d = week["worse"][0]
                out.append({"pid": p.id, "name": p.name, "drill": d["id"], "label": dr.drill_name(d),
                            "why": f"slipped: {dr.change_text(d)}", "link": base + "/maps#am-week"})
            elif m:
                out.append({"pid": p.id, "name": p.name, "drill": f"*map:{m}", "label": f"Match warm-up on {m}",
                            "why": "the week's map", "link": f"{base}/warmup?map={quote(m)}&tid={t.id}"})
            else:
                out.append({"pid": p.id, "name": p.name, "drill": "*", "label": "Daily warm-up",
                            "why": "10 minutes of his drills", "link": f"{base}/warmup"})
        return out

    def sync_drills(t, plan: dict) -> bool:
        """4.70: the drill items tick themselves: sessions played since the plan's week began. -> changed"""
        from ..stats import drills as dr
        changed = "drills" not in plan
        if changed:                                  # a plan from before 4.70: add them now
            plan["drills"] = pr.drill_items(player_drills(t, plan.get("map")))
        since = datetime.fromisoformat(plan["start"]).timestamp()
        for it in plan["drills"]:
            n = pr.drill_count(dr.read_runs(sr.games(it["pid"]).path.parent), it["drill"], since)
            done = n >= it["sessions"]
            if n != it.get("count") or done != it.get("done"):
                it["count"], it["done"] = n, done
                changed = True
        return changed

    def evening_items(t) -> list[dict]:
        """Items from the newest review evening sent to the plan in the last 8 days (kept when the plan is made again)."""
        fn = ext_evenings()
        if fn is None:
            return []
        now = datetime.now().timestamp()
        for ev in fn(t.id):
            if ev.get("plan_items") and now - float(ev.get("planned_at") or 0) < 8 * 86400:
                return [dict(x, evening=ev["id"], url=url_for("team_evening_session", tid=t.id, sid=ev["id"]) + "#summary")
                        for x in ev["plan_items"]]
        return []

    def ext_evenings():
        return app.extensions["nexus"].get("evenings")

    def add_evening(t, ev: dict) -> int:
        """Put a review evening's items on the next practice day of this week (today counts); returns how many."""
        week = week_id()
        plan = read(t.id, week) or make(t, week)
        today = date.today().isoformat()
        day = next((d for d in plan["days"] if d["date"] >= today), None)
        if day is None:
            return 0
        have = {(it.get("evening"), it["title"]) for d in plan["days"] for it in d["items"]}
        n = 0
        for x in ev.get("plan_items") or []:
            if (ev["id"], x["title"]) in have:
                continue
            day["items"].insert(1 if day["items"] else 0, {
                "id": pr._id(), "kind": "evening", "title": x["title"][:100], "detail": x.get("detail", "")[:400],
                "minutes": int(x.get("minutes") or 15), "who": x.get("who") or "team", "evening": ev["id"],
                "link": url_for("team_evening_session", tid=t.id, sid=ev["id"]) + "#summary", "done": False})
            n += 1
        write(t.id, plan)
        # a plan made just now already has them (the evening's items go into every new plan for 8 days)
        return sum(1 for d in plan["days"] for it in d["items"] if it.get("evening") == ev["id"])

    app.extensions["nexus"]["practice_add"] = add_evening

    def make(t, week: str) -> dict:
        plan = pr.build(week, pr.monday(), cfg_of(t), context(t))
        write(t.id, plan)
        return plan

    def links(t, plan: dict) -> dict:
        m = plan.get("map")
        me = (app.extensions["nexus"].get("aim") or {}).get("card", lambda *_: None)(t, g.user.id)
        return {"brief": url_for("team_match", tid=t.id) if m else "", "habits": "", "losses": "#losses",
                "aim": url_for("aim", pid=me["pid"]) + "#warmup" if me else "",
                "strats": url_for("team_strats", tid=t.id) + (f"#map-{m}" if m else ""),
                "lineups": url_for("team_lineups", tid=t.id, map=m) if m else url_for("team_lineups", tid=t.id)}

    def loss_pids(t, ld: dict | None) -> dict[str, int]:
        """{match id: a team player who was in it}, to open its rounds."""
        ids = {x["id"] for x in (ld or {}).get("matches") or []}
        out: dict[str, int] = {}
        for m in t.member_list:
            if store.profile(m["pid"]) is None or not ids - set(out):
                continue
            for mid in ids & set(sr.games(m["pid"]).load()["games"]):
                out.setdefault(mid, m["pid"])
        return out

    @app.get("/teams/<int:tid>/practice")
    def team_practice(tid: int):
        t = get_team(tid)
        week = week_id()
        plan = read(tid, week) or make(t, week)
        if sync_drills(t, plan):                                     # 4.70: the drills tick themselves
            write(t.id, plan)
        done, total = pr.progress(plan)
        pids = {store.profile(m["pid"]).name: m["pid"] for m in t.member_list if store.profile(m["pid"])}
        try:
            ahead = week_of(t, start=0)                              # 4.82: today and the 6 days after
        except Exception:
            ahead = []
        ws = app.extensions["nexus"].get("week_strat")                 # 4.96: the strat to drill this week
        try:
            wstrat = ws(t) if ws else None
        except Exception:
            wstrat = None
        ext = app.extensions["nexus"]
        streaks = []                                                   # 5.67: everyone's practice streak
        for m in t.member_list:
            pr_ = store.profile(m["pid"])
            if pr_ is None or "practice_streak" not in ext:
                continue
            s = ext["practice_streak"](m["pid"])
            streaks.append({"name": pr_.name, "now": s["now"], "best": s["best"], "today": s["today"], "last": s["last28"][-14:],
                            "days14": sum(1 for d in s["last28"][-14:] if d["what"])})
        streaks.sort(key=lambda x: (-x["now"], -x["days14"], x["name"].lower()))
        from ..stats import losses as lo                                # 5.151.0
        ld = losses_cached(t)
        have = {it["title"] for d in plan["days"] for it in d["items"]}
        return render_template("team_practice.html", losses=ld, loss_pids=loss_pids(t, ld),
                               loss_new=[x for x in lo.items(ld) if x["title"] not in have],
                               loss_day=any(d["date"] >= date.today().isoformat() for d in plan["days"]),
                               t=t, tab="practice", premier_status=None, plan=plan, cfg=cfg_of(t), ahead=ahead,
                               streaks=streaks, playlists=t.sync_info.get("playlists") or [], maps=list(t.map_list),
                               callout_board=ext["callout_board"](t) if "callout_board" in ext else [],          # 5.75
                               month_map=ext["month_map"](t) if "month_map" in ext else "", my_pid=next((x["pid"] for x in t.member_list if (store.profile(x["pid"]) and store.profile(x["pid"]).owner_id == g.user.id)), None),
                               month_strats=[s for s in store.strats(t.id) if s["map"] == (ext["month_map"](t) if "month_map" in ext else "")],
                               crosshairs=[(m["pid"], (store.profile(m["pid"]).name if store.profile(m["pid"]) else "?"),
                                            (t.sync_info.get("crosshairs") or {}).get(str(m["pid"])) or {},
                                            bool(g.team_owner or (store.profile(m["pid"]) and store.profile(m["pid"]).owner_id == g.user.id)
                                                 or m.get("user_id") == g.user.id)) for m in t.member_list],   # 5.81
                               wstrat=wstrat, pool=app.extensions["nexus"]["pool_view"](t) if "pool_view" in app.extensions["nexus"] else None,
                               cal=cal_url(t),
                               weekday=pr.WEEKDAY, done=done, total=total, links=links(t, plan), pids=pids, today_iso=date.today().isoformat(),
                               discord=bool(t.discord_info.get("focus_url") or t.discord_info.get("prep_url")),
                               my_pids={p.id for p in store.profiles(g.user.id)})

    @app.post("/teams/<int:tid>/crosshairs")
    def team_crosshairs(tid: int):
        """5.81: the team's crosshair codes (VALORANT › Settings › Crosshair › Export): one click to copy."""
        import re as _re
        t = get_team(tid)
        try:
            pid = int(request.form.get("pid", ""))
        except ValueError:
            abort(400)
        m = next((x for x in t.member_list if x["pid"] == pid), None)
        p = store.profile(pid) if m else None
        if p is None or not (g.team_owner or p.owner_id == g.user.id or m.get("user_id") == g.user.id):
            abort(403)
        code = " ".join(request.form.get("code", "").split())[:400]
        if code and not _re.fullmatch(r"[0-9A-Za-z;.\-]+", code):
            flash("That doesn't look like a crosshair code (VALORANT › Settings › Crosshair › Export).", "error")
            return redirect(url_for("team_practice", tid=tid) + "#crosshairs")
        info = t.sync_info
        cx = info.setdefault("crosshairs", {})
        if code:
            cx[str(pid)] = {"code": code, "note": request.form.get("note", "").strip()[:40]}
        else:
            cx.pop(str(pid), None)
        store.update_team(tid, sync=info)
        return redirect(url_for("team_practice", tid=tid) + "#crosshairs")

    @app.post("/teams/<int:tid>/playlists")
    def team_playlists(tid: int):
        """5.67: the coach's drill playlists: a name, for everyone or one player, a map's walk and lineups, and each
        player's own drills from his last 5 matches."""
        import re as _re
        import secrets as _secrets
        t = get_team(tid, manage=True)
        info = t.sync_info
        lists = list(info.get("playlists") or [])
        if request.form.get("act") == "remove":
            lists = [x for x in lists if x.get("id") != request.form.get("id")]
        else:
            name = (request.form.get("name") or "").strip()[:60]
            try:
                who = int(request.form.get("for") or 0)
            except ValueError:
                abort(400)
            if who and not any(m["pid"] == who for m in t.member_list):
                abort(400)
            mp = request.form.get("map") or ""
            items = ["mine5"] if request.form.get("mine5") else []
            if mp in t.map_list and _re.fullmatch(r"[A-Za-z' ]{2,24}", mp):
                items += [f"{k}@{mp}" for k in ("walk", "lineup") if request.form.get(k)]
            if not name or not items:
                flash("Give the playlist a name and pick at least one thing in it.", "error")
                return redirect(url_for("team_practice", tid=tid) + "#playlists")
            if len(lists) >= 20:
                flash("20 playlists at most: remove an old one first.", "error")
                return redirect(url_for("team_practice", tid=tid) + "#playlists")
            lists.append({"id": _secrets.token_hex(4), "name": name, "for": who, "items": items,
                          "by": g.user.display_name or g.user.username})
            flash("Playlist added: it shows on the players' Today page.", "ok")
        info["playlists"] = lists
        store.update_team(tid, sync=info)
        return redirect(url_for("team_practice", tid=tid) + "#playlists")

    def add_item(t, day: str, title: str, detail: str = "", minutes=15) -> str:
        """Your own item on a day of this week's plan. -> "" or what's wrong"""
        week = week_id()
        plan = read(t.id, week) or make(t, week)
        d = next((d for d in plan["days"] if d["date"] == day), None)
        if d is None:
            return "unknown day"
        title = str(title or "").strip()[:100]
        if not title:
            return "the item needs a name"
        try:
            minutes = max(0, min(240, int(minutes or 15)))
        except (TypeError, ValueError):
            minutes = 15
        d["items"].append({"id": pr._id(), "kind": "own", "title": title, "detail": str(detail or "").strip()[:300], "minutes": minutes, "who": "team",
                           "link": "", "done": False, "added_by": g.user.id, "by": g.user.display_name or g.user.username})
        write(t.id, plan)
        return ""
    app.extensions["nexus"]["plan_item_add"] = add_item          # 5.159.0: for the coach's drafts
    app.extensions["nexus"]["plan_days"] = lambda t: [(d["date"], d["label"]) for d in (read(t.id, week_id()) or {}).get("days") or []]

    @app.post("/api/teams/<int:tid>/practice")
    def team_practice_api(tid: int):
        """Tick an item, add one, remove one (removing: the owner or whoever added it)."""
        t = get_team(tid)
        b = request.get_json(silent=True) or {}
        week = week_id()
        plan = read(tid, week) or make(t, week)
        day = next((d for d in plan["days"] if d["date"] == b.get("day")), None)
        if day is None:
            return jsonify(error="unknown day"), 400
        act = b.get("action")
        if act == "tick":
            it = next((x for x in day["items"] if x["id"] == b.get("id")), None)
            if it is None:
                return jsonify(error="unknown item"), 400
            it["done"] = bool(b.get("done"))
            it["by"] = g.user.display_name or g.user.username
        elif act == "add":
            if err := add_item(t, day["date"], b.get("title"), b.get("detail"), b.get("minutes")):
                return jsonify(error=err), 400
            plan = read(tid, week)
        elif act == "remove":
            it = next((x for x in day["items"] if x["id"] == b.get("id")), None)
            if it is None:
                return jsonify(error="unknown item"), 400
            if not (g.team_owner or it.get("added_by") == g.user.id):
                return jsonify(error="only the team owner can remove planned items"), 403
            day["items"].remove(it)
        else:
            return jsonify(error="unknown action"), 400
        write(tid, plan)
        done, total = pr.progress(plan)
        return jsonify(ok=True, done=done, total=total)

    @app.post("/teams/<int:tid>/practice")
    def team_practice_settings(tid: int):
        t = get_team(tid, manage=True)
        f = request.form
        if f.get("action") == "remake":
            make(t, week_id())
            flash("Practice plan made again from the team's current numbers.", "ok")
        elif f.get("action") == "losses":                     # 5.151.0
            n = add_losses(t)
            flash(f"Added to this week's practice: {n}." if n else "No practice day left this week for it: the next plan has it by itself.", "ok")
        elif f.get("action") == "post_report":                # 4.80: the week in one post
            try:
                post_report(t)
                flash("Posted the team report to Discord.", "ok")
            except Exception as e:
                flash(f"Not posted: {e}", "error")
        elif f.get("action") == "post_drills":                # 4.67: the team's drill week
            try:
                post_drills(t)
                flash("Posted this week's drills to Discord.", "ok")
            except Exception as e:
                flash(f"Not posted: {e}", "error")
        elif f.get("action") == "post":
            from ..discord import channel, post as dpost
            url = channel(t.discord_info, "focus")
            plan = read(tid, week_id()) or make(t, week_id())
            try:
                if not url:
                    raise RuntimeError("Add a Discord webhook under Team settings first.")
                dpost(url, pr.discord_text(plan, t.name))
                flash("Posted the practice plan to Discord.", "ok")
            except Exception as e:
                flash(f"Not posted: {e}", "error")
        else:
            days = sorted({int(d) for d in f.getlist("days") if str(d).isdigit() and 0 <= int(d) <= 6})
            time = f.get("time", "19:00")
            if not re.fullmatch(r"\d{1,2}:\d{2}", time):
                time = "19:00"
            try:
                minutes = max(30, min(240, int(f.get("minutes") or 90)))
            except ValueError:
                minutes = 90
            info = t.sync_info
            info["practice"] = {"days": days or pr.DEFAULT_DAYS, "time": time, "minutes": minutes, "post": f.get("post") == "1",
                                "drills_week": f.get("drills_week") == "1", "team_report": f.get("team_report") == "1"}
            store.update_team(tid, sync=info)
            make(store.team(tid), week_id())
            flash("Practice days saved; this week's plan was made again.", "ok")
        return redirect(url_for("team_practice", tid=tid))

    def drills_of(t) -> dict:
        """4.67: the team's drill week (starters and subs), with this Premier week's map as the focus."""
        from ..stats import drills as dr
        from .stats_views import week_map_of
        players = []
        for mm in t.member_list:
            p = store.profile(mm["pid"])
            if p:
                from ..stats import drillgoals as dg
                sd_ = sr.games(p.id).path.parent
                runs_ = dr.read_runs(sd_)
                players.append((p.name, runs_, dg.status(dg.read(sd_), runs_)))
        focus = week_map_of(app, t) or (list(t.map_list)[0] if t.map_list else None)
        return dr.team_week(players, focus)

    def post_drills(t) -> None:
        from ..discord import channel, drills_embeds, post as dpost
        url = channel(t.discord_info, "focus")
        if not url:
            raise RuntimeError("Add a Discord webhook under Team settings first.")
        dpost(url, "", drills_embeds(t.name, week_id(), drills_of(t)))

    def tick_drills(now: datetime | None = None) -> list[int]:
        """4.67: Sundays from 20:00, once a week: the team's drill week to Discord (if on)."""
        now = now or datetime.now()
        if now.weekday() != 6 or now.hour < 20:
            return []
        done = []
        for t in store.all_teams():
            if not cfg_of(t).get("drills_week") or t.sync_info.get("drills_week_sent") == week_id():
                continue
            info = t.sync_info
            info["drills_week_sent"] = week_id()
            store.update_team(t.id, sync=info)
            try:
                post_drills(t)
                done.append(t.id)
            except Exception:
                pass
        return done

    app.extensions["nexus"].setdefault("ticks", []).append(tick_drills)

    # ---- 4.80: the Sunday team report (stats/teamreport.py)
    def report_of(t, now: datetime | None = None) -> dict:
        """The week's pieces for the report: strats, economy, drills, what's next."""
        from datetime import timedelta

        from ..stats import teamreport as trp
        ext = app.extensions["nexus"]
        now = now or datetime.now()
        start = (now - timedelta(days=now.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
        evs = ext["evenings"](t.id) if ext.get("evenings") else []
        week_evs = [e for e in evs if e.get("created", 0) >= start.timestamp()]
        week_rounds = []
        for e in week_evs:
            rounds = {r.get("n"): r for r in e.get("rounds") or []}
            for n, sid in (e.get("strats") or {}).items():
                r = rounds.get(int(n)) if str(n).isdigit() else None
                if r is not None and isinstance(sid, int):
                    week_rounds.append({"strat": sid, "won": bool(r.get("won"))})
        strats = store.strats(t.id)
        rates = ext["strat_rates"](t.id, strats) if ext.get("strat_rates") else {}
        # the week's matches: Premier reviews and reviewed matches, once each
        seen, matches = set(), []
        pj = ext.get("premier")
        for r in (pj.reviews(t.id) if pj else []):
            if (r.get("started_at") or "") >= start.strftime("%Y-%m-%d") and r.get("match_id") not in seen:
                seen.add(r["match_id"])
                matches.append({"id": r["match_id"], "label": f"{r.get('map', '?')} vs {r.get('opponent') or '?'}"})
        for e in week_evs:
            if e.get("match_id") and e["match_id"] not in seen:
                seen.add(e["match_id"])
                matches.append({"id": e["match_id"], "label": f"{e.get('map', '?')} vs {e.get('opponent') or '?'}"})
        er = ext.get("econ_review")
        econ = [{"label": m["label"], "econ": er(t, m["id"])} for m in matches] if er else []
        econ = [m for m in econ if m["econ"]]
        # 4.82: the week ahead: every practice and match day of the next 7 days, the boards against opponents
        days = week_of(t, now)
        ps = ext.get("prep_strats")
        prep: dict[str, list[str]] = {}
        for d in days:
            m = (d.get("match") or {}).get("map")
            if m and m not in prep and ps:
                prep[m] = [x["name"] for x in ps(t.id, m)]
        return {"strats": trp.strat_section(week_rounds, rates, strats), "econ": trp.econ_section(econ),
                "drills": trp.drills_section(drills_of(t)), "next": trp.week_section(days, prep), "days": days,
                "playbook": playbook_score(t, matches, start), **week_extras(t, now, start)}

    def week_extras(t, now: datetime, start: datetime) -> dict:
        """5.51: the week's changes (Team › History), the daily range challenge's winners and role fits that moved."""
        from datetime import timedelta

        from ..stats import roledays as rd
        from ..stats import teamreport as trp
        from ..stats.aggregate import filter_rows
        ext = app.extensions["nexus"]
        log = [r for r in store.team_log(t.id, limit=500)
               if datetime.fromisoformat(r["at"]).astimezone().replace(tzinfo=None) >= start]
        pids = {m.get("pid") for m in t.member_list if m.get("pid") and m.get("kind") != "removed"}
        days = []
        if ext.get("daily_rows"):
            d = start.date()
            while d <= now.date():
                days.append(ext["daily_rows"](pids, d))
                d += timedelta(days=1)
        moves = []
        for m in t.member_list:
            if m.get("kind") != "starter":
                continue
            p = store.profile(m.get("pid"))
            tr = rd.fit_trend(filter_rows(sr.games(p.id).rows(), t.queue), now.date(), ago=7) if p else None
            for role, (a, b) in (tr or {}).items():
                if abs(a - b) >= rd.FIT_MOVED:
                    moves.append({"name": p.name, "role": role, "before": b, "now": a})
        return {"changes": trp.changes_section(log), "daily": trp.daily_section(days), "fit": trp.fit_section(moves)}

    def playbook_score(t, matches: list[dict], start: datetime) -> list[str]:
        """5.43: the week's matches against the team playbook's economy_rules (findings, kind "plan"); the share is
        kept per week, so next week's report can compare."""
        from ..coach.engine import playbook_rules
        from ..stats import teamreport as trp
        rules = playbook_rules(None, store.team_playbook_path(t.id))
        if not rules or not matches:
            return []
        load = app.extensions["nexus"].get("match_and_team")
        if load is None:
            return []
        from .. import timeline
        from ..analysis import findings as fnd
        results = []
        for m in matches:
            try:
                match, side = load(t, m["id"])
                tl = timeline.of(match)
                broken = [(f.round, f.text) for f in fnd.find(tl, side, rules=rules) if f.kind == "plan"]
                results.append({"label": m["label"], "rounds": len(tl.rounds), "broken": broken})
            except Exception:                                  # noqa: BLE001 (a match that won't load: left out)
                continue
        key = f"pbscore:{t.id}"
        try:
            hist = json.loads(store.get(key) or "{}")
        except ValueError:
            hist = {}
        week = start.strftime("%Y-%m-%d")
        last = next((v for k, v in sorted(hist.items(), reverse=True) if k < week), None)
        rounds = sum(r["rounds"] for r in results)
        if rounds:
            kept = rounds - len({(r["label"], n) for r in results for n, _ in r["broken"]})
            hist[week] = round(100 * kept / rounds)
            store.set(key, json.dumps(dict(sorted(hist.items())[-12:])))
        return trp.playbook_section(results, last)

    def week_of(t, now: datetime | None = None, start: int = 1) -> list[dict]:
        """4.82: the next 7 days (from tomorrow; on Sunday that's Monday to Sunday): [{date, label, weekday, practice:
        {time, end, minutes, focus} | None, match: {time, map, playoffs, avail, level} | None}]. A practice's focus is
        the plan's items for that day (if the week's plan is made yet), without the warm-up and "Play together"."""
        from datetime import timedelta
        ext = app.extensions["nexus"]
        now = now or datetime.now()
        pc = cfg_of(t)
        pdays = set(pc.get("days") or pr.DEFAULT_DAYS)
        ptime, pmin = pc.get("time") or "19:00", int(pc.get("minutes") or 90)
        bc = ext["brief_cfg"](t) if ext.get("brief_cfg") else {}
        mtime = bc.get("time") or "20:00"
        dates = [(now + timedelta(days=k)).date() for k in range(start, start + 7)]
        try:
            avail = ext["avail_days"](t, dates) if ext.get("avail_days") else {}
        except Exception:
            avail = {}
        line = ext.get("avail_line")
        plans: dict[str, dict | None] = {}
        out = []
        for d in dates:
            row = {"date": d.isoformat(), "label": f"{pr.WEEKDAY[d.weekday()]} {d.day:02d}.{d.month:02d}.",
                   "weekday": d.weekday(), "practice": None, "match": None, "events": []}
            if d.weekday() in pdays:
                wk = week_id(datetime.combine(d, datetime.min.time()))
                if wk not in plans:
                    plans[wk] = read(t.id, wk)
                pd = next((x for x in (plans[wk] or {}).get("days", []) if x["date"] == row["date"]), None)
                focus = [it["title"] for it in (pd or {}).get("items", []) if it.get("kind") not in ("warmup", "play")]
                try:
                    h, mi = map(int, ptime.split(":"))
                    e = h * 60 + mi + pmin
                    end = f"{e // 60 % 24:02d}:{e % 60:02d}"
                except ValueError:
                    end = ""
                row["practice"] = {"time": (pd or {}).get("time") or ptime, "end": end, "minutes": pmin, "focus": focus}
            for s in avail.get(row["date"]) or []:
                x = {"time": s.get("time") or mtime, "map": s.get("map"), "playoffs": bool(s.get("playoffs")),
                     "avail": line(s) if line else "", "level": s.get("level"), "yes": len(s.get("yes") or [])}
                if s.get("kind", "match") == "match" and row["match"] is None:
                    row["match"] = x
                else:                                          # 4.88: Premier practice, scrims, training matches
                    row["events"].append({**x, "kind": s.get("kind"), "what": s.get("what") or "", "title": s.get("title") or ""})
            out.append(row)
        return out

    app.extensions["nexus"]["week_ahead"] = week_of
    app.extensions["nexus"]["practice_cfg"] = cfg_of                 # 4.91: for availability's team practice columns

    # ------------------------------------------------------------------ 4.86: the team calendar (iCalendar feed)
    CAL_DAYS_BACK, CAL_DAYS = 14, 84
    MATCH_MINUTES = 90

    def cal_token(t) -> str:
        return str((t.sync_info.get("calendar") or {}).get("token") or "")

    def cal_url(t) -> str:
        tok = cal_token(t)
        return url_for("team_calendar_feed", tid=t.id, token=tok, _external=True) if tok else ""

    app.extensions["nexus"]["cal_url"] = cal_url

    def cal_events(t) -> list[dict]:
        """The team's calendar: practice, the Premier days (your match days, practice) and the team's events.
        5.69: also what goes to Google Calendar (web/gcal.py)."""
        from ..stats import teamcal
        ext = app.extensions["nexus"]
        practice = cfg_of(t) if t.sync_info.get("practice") else None          # only what the team has set
        start = date.today() - timedelta(days=CAL_DAYS_BACK)
        evts = teamcal.events(start, CAL_DAYS_BACK + CAL_DAYS, practice, None, None, t.name)
        try:                                                  # 4.88: the Premier days (your match days, practice) and events
            cols = ext["avail_cols"](t, start, CAL_DAYS_BACK + CAL_DAYS) if ext.get("avail_cols") else []
        except Exception:
            app.logger.exception("calendar: Premier days")
            cols = []
        evts += teamcal.from_columns([c for c in cols if (c["kind"] != "match" or c["ours"]) and c["kind"] != "team"
                                      and not str(c.get("id") or "").startswith("g")], t.name, MATCH_MINUTES)
        evts.sort(key=lambda e: e["start"])
        return evts
    app.extensions["nexus"]["cal_events"] = cal_events

    @app.get("/teams/<int:tid>/calendar/<token>.ics")
    def team_calendar_feed(tid: int, token: str):
        """No login (calendar apps can't): the secret token in the link is the key; a wrong one is a 404."""
        import hmac
        from ..stats import teamcal
        t = store.team(tid)
        if t is None or not cal_token(t) or not hmac.compare_digest(cal_token(t).encode(), (token or "").encode()):
            abort(404)
        evts = cal_events(t)
        body = teamcal.ics(evts, f"{t.name} (Nexus)", f"t{t.id}", url=url_for("team_practice", tid=tid, _external=True))
        r = app.response_class(body, mimetype="text/calendar")
        r.headers["Content-Type"] = "text/calendar; charset=utf-8"
        r.headers["Content-Disposition"] = f'inline; filename="team-{t.id}.ics"'
        r.headers["Cache-Control"] = "private, max-age=900"
        return r

    @app.post("/teams/<int:tid>/calendar")
    def team_calendar(tid: int):
        """Make the calendar link (anyone in the team, once), or a new one (the owner: the old link stops working)."""
        import secrets
        reset = request.form.get("action") == "reset"
        t = get_team(tid, manage=reset)
        # back to the page the card is on: a name, never the address from the form (4.88.1)
        page = "team_availability" if request.form.get("back") == "availability" else "team_practice"
        if cal_token(t) and not reset:
            return redirect(url_for(page, tid=tid, _anchor="calendar"))
        info = t.sync_info
        info["calendar"] = {"token": secrets.token_urlsafe(24), "made": datetime.now().isoformat(timespec="seconds")}
        store.update_team(tid, sync=info)
        flash("New calendar link: the old one no longer works, so subscribe again with this one." if reset else
              "Calendar link made: add it to your calendar app.", "ok")
        return redirect(url_for(page, tid=tid, cal=1, _anchor="calendar"))

    def post_report(t) -> None:
        from ..discord import channel, post as dpost
        from ..stats import teamreport as trp
        url = channel(t.discord_info, "focus")
        if not url:
            raise RuntimeError("Add a Discord webhook under Team settings first.")
        r = report_of(t)
        dpost(url, "", trp.embeds(t.name, week_id(), r["strats"], r["econ"], r["drills"], r["next"], r.get("playbook"),
                                  r.get("changes"), r.get("daily"), r.get("fit")))

    def tick_report(now: datetime | None = None) -> list[int]:
        """4.80: Sundays from 20:00, once a week: the team report to Discord (if on)."""
        now = now or datetime.now()
        if now.weekday() != 6 or now.hour < 20:
            return []
        done = []
        for t in store.all_teams():
            if not cfg_of(t).get("team_report") or t.sync_info.get("team_report_sent") == week_id():
                continue
            info = t.sync_info
            info["team_report_sent"] = week_id()
            store.update_team(t.id, sync=info)
            try:
                post_report(t)
                done.append(t.id)
            except Exception:
                pass
        return done

    app.extensions["nexus"]["ticks"].append(tick_report)
    app.extensions["nexus"]["team_report"] = report_of
    app.extensions["nexus"]["drills_week"] = drills_of

    def tick() -> list[int]:
        """On practice days, 60 min before: a reminder to Discord (if on) and to everyone's devices."""
        from . import push
        now = datetime.now()
        done = []
        for t in store.all_teams():
            c = cfg_of(t)
            if now.weekday() not in (c.get("days") or []):
                continue
            try:
                hh, mm = (int(x) for x in str(c.get("time") or "19:00").split(":"))
            except ValueError:
                continue
            mins = (now.replace(hour=hh, minute=mm, second=0, microsecond=0) - now).total_seconds() / 60
            today = date.today().isoformat()
            if not (0 <= mins <= 60) or (t.sync_info.get("practice_sent") == today):
                continue
            info = t.sync_info
            info["practice_sent"] = today
            store.update_team(t.id, sync=info)
            plan = read(t.id, week_id())
            day = next((d for d in (plan or {}).get("days", []) if d["date"] == today), None)
            what = ", ".join(it["title"] for it in (day or {}).get("items", [])[:4]) or "practice"
            if c.get("post"):
                from ..discord import channel, post as dpost
                url = channel(t.discord_info, "focus")
                if url:
                    try:
                        dpost(url, f"**Practice today at {c['time']}** ({t.name}): {what}")
                    except Exception:
                        pass
            for u in store.users():
                if any(x.id == t.id for x in store.teams_for_user(u.id)):
                    push.send(store, u.id, f"Practice today at {c['time']}", what, url=f"/teams/{t.id}/practice",
                              tag=f"practice-{t.id}", kind="practice")
            done.append(t.id)
        return done

    app.extensions["nexus"].setdefault("ticks", []).append(tick)
