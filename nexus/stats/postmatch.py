"""5.73: three numbers after a match (Check-in, match screen): how often you died first, how many of your deaths were
traded, and how often you won after planting, in the last team match against your average. Plain data:
[(Match, team)] oldest first (web: team_data)."""
from __future__ import annotations

from .teamrounds import _pct


def numbers(m, team: str) -> dict:
    """{first_death (% of rounds your team died first), traded (% of your deaths traded within 5 s), postplant (% won
    of the rounds you planted), rounds}."""
    first = rounds = deaths = traded = planted = pwon = 0
    for rnd in m.rounds:
        ks = sorted(rnd.kills or [], key=lambda k: k.t_round_ms)
        if not ks:
            continue
        rounds += 1
        first += ks[0].victim_team == team
        for i, k in enumerate(ks):
            if k.victim_team != team or not k.killer or k.killer_team == team:
                continue
            deaths += 1
            if any(x.victim == k.killer and x.killer_team == team and x.t_round_ms - k.t_round_ms <= 5000 for x in ks[i + 1:]):
                traded += 1
        p = rnd.plant
        if p is not None and rnd.side_of(team) == "attack" and (p.team == team or not p.team):
            planted += 1
            pwon += rnd.winning_team == team
    return {"first_death": _pct(first, rounds), "traded": _pct(traded, deaths), "postplant": _pct(pwon, planted), "rounds": rounds}


def compare(items: list) -> dict | None:
    """The last match against the average of the ones before: {last: numbers, avg: numbers, map, won, lines}."""
    if not items:
        return None
    items = sorted(items, key=lambda mt: str(getattr(mt[0], "started_at", "") or ""))
    last_m, team = items[-1]
    last = numbers(last_m, team)
    prev = [numbers(m, t) for m, t in items[:-1][-20:]]
    avg = {}
    for k in ("first_death", "traded", "postplant"):
        vals = [p[k] for p in prev if p[k] is not None]
        avg[k] = round(sum(vals) / len(vals)) if vals else None
    lines = []
    if last["first_death"] is not None and avg["first_death"] is not None and last["first_death"] - avg["first_death"] >= 8:
        lines.append("You died first more often than usual: slow the openings down.")
    if last["traded"] is not None and avg["traded"] is not None and avg["traded"] - last["traded"] >= 8:
        lines.append("Fewer trades than usual: play closer together.")
    if last["postplant"] is not None and avg["postplant"] is not None and avg["postplant"] - last["postplant"] >= 15:
        lines.append("The post-plants went worse than usual: look at where you stood.")
    us = sum(1 for r in last_m.rounds if r.winning_team == team)
    return {"last": last, "avg": avg, "map": last_m.map_name, "score": f"{us}–{len(last_m.rounds) - us}",
            "won": us > len(last_m.rounds) - us, "lines": lines, "match_id": last_m.match_id}



# ---------------------------------------------------------------- 5.83: the result card in your Discord
def card(m, team: str, avg: dict, kind: str = "") -> dict:
    """A Discord embed for one of your matches: the score, your MVP (best of all ten) or Team MVP, the three numbers
    against your average and (5.111) your team's scoreboard. Only your team's players' names."""
    us = sum(1 for r in m.rounds if r.winning_team == team)
    them = len(m.rounds) - us
    n = numbers(m, team)
    board = scoreboard(m, team)
    lines = []
    if board:
        top = board[0]
        badge = "MVP" if top["place"] == 1 else "Team MVP"
        lines.append(f"**{badge}:** {top['name']} ({top['agent']}) {top['kda']}, score {top['rating']}"
                     + (" · best of all 10" if top["place"] == 1 else f" · {top['place_text']}"))
    lab = {"first_death": "Rounds you died first", "traded": "Deaths traded (5 s)", "postplant": "Won after planting"}
    for k, name in lab.items():
        if n[k] is not None:
            a = avg.get(k)
            lines.append(f"{name}: **{n[k]}%**" + (f" (usually {a}%)" if a is not None else ""))
    won = us > them
    if board:                                        # 5.111: the scoreboard of your team
        lines.append("")
        lines.append("```")
        lines.append(f"{'':2}{'Player':<14}{'Agent':<9}{'K/D/A':>9}{'ACS':>5}{'Score':>6} Place")
        for i, x in enumerate(board):
            mark = "★ " if i == 0 else "  "
            lines.append(f"{mark}{x['name'][:13]:<14}{x['agent'][:8]:<9}{x['kda']:>9}{x['acs']:>5}{x['rating']:>6} {x['place_short']}")
        lines.append("```")
    return {"title": f"{'WIN' if won else 'LOSS' if us < them else 'DRAW'} {us}–{them} on {m.map_name}" + (f" · {kind}" if kind else ""),
            "description": "\n".join(lines)[:3800], "color": 0x35D0A0 if won else 0xFF4655,
            "footer": {"text": "Nexus · score 0–1000 against the lobby, 500 = its average · your team only"}}


def scoreboard(m, team: str) -> list[dict]:
    """5.111: your team's players, best first, each with K/D/A, ACS and the 0-1000 score with the place among all
    ten (stats/power.py: the same numbers as the scoreboard on Home). Only names of your own team."""
    from .. import timeline
    from . import power
    tl = timeline.of(m)
    pts = {}
    for p in m.players.values():
        ms = power.match_score(tl, p.puuid)
        pts[p.puuid] = power.points(ms["score"]) if ms else None
    rounds = max(1, len(m.rounds))
    out = []
    for p in m.players_on(team):
        r = power.rating(pts.get(p.puuid), [v for k, v in pts.items() if k != p.puuid])
        out.append({"name": p.name, "agent": p.agent, "kda": f"{p.kills}/{p.deaths}/{p.assists}",
                    "acs": round((p.score or 0) / rounds), "rating": r["rating"] if r else "–",
                    "place": r["place"] if r else 99, "place_text": power.place_text(r),
                    "place_short": f"{r['place']}/{r['of']}" if r else "–"})
    return sorted(out, key=lambda x: (x["place"], -x["acs"]))
