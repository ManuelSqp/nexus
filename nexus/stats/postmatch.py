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
    """A Discord embed for one of your matches: the score, your MVP (your best ACS) and the three numbers against
    your average. Only your team's players: nothing about the other team's."""
    us = sum(1 for r in m.rounds if r.winning_team == team)
    them = len(m.rounds) - us
    n = numbers(m, team)
    ours = sorted(m.players_on(team), key=lambda p: -(p.score or 0))
    rounds = max(1, len(m.rounds))
    lines = []
    if ours:
        p = ours[0]
        lines.append(f"**MVP:** {p.name} ({p.agent}) {p.kills}/{p.deaths}/{p.assists}, ACS {round((p.score or 0) / rounds)}")
    lab = {"first_death": "Rounds you died first", "traded": "Deaths traded (5 s)", "postplant": "Won after planting"}
    for k, name in lab.items():
        if n[k] is not None:
            a = avg.get(k)
            lines.append(f"{name}: **{n[k]}%**" + (f" (usually {a}%)" if a is not None else ""))
    won = us > them
    return {"title": f"{'WIN' if won else 'LOSS' if us < them else 'DRAW'} {us}–{them} on {m.map_name}" + (f" · {kind}" if kind else ""),
            "description": "\n".join(lines)[:3800], "color": 0x35D0A0 if won else 0xFF4655,
            "footer": {"text": "Nexus · your team only"}}
