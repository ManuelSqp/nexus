"""5.148.0: one page per teammate: what he's good at, how to play with him, what he should practise next, and how you two
do together. Everything is counted from the stored games; the only written part is his own "what I need from you".

- **how to play with him**: habits of his that change what you should do (goes in first, dies alone, opens with the
  Operator, holds one site ...), each with what it rests on.
- **you two**: the matches both of you were on the same team in: won, how often you traded him and he traded you when
  the other one was close enough, and the agents that work together. The rounds where a close trade didn't happen are linked."""
from __future__ import annotations

import math
from collections import Counter, defaultdict
from pathlib import Path

from . import permatch
from .evidence import Tip

NEAR_M = 15.0               # this close, the other one can trade
TRADE_S = 5.0
MAX_MATCHES = 80
MIN_GAMES = 4
MIN_DEATHS = 10


def _full(rows: list[dict]) -> list[dict]:
    return [r for r in rows if r.get("source") == "full" and r.get("rounds") and r.get("v", 1) >= 2]


def play_with(rows: list[dict]) -> list[Tip]:
    """How to play with him, from his own games. rows: his game rows."""
    full = _full(rows)
    if len(full) < MIN_GAMES:
        return []
    total = lambda f: sum(f(r) for r in full)             # noqa: E731
    out: list[Tip] = []
    rounds, deaths = total(lambda r: r["rounds"]), total(lambda r: r.get("deaths") or 0)
    att = total(lambda r: r["sides"]["attack"][0]) or 1
    first = total(lambda r: (r.get("first_in") or {}).get("attack") or 0)
    if first / att >= 0.3:
        out.append(Tip(f"He's the first one in on attack in {first / att:.0%} of the rounds: be right behind him, 1 to 2 seconds.", att, "rounds"))
    elif first / att <= 0.08:
        out.append(Tip(f"He's rarely the first one in ({first / att:.0%} of the attack rounds): someone else has to open for him.", att, "rounds"))
    fk, fd = total(lambda r: r.get("fk") or 0), total(lambda r: r.get("fd") or 0)
    if fk + fd >= 20:
        wr = fk / (fk + fd)
        if wr >= 0.55:
            out.append(Tip(f"He wins {wr:.0%} of the first duels: give him the flash or the smoke for them.", fk + fd, "duels"))
        elif wr <= 0.42:
            out.append(Tip(f"He wins only {wr:.0%} of the first duels: don't let him take them alone, go with him or first.", fk + fd, "duels"))
    iso = [total(lambda r, i=i: sum((r.get("iso") or {}).get(s, [0, 0, 0, 0])[i] for s in ("attack", "defense"))) for i in (2, 3)]
    if iso[0] >= 20:
        if iso[1] / iso[0] >= 0.35:
            out.append(Tip(f"{iso[1] / iso[0]:.0%} of his deaths are far from everyone: ask where he is, or go with him.", iso[0], "deaths"))
        elif iso[1] / iso[0] <= 0.15:
            out.append(Tip("He stays close to the team: you can count on him for the trade.", iso[0], "deaths"))
    if deaths >= 30:
        tr = total(lambda r: r.get("traded_deaths") or 0) / deaths
        if tr <= 0.2:
            out.append(Tip(f"Only {tr:.0%} of his deaths get traded: when he fights, swing with him.", deaths, "deaths"))
    tk = total(lambda r: r.get("trade_kills") or 0)
    if tk / rounds >= 0.13:
        out.append(Tip(f"He trades a lot ({24 * tk / rounds:.1f} in 24 rounds): take the fight in front of him.", rounds, "rounds"))
    op = total(lambda r: r.get("op_rounds") or 0)
    if op / rounds >= 0.12:
        out.append(Tip(f"He plays the Operator in {op / rounds:.0%} of the rounds: keep the money for it and hold close to him.", rounds, "rounds"))
    zones = Counter(z for r in full for z in r.get("def_zones") or [] if z in ("A", "B", "C"))
    if sum(zones.values()) >= 30:
        z, n = zones.most_common(1)[0]
        if n / sum(zones.values()) >= 0.6:
            out.append(Tip(f"On defense he's on {z} in {n / sum(zones.values()):.0%} of the rounds: he knows that site best.", sum(zones.values()), "rounds"))
    return out


def of_match(m, a: str, b: str) -> dict | None:
    """You (a) and him (b) in one match, or None when you weren't on the same team."""
    if a not in m.players or b not in m.players or m.team_of(a) != m.team_of(b):
        return None
    team = m.team_of(a)
    out = {"won": int(m.team_rounds_won.get(team, 0) > m.team_rounds_won.get(m.other_team(team), 0)),
           "draw": int(m.team_rounds_won.get(team, 0) == m.team_rounds_won.get(m.other_team(team), 0)),
           "map": m.map_name, "agents": [m.players[a].agent, m.players[b].agent], "rounds": len(m.rounds), "for_him": [], "for_you": []}
    for r in m.rounds:
        ks = sorted(r.kills, key=lambda k: k.t_round_ms)
        for i, k in enumerate(ks):
            if k.victim not in (a, b) or not k.killer or m.team_of(k.killer) == team:
                continue
            other = b if k.victim == a else a
            loc = next((p for p in k.player_locations if p.puuid == other), None)
            if loc is None or any(x.victim == other for x in ks[:i]):
                continue
            near = math.hypot(loc.x - k.victim_x, loc.y - k.victim_y) / 100
            if near > NEAR_M:
                continue
            traded = any(x.victim == k.killer and x.killer == other and x.t_round_ms - k.t_round_ms <= TRADE_S * 1000 for x in ks[i + 1:])
            saved = traded or any(x.victim == k.killer and m.team_of(x.killer) == team and x.t_round_ms - k.t_round_ms <= TRADE_S * 1000
                                  for x in ks[i + 1:])
            out["for_you" if k.victim == a else "for_him"].append([r.number, int(traded), int(saved)])
    return out


def together(match_ids: list[str], cache_dir: Path, a: str, b: str, load) -> dict | None:
    """You two over your matches together. match_ids: played by both, newest first."""
    ms = []
    for mid in match_ids[:MAX_MATCHES]:
        f = Path(cache_dir) / "matches" / f"{mid}.json"
        if not f.is_file():
            continue

        def compute(f=f):
            try:
                return of_match(load(f), a, b), True
            except Exception:                            # noqa: BLE001 (a broken cache file: skip it)
                return None, False
        x = permatch.cached("teammate", f, (a, b), compute)
        if x:
            ms.append({**x, "id": mid})
    if not ms:
        return None

    def trades(key: str) -> dict:
        xs = [(m, d) for m in ms for d in m[key]]
        n, t = len(xs), sum(d[1] for _, d in xs)
        return {"n": n, "traded": t, "share": t / n if n else None,
                "refs": [(m["id"], d[0], m["map"]) for m, d in xs if not d[2]][:5]}
    decided = [m for m in ms if not m["draw"]]
    combos, maps = defaultdict(list), defaultdict(list)
    for m in decided:
        combos[tuple(m["agents"])].append(m["won"])
        maps[m["map"]].append(m["won"])
    best = lambda d: sorted(({"key": k, "n": len(v), "won": sum(v)} for k, v in d.items() if len(v) >= 3),  # noqa: E731
                            key=lambda x: (-(x["won"] + 2) / (x["n"] + 4), -x["n"]))
    out = {"matches": len(ms), "won": sum(m["won"] for m in ms), "lost": len(decided) - sum(m["won"] for m in ms),
           "share": sum(m["won"] for m in decided) / len(decided) if decided else None, "rounds": sum(m["rounds"] for m in ms),
           "you_trade": trades("for_him"), "he_trades": trades("for_you"), "agents": best(combos)[:4], "maps": best(maps)[:7]}
    lines = []
    y, h = out["you_trade"], out["he_trades"]
    if y["n"] >= MIN_DEATHS and y["share"] < 0.3:
        lines.append(Tip(f"He died within {NEAR_M:.0f} m of you {y['n']} times and you traded {y['traded']} of them: swing as soon as he's in the fight.", y["n"], "deaths", y["refs"]))
    if h["n"] >= MIN_DEATHS and h["share"] < 0.3:
        lines.append(Tip(f"You died within {NEAR_M:.0f} m of him {h['n']} times and he traded {h['traded']} of them: call your fight before you take it.", h["n"], "deaths", h["refs"]))
    if y["n"] >= MIN_DEATHS and h["n"] >= MIN_DEATHS and y["share"] >= 0.4 and h["share"] >= 0.4:
        lines.append(Tip("You trade each other well: play next to each other on purpose.", y["n"] + h["n"], "deaths"))
    out["lines"] = lines
    return out


def practise(focus: dict | None, habits: dict, tg: dict | None) -> list[dict]:
    """What he should practise next: [{what, why, how}] (his focus, his worst habit, and you two when trades fail)."""
    out = []
    if focus:
        out.append({"what": focus["title"], "why": "his focus for the next match", "how": focus["do"]})
    x = next((h for h in habits.get("problems") or [] if h.get("drill")), None)
    if x and not (focus and {"isolated": "alone", "untraded": "untraded", "opening": "opening"}.get(focus["key"]) == x["key"]):
        out.append({"what": x["title"], "why": {"worse": "getting worse", "new": "new"}.get(x["status"], "still there"), "how": x["drill"]})
    if tg and any(t["n"] >= MIN_DEATHS and t["share"] < 0.3 for t in (tg["you_trade"], tg["he_trades"])):
        out.append({"what": "You two: trades", "why": "too few of the close ones happen",
                    "how": "2v2 in a custom game: one goes in, the other is 1 to 2 seconds behind. Swap roles every 3 rounds."})
    return out
