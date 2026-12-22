"""The home page: what's up today, for you and your teams, in one place.

Per team: the next match day and who's playing (and whether you answered), this week's map and the
brief, your focus. For you: your profile (rank, score, agents, match history; profile()), today's warm-up and a
quiz waiting. Jobs that
run or failed. What changed since your last visit (strats, drafts, notes, Premier reviews by others)."""
from __future__ import annotations

import json
import time
from datetime import date, datetime, timedelta


def _ts(iso: str) -> float:
    try:
        return datetime.fromisoformat(str(iso).replace("Z", "+00:00")).timestamp()
    except (TypeError, ValueError):
        return 0.0


def _done_today(store, pid: int) -> tuple[bool, int]:
    try:
        done = set(json.loads((store.profile_dir(pid) / "stats" / "training.json").read_text()).get("done", []))
    except (OSError, ValueError):
        done = set()
    today = date.today()
    d = today if today.isoformat() in done else today - timedelta(days=1)
    n = 0
    while d.isoformat() in done:
        n += 1
        d -= timedelta(days=1)
    return today.isoformat() in done, n


def today(app, store, sr, user, since: float) -> dict:
    ext = app.extensions["nexus"]
    out: dict = {"teams": [], "me": None, "jobs": [], "new": []}
    my_profiles = store.profiles(user.id)
    my_pids = {p.id for p in my_profiles}
    teams = store.teams_for_user(user.id)
    # ---- teams
    for t in teams:
        mine = next((m for m in t.member_list if m.get("user_id") == user.id), None)
        if mine is None and t.owner_id == user.id and user.display_name:
            p = next((p for p in my_profiles if p.riot_id.lower() == user.display_name.lower()), None)
            mine = next((m for m in t.member_list if p and m["pid"] == p.id), None)
        x = {"t": t, "mine": mine, "map": None, "avail": None, "my_answer": None, "focus": None, "own": None, "live": False}
        try:
            x["live"] = bool(ext["match_window"](t)) if "match_window" in ext else False
        except Exception:
            pass
        try:
            x["map"] = ext["week_map"](t) if "week_map" in ext else None
        except Exception:
            x["map"] = None
        try:
            a = ext["next_avail"](t) if "next_avail" in ext else None
        except Exception:
            a = None
        if a:
            x["avail"] = a
            if mine:
                x["my_answer"] = a["state"].get(mine["pid"])
        if mine:
            x["own"] = sr.read_own_focus(mine["pid"])
        try:                                         # 5.149.0: polls you haven't voted in, open questions for this week's map
            x["polls"] = ext["open_polls"](t, user.id) if "open_polls" in ext else []
            x["questions"] = ext["strat_questions"](t, x["map"]) if "strat_questions" in ext and x["map"] else 0
            x["rules"] = ext["rules_todo"](t, user.id) if "rules_todo" in ext else 0          # 5.150.0
        except Exception:                            # noqa: BLE001 (never break Home)
            x["polls"], x["questions"], x["rules"] = [], 0, 0
        x["focus"] = sr.my_focus(t, user.id)
        x["warm"] = None
        if x["live"] and "aim" in ext:          # match day: your warm-up, until it's ticked off
            try:
                w = ext["aim"]["card"](t, user.id)
                x["warm"] = w if w and not w["done"] else None
            except Exception:
                x["warm"] = None
        out["teams"].append(x)
        # what's new since the last visit (by others)
        for s in store.strats(t.id):
            mine = s.get("author_id") == user.id if s.get("author_id") else s["author"] in (user.username, user.display_name)
            if _ts(s["updated_at"]) > since and s.get("author") and not mine:      # 5.133.0: by id (names can change)
                out["new"].append({"t": _ts(s["updated_at"]), "kind": "strat", "text": f"{s['author']} changed the strat “{s['name']}” ({s['map']})",
                                   "url": ("strat_edit", {"tid": t.id, "sid": s["id"]}), "team": t.name})
        for d in store.drafts(t.id):
            if _ts(d["updated_at"]) > since and d.get("updated_by") not in (None, user.id):
                out["new"].append({"t": _ts(d["updated_at"]), "kind": "draft", "text": f"{d.get('editor') or 'Someone'} changed the draft “{d['name']}” ({d['map']})",
                                   "url": ("team_drafts", {"tid": t.id, "map": d["map"], "d": d["id"]}), "team": t.name})
        for n in store.team_notes(t.id)[:20]:
            if _ts(n["created_at"]) > since and n.get("author_id") != user.id:
                out["new"].append({"t": _ts(n["created_at"]), "kind": "note", "text": f"{n.get('author') or 'Someone'}: {n['text'][:90]}",
                                   "url": ("team_notes", {"tid": t.id}), "team": t.name})
        pj = ext.get("premier")
        if pj is not None:
            for r in pj.reviews(t.id)[:10]:
                if float(r.get("created") or 0) > since:
                    out["new"].append({"t": float(r["created"]), "kind": "review",
                                       "text": f"Review: {'won' if r.get('won') else 'lost'} {r.get('score')} on {r.get('map')} vs {r.get('opponent')}",
                                       "url": ("team_review_page", {"tid": t.id, "match_id": r["match_id"]}), "team": t.name})
    out["new"].sort(key=lambda x: -x["t"])
    out["new"] = out["new"][:12]
    # ---- me: your own player (the one named like your in-game name, else the first)
    me = next((p for p in my_profiles if user.display_name and p.riot_id.lower() == user.display_name.lower()), my_profiles[0] if my_profiles else None)
    if me is None:                                   # 5.106: no player of your own: the one you play as in a team
        linked = next((x["mine"] for x in out["teams"] if x["mine"] and x["mine"].get("user_id") == user.id), None)
        me = store.profile(linked["pid"]) if linked else None
    if me is not None:
        done, streak = _done_today(store, me.id)
        if "practice_streak" in ext:                 # 4.95: every day you practised, not only the ticked ones
            ps = ext["practice_streak"](me.id)
            done, streak = done or ps["today"], max(streak, ps["now"])
        q = sr.read_quiz(me.id)
        played = {r.get("created") for r in q.get("results") or []}
        from ..stats import quizagain
        out["me"] = {"p": me, "ask": sr.talks(me.id).open_ask(),               # 5.146.0: the coach's question
                     "again": len(quizagain.due(q)),                           # 5.145.0: wrong ones that are back
                     "warmup_done": done, "streak": streak,
                     "quiz": len(q.get("questions") or []) if q.get("questions") and q.get("created") not in played else 0,
                     "has_quiz": bool(q.get("questions")), "focus": sr.focus_view(me.id)}       # 5.144.0
    # ---- jobs: running now, or failed in the last day
    names = {"import": "history import", "tips": "playstyle tips", "premier": "Premier roster", "plans": "game plans",
             "focus": "weekly focus", "post": "Discord post", "scout": "scouting", "review": "match reviews",
             "schedule": "season schedule", "watch": "what to watch", "quiz": "quiz", "talk": "the coach's answer"}
    team_kinds = {"premier", "plans", "focus", "post", "scout", "review", "schedule"}
    tids = {t.id for t in teams}
    pname = {p.id: p.name for p in my_profiles}
    now = time.time()
    for key, st in sr.states().items():
        kind, _, rest = key.partition(":")
        ident = rest.split(":")[0]
        if not ident.isdigit():
            continue
        ident = int(ident)
        if (kind in team_kinds and ident not in tids) or (kind not in team_kinds and ident not in my_pids):
            continue
        if st["status"] in ("queued", "running") or (st["status"] == "error" and now - st["t"] < 86400):
            who = next((t.name for t in teams if t.id == ident), "") if kind in team_kinds else pname.get(ident, "")
            out["jobs"].append({"what": names.get(kind, kind), "who": who, "status": st["status"], "error": st.get("error", ""),
                                "age": int(now - st["t"])})
    for j in store.jobs_for_owner(user.id, 10):
        if j.status in ("queued", "running") or (j.status == "error" and now - _ts(j.created_at) < 86400):
            out["jobs"].append({"what": f"coaching {j.map or 'a match'}", "who": pname.get(j.profile_id, ""), "status": j.status,
                                "error": (j.error or "")[:140], "age": int(now - _ts(j.created_at)), "jid": j.id})
    return out


SESSION_SHOWN_H = 72       # 5.111: the last session's card shows for this long after its last game


def profile(store, sr, p, history: int = 20) -> dict:
    """The profile at the top of Home: rank and its line, the last ranked games as W/L, and the newest games by
    day, each with its coaching job (report ready, running, or none yet)."""
    from ..stats import rank as rk
    from ..report import skills_html
    from ..stats import games, playbadges, power, replayskills, skills
    from ..stats.aggregate import RANKED, by_agent, by_map, filter_rows
    gs = sr.games(p.id)
    rows = gs.rows()                                       # newest first
    pts, _ = rk.series(rk.RankStore(sr.rank_path(p.id)).load(), rows)
    ranked = [r for r in rows if r.get("queue") in RANKED][:history]
    jobs: dict = {}
    for j in store.jobs(p.id, 200):                        # newest job per match
        jobs.setdefault(j.match_id, j)
    days: list[dict] = []
    for r in rows[:history]:
        day = (r.get("started_at") or "")[:10]
        if not days or days[-1]["day"] != day:
            days.append({"day": day, "label": ".".join(reversed(day.split("-"))), "games": [], "won": 0})
        days[-1]["games"].append({**r, "job": jobs.get(r.get("match_id")),
                                  "rate": power.row_rating(r), "place": power.place_text(power.row_rating(r)),
                                  "tags": games.tags(r), "lobby": games.lobby_rank(r)})
        days[-1]["won"] += r.get("won") == 1.0
    wins = sum(r.get("won") == 1.0 for r in ranked)
    agents = by_agent(filter_rows(rows))[:3]
    for a in agents:                                       # the agent's best map (2+ games, win rate pulled to 50 %)
        maps = [m for m in by_map([r for r in rows if r.get("agent") == a["agent"] and r.get("queue") in RANKED])
                if m["games"] >= 2]
        a["best"] = max(maps, key=lambda m: m["wr_s"]) if maps else None
    try:                                                   # 5.121: the role your habits fit and an agent to try
        from ..stats import roles as agent_roles
        from ..stats.agentroles import overview as role_overview
        agent_roles.load(store.data_dir / "cache")
        ro = role_overview(filter_rows(rows))
        fit = ({"role": ro["suggested"], "strength": ro["strength"], "verdict": ro["verdict"], "match": ro["match"],
                "cls": ro["try_class"], "to_try": ro["to_try"][:2]} if ro.get("to_try") and ro.get("strength") != "open" else None)
    except Exception:                                      # noqa: BLE001 (a nice-to-have on Home: never break the page)
        fit = None
    from ..stats.sessions import last_session                     # 5.111
    sess = last_session([r for r in rows if r.get("queue") in RANKED], pts)
    if sess and (sess["ago_h"] is None or sess["ago_h"] > SESSION_SHOWN_H):
        sess = None
    return {"p": p, "rank": rk.summary(pts), "forecast": rk.forecast(pts), "session": sess, "chart": rk.chart(pts, width=600, height=170, last=40),
            "strip": [r.get("won") for r in reversed(ranked)], "wins": wins, "losses": len(ranked) - wins,
            "updated": gs.load().get("updated", ""), "account": card_of(rows, gs.load().get("account") or {}), "badges": playbadges.badges(rows),
            "score": power.summary(filter_rows(rows)), "agents": agents,
            "overview": overview([r for r in rows if r.get("queue") in RANKED]), "fit": fit,
            "skills_html": skills_html(skills.profile(rows, replays=replay_numbers(store, gs.load().get("puuid") or ""),
                                                      rpool=replayskills.pool(store.data_dir / "replays")),
                                       "Power graph", "panel pf-graph"),
            "busy": sr.busy(f"import:{p.id}"), "days": days}


TILES = (  # key, label, format, higher is better (None: a count, no arrow)
    ("adr", "Damage / round", "{:.1f}", True), ("kd", "K/D", "{:.2f}", True), ("hs", "Headshot %", "{:.1f} %", True),
    ("wr", "Win %", "{:.1f} %", True), ("kast", "KAST", "{:.1f} %", True), ("acs", "ACS", "{:.1f}", True),
    ("kad", "KAD", "{:.2f}", True), ("kpr", "Kills / round", "{:.2f}", True), ("opening", "Opening duels won", "{:.0f} %", True),
    ("wins", "Wins", "{:.0f}", None), ("kills", "Kills", "{:.0f}", None), ("deaths", "Deaths", "{:.0f}", None),
    ("assists", "Assists", "{:.0f}", None), ("fk", "First kills", "{:.0f}", None))
HEADLINE = ("wr", "kd", "adr", "kast", "opening")      # 5.121: what says how you play, in this order
COUNTS = ("wins", "kills", "deaths", "assists")       # raw totals: the rates already say it


def numbers(rows: list[dict]) -> dict:
    """The overview's numbers over some games (None where they don't have it)."""
    from ..stats.aggregate import summary
    if not rows:
        return {}
    s = summary(rows)
    k, d, a = (sum(r.get(x, 0) for r in rows) for x in ("kills", "deaths", "assists"))
    rounds = sum(r.get("rounds", 0) for r in rows)
    shots = [sum(x) for x in zip(*[r["shots"] for r in rows if r.get("shots")])] or [0, 0, 0]
    return {"adr": s["adr"], "kd": s["kd"], "hs": 100 * shots[0] / sum(shots) if sum(shots) else None,
            "wr": 100 * s["wr"], "kast": 100 * s["kast"] if s.get("kast") is not None else None, "acs": s["acs"],
            "kad": (k + a) / d if d else None, "kpr": k / rounds if rounds else None,
            "opening": 100 * s["opening_wr"] if s.get("opening_wr") is not None else None,
            "wins": sum(r.get("won") == 1.0 for r in rows), "kills": k, "deaths": d, "assists": a, "fk": s.get("fk")}


def overview(ranked: list[dict], n: int = 20) -> dict | None:
    """The overview strip: your last n ranked games, each rate with its change against the n before."""
    now, before = numbers(ranked[:n]), numbers(ranked[n:2 * n]) if len(ranked) >= n + 5 else {}
    if not now:
        return None
    tiles = []
    for key, label, fmt, better in TILES:
        v, v0 = now.get(key), before.get(key)
        if v is None:
            continue
        ch = None if better is None or v0 is None else v - v0
        tiles.append({"key": key, "label": label, "value": fmt.format(v), "change": None if ch is None else fmt.format(abs(ch)),
                      "up": None if ch is None or abs(ch) < 1e-9 else ch > 0, "big": better is not None})
    head = [t for k in HEADLINE for t in tiles if t["key"] == k]           # 5.121: five big numbers, the rest behind More
    more = [t for t in tiles if t["key"] not in HEADLINE and t["key"] not in COUNTS]
    return {"games": len(ranked[:n]), "before": len(ranked[n:2 * n]) if before else 0, "tiles": tiles,
            "head": head, "more": more, "wins": now["wins"], "losses": len(ranked[:n]) - now["wins"]}


def scoreboard(store, sr, p, mid: str) -> dict | None:
    """Both teams of one match from the cached match data (no API call): per player agent, rank, K/D/A, ACS, ADR,
    HS%, KAST, damage delta per round (DDΔ), first kills and deaths, rounds with 3+ kills, and the 0-1000 rating with the place in the lobby (stats/power.py); your team
    first, sorted by ACS."""
    from .. import pipeline, timeline
    from ..stats import power
    from ..stats.games import _stacks, kast_rounds, multi_kills, stacks_text
    if not pipeline.valid_match_id(mid):
        return None
    try:
        m = pipeline.load_match_from_file(store.data_dir / "cache" / "matches" / f"{mid}.json")
    except Exception:                                # noqa: BLE001 (not cached: only the summary was imported)
        return None
    me = m.find_player(p.name, p.tag) or m.players.get(sr.games(p.id).load().get("puuid") or "")
    tl, n = timeline.of(m), len(m.rounds) or 1
    fk: dict[str, int] = {}
    fd: dict[str, int] = {}
    for r in m.rounds:
        if r.kills:
            fk[r.kills[0].killer] = fk.get(r.kills[0].killer, 0) + 1
            fd[r.kills[0].victim] = fd.get(r.kills[0].victim, 0) + 1
    ours = me.team if me else m.teams[0]
    teams = []
    pts: dict[str, int | None] = {}
    kast, mk = kast_rounds(m), multi_kills(m)                 # 5.107
    from ..stats import winprob
    imp = winprob.impact(m, winprob.table(store.data_dir / "cache"))   # 5.114: rounds' worth of win chance
    util = utility(store, m)                                  # 5.112
    for team in [ours] + [t for t in m.teams if t != ours]:
        rows = []
        for x in m.players_on(team):
            dmg = sum((r.stats.get(x.puuid).damage_dealt or 0) for r in m.rounds if r.stats.get(x.puuid))
            shots = x.headshots + x.bodyshots + x.legshots
            ms = power.match_score(tl, x.puuid)
            pts[x.puuid] = power.points(ms["score"]) if ms else None
            rows.append({"name": x.riot_id, "agent": x.agent, "tier": x.tier, "me": me is not None and x.puuid == me.puuid,
                         "k": x.kills, "d": x.deaths, "a": x.assists, "acs": round(x.score / n), "adr": round(dmg / n),
                         "hs": round(100 * x.headshots / shots) if shots else None, "fk": fk.get(x.puuid, 0),
                         "fd": fd.get(x.puuid, 0), "puuid": x.puuid,
                         "kast": round(100 * kast.get(x.puuid, 0) / n) if m.rounds else None,
                         "ddd": round((x.damage_dealt - x.damage_received) / n) if x.damage_dealt or x.damage_received else None,
                         "mk": mk.get(x.puuid, 0), "util": util.get(x.puuid), "impact": imp.get(x.puuid),
                         "party": None, "_pid": x.party_id})
        won = m.team_rounds_won.get(team, 0) > max((v for t, v in m.team_rounds_won.items() if t != team), default=0)
        teams.append({"mine": team == ours, "won": won, "players": sorted(rows, key=lambda r: -r["acs"]),
                      "stacks": stacks_text(_stacks(m.players_on(team)))})
    mark_parties(teams)
    for t in teams:                                  # 5.104: everyone's 0-1000 rating against this lobby
        for r in t["players"]:
            who = r.pop("puuid")
            r["rate"] = power.rating(pts.get(who), [v for k, v in pts.items() if k != who])
            r["place"] = power.place_text(r["rate"])
    return {"teams": teams, "map": m.map_name}


SLOT_KEYS = (("grenade", "C"), ("ability1", "Q"), ("ability2", "E"), ("ultimate", "X"))


def utility(store, m) -> dict[str, dict]:
    """5.112: abilities each player used per round: {puuid: {"per": 2.4, "title": "C 12 · Q 9 · E 15 · X 2"}}.
    From the match data when it has them (HenrikDev's casts), else from the match's replay file when there is one
    (vrfkit's cast observations, no slot names); {} when neither has them."""
    n = len(m.rounds) or 1
    out: dict[str, dict] = {}
    if m.has_utility:
        for p in m.players.values():
            c = p.ability_casts or {}
            total = sum(int(c.get(k) or 0) for k, _ in SLOT_KEYS)
            out[p.puuid] = {"per": round(total / n, 1),
                            "title": " · ".join(f"{lab} {int(c.get(k) or 0)}" for k, lab in SLOT_KEYS)}
        return out
    from .. import pipeline, replayfile
    try:
        data = replayfile.load(store.data_dir / "replays", m.match_id) if pipeline.valid_match_id(m.match_id) else None
    except Exception:                                # noqa: BLE001 (no readable replay: no utility column)
        data = None
    if not data or not data.get("casts"):
        return {}
    counts: dict[str, int] = {}
    for _t, who, _slot in data["casts"]:
        counts[str(who).lower()] = counts.get(str(who).lower(), 0) + 1
    for p in m.players.values():
        k = counts.get(p.puuid.lower(), 0)
        out[p.puuid] = {"per": round(k / n, 1), "title": f"{k} abilities (from the replay file)"}
    return out


PARTY_MARKS = 4      # colours .pf-p1 ... .pf-p4 (a match has at most 4 groups of 2+: 2+2+1 on both teams)


def mark_parties(teams: list[dict]) -> None:
    """Who queued with whom: players of one team with the same HenrikDev party id get the same coloured mark, a
    party of one (solo) gets none. Groups are numbered in the order shown (your team first), so the colours stay
    the same each time the scoreboard opens; the mark's text says the party size and who was in it."""
    from ..stats.games import party_name
    n = 0
    for t in teams:
        groups: dict[str, list[dict]] = {}
        for r in t["players"]:
            pid = r.pop("_pid", "")
            if pid:
                groups.setdefault(pid, []).append(r)
        for members in groups.values():
            if len(members) < 2:
                continue
            n += 1
            for r in members:
                r["party"] = {"n": (n - 1) % PARTY_MARKS + 1, "size": party_name(len(members)),
                              "with": [o["name"] for o in members if o is not r]}


def card_of(rows: list[dict], account: dict) -> dict:
    """The player card and level for Home's header: from your newest game that has them (what you picked in game
    then), else from the account lookup an Update makes."""
    new = next((r for r in rows if r.get("card")), None)           # rows: newest first
    if new is None:
        return account
    return {"card": new["card"], "level": max(x for x in (new.get("level"), account.get("level"), 0) if x is not None)}


def newest_card(sr, pid: int) -> str:
    """The player card of a player's newest game that has one, else the account lookup's (the menu's avatars)."""
    data = sr.games(pid).load()
    best = max((r for r in data["games"].values() if r.get("card")), key=lambda r: r.get("started_at", ""), default=None)
    return best["card"] if best else (data.get("account") or {}).get("card") or ""


def replay_numbers(store, puuid: str):
    """match id -> your aim and movement numbers from that game's replay (replayskills), measured on first use."""
    from .. import pipeline, replayfile
    from ..stats import replayskills
    rd = store.data_dir / "replays"

    def of(mid: str) -> dict | None:
        got = replayskills.cached(rd, mid)
        if got is None and pipeline.valid_match_id(mid) and replayfile.has_replay(rd, mid.lower()):
            try:
                got = replayskills.cached(rd, mid, pipeline.load_match_from_file(
                    store.data_dir / "cache" / "matches" / f"{mid}.json"))
            except Exception:                        # noqa: BLE001 (no cached match: no numbers for it)
                got = None
        return (got or {}).get(puuid) if puuid else None
    return of
