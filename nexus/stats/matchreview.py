"""4.93: the match review's analysis, worked out from the match data (HenrikDev v4: every kill with everyone's position
at that moment, the plant and defuse, each player's utility per round):

  timeline     per round and player: first contact (first kill or death they were in), kills, death; the plant,
               the defuse and when the round was decided
  first deaths who of yours died first how often, where (callout), against which agent, and how many of those rounds
               were lost; into the practice plan when it's one player a lot
  trades       per death of yours: traded within 3 s or not; when not, how far the nearest teammate alive was (from
               the positions at that kill), so "too far to trade" has a name and a distance
  ults         the rounds each player used the ultimate (X), and the points earned since the last one (kills, deaths,
               plants, defuses; orbs aren't in the match data). 9 or more without using it is flagged: no ultimate
               costs more than 9 points, so it was ready whatever the agent
  clutches     every 1vX of yours (and theirs against you) with the outcome
  compared     this evening against the team's last three: openings, trades, the round tags; what keeps coming back

compare() works from the evenings' stored rounds only (no match data needed), so older evenings count too."""
from __future__ import annotations

import math
from collections import Counter, defaultdict

from ..models import Match

TRADE_MS = 3000
TRADE_RANGE = 1500             # world units (100 = 1 m): a teammate further than 15 m couldn't trade
ULT_SURE = 9                   # no ultimate costs more than 9 points (as far as Nexus knows)
ROUND_MS = 100_000             # a round without a plant: 1:40
V = 1                          # bump when the analysis changes (stored evenings are worked out again)

TAG_TEXT = {"lead_lost": "rounds lost with a man advantage", "first_kill_lost": "lost after taking the first kill",
            "opening_lost": "opening duels lost", "untraded": "rounds with a death that wasn't traded",
            "postplant_lost": "post-plants lost", "retake_lost": "retakes lost", "pistol_lost": "pistol rounds lost",
            "anti_eco_lost": "lost against saving teams", "force_lost": "force buys lost"}


def _m(units: float) -> int:
    return int(round(units / 100))


def _fmt(ms: int) -> str:
    s = max(0, int(ms // 1000))
    return f"{s // 60}:{s % 60:02d}"


def _spot(area, x: float, y: float) -> str:
    if area is None:
        return ""
    try:
        return area(x, y) or ""
    except Exception:
        return ""


def analyse(m: Match, side: str, area=None) -> dict:
    other = m.other_team(side)
    ours = m.players_on(side)
    theirs = m.players_on(other)
    name = {p.puuid: p.name for p in m.players.values()}
    agent = {p.puuid: p.agent for p in m.players.values()}
    n_rounds = len(m.rounds)

    timeline: dict[int, dict] = {}
    fd = defaultdict(lambda: {"n": 0, "rounds": [], "lost": 0, "where": Counter(), "by": Counter()})
    trades = defaultdict(lambda: {"deaths": 0, "traded": 0, "untraded": 0, "far": 0})
    untraded_list = []
    clutches = []
    ult_rounds = defaultdict(list)
    points = defaultdict(int)                # since the last ult
    ult_flags = defaultdict(list)            # rounds with 9+ points and no ult
    opening = {"won": 0, "lost": 0}

    for rnd in m.rounds:
        kills = sorted(rnd.kills, key=lambda k: k.t_round_ms)
        alive = {side: {p.puuid for p in ours}, other: {p.puuid for p in theirs}}
        lanes = {p.puuid: {"name": p.name, "agent": p.agent, "ours": True, "contact": None, "kills": [], "death": None}
                 for p in ours}
        lanes.update({p.puuid: {"name": p.name, "agent": p.agent, "ours": False, "contact": None, "kills": [], "death": None}
                      for p in theirs})
        clutch = {side: None, other: None}
        for k in kills:
            for pu in (k.killer, k.victim):
                if pu in lanes and lanes[pu]["contact"] is None:
                    lanes[pu]["contact"] = k.t_round_ms
            if k.killer in lanes:
                lanes[k.killer]["kills"].append(k.t_round_ms)
            if k.victim in lanes:
                lanes[k.victim]["death"] = k.t_round_ms
            for t in alive:
                alive[t].discard(k.victim)
            for t, o in ((side, other), (other, side)):
                if clutch[t] is None and len(alive[t]) == 1 and alive[o]:
                    pu = next(iter(alive[t]))
                    clutch[t] = {"who": name.get(pu, "?"), "agent": agent.get(pu, ""), "vs": len(alive[o]),
                                 "t": _fmt(k.t_round_ms)}
            # trades of our deaths
            if k.victim_team == side and k.killer:
                tr = trades[name.get(k.victim, "?")]
                tr["deaths"] += 1
                paid = any(k2.victim == k.killer and k2.killer_team == side and 0 <= k2.t_round_ms - k.t_round_ms <= TRADE_MS
                           for k2 in kills)
                if paid:
                    tr["traded"] += 1
                else:
                    tr["untraded"] += 1
                    near, dist = None, None
                    for pl in k.player_locations:
                        if pl.team != side or pl.puuid == k.victim:
                            continue
                        d = math.hypot(pl.x - k.victim_x, pl.y - k.victim_y)
                        if dist is None or d < dist:
                            near, dist = pl.puuid, d
                    far = dist is not None and dist > TRADE_RANGE
                    if far:
                        tr["far"] += 1
                    untraded_list.append({"n": rnd.number, "t": _fmt(k.t_round_ms), "victim": name.get(k.victim, "?"),
                                          "killer": name.get(k.killer, "?"), "ka": agent.get(k.killer, ""),
                                          "near": name.get(near, "") if near else "", "m": _m(dist) if dist is not None else None,
                                          "far": far, "where": _spot(area, k.victim_x, k.victim_y)})
        first = kills[0] if kills else None
        if first is not None:
            if first.victim_team == side:
                f = fd[name.get(first.victim, "?")]
                f["n"] += 1
                f["rounds"].append(rnd.number)
                f["lost"] += rnd.winning_team != side
                spot = _spot(area, first.victim_x, first.victim_y)
                if spot:
                    f["where"][spot] += 1
                if agent.get(first.killer):
                    f["by"][agent[first.killer]] += 1
                opening["lost"] += 1
            elif first.killer_team == side:
                opening["won"] += 1
        won = rnd.winning_team == side
        for t, c in clutch.items():
            if c is not None:
                clutches.append({**c, "n": rnd.number, "ours": t == side, "won": (won if t == side else not won),
                                 "side": rnd.side_of(side)})
        # ultimates: used this round? points: kills, deaths, plant, defuse (orbs aren't in the data)
        for p in ours:
            st = rnd.stats.get(p.puuid)
            used = bool(st and (st.ability_casts or {}).get("ultimate"))
            if not used and points[p.puuid] >= ULT_SURE:
                ult_flags[p.name].append(rnd.number)
            if used:
                ult_rounds[p.name].append(rnd.number)
                points[p.puuid] = 0
            gained = sum(1 for k in kills if k.killer == p.puuid) + sum(1 for k in kills if k.victim == p.puuid)
            gained += bool(rnd.plant and rnd.plant.player == p.puuid) + bool(rnd.defuse and rnd.defuse.player == p.puuid)
            points[p.puuid] += gained
        end = max([k.t_round_ms for k in kills] + [rnd.plant.t_round_ms if rnd.plant else 0,
                                                     rnd.defuse.t_round_ms if rnd.defuse else 0])
        span = max(end + 3000, ROUND_MS if not rnd.plant else rnd.plant.t_round_ms + 48000, 30000)
        timeline[rnd.number] = {
            "span": span, "plant": rnd.plant.t_round_ms if rnd.plant else None, "plant_ours": bool(
                rnd.plant and (rnd.plant.team == side if rnd.plant.team else rnd.attacking_team == side)),
            "defuse": rnd.defuse.t_round_ms if rnd.defuse else None, "first": first.t_round_ms if first else None,
            "lanes": sorted(lanes.values(), key=lambda x: (not x["ours"], x["contact"] is None, x["contact"] or 0)),
        }

    fd_rows = sorted(({"name": k, **{x: v[x] for x in ("n", "rounds", "lost")},
                       "pct": round(100 * v["n"] / n_rounds) if n_rounds else 0,
                       "where": v["where"].most_common(3), "by": v["by"].most_common(3)} for k, v in fd.items()),
                     key=lambda x: -x["n"])
    tr_rows = sorted(({"name": k, **v, "pct": round(100 * v["traded"] / v["deaths"]) if v["deaths"] else None}
                      for k, v in trades.items()), key=lambda x: (x["pct"] if x["pct"] is not None else 101))
    deaths = sum(v["deaths"] for v in trades.values())
    traded = sum(v["traded"] for v in trades.values())
    has_ult = m.has_utility and any(ult_rounds.values())
    ults = [{"name": p.name, "agent": p.agent, "used": ult_rounds.get(p.name, []), "idle": ult_flags.get(p.name, []),
             "left": points[p.puuid]} for p in ours] if m.has_utility else []
    mine = [c for c in clutches if c["ours"]]
    return {
        "v": V, "rounds": n_rounds, "timeline": timeline,
        "first_deaths": {"rows": fd_rows, "opening": opening,
                         "lost_after": sum(r["lost"] for r in fd_rows), "total": sum(r["n"] for r in fd_rows)},
        "trades": {"rows": tr_rows, "deaths": deaths, "traded": traded,
                   "pct": round(100 * traded / deaths) if deaths else None, "untraded": untraded_list,
                   "far": sum(1 for x in untraded_list if x["far"])},
        "ults": {"rows": ults, "has": has_ult, "known": m.has_utility},
        "clutches": {"rows": clutches, "ours": len(mine), "won": sum(1 for c in mine if c["won"]),
                     "against": sum(1 for c in clutches if not c["ours"]),
                     "against_won": sum(1 for c in clutches if not c["ours"] and c["won"])},
    }


def light(rounds: list[dict]) -> dict:
    """The few numbers compare() needs, from an evening's stored rounds (round_facts)."""
    n = len(rounds)
    op_won = sum(1 for r in rounds if r.get("first") and r["first"].get("ours"))
    op = sum(1 for r in rounds if r.get("first"))
    untraded = sum(len(r.get("untraded") or []) for r in rounds)
    tags = Counter(t for r in rounds for t in r.get("tags") or [])
    won = sum(1 for r in rounds if r.get("won"))
    return {"rounds": n, "won": won, "opening": round(100 * op_won / op) if op else None,
            "untraded": round(untraded / n, 2) if n else 0, "tags": dict(tags)}


def compare(cur: dict, others: list[dict]) -> dict:
    """cur, others: {label, rounds (round_facts)}. -> {cols: [labels], rows: [{label, values, worse}], back: [tags
    that came up in 3 of the evenings or more, 2+ rounds each]}"""
    evs = [cur] + others
    ls = [light(e.get("rounds") or []) for e in evs]
    rows = [{"key": "opening", "label": "Opening duels won", "unit": "%", "values": [x["opening"] for x in ls], "up": True},
            {"key": "untraded", "label": "Deaths not traded per round", "unit": "", "values": [x["untraded"] for x in ls], "up": False}]
    tags = sorted({t for x in ls for t in x["tags"]}, key=lambda t: -sum(x["tags"].get(t, 0) for x in ls))
    for t in tags:
        rows.append({"key": t, "label": TAG_TEXT.get(t, t).capitalize(), "unit": "", "up": False,
                     "values": [x["tags"].get(t, 0) for x in ls]})
    for r in rows:
        vals = [v for v in r["values"][1:] if v is not None]
        c = r["values"][0]
        if c is None or not vals:
            r["trend"] = ""
            continue
        avg = sum(vals) / len(vals)
        better = c > avg if r["up"] else c < avg
        same = abs(c - avg) < (5 if r["unit"] == "%" else 0.15 if r["key"] == "untraded" else 1)
        r["trend"] = "same" if same else ("better" if better else "worse")
    back = [{"tag": t, "text": TAG_TEXT.get(t, t), "in": sum(1 for x in ls if x["tags"].get(t, 0) >= 2)}
            for t in tags if sum(1 for x in ls if x["tags"].get(t, 0) >= 2) >= 3]
    return {"cols": [e.get("label", "") for e in evs], "rows": rows, "back": back, "n": len(evs)}


def plan_items(an: dict) -> list[dict]:
    """Practice-plan items from the analysis when something stands out: one player dying first a lot, few trades,
    deaths too far from help."""
    out = []
    n = an.get("rounds") or 0
    for r in an["first_deaths"]["rows"][:2]:
        if n and r["n"] >= 4 and r["pct"] >= 20:
            where = f", mostly at {r['where'][0][0]}" if r["where"] else ""
            by = f", against {r['by'][0][0]}" if r["by"] else ""
            out.append({"title": f"From the review evening: first-death check for {r['name']}",
                        "detail": f"{r['name']} died first in {r['n']} of {n} rounds{where}{by}; {r['lost']} of those "
                                  f"rounds were lost. Go through them: was the peek needed, was there utility, was "
                                  f"someone there to trade? Then dry peeks only with a trader, utility before the duel.",
                        "who": [r["name"]], "minutes": 10})
    tr = an["trades"]
    if tr["deaths"] >= 8 and tr["pct"] is not None and tr["pct"] < 40:
        far = f" {tr['far']} of the untraded deaths had nobody within 15 m." if tr["far"] else ""
        out.append({"title": "From the review evening: trade drill",
                    "detail": f"Only {tr['pct']} % of your deaths were traded within 3 seconds.{far} 2v2 and 3v3 in a "
                              f"custom game: entry + trader, the trader close enough to swing right after.",
                    "who": "team", "minutes": 15})
    return out
