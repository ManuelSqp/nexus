"""Team tab "Premier": this week's map and the pre-match brief, reviews of your Premier matches,
your division (scouted in advance), one team's scouting page with the map veto for playoffs."""
from __future__ import annotations

import json
import re
import time
from datetime import datetime, timedelta, timezone

from flask import abort, flash, g, jsonify, redirect, render_template, request, url_for

from ..modes import mode_name
from ..stats import roles
from ..stats import season
from ..stats.scouting import general_lines, map_lines, map_record, side_rates, veto
from ..stats.premier_schedule import current
from ..stats.weekly import week_id
from .premierjobs import PremierJobs

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
TEAM_RE = re.compile(r"^\s*(.{1,40}?)\s*#\s*([^#\s]{1,10})\s*$")


def _ts(s: str | None) -> datetime | None:
    try:
        return datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None


def season_week_map(seasons, now: datetime | None = None) -> str | None:
    """The fixed map of the current Premier week from the seasons data, if it can be read.
    The structure isn't documented, so: any object with a start/end around now and exactly one map."""
    now = now or datetime.now(timezone.utc)
    found: list[str] = []

    def walk(x):
        if isinstance(x, dict):
            st, en = _ts(x.get("starts_at") or x.get("start_time")), _ts(x.get("ends_at") or x.get("end_time"))
            maps = (x.get("map_selection") or {}).get("maps") if isinstance(x.get("map_selection"), dict) else None
            if st and en and st <= now <= en and isinstance(maps, list) and len(maps) == 1:
                m = maps[0]
                name = m.get("name") if isinstance(m, dict) else m
                if isinstance(name, str):
                    found.append(name)
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(seasons)
    return found[0] if found else None


def register(app, store, sr, helpers: dict) -> PremierJobs:
    get_team, team_data, build, known_maps = helpers["get_team"], helpers["team_data"], helpers["build"], helpers["known_maps"]
    pj = PremierJobs(sr)
    cache_dir = store.data_dir / "cache"

    def brief_cfg(t) -> dict:
        b = dict(t.sync_info.get("brief") or {})
        b.setdefault("on", False)
        b.setdefault("days", [])
        b.setdefault("time", "20:00")
        b.setdefault("before", 60)
        b.setdefault("ping", False)                          # 4.85: the match-day ping in the morning
        b.setdefault("ping_at", "12:00")
        return b

    def pool(t) -> list[str]:
        return list(t.map_list) or sorted(known_maps)

    def week_map(t) -> tuple[str | None, str]:
        """(map, where it comes from) for this Premier week."""
        b = brief_cfg(t)
        if b.get("map") and b.get("map_week") == week_id():
            return b["map"], "set by hand"
        if t.premier_info.get("tag"):
            sched = pj.schedule_for(t)
            cur = current(sched)
            if cur["week"]:
                when = "coming week" if cur["upcoming"] else "this week"
                return cur["week"]["map"], f"Premier week {cur['week']['week']} ({when})" + (
                    "" if sched.get("source") == "Premier API" else ", built-in schedule")
        wk = week_id()
        for r in pj.reviews(t.id):
            d = _ts(r.get("started_at"))
            if d and week_id(d.astimezone().replace(tzinfo=None)) == wk and not r.get("tournament"):
                return r["map"], "your match this week"
        return None, ""

    from .availability import register as register_availability, summary_line
    _, next_avail = register_availability(app, store, get_team, {
        "brief_cfg": brief_cfg, "schedule_for": pj.schedule_for, "team_context": helpers["team_context"], "build": build})

    def our_records(t) -> tuple[dict, list]:
        d = team_data(t)
        return map_record(d["matches"]), d["matches"]

    def replays_of(t, s: dict | None, map_name: str | None, sc: dict | None = None) -> dict | None:
        """4.21: the scouted team in your replay files (3+ of its players), or None."""
        fn = app.extensions["nexus"].get("replays_of")
        if not fn or not s:
            return None
        try:
            return fn(t, {p.get("puuid") for p in s.get("players") or []}, map_name, sc)
        except Exception:
            return None

    def division_replays(t, map_name: str | None, idx: dict) -> list[dict]:
        """4.21: every scouted team of the division you have replay files of."""
        fn = app.extensions["nexus"].get("replay_scouting_all")
        if not fn:
            return []
        try:
            sc = fn(t)
        except Exception:
            return []
        if not sc["opps"]:
            return []
        out = []
        for tm in (idx.get("teams") or {}).values():
            r = replays_of(t, pj.scouted(t.id, tm["id"]), map_name, sc)
            if r:
                out.append({"id": tm["id"], "name": tm["name"], **r})
        return sorted(out, key=lambda x: -x["matches"])

    # ------------------------------------------------------------------ brief
    def brief(t, map_name: str | None) -> dict:
        out: dict = {"map": map_name, "week": week_id()}
        try:
            out["avail"] = next_avail(t)
        except Exception:
            out["avail"] = None
        if not map_name:
            return out
        drafts = [d for d in store.drafts(t.id, map_name) if (d["data"] or {}).get("status") == "main"]
        names = {}
        for m in t.member_list:
            p = store.profile(m["pid"])
            if p:
                names[m["pid"]] = p.name
        if drafts:
            d = drafts[0]
            out["comp"] = {"source": f"draft “{d['name']}”",
                           "picks": [{"player": names.get(s.get("pid"), "?"), "agent": s.get("agent") or "?", "alt": s.get("alt") or "",
                                      "note": s.get("note") or ""} for s in d["data"].get("slots", []) if s.get("agent") or s.get("pid")]}
        else:
            b = build(t)
            c = next((c for c in (b["comps"].get(map_name) or []) if c.get("ok")), None)
            if c:
                out["comp"] = {"source": "suggested comp", "picks": [{"player": pk["player"], "agent": pk["agent"], "alt": "", "note": ""}
                                                                     for pk in c["picks"]]}
        plans = sr.read_plans(t.id, map_name) or {}
        out["plans"] = [{"title": p.get("title"), "side": p.get("side"), "idea": p.get("idea")} for p in plans.get("plans", [])[:3]]
        ps = app.extensions["nexus"].get("prep_strats")                  # 4.79: boards drafted against opponents
        out["prep"] = [dict(x, url=url_for("strat_edit", tid=t.id, sid=x["id"])) for x in (ps(t.id, map_name) if ps else [])[:4]]
        f = sr.read_focus(t.id) or {}
        out["focus"] = []
        for m in t.member_list:
            if m.get("kind") != "starter":
                continue
            fp = (f.get("players") or {}).get(str(m["pid"])) or {}
            own = sr.read_own_focus(m["pid"])
            if own:                                   # the player's own pick this week wins
                out["focus"].append({"player": names.get(m["pid"], "?"), "focus": own["focus"], "first": "", "own": True})
            elif fp.get("focus"):
                out["focus"].append({"player": names.get(m["pid"], "?"), "focus": fp["focus"],
                                     "first": (fp.get("in_game") or [""])[0]})
        rec, matches = our_records(t)
        r = rec.get(map_name)
        sides = side_rates(matches, map_name)
        out["ours"] = {"games": r["games"] if r else 0, "wins": r["wins"] if r else 0,
                       "attack": sides["attack"], "defense": sides["defense"]}
        idx = pj.scout_index(t.id)
        threats = []
        for tm in (idx.get("teams") or {}).values():
            w, gms = (tm.get("maps") or {}).get(map_name, [0, 0])
            if gms:
                threats.append({"id": tm["id"], "name": tm["name"], "tag": tm.get("tag", ""), "wins": w, "games": gms})
        threats.sort(key=lambda x: (-(x["wins"] + 1) / (x["games"] + 2), -x["games"]))
        out["threats"] = threats[:4]
        out["scouted"] = len(idx.get("teams") or {})
        out["replays"] = division_replays(t, map_name, idx)        # 4.21
        return out

    def brief_embed(t, b: dict) -> dict:
        lines = []
        a = b.get("avail")
        if a and a.get("today"):
            lines.append("**Who's playing:** " + summary_line(a))
        if b.get("comp"):
            lines.append("**Comp** (" + b["comp"]["source"] + "): " + " · ".join(
                f"**{p['agent']}** {p['player']}" + (f" (or {p['alt']})" if p.get("alt") else "") for p in b["comp"]["picks"]))
        o = b.get("ours") or {}
        if o.get("games"):
            parts = [f"{k} {o[k]:.0%}" for k in ("attack", "defense") if o.get(k) is not None]   # one side can be unknown
            sides = (", rounds won: " + ", ".join(parts)) if parts else ""
            lines.append(f"**Our record on {b['map']}:** {o['wins']}–{o['games'] - o['wins']}{sides}")
        for p in b.get("plans", []):
            lines.append(f"{'⚔' if p.get('side') == 'attack' else '🛡'} **{p['title']}**: {p.get('idea') or ''}")
        if b.get("focus"):
            lines.append("**Focus today:** " + "; ".join(f"{f['player']}: {f['focus']}" for f in b["focus"]))
        if b.get("threats"):
            lines.append("**Strongest on this map in our division:** " + ", ".join(
                f"{x['name']} {x['wins']}–{x['games'] - x['wins']}" for x in b["threats"][:3]))
        for r in (b.get("replays") or [])[:3]:                      # 4.21: teams we have replay files of
            lines.append(f"**Replays of {r['name']}** ({r['matches']} {'match' if r['matches'] == 1 else 'matches'})"
                         + (": " + "; ".join(r["hints"][:2]) if r.get("hints") else ""))
        lines.append("When you get matched: open the opponent under Premier › Division in Nexus.")
        return {"title": f"Match day: {b['map']}"[:250], "description": "\n".join(lines)[:3900], "color": 0xFF4655,
                "footer": {"text": f"{t.name} · Nexus brief"}}

    def post_brief(t) -> str:
        from ..discord import post as dpost
        url = t.discord_info.get("prep_url") or t.discord_info.get("focus_url")
        if not url:
            raise RuntimeError("Add a Discord webhook under the team's ⚙ Settings first.")
        m, _ = week_map(t)
        if not m:
            raise RuntimeError("This week's map isn't known yet: set it on the Premier tab.")
        dpost(url, "", embeds=[brief_embed(t, brief(t, m))])
        return m

    def tick_brief(now: datetime | None = None) -> list[int]:
        """Post the brief `before` minutes before the match time on match days (server time)."""
        now = now or datetime.now()
        done = []
        for t in store.all_teams():
            b = brief_cfg(t)
            if not b["on"] or now.weekday() not in b["days"]:
                continue
            try:
                hh, mm = (int(x) for x in str(b["time"]).split(":"))
            except ValueError:
                continue
            start = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
            mins = (start - now).total_seconds() / 60
            today = now.strftime("%Y-%m-%d")
            if not (0 <= mins <= int(b["before"])) or b.get("last_day") == today:
                continue
            info = t.sync_info
            info.setdefault("brief", {})
            info["brief"]["last_day"] = today
            store.update_team(t.id, sync=info)
            try:
                post_brief(t)
                done.append(t.id)
            except Exception:
                pass
        return done

    def ping_text(t, day, url: str = "") -> tuple[str, list[str]]:
        """4.85: the match-day ping for a day ("" if it's no match day)."""
        from .availability import morning_text
        ext = app.extensions["nexus"]
        s, ids = ext["avail_ping"](t, day)
        if s is None:
            return "", []
        b = brief_cfg(t)
        extra = []
        ps = ext.get("prep_strats")
        if s.get("map") and ps:
            boards = [x["name"] for x in ps(t.id, s["map"])][:4]
            if boards:
                extra.append(f"**Boards against opponents on {s['map']}:** " + ", ".join(boards))
        try:
            hh, mm = (int(x) for x in str(b["time"]).split(":"))
            at = (hh * 60 + mm - int(b["before"])) % (24 * 60)
            if b["on"]:
                extra.append(f"The brief (comp, game plans, focus) comes at {at // 60:02d}:{at % 60:02d}. "
                             "Your lineups for the strats: the match screen in Nexus.")
        except ValueError:
            pass
        return morning_text(s, ids, t.name, b["time"], extra, url)

    def post_ping(t, day=None, url: str = "") -> bool:
        from ..discord import post as dpost
        hook = t.discord_info.get("prep_url") or t.discord_info.get("focus_url")
        if not hook and not app.extensions["nexus"]["discord_ready"](t):
            raise RuntimeError("Add a Discord webhook under the team's ⚙ Settings first.")
        d = day or datetime.now().date()
        text, ping = ping_text(t, d, url)
        if not text:
            return False
        send = app.extensions["nexus"].get("discord_send")              # 4.98: through the bot, with the buttons
        if send and app.extensions["nexus"]["discord_ready"](t):
            from ..discordbot import buttons
            send(t, text, [buttons(t.id, d.isoformat() if hasattr(d, "isoformat") else str(d))], mentions=ping)
            return True
        dpost(hook, text, mentions=ping)
        return True

    def tick_ping(now: datetime | None = None) -> list[int]:
        """4.85: on the match days set for the brief, once a day from ping_at until the match starts."""
        now = now or datetime.now()
        done = []
        for t in store.all_teams():
            b = brief_cfg(t)
            if not b["ping"] or not b["days"] or now.weekday() not in b["days"]:
                continue
            today = now.strftime("%Y-%m-%d")
            try:
                ph, pm = (int(x) for x in str(b["ping_at"]).split(":"))
                hh, mm = (int(x) for x in str(b["time"]).split(":"))
            except ValueError:
                continue
            if not (ph * 60 + pm <= now.hour * 60 + now.minute < hh * 60 + mm) or b.get("ping_day") == today:
                continue
            info = t.sync_info
            info.setdefault("brief", {})["ping_day"] = today
            store.update_team(t.id, sync=info)
            site = store.get("site_url") or ""               # the address Nexus is opened at (4.16), for the link
            try:
                if post_ping(t, now.date(), f"{site}/teams/{t.id}/premier/availability" if site else ""):
                    done.append(t.id)
            except Exception:
                app.logger.exception("match-day ping")
        return done

    @app.post("/teams/<int:tid>/premier/ping")
    def team_ping_now(tid: int):
        """Send today's (or the next match day's) ping now."""
        t = get_team(tid, manage=True)
        from .availability import DEFAULT_DAYS
        days = brief_cfg(t)["days"] or DEFAULT_DAYS
        day = datetime.now().date()
        for k in range(7):
            if (day + timedelta(days=k)).weekday() in days:
                day = day + timedelta(days=k)
                break
        try:
            ok = post_ping(t, day, url_for("team_availability", tid=tid, _external=True))
            flash(f"Posted the match-day ping for {day.strftime('%a %d.%m.')}." if ok else "No match day in the next 7 days.",
                  "ok" if ok else "error")
        except Exception as e:
            flash(str(e), "error")
        return redirect(url_for("team_premier", tid=tid))

    app.extensions["nexus"]["match_ping"] = ping_text
    # ------------------------------------------------------------------ 5.63: the map pool changes (stats/mappool.py)
    last_pool = [0.0]

    def tick_pool(force: bool = False) -> list[int]:
        """Twice a day: each Premier team's pool from its stage; a change updates the team's maps, tells the team
        and starts a new map's checklist."""
        from ..stats import mappool as mpl
        from . import push
        if not force and time.time() - last_pool[0] < 12 * 3600:
            return []
        last_pool[0] = time.time()
        changed = []
        for t in store.all_teams():
            if not t.premier_info.get("tag"):
                continue
            try:
                new = mpl.pool_of(pj.schedule_for(t))
            except Exception:                            # noqa: BLE001
                continue
            if not new:
                continue
            info = t.sync_info
            ch = mpl.change(info.get("pool_seen"), new)
            info["pool_seen"] = new
            if ch:
                today = datetime.now().date().isoformat()
                info["pool_change"] = {**ch, "at": today}
                nm = info.setdefault("newmaps", {})
                for m in ch["added"]:
                    nm[m] = {"since": today, "walked": []}
                maps = [m for m in (t.map_list or []) if m not in ch["removed"]] + [m for m in ch["added"] if m not in (t.map_list or [])]
                store.update_team(t.id, sync=info, maps=maps)
                text = "; ".join(x for x in (("In: " + ", ".join(ch["added"])) if ch["added"] else "",
                                             ("Out: " + ", ".join(ch["removed"])) if ch["removed"] else "") if x)
                uids = {t.owner_id} | {m.get("user_id") for m in t.member_list if m.get("user_id")} | {u.id for u in store.team_access(t.id)}
                for uid in sorted(u for u in uids if u):
                    push.send(store, uid, f"{t.name}: the map pool changed", text, url=f"/teams/{t.id}/strats#pool",
                              tag=f"pool-{t.id}", kind="maps")
                changed.append(t.id)
            else:
                store.update_team(t.id, sync=info)
        return changed
    app.extensions["nexus"]["pool_tick"] = tick_pool

    def pool_view(t) -> dict:
        """For the strat book and the practice page: the last change (what's on maps that left) and each new map's
        checklist."""
        from ..stats import mappool as mpl
        info = t.sync_info
        out: dict = {"change": None, "new": []}
        ch = info.get("pool_change")
        if ch:
            strats = store.strats(t.id)
            out["change"] = {**ch, "left": [{"map": m, "strats": sum(1 for s in strats if s["map"] == m),
                                             "lineups": len(store.lineups(t.id, m)),
                                             "plans": len((sr.read_plans(t.id, m) or {}).get("plans", []))} for m in ch["removed"]]}
        today = datetime.now().date()
        members = [(m["pid"], store.profile(m["pid"])) for m in t.member_list if m.get("kind") != "removed"]
        members = [(pid, p) for pid, p in members if p]
        l3d = app.extensions["nexus"].get("lineup3d")
        for mname, d in (info.get("newmaps") or {}).items():
            try:
                since = datetime.fromisoformat(d.get("since", "")).date()
            except ValueError:
                continue
            if (today - since).days > mpl.NEW_FOR_DAYS:
                continue
            games = {}
            for pid, p in members:
                try:
                    games[p.name] = sum(1 for r in sr.games(pid).rows() if r.get("map") == mname and (r.get("started_at") or "")[:10] >= d["since"])
                except Exception:                        # noqa: BLE001
                    games[p.name] = 0
            names = {pid: p.name for pid, p in members}
            has3d = bool(l3d(members[0][0], mname).get("map")) if (l3d and members) else False
            items = mpl.checklist(mname, [s for s in store.strats(t.id) if s["map"] == mname], len(store.lineups(t.id, mname)),
                                  games, [names[x] for x in d.get("walked", []) if x in names], [p.name for _, p in members], has3d)
            mine = next((pid for pid, p in members if any(m.get("pid") == pid and m.get("user_id") == g.user.id for m in t.member_list)), None)
            out["new"].append({"map": mname, "since": d["since"], "items": items, "done": sum(1 for i in items if i["done"]),
                               "me": mine, "i_walked": mine in d.get("walked", [])})
        return out
    app.extensions["nexus"]["pool_view"] = pool_view

    @app.post("/teams/<int:tid>/newmap/<map_name>/walked")
    def team_newmap_walked(tid: int, map_name: str):
        """Tick (or untick) "I walked the callouts" for your own player on a new map."""
        t = get_team(tid)
        info = t.sync_info
        d = (info.get("newmaps") or {}).get(map_name)
        mine = next((m["pid"] for m in t.member_list if m.get("user_id") == g.user.id), None)
        if d is None or mine is None:
            abort(404)
        w = set(d.get("walked") or [])
        w.symmetric_difference_update({mine})
        d["walked"] = sorted(w)
        store.update_team(tid, sync=info)
        back = url_for("team_strats", tid=tid) + "#pool" if request.form.get("next") == "strats" else url_for("team_practice", tid=tid)
        return redirect(back)

    app.extensions["nexus"].setdefault("ticks", []).append(tick_brief)
    app.extensions["nexus"]["ticks"].append(tick_ping)
    app.extensions["nexus"]["ticks"].append(tick_pool)          # 5.63
    from .reminders import register as register_reminders     # 4.92: the team's own reminders (after the brief's tick)
    register_reminders(app, store, get_team)
    from .discordbot import register as register_bot          # 4.98: buttons and slash commands
    register_bot(app, store, get_team)
    app.extensions["nexus"]["premier"] = pj
    app.extensions["nexus"]["week_map"] = lambda t: week_map(t)[0]
    app.extensions["nexus"]["next_avail"] = next_avail
    app.extensions["nexus"]["brief_cfg"] = brief_cfg                 # 4.80: match days and time, for the team report
    app.extensions["nexus"]["match_window"] = lambda t: match_window(t)
    app.extensions["nexus"]["minutes_to_match"] = lambda t: minutes_to_match(t)

    # ------------------------------------------------------------------ pages
    def ctx(t, tab2: str, **kw) -> dict:
        return dict(t=t, tab="premier", tab2=tab2, premier_status=None, pi=t.premier_info, **kw)

    @app.get("/teams/<int:tid>/premier")
    def team_premier(tid: int):
        t = get_team(tid)
        if t.premier_info.get("tag"):
            _, fetched = pj.read_seasons(t.premier_info.get("region") or "eu")
            if time.time() - fetched > 86400:           # refresh the schedule in the background once a day
                pj.submit_schedule(tid)
            if pj.apply_pool(t):
                t = get_team(tid)
        sched = pj.schedule_for(t) if t.premier_info.get("tag") else None
        cur = current(sched) if sched else None
        results: dict[str, list] = {}
        for r in pj.reviews(tid):
            if sched and not r.get("tournament"):
                day = (r.get("started_at") or "")[:10]
                w = next((w for w in sched["weeks"] if w["starts"] <= day <= w["ends"]), None)
                if w:
                    results.setdefault(str(w["week"]), []).append(r)
        m, src = week_map(t)
        b = brief(t, m)
        from .availability import week_kinds
        pts = points_of(t, sched)                                   # 4.97: the points over the stage
        return render_template("premier.html", **ctx(t, "overview", week_map=m, week_src=src, b=b, cfg=brief_cfg(t),
                                                     pts=pts, pchart=season.chart(pts, target=t.premier_info.get("target")) if pts and pts["matches"] else None,
                                                     pace=season.pace(pts, t.premier_info.get("target"), datetime.now().date().isoformat()) if pts else None,
                                                     pdays=week_kinds(brief_cfg(t)),
                                                      sched=sched, cur=cur, results=results, today=datetime.now().date().isoformat(),
                                                      reviews=pj.reviews(tid)[:8], pool=pool(t), days=DAYS,
                                                      rstatus=sr.status(f"review:{tid}"), discord=t.discord_info))

    # ---- 4.97: the points over the stage, the season review
    def points_of(t, sched) -> dict | None:
        if not t.premier_info.get("tag"):
            return None
        info = t.sync_info
        today = datetime.now().date().isoformat()
        hist = season.snapshot(info.get("points_hist"), (t.premier_info.get("placement") or {}).get("points"), today)
        if hist != (info.get("points_hist") or []):
            info["points_hist"] = hist
            store.update_team(t.id, sync=info)
        from ..stats.premier_schedule import PLAYOFF_POINTS
        return season.points(pj.reviews(t.id), sched, hist, PLAYOFF_POINTS)

    def season_review(t) -> tuple[dict, dict | None]:
        sched = pj.schedule_for(t) if t.premier_info.get("tag") else None
        strats = store.strats(t.id)
        tr = app.extensions["nexus"].get("team_rates")
        rates = tr(t.id, strats) if tr else {}
        back = []
        evs = app.extensions["nexus"].get("evenings")
        weeks = (sched or {}).get("weeks") or []
        if evs and weeks:
            from collections import Counter
            from ..stats.matchreview import TAG_TEXT
            first, last = weeks[0]["starts"], weeks[-1]["ends"]
            inside = [e for e in evs(t.id) if first <= (e.get("started_at") or "")[:10] <= last]
            c = Counter(tag for e in inside for tag, n in Counter(x for r in e.get("rounds") or [] for x in r.get("tags") or []).items() if n >= 2)
            back = [{"text": TAG_TEXT.get(k, k), "in": n, "of": len(inside)} for k, n in c.most_common() if n >= 3]
        rv = season.review(pj.reviews(t.id), sched, t.premier_info.get("placement"), strats, rates, back)
        return rv, sched

    @app.get("/teams/<int:tid>/premier/season-review")
    def team_season_review(tid: int):
        t = get_team(tid)
        rv, sched = season_review(t)
        pts = points_of(t, sched)
        return render_template("premier_season.html", **ctx(t, "overview", rv=rv, pts=pts,
                                                             pchart=season.chart(pts) if pts and pts["matches"] else None,
                                                             stage=(sched or {}).get("id") or "", discord=bool(t.discord_info.get("prep_url") or t.discord_info.get("focus_url"))))

    def stage_players(t, sched) -> list[dict]:
        """5.59: each member's Premier games of the stage (for the wrap-up)."""
        members = []
        for m in t.member_list:
            p = store.profile(m.get("pid"))
            if p is None:
                continue
            try:
                members.append((p.name, sr.games(p.id).rows()))
            except Exception:                               # noqa: BLE001 (no stats yet)
                continue
        return season.players(members, sched)

    WRAP_DAYS = 4                                         # the wrap-up goes out within this many days after the stage
    last_wrap = [0.0]

    def tick_stage_wrap(now: datetime | None = None, force: bool = False) -> list[int]:
        """5.59: once a Premier stage is over (the playoffs too), its wrap-up goes to the team's Discord by itself:
        the season review (record, points, place, maps, strats that worked, what kept coming back) and each player's
        stage. Once per stage and team; off with "Post the stage wrap-up" in the team's Discord settings."""
        if not force and time.time() - last_wrap[0] < 3600:
            return []
        last_wrap[0] = time.time()
        from ..discord import post as dpost
        from ..stats.premier_schedule import stage_end
        today = (now or datetime.now()).date()
        done = []
        for t in store.all_teams():
            info = t.discord_info
            url = info.get("prep_url") or info.get("focus_url")
            if not url or info.get("stage_wrap") is False or not t.premier_info.get("tag"):
                continue
            try:
                sched = pj.schedule_for(t)
            except Exception:                               # noqa: BLE001
                continue
            end = stage_end(sched)
            if not end:
                continue
            days = (today - datetime.fromisoformat(end).date()).days
            key = f"stagewrap:{t.id}:{(sched or {}).get('id') or end}"
            if not 1 <= days <= WRAP_DAYS or store.get(key):
                continue
            store.set(key, today.isoformat())
            try:
                rv, _s = season_review(t)
                if not rv["games"]:
                    continue
                dpost(url, season.discord_text(t.name, rv, (sched or {}).get("id") or "", stage_players(t, sched)))
                done.append(t.id)
            except Exception:                               # noqa: BLE001 (one team never stops the others)
                app.logger.exception("stage wrap-up")
        return done
    app.extensions["nexus"].setdefault("ticks", []).append(tick_stage_wrap)
    app.extensions["nexus"]["stage_wrap_tick"] = tick_stage_wrap

    @app.post("/teams/<int:tid>/premier/season-review/post")
    def team_season_post(tid: int):
        from ..discord import post as dpost
        t = get_team(tid, manage=True)
        url = t.discord_info.get("prep_url") or t.discord_info.get("focus_url")
        if not url:
            flash("Add a Discord webhook under the team's ⚙ Settings first.", "error")
        else:
            rv, sched = season_review(t)
            try:
                dpost(url, season.discord_text(t.name, rv, (sched or {}).get("id") or "", stage_players(t, sched)))
                flash("Posted the season review to Discord.", "ok")
            except Exception as e:
                flash(f"Discord: {e}", "error")
        return redirect(url_for("team_season_review", tid=tid))

    @app.get("/teams/<int:tid>/premier/seasons.json")
    def team_seasons_raw(tid: int):
        """What HenrikDev returned for the season schedule (for checking the format)."""
        t = get_team(tid, manage=True)
        data, fetched = pj.read_seasons(t.premier_info.get("region") or "eu")
        return jsonify(fetched_at=fetched, data=data)

    def h2h(tid: int, team_id: str, name: str = "") -> list[dict]:
        """5.55: your reviewed matches against a team (its id, or its name), newest first."""
        out = []
        for r in pj.reviews(tid):
            if (team_id and r.get("opponent_id") == team_id) or (name and (r.get("opponent") or "").lower() == name.lower()):
                out.append({"won": bool(r.get("won")), "score": r.get("score", ""), "map": r.get("map", ""),
                            "day": (r.get("started_at") or "")[:10], "match_id": r.get("match_id")})
        return out

    def opp_diff(t, s: dict, hh: list[dict]) -> list[str]:
        """5.74: what they did differently in your matches against them (stats/oppdiff.py)."""
        from ..stats import oppdiff
        ids = {x["match_id"] for x in hh if x.get("match_id")}
        if not ids:
            return []
        try:
            items = [(m, next(p.team for p in m.players.values() if p.team != team)) for m, team in team_data(t)["matches"]
                     if m.match_id in ids]
        except Exception:                                 # noqa: BLE001
            return []
        return oppdiff.lines(s, oppdiff.against_us(items))

    @app.get("/teams/<int:tid>/premier/division")
    def team_division(tid: int):
        t = get_team(tid)
        idx = pj.scout_index(tid)
        div = idx.get("division") or {}
        scouted = idx.get("teams") or {}
        rows = []
        for tm in div.get("teams") or []:
            s = scouted.get(tm["id"]) or {}
            rows.append({**tm, "scouted_at": s.get("scouted_at"), "matches": s.get("matches"), "maps": s.get("maps") or {},
                         "ours": tm["id"] == div.get("ours"), "h2h": h2h(tid, tm["id"], tm.get("name", ""))})
        others = [s for k, s in scouted.items() if k not in {r["id"] for r in rows}]
        return render_template("premier_division.html", **ctx(t, "division", div=div, rows=rows, others=others,
                                                               status=sr.status(f"scout:{tid}"), wm=week_map(t)[0]))

    @app.post("/teams/<int:tid>/premier/scout")
    def team_scout(tid: int):
        t = get_team(tid)
        if not t.premier_info.get("tag"):
            flash("Link the team to Premier first (Teams › new team from Premier, or Sync Premier roster).", "error")
            return redirect(url_for("team_premier", tid=tid))
        q = (request.form.get("q") or "").strip()
        if request.form.get("division"):
            pj.submit_scout(tid, {"division": True})
            flash("Scouting your division in the background: the first time takes a few minutes (HenrikDev rate limit).", "ok")
        elif q:
            m = TEAM_RE.match(q)
            if not m:
                flash("Write the team as Name#TAG.", "error")
                return redirect(url_for("team_division", tid=tid))
            pj.submit_scout(tid, {"name": m.group(1), "tag": m.group(2)})
            flash(f"Scouting {m.group(1)}#{m.group(2)} …", "ok")
        elif request.form.get("id"):
            tm = (pj.scout_index(tid).get("teams") or {}).get(request.form["id"]) or next(
                (x for x in (pj.scout_index(tid).get("division") or {}).get("teams") or [] if x["id"] == request.form["id"]), None)
            if not tm:
                abort(404)
            pj.submit_scout(tid, {k: tm.get(k) for k in ("id", "name", "tag", "wins", "losses", "points", "place")})
            flash(f"Scouting {tm['name']} again …", "ok")
            return redirect(url_for("team_scouted", tid=tid, team_id=tm["id"]))
        return redirect(url_for("team_division", tid=tid))

    # 5.63: the team votes on the playoff bans and pick against a team; the owner (or a manager) locks it in
    def veto_votes(t, team_id: str, pool: list[str]) -> dict:
        v = (t.sync_info.get("veto_votes") or {}).get(team_id) or {}
        votes = v.get("votes") or {}
        bans: dict[str, list] = {}
        picks: dict[str, list] = {}
        for uid, x in votes.items():
            u = store.user(int(uid)) if str(uid).isdigit() else None
            who = u.label if u else "?"
            for m in x.get("bans") or []:
                if m in pool:
                    bans.setdefault(m, []).append(who)
            if x.get("pick") in pool:
                picks.setdefault(x["pick"], []).append(who)
        mine = votes.get(str(g.user.id)) or {}
        return {"bans": sorted(bans.items(), key=lambda kv: -len(kv[1])), "picks": sorted(picks.items(), key=lambda kv: -len(kv[1])),
                "n": len(votes), "mine": mine, "lock": v.get("lock")}

    @app.post("/teams/<int:tid>/premier/team/<team_id>/veto")
    def team_veto_vote(tid: int, team_id: str):
        t = get_team(tid)
        if pj.scouted(tid, team_id) is None:
            abort(404)
        pool_ = pool(t)
        info = t.sync_info
        v = info.setdefault("veto_votes", {}).setdefault(team_id, {"votes": {}})
        f = request.form
        if f.get("act") == "lock":
            get_team(tid, manage=True)                       # the owner and managers set it
            bans = [m for m in f.getlist("lock_ban") if m in pool_][:2]
            pick = f.get("lock_pick") if f.get("lock_pick") in pool_ else ""
            v["lock"] = {"bans": bans, "pick": pick, "by": g.user.label, "at": datetime.now().date().isoformat()} if (bans or pick) else None
            flash("The veto is set." if v["lock"] else "The veto is open again.", "ok")
        else:
            bans = [m for m in f.getlist("ban") if m in pool_][:2]
            pick = f.get("pick") if f.get("pick") in pool_ and f.get("pick") not in bans else ""
            if bans or pick:
                v["votes"][str(g.user.id)] = {"bans": bans, "pick": pick}
                flash("Voted.", "ok")
            else:
                v["votes"].pop(str(g.user.id), None)
                flash("Your vote is taken back.", "ok")
        store.update_team(tid, sync=info)
        return redirect(url_for("team_scouted", tid=tid, team_id=team_id) + "#veto")

    @app.get("/teams/<int:tid>/premier/team/<team_id>")
    def team_scouted(tid: int, team_id: str):
        t = get_team(tid)
        s = pj.scouted(tid, team_id)
        if s is None:
            abort(404)
        rec, matches = our_records(t)
        mp = pool(t)
        our_sides = {m: side_rates(matches, m) for m in mp}
        their_sides = {m: (v.get("sides") or {}) for m, v in s.get("maps", {}).items()}
        v = veto(rec, {m: {"games": x["games"], "wins": x["wins"]} for m, x in s.get("maps", {}).items()}, mp, our_sides, their_sides)
        wm = week_map(t)[0]
        roles.load(cache_dir)
        mlines = {m: map_lines(s, m) for m in s.get("maps", {})}
        from ..stats import compstyle, counter as ctr                # 4.66: the comp style that counters them
        counters = {m: ctr.counter(s, m) for m in s.get("maps", {})}
        from ..stats.roundplay import setup_text
        boards: dict[str, list] = {}                                  # 4.84: your boards against them, how they did
        ps, rt = app.extensions["nexus"].get("prep_strats"), app.extensions["nexus"].get("strat_rates")
        if ps:
            from ..stats import prepresult
            rates = rt(tid) if rt else {}
            for p in ps(tid):
                if prepresult.against(p, team_id, f"{s.get('name', '')}#{s.get('tag', '')}"):
                    rec = prepresult.record(rates.get(p["id"]), p)
                    boards.setdefault(p["map"], []).append({**p, "rec": rec["vs"]})
        votes = veto_votes(t, team_id, mp)                           # 5.63
        return render_template("premier_team.html", **ctx(t, "division", s=s, v=v, votes=votes, pool_maps=mp, lines=general_lines(s), mlines=mlines, wm=wm, boards=boards,
                                                           h2h=(hh := h2h(tid, team_id, s.get("name", ""))), opp_diff=opp_diff(t, s, hh),
                                                           counters=counters, setup_text=setup_text, style_names=compstyle.STYLES, team_id=team_id,
                                                           status=sr.status(f"scout:{tid}"), replays=replays_of(t, s, wm),
                                                           onotes=app.extensions["nexus"]["opp_notes"](tid, team_id) if "opp_notes" in app.extensions["nexus"] else []))

    @app.get("/teams/<int:tid>/premier/review/<match_id>")
    def team_review_page(tid: int, match_id: str):
        t = get_team(tid)
        r = pj.review(tid, match_id)
        if r is None:
            abort(404)
        from ..stats import econreview
        er = app.extensions["nexus"].get("econ_review")
        econ = er(t, match_id) if er else None                  # 4.76: money against the buys, round by round
        return render_template("premier_review.html", **ctx(t, "overview", r=r, econ=econ, econ_lines=econreview.lines(econ)))

    @app.post("/teams/<int:tid>/premier/reviews")
    def team_reviews_run(tid: int):
        t = get_team(tid, manage=True)
        if not t.premier_info.get("tag"):
            abort(400)
        force = request.form.get("force") or None
        if force and not re.fullmatch(r"[A-Za-z0-9-]{8,64}", force):
            abort(400)
        from .models import picked
        pj.submit_reviews(tid, post=bool(request.form.get("post")), force=force, llm_choice=picked(store))
        flash("Reviewing your Premier matches in the background.", "ok")
        return redirect(url_for("team_premier", tid=tid))

    @app.get("/teams/<int:tid>/premier/brief")
    def team_brief(tid: int):
        t = get_team(tid)
        m = request.args.get("map") or week_map(t)[0]
        if m and m not in pool(t) and m not in known_maps:
            abort(404)
        qv = app.extensions["nexus"].get("strat_questions_view")            # 5.149.0
        return render_template("premier_brief.html", **ctx(t, "overview", b=brief(t, m) if m else {"map": None}, qs=qv(t, m) if qv and m else None,
                                                           pool=pool(t), discord=t.discord_info))

    # ------------------------------------------------------------------ match screen (second screen)
    def minutes_to_match(t, now: datetime | None = None) -> float | None:
        """Minutes until today's match time (negative once it started), or None when today isn't a match day."""
        from .availability import DEFAULT_DAYS
        now = now or datetime.now()
        b = brief_cfg(t)
        if now.weekday() not in (b.get("days") or DEFAULT_DAYS):
            return None
        try:
            hh, mm = (int(x) for x in str(b.get("time") or "20:00").split(":"))
        except ValueError:
            return None
        return (now.replace(hour=hh, minute=mm, second=0, microsecond=0) - now).total_seconds() / 60

    def match_window(t, now: datetime | None = None) -> bool:
        """True from 90 min before the match time to 3 h after it, on match days (server time)."""
        from .availability import DEFAULT_DAYS
        now = now or datetime.now()
        b = brief_cfg(t)
        if now.weekday() not in (b.get("days") or DEFAULT_DAYS):
            return False
        try:
            hh, mm = (int(x) for x in str(b.get("time") or "20:00").split(":"))
        except ValueError:
            return False
        start = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
        mins = (now - start).total_seconds() / 60
        return -90 <= mins <= 180

    def strat_needs(t, m, strats, lineups, comp_agents, b, me_name, me_pid) -> dict:
        """4.83: per strat of the map, the lineups it needs (web/strats.strat_lineups), yours marked (your comp agent
        or your name on the agent token), with a link to practise or record it in the 3D trainer."""
        from ..stats import lineups as lu3
        from ..stats import stratlineups as sl
        ext = app.extensions["nexus"]
        fn = ext.get("strat_lineups")
        if not m or fn is None or not strats:
            return {}
        my_agent = next((p["agent"] for p in (b.get("comp") or {}).get("picks", []) if me_name and p.get("player") == me_name), "")
        out = {}
        for x in strats:
            full = store.strat(x["id"]) or {}
            try:
                steps = fn(t, full, ideas=[], library=lineups)
            except Exception:
                app.logger.exception("lineups for a strat")
                steps = []
            if steps:
                out[x["id"]] = {"steps": steps, "side": full.get("side") or ""}
        if any(sl.missing(v["steps"]) for v in out.values()) and ext.get("lineup_ideas"):
            try:
                ideas = ext["lineup_ideas"](t, m)
            except Exception:
                ideas = []
            for v in out.values():
                sl.match(v["steps"], lineups, v["side"], ideas)
        d3 = ext["lineup3d"](me_pid, m) if me_pid and ext.get("lineup3d") else {"map": None, "have": []}
        for v in out.values():
            mine = []
            for st in v["steps"]:
                for u in st["uses"]:
                    u["mine"] = bool(me_name) and (u["player"] == me_name or (not u["player"] and u["agent"] == my_agent))
                    if u["mine"]:
                        key = lu3.SLOT_KEY.get(u["slot"].lower(), "")
                        have = next((h for h in d3["have"] if h["agent"] == u["agent"] and h["ability"] == key), None)
                        if d3["map"] and have:
                            u["d3"] = url_for("aim_lineup_play", pid=me_pid, map_name=d3["map"], ids=have["id"])
                        elif d3["map"] and key:
                            u["d3"] = url_for("aim_lineup_record", pid=me_pid, map=d3["map"], agent=u["agent"], ability=key,
                                              name=(f"{u['agent']} {key} {u['near']}".strip())[:60])
                        mine.append((st["step"], u))
            v["mine"] = mine
            v["n"] = sum(len(st["uses"]) for st in v["steps"])
            v["missing"] = sl.missing(v["steps"])
        return out

    # ------------------------------------------------------------------ 5.60: the buy helper (stats/buycalc.py)
    def buy_track(t) -> dict:
        today = datetime.now().date().isoformat()
        bt = t.sync_info.get("buy") or {}
        if bt.get("day") != today:                     # a new day, a new match
            bt = {"day": today, "start": bt.get("start") or "attack", "rounds": []}
        return bt

    def buy_view(bt: dict, lowest) -> dict:
        from ..stats import buycalc as bc
        st = bc.state(bt["rounds"], bt["start"])
        return {"start": bt["start"], "rounds": bt["rounds"], "state": st, "call": bc.call(st, lowest)}

    @app.route("/api/teams/<int:tid>/buy", methods=["GET", "POST"])
    def team_buy(tid: int):
        """GET ?lowest=: where the match is and the buy call. POST {act: won | lost | undo | reset | start, plant,
        start}: someone of the team taps the round's result; everyone's match screen shows it."""
        t = get_team(tid)
        try:
            lowest = int(request.args.get("lowest", "")) if request.args.get("lowest", "").strip() else None
        except ValueError:
            lowest = None
        bt = buy_track(t)
        if request.method == "POST":
            b = request.get_json(silent=True) or {}
            act = b.get("act")
            if act in ("won", "lost") and len(bt["rounds"]) < 40:
                bt["rounds"].append({"won": act == "won", "plant": bool(b.get("plant"))})
            elif act == "undo" and bt["rounds"]:
                bt["rounds"].pop()
            elif act == "reset":
                bt["rounds"] = []
            elif act == "start" and b.get("start") in ("attack", "defense"):
                bt["start"] = b["start"]
            else:
                return jsonify(error="That's no round result."), 400
            info = t.sync_info
            info["buy"] = bt
            if act == "reset" and (info.get("matchday") or {}).get("day") == bt.get("day"):
                info["matchday"] = {**info["matchday"], "comp": [], "used": {}, "caller": {}}    # 5.70: a new match
            store.update_team(tid, sync=info)
        return jsonify(buy_view(bt, lowest))

    # ------------------------------------------------------------------ 5.70: more for match day (stats/matchday.py)
    def day_state(t) -> dict:
        today = datetime.now().date().isoformat()
        md = t.sync_info.get("matchday") or {}
        if md.get("day") != today:
            md = {"day": today, "comp": [], "used": {}, "caller": {}, "ready": []}
        return md

    def agent_set() -> set[str]:
        from ..stats import matchday as mdy
        roles.load(cache_dir)
        return set(roles.all_agents()) | set(mdy.ULT)

    def matchday_view(t, md: dict, m: str | None, oid: str) -> dict:
        from ..stats import matchday as mdy
        bt = buy_track(t)
        n = len(bt["rounds"]) + 1
        s = pj.scouted(t.id, oid) if oid else None
        names = {x["pid"]: (store.profile(x["pid"]).name if store.profile(x["pid"]) else "?") for x in t.member_list}
        half = 1 if n <= 12 else 2
        cid = (md.get("caller") or {}).get(str(half))
        ext = app.extensions["nexus"]
        warm = []                                         # 5.73: who did his warm-up / practice today
        if "practice_streak" in ext:
            for x in t.member_list:
                if x.get("kind", "starter") != "starter":
                    continue
                try:
                    warm.append({"name": names.get(x["pid"], "?"), "done": bool(ext["practice_streak"](x["pid"])["today"])})
                except Exception:                     # noqa: BLE001
                    pass
        return {"round": n, "comp": md.get("comp") or [], "warm": warm, "notes": (md.get("notes") or [])[-12:],
                "overtime": mdy.overtime(bt["rounds"]),                                     # 5.79
                "timeout": mdy.timeout(bt["rounds"], bt["start"]), "ults": mdy.ults(md.get("comp") or [], md.get("used") or {}, n),
                "comp_info": mdy.comp_info(s, m or "", md["comp"]) if s and md.get("comp") else None,
                "half": mdy.halftime(bt["rounds"], bt["start"], mdy.their_lines(map_lines(s, m)) if s and m else None),
                "caller": {"half": half, "pid": cid, "name": names.get(cid, "")},
                "ready": [names.get(p, "?") for p in md.get("ready") or []],
                "members": [[pid, nm] for pid, nm in names.items()]}

    def mdy_star(tid: int, oid: str | None) -> dict | None:
        from ..stats import matchday as mdy
        return mdy.star(pj.scouted(tid, oid)) if oid else None

    def mdy_last(t, m: str | None) -> list[dict]:
        from ..stats import matchday as mdy
        if not m:
            return []
        try:
            return mdy.last_on_map(team_data(t)["matches"], m)
        except Exception:                                 # noqa: BLE001
            return []

    @app.post("/teams/<int:tid>/match/overtime")
    def team_ot_plan(tid: int):
        """5.79: the team's overtime plan for a map (shown at 12–12)."""
        t = get_team(tid, manage=True)
        m = request.form.get("map", "")
        if m not in pool(t):
            abort(400)
        info = t.sync_info
        info.setdefault("ot_plan", {})[m] = request.form.get("plan", "").strip()[:400]
        store.update_team(tid, sync=info)
        return redirect(url_for("team_match", tid=tid, map=m) + "#md-ot")

    def post_numbers(t) -> dict | None:
        """5.73: the last team match's three numbers against your average (stats/postmatch.py)."""
        from ..stats import postmatch
        try:
            return postmatch.compare(team_data(t)["matches"])
        except Exception:                                 # noqa: BLE001
            return None
    app.extensions["nexus"]["post_numbers"] = post_numbers

    # ------------------------------------------------------------------ 5.83: result cards and the weekly digest
    res_last = [0.0]

    def results_tick(now: float | None = None, force: bool = False) -> int:
        """Every team match that isn't a Premier review (those post their own): a card in the team's channel, once."""
        from ..discord import post as dpost
        from ..stats import postmatch
        if not force and time.time() - res_last[0] < 1800:
            return 0
        res_last[0] = time.time()
        sent = 0
        for t in store.all_teams():
            url = t.discord_info.get("prep_url") or t.discord_info.get("focus_url")
            info = t.sync_info
            if not url or "results" in (info.get("posts_off") or []):
                continue
            try:
                items = sorted(team_data(t)["matches"], key=lambda mt: str(getattr(mt[0], "started_at", "") or ""))
            except Exception:                             # noqa: BLE001
                continue
            reviewed = {r.get("match_id") for r in pj.reviews(t.id)}
            seen = set(info.get("result_posted") or [])
            if not seen:                                 # first run: don't post the whole history
                info["result_posted"] = [m.match_id for m, _ in items][-200:]
                store.update_team(t.id, sync=info)
                continue
            new = [(m, tm) for m, tm in items if m.match_id not in seen and m.match_id not in reviewed][-3:]
            for m, tm in new:
                prev = [postmatch.numbers(x, y) for x, y in items if x.match_id != m.match_id][-20:]
                avg = {k: (round(sum(p[k] for p in prev if p[k] is not None) / max(1, sum(1 for p in prev if p[k] is not None)))
                           if any(p[k] is not None for p in prev) else None) for k in ("first_death", "traded", "postplant")}
                try:
                    dpost(url, "", embeds=[postmatch.card(m, tm, avg, mode_name(m.queue))])
                    sent += 1
                except Exception:                         # noqa: BLE001
                    app.logger.exception("result card")
            info["result_posted"] = (list(seen) + [m.match_id for m, _ in items if m.match_id not in seen])[-400:]
            store.update_team(t.id, sync=info)
        return sent
    app.extensions["nexus"].setdefault("ticks", []).append(results_tick)
    app.extensions["nexus"]["results_tick"] = results_tick

    def digest_tick(now: datetime | None = None) -> list[int]:
        """Mondays from 10:00: last week in one message: games together, practice, goals, what's next."""
        from ..discord import post as dpost
        from ..stats import teamlife as tl
        now = now or datetime.now()
        if now.weekday() != 0 or now.hour < 10:
            return []
        wk = now.date().isocalendar()[:2]
        done = []
        ext = app.extensions["nexus"]
        for t in store.all_teams():
            url = t.discord_info.get("prep_url") or t.discord_info.get("focus_url")
            info = t.sync_info
            if not url or "digest" in (info.get("posts_off") or []) or info.get("digest_week") == list(wk):
                continue
            since = (now - timedelta(days=7)).isoformat()
            try:
                games = [(m, tm) for m, tm in team_data(t)["matches"] if str(getattr(m, "started_at", "")) >= since[:10]]
            except Exception:                             # noqa: BLE001
                games = []
            won = sum(1 for m, tm in games if sum(1 for r in m.rounds if r.winning_team == tm) * 2 > len(m.rounds))
            prac = []
            for x in t.member_list:
                p = store.profile(x["pid"])
                if p and "practice_days" in ext:
                    days = ext["practice_days"](p.id)
                    prac.append((p.name, sum(1 for d in days if d >= since[:10])))
            cols = ext["avail_cols"](t, now.date(), 7) if "avail_cols" in ext else []
            nxt = cols[0] if cols else None
            lines = [f"🗓 **{t.name}: last week**",
                     f"Games together: **{len(games)}** ({won} won)" if games else "No games together last week.",
                     "Practice days: " + ", ".join(f"{n} {k}" for n, k in sorted(prac, key=lambda x: -x[1])) if prac else ""]
            duties = tl.duties_for(info.get("duties") or [], [(x["pid"], (store.profile(x["pid"]).name if store.profile(x["pid"]) else "?"))
                                                              for x in t.member_list if x.get("kind", "starter") == "starter"], now.date())
            if duties:
                lines.append("This week: " + ", ".join(f"{d['duty']}: {d['name']}" for d in duties))
            if nxt:
                lines.append(f"Next: {nxt.get('what', '')} {nxt.get('date', '')} {nxt.get('time') or ''}".strip())
            try:
                dpost(url, "\n".join(x for x in lines if x))
                info["digest_week"] = list(wk)
                store.update_team(t.id, sync=info)
                done.append(t.id)
            except Exception:                             # noqa: BLE001
                app.logger.exception("weekly digest")
        return done
    app.extensions["nexus"].setdefault("ticks", []).append(digest_tick)
    app.extensions["nexus"]["digest_tick"] = digest_tick

    def keep_note(tid: int, day: str, note: dict) -> None:
        """5.73: round notes stay after the day (data/teams/<tid>/roundnotes.json: {day: [note]}) for the review."""
        p = sr.team_dir(tid) / "roundnotes.json"
        try:
            d = json.loads(p.read_text())
        except (OSError, ValueError):
            d = {}
        d.setdefault(day, []).append(note)
        d = dict(sorted(d.items())[-60:])
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False))
        tmp.replace(p)
    def round_notes(tid: int) -> dict:
        try:
            return json.loads((sr.team_dir(tid) / "roundnotes.json").read_text())
        except (OSError, ValueError):
            return {}
    app.extensions["nexus"]["round_notes"] = round_notes

    @app.route("/api/teams/<int:tid>/matchday", methods=["GET", "POST"])
    def team_matchday(tid: int):
        """GET ?map=&opp=: the ult tracker, their comp, the half-time recap, the caller, who's here. POST {act: comp
        (agents) | ult (agent) | unult (agent) | caller (pid, half) | ready | reset}."""
        from ..stats import matchday as mdy
        t = get_team(tid)
        md = day_state(t)
        if request.method == "POST":
            b = request.get_json(silent=True) or {}
            act = b.get("act")
            if act == "comp":
                md["comp"] = mdy.clean_comp(b.get("agents") or [], agent_set())
                md["used"] = {a: r for a, r in (md.get("used") or {}).items() if a in md["comp"]}
            elif act in ("ult", "unult") and b.get("agent") in (md.get("comp") or []):
                if act == "ult":
                    md.setdefault("used", {})[b["agent"]] = len(buy_track(t)["rounds"]) + 1
                else:
                    (md.get("used") or {}).pop(b["agent"], None)
            elif act == "caller" and str(b.get("half")) in ("1", "2"):
                pid = b.get("pid")
                if pid not in (None, "") and not any(x["pid"] == pid for x in t.member_list):
                    abort(400)
                md.setdefault("caller", {})[str(b["half"])] = pid if pid not in (None, "") else None
            elif act == "ready":
                me = next((x["pid"] for x in t.member_list if x.get("user_id") == g.user.id), None)
                if me is None:
                    me = next((x["pid"] for x in t.member_list if (p := store.profile(x["pid"])) and g.user.display_name
                               and p.riot_id.lower() == g.user.display_name.lower()), None)
                if me is None:
                    abort(400)
                rd = set(md.get("ready") or [])
                rd ^= {me}
                md["ready"] = sorted(rd)
            elif act == "note":                              # 5.73: a round note (typed or said)
                text = str(b.get("text") or "").strip()[:200]
                if not text:
                    abort(400)
                note = {"round": len(buy_track(t)["rounds"]) + 1, "text": text, "by": g.user.label}
                md.setdefault("notes", []).append(note)
                md["notes"] = md["notes"][-60:]
                keep_note(tid, md["day"], note)
            elif act == "reset":
                md = {"day": md["day"], "comp": [], "used": {}, "caller": {}, "ready": md.get("ready") or [], "notes": md.get("notes") or []}
            else:
                abort(400)
            info = store.team(tid).sync_info
            info["matchday"] = md
            store.update_team(tid, sync=info)
            t = store.team(tid)
        m = request.args.get("map") or None
        oid = request.args.get("opp", "")
        if oid and not re.fullmatch(r"[A-Za-z0-9-]{1,64}", oid):
            oid = ""
        return jsonify(matchday_view(t, md, m, oid))

    @app.post("/teams/<int:tid>/match/pistol")
    def team_pistol(tid: int):
        """5.70: the pistol plan for a map and side: what to buy and the plan, big on the match screen."""
        t = get_team(tid, manage=True)
        m, side = request.form.get("map", ""), request.form.get("side", "")
        if m not in pool(t) or side not in ("attack", "defense"):
            abort(400)
        info = t.sync_info
        pp = info.setdefault("pistol", {}).setdefault(m, {})
        buy, plan = request.form.get("buy", "").strip()[:120], request.form.get("plan", "").strip()[:400]
        if buy or plan:
            pp[side] = {"buy": buy, "plan": plan, "by": g.user.label}
        else:
            pp.pop(side, None)
        store.update_team(tid, sync=info)
        return redirect(url_for("team_match", tid=tid, map=m, side=side) + "#pistol")

    @app.get("/teams/<int:tid>/match")
    def team_match(tid: int):
        """Everything for the match you're playing, on one screen: comp, plans, strats, lineups, the opponent."""
        from .lineups import clip_info
        t = get_team(tid)
        maps = pool(t)
        m = request.args.get("map") or week_map(t)[0] or (maps[0] if maps else None)
        if m and m not in maps and m not in known_maps:
            abort(404)
        b = brief(t, m) if m else {"map": None}
        plans = (sr.read_plans(t.id, m) or {}).get("plans", []) if m else []
        strats = [x for x in store.strats(t.id) if x["map"] == m]
        comp_agents = [p["agent"] for p in (b.get("comp") or {}).get("picks", [])]
        lineups = store.lineups(t.id, m) if m else []
        for r in lineups:
            r["clip"] = clip_info(r["url"]) if r.get("url") else None
        lineups.sort(key=lambda r: (r["agent"] not in comp_agents, r["agent"], r.get("site") or "", r["title"]))
        # you: the member linked to your account (or named like your in-game name)
        me_name, me_pid = "", None
        for mm in t.member_list:
            p = store.profile(mm["pid"])
            if p and (mm.get("user_id") == g.user.id or (g.user.display_name and p.riot_id.lower() == g.user.display_name.lower())):
                me_name, me_pid = p.name, p.id
        needs = strat_needs(t, m, strats, lineups, comp_agents, b, me_name, me_pid)        # 4.83
        idx = pj.scout_index(t.id)
        opponents = sorted(((tm["id"], tm["name"]) for tm in (idx.get("teams") or {}).values()), key=lambda x: x[1].lower())
        opp = None
        oid = request.args.get("opp", "")
        if oid:
            s = pj.scouted(tid, oid)
            if s:
                mp = (s.get("maps") or {}).get(m) or {}
                opp = {"id": oid, "name": s.get("name"), "tag": s.get("tag", ""), "record": f"{s.get('wins', 0)}–{s.get('losses', 0)}",
                       "map": mp, "lines": map_lines(s, m) if m else [], "general": general_lines(s)[:3],
                       "econ": [x for x in (s.get("economy") or {}).get("lines", []) if not x.startswith("Pistol")][:2],
                       "comps": (mp.get("comps") or [])[:2], "replays": replays_of(t, s, m)}
        roles.load(cache_dir)
        return render_template("team_match.html", **ctx(t, "match", b=b, sel=m, maps=maps, plans=plans, strats=strats,
                                                         lineups=lineups, comp_agents=comp_agents, me_name=me_name, needs=needs,
                                                         opponents=opponents, opp=opp, live=match_window(t),
                                                         pistol=((t.sync_info.get("pistol") or {}).get(m) or {}),          # 5.70
                                                         opp_pistols=[x for x in ((pj.scouted(tid, oid) or {}).get("economy") or {}).get("lines", [])
                                                                      if x.startswith("Pistol")][:2] if oid else [],
                                                         agents=sorted(agent_set()), post=post_numbers(t),          # 5.73
                                                         star=mdy_star(tid, oid), last_map=mdy_last(t, m),          # 5.79
                                                         ot_plan=((t.sync_info.get("ot_plan") or {}).get(m) or ""), ot_tips=__import__("nexus.stats.matchday", fromlist=["OT_TIPS"]).OT_TIPS,
                                                         warm=(app.extensions["nexus"].get("aim") or {}).get("card", lambda *_: None)(t, g.user.id),
                                                         side=request.args.get("side") if request.args.get("side") in ("attack", "defense") else "attack"))

    @app.post("/teams/<int:tid>/premier/brief/post")
    def team_brief_post(tid: int):
        t = get_team(tid, manage=True)
        try:
            m = post_brief(t)
            flash(f"Posted the {m} brief to Discord.", "ok")
        except Exception as e:
            flash(str(e), "error")
        return redirect(url_for("team_premier", tid=tid))

    @app.post("/teams/<int:tid>/premier/settings")
    def team_premier_settings(tid: int):
        t = get_team(tid, manage=True)
        f = request.form
        info = t.sync_info
        b = dict(info.get("brief") or {})
        if "points_target" in f:                              # 5.54: the stage's points target
            pi = dict(t.premier_info)
            try:
                tg = int(f.get("points_target") or 0)
            except ValueError:
                tg = 0
            if 100 <= tg <= 3000:
                pi["target"] = tg
            else:
                pi.pop("target", None)
            store.update_team(tid, premier=pi)
            flash(f"Points target: {tg}." if pi.get("target") else "No points target.", "ok")
            return redirect(url_for("team_premier", tid=tid) + "#points")
        if "follow_pool" in f:                                # team maps follow the stage's map pool
            pi = dict(t.premier_info)
            pi["follow_pool"] = f.get("follow_pool") == "1"
            store.update_team(tid, premier=pi)
            if pi["follow_pool"]:
                pj.apply_pool(get_team(tid))
            flash("Map pool: " + ("follows the Premier stage." if pi["follow_pool"] else "your own list (the team's ⚙ Settings)."), "ok")
            return redirect(url_for("team_premier", tid=tid) + "#schedule")
        if "week_map" in f:                                   # the week's map, by hand (only for this week)
            m = f.get("week_map", "")
            if m and m not in pool(t) and m not in known_maps:
                abort(400)
            b.update(map=m, map_week=week_id() if m else "")
        else:
            b["on"] = bool(f.get("on"))
            b["days"] = sorted({int(d) for d in f.getlist("days") if d.isdigit() and 0 <= int(d) <= 6})
            tm = f.get("time", "20:00")
            b["time"] = tm if re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", tm) else "20:00"
            try:
                b["before"] = max(10, min(240, int(f.get("before", 60))))
            except ValueError:
                b["before"] = 60
            if any(f"pd_{i}" in f for i in range(7)):         # 4.88: the Premier week (match / practice per weekday)
                b["premier_days"] = {str(i): f.get(f"pd_{i}") for i in range(7) if f.get(f"pd_{i}") in ("match", "practice")}
            pt = f.get("practice_time", "")
            b["practice_time"] = pt if re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", pt) else ""
            b["ping"] = bool(f.get("ping"))                   # 4.85
            pa = f.get("ping_at", "12:00")
            b["ping_at"] = pa if re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", pa) else "12:00"
        info["brief"] = b
        store.update_team(tid, sync=info)
        flash("Saved.", "ok")
        return redirect(url_for("team_premier", tid=tid))

    return pj
