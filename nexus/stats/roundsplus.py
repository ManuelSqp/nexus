"""5.86: three more looks at your team's rounds (Team › Rounds):

- thrown advantages: rounds you lost after being 2+ players up (5v3, 4v2, ...), and where it went wrong;
- utility timing: who dies with all his utility still unused, and in which rounds;
- weapons: your kills per weapon, the round win rate by your main gun, and how your eco and force rounds go.
Plain data in: [(Match, team)]."""
from __future__ import annotations

from collections import Counter, defaultdict

ECO = 2000        # average loadout below this: an eco round
FORCE = 3900      # below this (and above ECO): a force buy


def _pct(a: int, b: int) -> int | None:
    return round(100 * a / b) if b else None


def thrown(items: list, gap: int = 2) -> dict:
    """{rounds, thrown, pct, by_side: {attack, defense}, last: [{map, round, best, side, first_after}]}: rounds where
    you were `gap`+ players up at some point and still lost. first_after: what happened next (who of yours died)."""
    out = {"rounds": 0, "thrown": 0, "by_side": Counter(), "last": []}
    for m, team in items:
        ours = {p.puuid: p.name for p in m.players_on(team)}
        for rnd in m.rounds:
            n_us = n_them = 5
            best, at = 0, None
            for i, k in enumerate(sorted(rnd.kills, key=lambda k: k.t_round_ms)):
                if k.victim in ours:
                    n_us -= 1
                else:
                    n_them -= 1
                if n_us - n_them > best:
                    best, at = n_us - n_them, i
            if best < gap:
                continue
            out["rounds"] += 1
            if rnd.winning_team == team:
                continue
            out["thrown"] += 1
            side = rnd.side_of(team)
            out["by_side"][side] += 1
            ks = sorted(rnd.kills, key=lambda k: k.t_round_ms)
            nxt = next((k for k in ks[at + 1:] if k.victim in ours), None)
            out["last"].append({"map": m.map_name, "round": rnd.number, "best": _state(ks[:at + 1], ours),
                                "side": side, "first_after": ours.get(nxt.victim, "") if nxt else "",
                                "spike": "planted" if rnd.plant else "not planted", "at": str(getattr(m, "started_at", "") or "")})
    out["pct"] = _pct(out["thrown"], out["rounds"])
    out["by_side"] = dict(out["by_side"])
    out["last"] = sorted(out["last"], key=lambda x: x["at"])[-8:][::-1]
    return out


def _state(kills: list, ours: dict) -> str:
    us = 5 - sum(1 for k in kills if k.victim in ours)
    them = 5 - sum(1 for k in kills if k.victim not in ours)
    return f"{us}v{them}"


def utility_timing(items: list, min_deaths: int = 10) -> list[dict]:
    """Per player: [{name, deaths, unused, pct, early_unused}]: how often he died having used no ability that round,
    and how often that was in the first 30 seconds."""
    by: dict[str, list] = defaultdict(lambda: ["", 0, 0, 0])
    for m, team in items:
        ours = {p.puuid: p.name for p in m.players_on(team)}
        for rnd in m.rounds:
            for k in rnd.kills:
                if k.victim not in ours:
                    continue
                st = rnd.stats.get(k.victim)
                e = by[k.victim]
                e[0] = ours[k.victim]
                e[1] += 1
                if st is not None and not any((st.ability_casts or {}).values()):
                    e[2] += 1
                    if k.t_round_ms < 30000:
                        e[3] += 1
    out = [{"name": n, "deaths": d, "unused": u, "pct": _pct(u, d), "early_unused": eu}
           for n, d, u, eu in by.values() if d >= min_deaths]
    return sorted(out, key=lambda x: -(x["pct"] or 0))


def weapons(items: list) -> dict:
    """{kills: [{weapon, kills, pct}], guns: [{weapon, rounds, win}], buys: [{kind, rounds, win}]}."""
    kills, guns, buys = Counter(), defaultdict(lambda: [0, 0]), defaultdict(lambda: [0, 0])
    for m, team in items:
        ours = {p.puuid for p in m.players_on(team)}
        for rnd in m.rounds:
            won = rnd.winning_team == team
            for k in rnd.kills:
                if k.killer in ours and k.weapon:
                    kills[k.weapon] += 1
            sts = [s for p, s in rnd.stats.items() if p in ours]
            if not sts:
                continue
            main = Counter(s.weapon for s in sts if s.weapon).most_common(1)
            if main:
                g = guns[main[0][0]]
                g[0] += 1
                g[1] += won
            if rnd.index in (0, 12):
                kind = "Pistol"
            else:
                avg = sum(s.loadout_value or 0 for s in sts) / len(sts)
                kind = "Eco" if avg < ECO else "Force" if avg < FORCE else "Full buy"
            b = buys[kind]
            b[0] += 1
            b[1] += won
    total = sum(kills.values())
    return {"kills": [{"weapon": w, "kills": n, "pct": _pct(n, total)} for w, n in kills.most_common(8)],
            "guns": sorted(({"weapon": w, "rounds": r, "win": _pct(v, r)} for w, (r, v) in guns.items() if r >= 5),
                           key=lambda x: -x["rounds"])[:8],
            "buys": [{"kind": k, "rounds": buys[k][0], "win": _pct(buys[k][1], buys[k][0])}
                     for k in ("Pistol", "Eco", "Force", "Full buy") if buys[k][0]]}
