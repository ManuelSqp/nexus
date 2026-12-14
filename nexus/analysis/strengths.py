"""What went well, found by code like the findings (findings.py), never by the model: each one a fact from the timeline,
so the report can say what to keep doing without inventing it. Kept apart from the findings: the coaching that
ranks what cost rounds never sees these.

Kinds (each about `team`; with `focus`, the ones about one player only when that player did it):
    trade        one of ours killed the enemy who had just killed a teammate (within 5 s)
    opening      our team got the first kill of the round
    clutch       we won a round after being down in numbers (1v2, 2v3, ...)
    post_plant   we planted and won the round
    retake       they planted and we defused
    eco_win      we won on an eco or a force against their full buy"""
from __future__ import annotations

from .findings import CHEAP, FULL, TRADE_S, _alive
from ..timeline import Timeline

KINDS = {
    "trade": "Trades made",
    "opening": "Opening kills",
    "clutch": "Clutches won",
    "post_plant": "Post-plants won",
    "retake": "Retakes won",
    "eco_win": "Won on a cheap buy",
}


def find(tl: Timeline, team: str, focus: str | None = None) -> list[dict]:
    """[{kind, round, t, players, text}] in round order."""
    opp = next((t for t in tl.teams if t != team), "")
    names = tl.names
    out: list[dict] = []

    def add(r, t, kind, players, text):
        if focus and players and focus not in players:
            return
        out.append({"kind": kind, "round": r.number, "t": round(t, 1), "players": players, "text": text})

    for r in tl.rounds:
        deaths = r.deaths()
        won = r.winner == team
        for i, e in enumerate(deaths):            # trades: a kill on someone who just killed one of ours
            if tl.team_of.get(e.actor) != team or tl.team_of.get(e.target) != opp:
                continue
            if any(p.actor == e.target and tl.team_of.get(p.target) == team and 0 <= e.t - p.t <= TRADE_S
                   for p in deaths[:i]):
                add(r, e.t, "trade", [e.actor], f"{names.get(e.actor, '?')} traded within {TRADE_S:.0f} s")
        if deaths and tl.team_of.get(deaths[0].actor) == team:
            add(r, deaths[0].t, "opening", [deaths[0].actor], f"{names.get(deaths[0].actor, '?')} got the first kill")
        if won:
            worst = None
            for e in deaths:
                us, them = _alive(r, tl.team_of, team, e.t + 0.01), _alive(r, tl.team_of, opp, e.t + 0.01)
                if us > 0 and us < them and (worst is None or them - us > worst[1] - worst[0]):
                    worst = (us, them, e.t)
            if worst:
                alive = [p for p, tm in tl.team_of.items() if tm == team
                         and not any(d.target == p and d.t <= worst[2] for d in deaths)]
                who = alive if worst[0] == 1 else []
                add(r, worst[2], "clutch", who,
                    f"won the round from {worst[0]}v{worst[1]}"
                    + (f" ({names.get(who[0], '?')})" if who else ""))
        plant = next((e for e in r.events if e.kind == "plant"), None)
        defuse = next((e for e in r.events if e.kind == "defuse"), None)
        if plant is not None and won:
            if plant.team == team:
                add(r, plant.t, "post_plant", [], f"planted {plant.detail or ''} and won the round".replace("  ", " "))
            elif defuse is not None:
                add(r, defuse.t, "retake", [],
                    f"retook {plant.detail or 'the site'} and defused")
        if won and r.buys.get(team) in CHEAP and r.buys.get(opp) == FULL:
            add(r, 0, "eco_win", [], f"won on {r.buys.get(team)} against their full buy")
    return out


def summary(found: list[dict]) -> list[dict]:
    """Per kind, biggest first: {kind, label, n, rounds}."""
    by: dict[str, list[int]] = {}
    for s in found:
        by.setdefault(s["kind"], [])
        if s["round"] not in by[s["kind"]]:
            by[s["kind"]].append(s["round"])
    rows = [{"kind": k, "label": KINDS[k], "n": sum(1 for s in found if s["kind"] == k), "rounds": rs}
            for k, rs in by.items()]
    return sorted(rows, key=lambda x: (-x["n"], list(KINDS).index(x["kind"])))
