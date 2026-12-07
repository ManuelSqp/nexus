"""5.64: Team › Rounds: what the team's matches together show about a few kinds of rounds, from the match data
(every kill with its time, the plant with where everyone stood):

  retakes     defense rounds where they planted: won per site and per "you vs them" alive at the plant (2v3, 3v3…)
  postplants  attack rounds you planted: where your players stood at the plant (callouts) in the won and the lost
              ones, per map and site
  trades      after each death of yours: how long until a teammate killed the killer (or never), as a spread
  overtime    the matches that went to overtime: the record, overtime rounds won, on attack and on defense
  leads       matches you led by LEAD or more and lost (and the ones you came back in): the score at the lead, and
              what changed after it against before (rounds won, first deaths, plants, buys)

Everything takes [(Match, our team id)] (stats/teamdata.team_matches) and plain functions for the callouts."""
from __future__ import annotations

from collections import Counter, defaultdict

from .rounds import kind as buy_kind

LEAD = 3                    # a lead this big counts as "a lead"
TRADE_BINS = ((1.0, "under 1 s"), (2.0, "1–2 s"), (3.0, "2–3 s"), (5.0, "3–5 s"), (10.0, "5–10 s"))
MIN_ROUNDS = 3


def _pct(w: int, n: int) -> int | None:
    return round(100 * w / n) if n else None


def _alive_at(rnd, team: str, t_ms: int, players: set[str]) -> int:
    dead = {k.victim for k in rnd.kills if k.t_round_ms <= t_ms}
    return len([p for p in players if p not in dead])


def retakes(items: list) -> dict:
    """{rounds, won, sites: [{site, rounds, won, pct}], odds: [{label, us, them, rounds, won, pct}]}."""
    sites: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    odds: dict[tuple, list[int]] = defaultdict(lambda: [0, 0])
    total = [0, 0]
    for m, team in items:
        ours = {p for p, pl in m.players.items() if pl.team == team}
        theirs = {p for p, pl in m.players.items() if pl.team and pl.team != team}
        for rnd in m.rounds:
            if rnd.side_of(team) != "defense" or not rnd.plant or rnd.plant.team == team:
                continue
            won = int(rnd.winning_team == team)
            t = rnd.plant.t_round_ms
            us, them = _alive_at(rnd, team, t, ours), _alive_at(rnd, team, t, theirs)
            if us == 0:
                continue                                    # nobody left to retake
            total[0] += 1
            total[1] += won
            s = sites[rnd.plant.site or "?"]
            s[0] += 1
            s[1] += won
            o = odds[(us, them)]
            o[0] += 1
            o[1] += won
    return {"rounds": total[0], "won": total[1], "pct": _pct(total[1], total[0]),
            "sites": [{"site": k, "rounds": v[0], "won": v[1], "pct": _pct(v[1], v[0])} for k, v in sorted(sites.items())],
            "odds": [{"label": f"{u}v{t}", "us": u, "them": t, "rounds": v[0], "won": v[1], "pct": _pct(v[1], v[0])}
                     for (u, t), v in sorted(odds.items(), key=lambda kv: (-(kv[0][0] - kv[0][1]), -kv[0][0]))]}


def postplants(items: list, area_of) -> list[dict]:
    """area_of(match, x, y) -> callout. [{map, site, rounds, won, pct, spots: [{area, won, lost, pct}]}] where your
    players stood at the plant, the spots in won rounds against lost ones."""
    out: dict[tuple, dict] = {}
    for m, team in items:
        for rnd in m.rounds:
            p = rnd.plant
            if rnd.side_of(team) != "attack" or not p or p.team != team:
                continue
            won = int(rnd.winning_team == team)
            e = out.setdefault((m.map_name, p.site or "?"), {"map": m.map_name, "site": p.site or "?", "rounds": 0, "won": 0,
                                                             "spots": defaultdict(lambda: [0, 0])})
            e["rounds"] += 1
            e["won"] += won
            seen = set()
            for loc in p.player_locations:
                if loc.team != team:
                    continue
                try:
                    a = area_of(m, loc.x, loc.y)
                except Exception:                           # noqa: BLE001 (no map data)
                    continue
                if not a or a in seen:
                    continue
                seen.add(a)
                e["spots"][a][0 if won else 1] += 1
    res = []
    for e in out.values():
        spots = [{"area": a, "won": v[0], "lost": v[1], "pct": _pct(v[0], v[0] + v[1])} for a, v in e["spots"].items()]
        spots.sort(key=lambda s: -(s["won"] + s["lost"]))
        res.append({**{k: e[k] for k in ("map", "site", "rounds", "won")}, "pct": _pct(e["won"], e["rounds"]), "spots": spots[:6]})
    return sorted(res, key=lambda e: (e["map"], -e["rounds"]))


def trades(items: list) -> dict:
    """{deaths, traded, bins: [{label, n, share}], never, median_s}: per death of yours, the seconds until a teammate
    killed your killer in the same round."""
    times: list[float] = []
    deaths = never = 0
    for m, team in items:
        for rnd in m.rounds:
            ks = sorted(rnd.kills, key=lambda k: k.t_round_ms)
            for i, k in enumerate(ks):
                if k.victim_team != team or not k.killer or k.killer_team == team:
                    continue
                deaths += 1
                back = next((x for x in ks[i + 1:] if x.victim == k.killer and x.killer_team == team), None)
                if back is None:
                    never += 1
                else:
                    times.append((back.t_round_ms - k.t_round_ms) / 1000)
    bins = []
    lo = 0.0
    for hi, label in TRADE_BINS:
        n = sum(1 for t in times if lo <= t < hi)
        bins.append({"label": label, "n": n, "share": _pct(n, deaths)})
        lo = hi
    late = sum(1 for t in times if t >= lo)
    bins.append({"label": f"over {int(lo)} s", "n": late, "share": _pct(late, deaths)})
    times.sort()
    return {"deaths": deaths, "traded": len(times), "traded_3s": sum(1 for t in times if t < 3), "never": never,
            "never_share": _pct(never, deaths), "bins": bins, "median_s": round(times[len(times) // 2], 1) if times else None}


def _score_line(m, team) -> list[tuple[int, int]]:
    us = them = 0
    out = []
    for rnd in m.rounds:
        if rnd.winning_team == team:
            us += 1
        elif rnd.winning_team:
            them += 1
        out.append((us, them))
    return out


def overtime(items: list) -> dict:
    """{matches, won, rounds, rounds_won, attack: [w, n], defense: [w, n], list: [{map, score, won, at}]}."""
    res = {"matches": 0, "won": 0, "rounds": 0, "rounds_won": 0, "attack": [0, 0], "defense": [0, 0], "list": []}
    for m, team in items:
        if len(m.rounds) <= 24:
            continue
        sl = _score_line(m, team)
        won = sl[-1][0] > sl[-1][1]
        res["matches"] += 1
        res["won"] += won
        for rnd in m.rounds[24:]:
            w = int(rnd.winning_team == team)
            res["rounds"] += 1
            res["rounds_won"] += w
            side = res[rnd.side_of(team)] if rnd.side_of(team) in ("attack", "defense") else None
            if side is not None:
                side[0] += w
                side[1] += 1
        res["list"].append({"map": m.map_name, "score": f"{sl[-1][0]}–{sl[-1][1]}", "won": won, "at": m.started_at or ""})
    res["list"].sort(key=lambda x: x["at"], reverse=True)
    return res


def _first_death_ours(rnd, team) -> bool | None:
    ks = sorted(rnd.kills, key=lambda k: k.t_round_ms)
    return ks[0].victim_team == team if ks else None


def _phase(m, team, rounds) -> dict:
    n = len(rounds)
    won = sum(1 for r in rounds if r.winning_team == team)
    fd = [x for x in (_first_death_ours(r, team) for r in rounds) if x is not None]
    plants = [r for r in rounds if r.side_of(team) == "attack"]
    planted = sum(1 for r in plants if r.plant and r.plant.team == team)
    buys = Counter()
    for r in rounds:
        vals = [s.loadout_value for p, s in r.stats.items() if s.team == team]
        if vals:
            buys[buy_kind(r.number, sum(vals) / len(vals))] += 1
    return {"rounds": n, "won": won, "pct": _pct(won, n), "first_death_pct": _pct(sum(fd), len(fd)),
            "plant_pct": _pct(planted, len(plants)), "attack_rounds": len(plants), "buys": dict(buys)}


def leads(items: list, lead: int = LEAD) -> dict:
    """{thrown: [...], comebacks: [...]}: matches where you led by `lead`+ and lost (or trailed by `lead`+ and won).
    Each: {map, at, final, lead (the score at the biggest lead), round (its number), before, after, changes: [text]}."""
    out = {"thrown": [], "comebacks": [], "leads": 0}
    for m, team in items:
        sl = _score_line(m, team)
        if not sl:
            continue
        final_won = sl[-1][0] > sl[-1][1]
        diffs = [u - t for u, t in sl]
        best = max(range(len(diffs)), key=lambda i: diffs[i])
        worst = min(range(len(diffs)), key=lambda i: diffs[i])
        if diffs[best] >= lead:
            out["leads"] += 1
        for kind, i, cond in (("thrown", best, diffs[best] >= lead and not final_won),
                              ("comebacks", worst, diffs[worst] <= -lead and final_won)):
            if not cond:
                continue
            before, after = _phase(m, team, m.rounds[:i + 1]), _phase(m, team, m.rounds[i + 1:])
            changes = []
            if before["first_death_pct"] is not None and after["first_death_pct"] is not None and \
                    after["first_death_pct"] - before["first_death_pct"] >= 15:
                changes.append(f"you died first in {after['first_death_pct']}% of rounds (before: {before['first_death_pct']}%)")
            if before["plant_pct"] is not None and after["plant_pct"] is not None and before["plant_pct"] - after["plant_pct"] >= 20:
                changes.append(f"you planted in {after['plant_pct']}% of attack rounds (before: {before['plant_pct']}%)")
            half = 12
            if i + 1 <= half < len(m.rounds) and kind == "thrown":
                changes.append("the lead came before the side switch")
            weak = after["buys"].get("eco", 0) + after["buys"].get("force", 0)
            if after["rounds"] and weak / after["rounds"] >= 0.4:
                changes.append(f"{weak} of {after['rounds']} rounds after it were ecos or forces")
            out[kind].append({"map": m.map_name, "at": m.started_at or "", "final": f"{sl[-1][0]}–{sl[-1][1]}",
                              "lead": f"{sl[i][0]}–{sl[i][1]}", "round": i + 1, "before": before, "after": after,
                              "changes": changes})
    for k in ("thrown", "comebacks"):
        out[k].sort(key=lambda x: x["at"], reverse=True)
    return out


# ---------------------------------------------------------------- 5.65: caught looking away (where you looked)
def caught(items: list, names: dict[str, str], area_of, calibrate) -> list[dict]:
    """Per player of yours: of his deaths, how often he wasn't looking at his killer (more than 30° off, from the
    match data's view angles, calibrated per match) and where that happened most. [{name, deaths, off, pct, where}]"""
    from ..analysis.view import FACING_DEG
    per: dict[str, dict] = {}
    for m, team in items:
        try:
            vm = calibrate(m)
        except Exception:                                   # noqa: BLE001
            continue
        if not vm.ok:
            continue
        for rnd in m.rounds:
            for k in rnd.kills:
                if k.victim_team != team or not k.killer or k.killer_team == team or k.victim not in names:
                    continue
                me, other = k.loc_of(k.victim), k.loc_of(k.killer)
                if me is None or other is None:
                    continue
                a = vm.angle_to(me, other.x, other.y)
                if a is None:
                    continue
                e = per.setdefault(k.victim, {"deaths": 0, "off": 0, "where": Counter()})
                e["deaths"] += 1
                if a > FACING_DEG:
                    e["off"] += 1
                    try:
                        e["where"][area_of(m, me.x, me.y)] += 1
                    except Exception:                       # noqa: BLE001
                        pass
    out = [{"name": names[pu], "deaths": e["deaths"], "off": e["off"], "pct": _pct(e["off"], e["deaths"]),
            "where": [w for w, _ in e["where"].most_common(3) if w]} for pu, e in per.items() if e["deaths"] >= 5]
    return sorted(out, key=lambda x: -(x["pct"] or 0))


# ---------------------------------------------------------------- 5.65: what utility led to
UTIL_WINDOW_S = 5.0
UTIL_NEAR_M = 15.0


def utility_value(extracts: dict, matches: dict, puuids: set[str], names: dict[str, str], to_uv) -> list[dict]:
    """Per player of yours and ability type: thrown (from the replay files' utility, stats/replayprep extracts) and
    how many led to a kill of yours within UTIL_WINDOW_S near it (UTIL_NEAR_M), in the first 100 s of the round.
    matches: match id -> Match; to_uv(match, x, y) -> minimap (0..1000)."""
    per: dict[tuple, list[int]] = defaultdict(lambda: [0, 0])
    for mid, ex in extracts.items():
        m = matches.get(mid)
        if m is None:
            continue
        per_m = float(ex.get("m") or 7.0)
        by_no = {r.number: r for r in m.rounds}
        for e in ex.get("rounds") or []:
            rnd = by_no.get(e.get("n"))
            if rnd is None:
                continue
            for it in e.get("util") or []:
                if len(it) < 12 or it[11] not in puuids:
                    continue
                typ, _ag, _slot, t0, _z, _a, u, v = it[:8]
                owner = it[11]
                team = m.players[owner].team if owner in m.players else None
                hit = False
                for k in rnd.kills:
                    t = k.t_round_ms / 1000
                    if k.killer_team != team or k.victim_team == team or not (t0 <= t <= t0 + UTIL_WINDOW_S):
                        continue
                    try:
                        ku, kv = to_uv(m, k.victim_x, k.victim_y)
                    except Exception:                       # noqa: BLE001
                        continue
                    if ((ku - u) ** 2 + (kv - v) ** 2) ** 0.5 <= UTIL_NEAR_M * per_m:
                        hit = True
                        break
                x = per[(owner, typ)]
                x[0] += 1
                x[1] += hit
    out: dict[str, dict] = {}
    for (pu, typ), (n, hit) in per.items():
        p = out.setdefault(pu, {"name": names.get(pu, "?"), "thrown": 0, "led": 0, "types": []})
        p["thrown"] += n
        p["led"] += hit
        p["types"].append({"type": typ, "thrown": n, "led": hit, "pct": _pct(hit, n)})
    for p in out.values():
        p["pct"] = _pct(p["led"], p["thrown"])
        p["types"].sort(key=lambda x: -x["thrown"])
    return sorted(out.values(), key=lambda p: -p["thrown"])


# ---------------------------------------------------------------- 5.71: the spike
def spike(items: list, names: dict[str, str]) -> dict:
    """Your attack rounds and the spike: who plants (share of your plants, how often that round is won), the sites,
    how fast you plant, and the rounds without a plant (all dead before it, or the time ran out). The match data
    doesn't say who carries the spike or where it's dropped, only who plants it.
    {rounds, planted, win_planted, win_unplanted, median_s, planters: [{name, plants, won}], sites: {map: {site: n}},
    no_plant: {dead, time}}"""
    planters: dict[str, list] = {}
    sites: dict[str, dict[str, int]] = {}
    times, n, planted, wp, wu, dead, time_out = [], 0, 0, 0, 0, 0, 0
    for m, team in items:
        ours = {p.puuid for p in m.players_on(team)}
        for rnd in m.rounds:
            if rnd.side_of(team) != "attack":
                continue
            n += 1
            won = rnd.winning_team == team
            pl = rnd.plant
            if pl is not None and (pl.player in ours or pl.team == team):
                planted += 1
                wp += won
                e = planters.setdefault(pl.player, [0, 0])
                e[0] += 1
                e[1] += won
                sites.setdefault(m.map_name, {}).setdefault(pl.site or "?", 0)
                sites[m.map_name][pl.site or "?"] += 1
                times.append(pl.t_round_ms / 1000)
            else:
                wu += won
                if not won:
                    deaths = sum(1 for k in rnd.kills or [] if k.victim in ours)
                    if deaths >= len(ours):
                        dead += 1
                    else:
                        time_out += 1
    times.sort()
    return {"rounds": n, "planted": planted, "win_planted": _pct(wp, planted), "win_unplanted": _pct(wu, n - planted),
            "median_s": round(times[len(times) // 2]) if times else None,
            "planters": sorted(({"name": names.get(p, "?"), "plants": v[0], "won": _pct(v[1], v[0]),
                                 "share": _pct(v[0], planted)} for p, v in planters.items()), key=lambda x: -x["plants"]),
            "sites": sites, "no_plant": {"dead": dead, "time": time_out}}
