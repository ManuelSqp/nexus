"""5.113: compare two players side by side (/compare?a=<player>&b=<player>).

Both power graphs on one radar (the same skills, each graded against players of that player's own rank), the
overview numbers of the last 20 ranked games next to each other with who's ahead, the 0-1000 score, the rank, the
top agents and the maps both played. Anyone you can see: your own players and the players of your teams (the same
rule as every player page). Reached from the "online" list (Compare next to a teammate), a team page's online
chips, and Home's header when you look at another player.
"""
from __future__ import annotations

from flask import abort, g, render_template, request, url_for

from .home import TILES, numbers

COLOURS = ("#f4b740", "#6aa8f7")          # A: the accent, B: blue (both readable on dark and light)


def side(store, sr, p) -> dict:
    """One player's column: name, rank, score, overview numbers, power graph (skills), top agents, maps."""
    from ..stats import power, replayskills, skills
    from ..stats import rank as rk
    from ..stats.aggregate import RANKED, by_agent, by_map, filter_rows
    from .home import replay_numbers
    gs = sr.games(p.id)
    rows = gs.rows()
    ranked = [r for r in rows if r.get("queue") in RANKED]
    pts, _ = rk.series(rk.RankStore(sr.rank_path(p.id)).load(), rows)
    sk = skills.profile(rows, replays=replay_numbers(store, gs.load().get("puuid") or ""),
                        rpool=replayskills.pool(store.data_dir / "replays"))
    return {"p": p, "rank": rk.summary(pts), "score": power.summary(filter_rows(rows)), "nums": numbers(ranked[:20]),
            "games": len(ranked[:20]), "skills": sk, "agents": by_agent(filter_rows(rows))[:5],
            "maps": {m["map"]: m for m in by_map([r for r in rows if r.get("queue") in RANKED])}}


def radar(a: dict | None, b: dict | None) -> dict | None:
    """Both shapes on the same rings: skill names from whichever has them (both use stats/skills.SKILLS order)."""
    from ..stats.skills import radar as one
    base = (a or {}).get("skills") or (b or {}).get("skills")
    if not base:
        return None
    r = one(base)
    r["shapes"] = [one(x["skills"])["shape"] if x and x.get("skills") else "" for x in (a, b)]
    r["names"] = [s["name"] for s in base]
    r["pcts"] = [[s.get("pct") for s in (x or {}).get("skills") or []] if x else [] for x in (a, b)]
    return r


def rows_table(A: dict, B: dict) -> list[dict]:
    """The overview numbers next to each other; "lead" is 0 (A ahead), 1 (B ahead) or None."""
    out = []
    for key, label, fmt, better in TILES:
        va, vb = A["nums"].get(key), B["nums"].get(key)
        if va is None and vb is None:
            continue
        lead = None
        if better is not None and va is not None and vb is not None and abs(va - vb) > 1e-9:
            lead = 0 if va > vb else 1
        out.append({"label": label, "a": "–" if va is None else fmt.format(va), "b": "–" if vb is None else fmt.format(vb),
                    "lead": lead, "count": better is None})
    return out


def choices(store, uid: int) -> list:
    """Every player this account may look at: its own and the players of its teams (by name)."""
    seen, out = set(), []
    for p in store.profiles(uid):
        seen.add(p.id)
        out.append(p)
    for t in store.teams_for_user(uid):
        for m in t.member_list:
            p = store.profile(m.get("pid")) if m.get("pid") not in seen else None
            if p is not None and t.owner_id == p.owner_id:
                seen.add(p.id)
                out.append(p)
    return sorted(out, key=lambda p: p.riot_id.lower())


def default_player(store, user) -> int | None:
    """You: the player named like your in-game name, else your first, else the team player linked to you."""
    mine = store.profiles(user.id)
    me = next((p for p in mine if user.display_name and p.riot_id.lower() == user.display_name.lower()), None)
    if me or mine:
        return (me or mine[0]).id
    for t in store.teams_for_user(user.id):
        m = next((m for m in t.member_list if m.get("user_id") == user.id), None)
        if m:
            return m["pid"]
    return None


def linked_player(store, me_id: int, uid: int) -> int | None:
    """The player an account plays as in a team you share (for "Compare" in the online lists)."""
    for t in store.teams_for_user(me_id):
        m = next((m for m in t.member_list if m.get("user_id") == uid), None)
        if m and store.profile(m.get("pid")) is not None:
            return m["pid"]
    return None


def register(app, store, sr, view_profile) -> None:
    @app.get("/compare")
    def compare():
        opts = choices(store, g.user.id)
        ids = {p.id for p in opts}

        def pick(arg: str, fallback):
            try:
                v = int(request.args.get(arg) or 0)
            except ValueError:
                abort(400)
            return v or fallback
        a = pick("a", default_player(store, g.user))
        b = pick("b", next((p.id for p in opts if p.id != a), None))
        if a is None or b is None:
            return render_template("compare.html", A=None, B=None, opts=opts, a=a, b=b)
        if a not in ids or b not in ids:
            for x in (a, b):
                view_profile(x)                           # 404 for a player you may not see
        A, B = side(store, sr, view_profile(a)[0]), side(store, sr, view_profile(b)[0])
        maps = sorted(set(A["maps"]) & set(B["maps"]),
                      key=lambda m: -(A["maps"][m]["games"] + B["maps"][m]["games"]))
        return render_template("compare.html", A=A, B=B, opts=opts, a=a, b=b, colours=COLOURS,
                               radar=radar(A["skills"], B["skills"]), table=rows_table(A, B), maps=maps,
                               swap=url_for("compare", a=b, b=a))
