"""Lineups library (part of the strat book): one entry per smoke / molly / dart lineup with a clip link,
per team and map. Everyone in the team can add; the author and the team owner can delete."""
from __future__ import annotations

import re
from urllib.parse import parse_qs, urlsplit

from flask import abort, flash, g, redirect, render_template, request, url_for

from ..maps import AgentRegistry
from ..stats import roles

SIDES = ("", "attack", "defense")
SITES = ("", "A", "B", "C", "Mid")
TYPE_TITLE = {"smoke": "Smoke", "damage": "Molly", "slow": "Slow", "recon": "Recon", "flash": "Flash", "wall": "Wall",
              "trap": "Trap"}


# exactly these hosts (not "…youtube.com": evilyoutube.com would pass that)
YOUTUBE_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com"}


def clip_info(url: str) -> dict | None:
    """Only http(s) links; YouTube gets a thumbnail (the ID is checked, nothing else from the URL is used)."""
    try:
        u = urlsplit((url or "").strip())
    except ValueError:
        return None
    if u.scheme not in ("http", "https") or not u.netloc:
        return None
    host = u.netloc.lower().split(":")[0]
    vid = None
    if host in ("youtu.be",):
        vid = u.path.strip("/").split("/")[0]
    elif host in YOUTUBE_HOSTS:
        if u.path == "/watch":
            vid = (parse_qs(u.query).get("v") or [""])[0]
        elif u.path.startswith(("/shorts/", "/embed/", "/live/")):
            vid = u.path.split("/")[2] if len(u.path.split("/")) > 2 else None
    if vid and not re.fullmatch(r"[A-Za-z0-9_-]{6,20}", vid):
        vid = None
    return {"url": u.geturl(), "host": host.removeprefix("www."),
            "thumb": f"https://i.ytimg.com/vi/{vid}/mqdefault.jpg" if vid else None}


def register(app, store, get_team, known_maps: list[str]) -> None:
    @app.route("/teams/<int:tid>/lineups/quiz", methods=["GET", "POST"])
    def team_lineup_quiz(tid: int):
        """5.71: which of your lineups is this? (stats/lineupquiz.py)"""
        from ..stats import lineupquiz as lq
        t = get_team(tid)
        m = request.values.get("map") or None
        rows = []
        for r in store.lineups(t.id, m):
            c = clip_info(r["url"]) if r.get("url") else None
            rows.append({**r, "thumb": c["thumb"] if c else None})
        result = None
        if request.method == "POST":
            try:
                qid, pick = int(request.form.get("q", "")), int(request.form.get("pick", ""))
            except ValueError:
                abort(400)
            right = next((r for r in rows if r["id"] == qid), None)
            if right is None:
                abort(404)
            result = {"ok": pick == qid, "right": right["title"], "site": right.get("site", ""), "url": right.get("url", "")}
        q = lq.question(rows, map_name=m)
        maps = sorted({r["map"] for r in rows if r.get("thumb")})
        return render_template("lineup_quiz.html", t=t, tab="lineups", q=q, result=result, maps=maps, sel=m or "",
                               page_title="Lineup quiz")

    cache_dir = store.data_dir / "cache"
    agents_reg = AgentRegistry(cache_dir)

    def abilities() -> dict[str, list[str]]:
        try:
            ags = agents_reg.load()
        except Exception:
            ags = []
        out = {a["name"]: [ab["name"] for ab in a.get("abilities", [])] for a in ags if a.get("name")}
        for n in roles.all_agents():
            out.setdefault(n, [])
        return dict(sorted(out.items()))

    def maps_for(t) -> list[str]:
        return list(t.map_list) or sorted(known_maps)

    def search_items(t):
        """5.52: Ctrl+K finds the team's lineups."""
        return [("lineup", x["title"], url_for("team_lineups", tid=t.id, map=x["map"]),
                 f"{x['agent']} · {x['map']} · {t.name}") for x in store.lineups(t.id)[:80]]
    app.extensions["nexus"].setdefault("search_extra", []).append(search_items)

    @app.route("/teams/<int:tid>/lineups", methods=["GET", "POST"])
    def team_lineups(tid: int):
        t = get_team(tid)
        maps = maps_for(t)
        ab = abilities()
        if request.method == "POST":
            f = request.form
            m, agent = f.get("map", ""), f.get("agent", "")
            title = (f.get("title") or "").strip()[:80]
            if m not in maps and m not in known_maps:
                abort(400)
            if agent not in ab or not title:
                flash("Pick an agent and give the lineup a name.", "error")
                return redirect(url_for("team_lineups", tid=tid, map=m))
            url = (f.get("url") or "").strip()
            clip = clip_info(url) if url else None
            if url and not clip:
                flash("The clip link must start with https:// (YouTube, Medal, Outplayed, a Discord link …).", "error")
                return redirect(url_for("team_lineups", tid=tid, map=m))
            ability = f.get("ability", "")
            store.add_lineup(tid, g.user.id, map=m, agent=agent, ability=ability if ability in ab[agent] else "",
                             side=f.get("side") if f.get("side") in SIDES else "", site=f.get("site") if f.get("site") in SITES else "",
                             title=title, url=clip["url"][:500] if clip else "", notes=(f.get("notes") or "").strip()[:500])
            flash(f"Added {title}.", "ok")
            return redirect(url_for("team_lineups", tid=tid, map=m, agent=agent))
        sel = request.args.get("map") or ""
        if sel not in maps:
            fn = app.extensions["nexus"].get("week_map")
            wm = fn(t) if fn and t.premier_info.get("tag") else None
            sel = wm if wm in maps else (maps[0] if maps else "")
        rows = store.lineups(tid, sel) if sel else []
        counts = {}
        for r in store.lineups(tid):
            counts[r["map"]] = counts.get(r["map"], 0) + 1
        agent = request.args.get("agent", "")
        side = request.args.get("side", "")
        shown = [r for r in rows if (not agent or r["agent"] == agent) and (not side or r["side"] == side)]
        for r in shown:
            r["clip"] = clip_info(r["url"]) if r["url"] else None
            r["can_delete"] = bool(g.team_owner or r["author_id"] == g.user.id)
        groups: dict[str, list] = {}
        for r in shown:
            groups.setdefault(r["agent"], []).append(r)
        return render_template("team_lineups.html", t=t, tab="strats", maps=maps, sel=sel, counts=counts, groups=groups,
                               agents_with=sorted({r["agent"] for r in rows}), agent=agent, side=side, abilities=ab,
                               sides=SIDES, sites=SITES, premier_status=None, suggested=suggestions(t, sel, rows),
                               map_img=url_for("map_image", name=sel) if sel else "",
                               checks=checks_view(t), mates=[(u.id, u.label) for u in team_users(t) if u.id != g.user.id])

    # ---------------------------------------------------------------- 5.72: "check my lineup"
    def team_users(t) -> list:
        return [u for u in store.users() if not u.disabled and (u.id == t.owner_id or store.has_team_access(t.id, u.id))]

    def checks_view(t) -> dict:
        """{lid: [check]} and the ones waiting for you."""
        out: dict = {"by_lid": {}, "for_me": []}
        for c in t.sync_info.get("lineup_checks") or []:
            out["by_lid"].setdefault(c["lid"], []).append(c)
            if c["to"] == g.user.id and c["status"] == "asked":
                out["for_me"].append(c)
        return out

    @app.post("/teams/<int:tid>/lineups/<int:lid>/check")
    def lineup_check(tid: int, lid: int):
        """Ask a teammate to try your lineup in a custom game, or answer: it works / it doesn't (with a line)."""
        import secrets as _secrets
        import time as _time
        from . import push
        t = get_team(tid)
        r = store.lineup(lid)
        if r is None or r["team_id"] != tid:
            abort(404)
        info = t.sync_info
        cs = list(info.get("lineup_checks") or [])
        act = request.form.get("act")
        if act == "ask":
            try:
                to = int(request.form.get("to", ""))
            except ValueError:
                abort(400)
            if to == g.user.id or to not in {u.id for u in team_users(t)}:
                abort(400)
            cs = [c for c in cs if not (c["lid"] == lid and c["to"] == to)][-199:]
            cs.append({"id": _secrets.token_hex(4), "lid": lid, "title": r["title"], "map": r["map"], "from": g.user.id,
                       "from_name": g.user.label, "to": to,
                       "to_name": next((u.label for u in team_users(t) if u.id == to), ""), "status": "asked", "note": "", "at": _time.time()})
            push.send(store, to, f"{g.user.label} asks you to check a lineup", f"{r['map']}: {r['title']}",
                      url=url_for("team_lineups", tid=tid, map=r["map"]) + "#checks", tag=f"lc-{lid}", kind="strats")
            flash("Asked: they get a notification.", "ok")
        elif act in ("works", "broken"):
            c = next((c for c in cs if c["id"] == request.form.get("id") and c["lid"] == lid and c["to"] == g.user.id), None)
            if c is None:
                abort(404)
            c.update(status=act, note=request.form.get("note", "").strip()[:200], by_name=g.user.label, done=_time.time())
            push.send(store, c["from"], f"{r['title']}: " + ("it works" if act == "works" else "it doesn't work"),
                      c["note"] or f"{g.user.label} tried it.", url=url_for("team_lineups", tid=tid, map=r["map"]), tag=f"lc-{lid}",
                      kind="strats")
        else:
            abort(400)
        info["lineup_checks"] = cs
        store.update_team(tid, sync=info)
        return redirect(url_for("team_lineups", tid=tid, map=r["map"]) + "#checks")

    def suggestions(t, sel: str, rows: list[dict]) -> list[dict]:
        """4.20: lineups your team already throws again and again (replay files), not in the library yet."""
        from ..coach.replay import ABILITY_SLOT
        from ..stats import replayprep as rp
        fn = app.extensions["nexus"].get("team_replays")
        if not sel or fn is None:
            return []
        try:
            ex, ours = fn(t)
            found = rp.lineups(ex, ours).get(sel, []) if ex else []
        except Exception:
            return []
        try:
            slots = {a["name"]: {ab["slot"]: ab["name"] for ab in a.get("abilities", [])} for a in agents_reg.load() if a.get("name")}
        except Exception:
            slots = {}
        have = {(r["agent"], r["title"].lower()) for r in rows}
        out = []
        for x in found:
            ability = slots.get(x["agent"], {}).get(ABILITY_SLOT.get(x["slot"], ""), "")
            kind = TYPE_TITLE.get(x["type"], x["type"])
            x["title"] = f"{kind} {x['area']} from {x['from_area']}"[:80]
            if (x["agent"], x["title"].lower()) in have:
                continue
            x["ability"] = ability
            x["site"] = x["zone"] if x["zone"] in SITES else ""
            # the mini map shows the throw: both ends with room around them, 16:10
            x0, x1 = sorted((x["from"][0], x["to"][0]))
            y0, y1 = sorted((x["from"][1], x["to"][1]))
            w = max(x1 - x0 + 220, (y1 - y0 + 220) * 1.6, 360)
            h = w / 1.6
            x["box"] = f"{(x0 + x1) / 2 - w / 2:.0f} {(y0 + y1) / 2 - h / 2:.0f} {w:.0f} {h:.0f}"
            x["notes"] = (f"Thrown {x['n']}× in your replay files ({x['matches']} {'match' if x['matches'] == 1 else 'matches'}), "
                          f"around {int(x['t'] or 0)} s into the round, mostly by {x['who']}.")
            out.append(x)
        return out[:12]

    app.extensions["nexus"]["lineup_ideas"] = lambda t, m: suggestions(t, m, store.lineups(t.id, m))   # 4.83

    @app.post("/teams/<int:tid>/lineups/<int:lid>/delete")
    def lineup_delete(tid: int, lid: int):
        get_team(tid)
        r = store.lineup(lid)
        if r is None or r["team_id"] != tid:
            abort(404)
        if not (g.team_owner or r["author_id"] == g.user.id):
            abort(403)
        store.delete_lineup(lid)
        flash(f"Deleted {r['title']}.", "ok")
        return redirect(url_for("team_lineups", tid=tid, map=r["map"]))
