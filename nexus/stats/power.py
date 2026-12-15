"""Power graph: how much one player (and their team) swung each round of a match, computed from the timeline.

One transparent score per round, the sum of these parts (weights in WEIGHTS):

    kill +1.0 each, death -0.7, opening kill +0.6, opening death -0.6, trade kill +0.3 each, assist +0.25 each,
    died untraded -0.3, planted +0.4, defused +0.8, survived +0.3, round won +0.5

Economy: buy tiers eco 0, force/half 1, light 2, full 3 (pistol rounds are level). Kill parts count
x(1 + ECON_STEP * (their tier - our tier)), death parts x(1 + ECON_STEP * (our tier - their tier)).
A round without a winner or without any events is unknown (None), never 0. Reads only the timeline.

Points (what people see, 0 to 100): a straight line through two named rounds, both made of the weights above:
    0 points    LOW:  died first, untraded, round lost            (-0.7 - 0.6 - 0.3 = -1.6)
    100 points  HIGH: two kills, survived, round won               (2 x 1.0 + 0.3 + 0.5 = 2.8)
so every round starts at BASE (about 36) and each part adds or takes its share (1.0 power = about 23 points). A
round can go past either end (a 4k is more than 100); a match or a run of games is clamped to 0..100.

Rating (what Home and the scoreboard show, 0 to 1000, 5.104): a match's points against everyone in that match, like
tracker.gg's and op.gg's scores. 500 is the lobby's average; each point above or below it is RATING_STEP more or
less (a game 10 points better than the lobby is 700). With it comes your place in the lobby (1st to 10th)."""
from __future__ import annotations

from ..timeline import Timeline, TRound

WEIGHTS = {"kill": 1.0, "death": -0.7, "opening_kill": 0.6, "opening_death": -0.6, "trade_kill": 0.3, "assist": 0.25,
           "untraded": -0.3, "plant": 0.4, "defuse": 0.8, "survived": 0.3, "won": 0.5}
ECON_STEP = 0.15
TIERS = {"eco": 0, "force/half buy": 1, "light buy": 2, "full buy": 3}
TRADE_S = 5.0
LOW = WEIGHTS["death"] + WEIGHTS["opening_death"] + WEIGHTS["untraded"]
HIGH = 2 * WEIGHTS["kill"] + WEIGHTS["survived"] + WEIGHTS["won"]
SCALE = 100 / (HIGH - LOW)                     # points per 1.0 power
BASE = -LOW * SCALE                            # the points of a round with nothing in it


def points(power: float | None, clamp: bool = True) -> int | None:
    """Power per round -> points (0 = LOW's round, 100 = HIGH's round); clamped to 0..100 unless clamp=False."""
    if power is None:
        return None
    v = round((power - LOW) * SCALE)
    return max(0, min(100, v)) if clamp else v
HOW = (("detonat", "S"), ("defus", "D"), ("elimin", "E"), ("time", "T"), ("expire", "T"))


def _plural(n: int, word: str) -> str:
    return f"{n} {word}" + ("" if n == 1 else "s")


def econ(buys: dict[str, str], ours: str, theirs: str) -> tuple[float, float, str]:
    """(kill factor, death factor, label). Unknown or level buys count 1.0."""
    a, b = buys.get(ours), buys.get(theirs)
    if not a or not b:
        return 1.0, 1.0, "economy unknown"
    if a == "pistol" or b == "pistol":
        return 1.0, 1.0, "pistol round"
    d = TIERS.get(b, 0) - TIERS.get(a, 0)
    return 1 + ECON_STEP * d, 1 - ECON_STEP * d, ("" if d == 0 else f"{a} vs {b}")


def round_power(tr: TRound, puuid: str, team_of: dict[str, str]) -> tuple[float | None, list]:
    """The player's score for one round and its parts [(label, points), ...]; (None, [why]) when unknown."""
    if not tr.winner or not tr.events:
        return None, [("unknown: no events in the data", None)]
    team = team_of.get(puuid, "")
    other = next((t for t in set(team_of.values()) if t != team), "")
    fk, fd, elabel = econ(tr.buys, team, other)
    kills = [e for e in tr.events if e.kind == "kill"]
    mine = [k for k in kills if k.actor == puuid and team_of.get(k.target) != team]
    died = next((k for k in kills if k.target == puuid), None)
    trades = [k for k in mine if any(p.actor == k.target and team_of.get(p.target) == team
                                     and 0 <= k.t - p.t <= TRADE_S for p in kills)]
    w = WEIGHTS
    parts = []
    if mine:
        parts.append((_plural(len(mine), "kill"), w["kill"] * len(mine) * fk))
    if mine and kills[0] is mine[0]:
        parts.append(("first kill", w["opening_kill"] * fk))
    if trades:
        parts.append((_plural(len(trades), "trade kill"), w["trade_kill"] * len(trades) * fk))
    helped = [k for k in kills if puuid in k.helpers and k.actor != puuid and team_of.get(k.target) != team]
    if helped:
        parts.append((_plural(len(helped), "assist"), w["assist"] * len(helped) * fk))
    if died:
        parts.append(("died", w["death"] * fd))
        if kills[0] is died:
            parts.append(("first death", w["opening_death"] * fd))
        if died.actor and not any(k.target == died.actor and team_of.get(k.actor) == team
                                  and 0 <= k.t - died.t <= TRADE_S for k in kills):
            parts.append(("died untraded", w["untraded"] * fd))
    else:
        parts.append(("survived", w["survived"]))
    for e in tr.events:
        if e.kind in ("plant", "defuse") and e.actor == puuid:
            parts.append(("planted" if e.kind == "plant" else "defused", w[e.kind]))
    if tr.winner == team:
        parts.append(("round won", w["won"]))
    if elabel:
        parts.append((elabel, None))
    return round(sum(p for _, p in parts if p is not None), 2), [(t, None if p is None else round(p, 2))
                                                                for t, p in parts]


def part_key(label: str) -> str:
    """"2 kills" -> "kill", "1 trade kill" -> "trade kill": the part's name without its count."""
    name = label.split(" ", 1)[1] if label[:1].isdigit() else label
    return name.removesuffix("s") if name.endswith(("kills", "assists")) else name


def match_score(tl: Timeline, puuid: str) -> dict | None:
    """One match's score: the player's mean power over the rounds with data, and each part per round."""
    if puuid not in tl.team_of:
        return None
    vals: list[float] = []
    parts: dict[str, float] = {}
    for tr in tl.rounds:
        val, ps = round_power(tr, puuid, tl.team_of)
        if val is None:
            continue
        vals.append(val)
        for label, pts in ps:
            if pts is not None:
                parts[part_key(label)] = parts.get(part_key(label), 0.0) + pts
    if not vals:
        return None
    n = len(vals)
    return {"score": round(sum(vals) / n, 2), "rounds": n, "parts": {k: round(v / n, 3) for k, v in parts.items()}}


RATING_MID = 500
RATING_STEP = 20         # rating per point above or below the lobby's average
MIN_LOBBY = 5            # fewer scored players: no rating


def rating(me: int | None, others: list) -> dict | None:
    """A match's points (points()) against the other players' -> {"rating": 0..1000, "place": 1.., "of": n}."""
    others = [x for x in others if x is not None]
    if me is None or len(others) + 1 < MIN_LOBBY:
        return None
    mean = (me + sum(others)) / (len(others) + 1)
    return {"rating": max(0, min(1000, round(RATING_MID + RATING_STEP * (me - mean)))),
            "place": 1 + sum(1 for x in others if x > me), "of": len(others) + 1}


def row_rating(row: dict) -> dict | None:
    """The rating of one game row: your points against the lobby's (the row's peers keep everyone else's points)."""
    me = points((row.get("power") or {}).get("score"))
    return rating(me, [p[10] for p in row.get("peers") or [] if len(p) > 10])


def place_text(r: dict | None) -> str:
    """{"place": 2, "of": 10} -> "2nd of 10"."""
    if not r:
        return ""
    n = r["place"]
    suf = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suf} of {r['of']}"


def summary(rows: list[dict], n: int = 20, min_before: int = 5) -> dict | None:
    """Your rating over the newest n games that have one (rows newest first): the mean, and the change against the
    n games before (only with at least min_before of them)."""
    rated = [x["rating"] for x in map(row_rating, rows) if x]
    now, before = rated[:n], rated[n:2 * n]
    if not now:
        return None
    score = round(sum(now) / len(now))
    s0 = round(sum(before) / len(before)) if len(before) >= min_before else None
    return {"score": score, "games": len(now), "before": len(before) if s0 is not None else 0,
            "change": None if s0 is None else score - s0, "mid": RATING_MID}


def marks(findings: list[dict] | None, coaching: dict | None) -> dict[int, list[list]]:
    """Round -> [[anchor, label], ...]: the issues of "What cost rounds" whose findings are in that round
    (#issue-1, ...), or, without issues, every round with a finding (#findings)."""
    rnd = {f.get("id"): int(f.get("round") or 0) for f in findings or []}
    out: dict[int, list[list]] = {}
    issues = (coaching or {}).get("issues") or []
    for i, iss in enumerate(issues, 1):
        for n in sorted({rnd[f] for f in iss.get("findings") or [] if f in rnd}):
            out.setdefault(n, []).append([f"issue-{i}", iss.get("title") or f"Issue {i}"])
    if not issues:
        for n in sorted(set(rnd.values())):
            out.setdefault(n, []).append(["findings", "What the data shows"])
    return out


def build(tl: Timeline, puuid: str, half: int = 12, findings: list[dict] | None = None,
          coaching: dict | None = None) -> dict | None:
    """The graph's data for the report: per round the player's score and parts, the team average, the result."""
    team = tl.team_of.get(puuid)
    if not team:
        return None
    mates = [p for p, t in tl.team_of.items() if t == team]
    mk = marks(findings, coaching)
    rounds = []
    for tr in tl.rounds:
        n = tr.number if tr.number else len(rounds) + 1
        val, parts = round_power(tr, puuid, tl.team_of)
        vals = [v for v in (round_power(tr, p, tl.team_of)[0] for p in mates) if v is not None]
        how = next((c for k, c in HOW if k in (tr.result or "").lower()), "")
        pts = [("base", round(BASE, 1))] + [(t, None if v is None else round(v * SCALE, 1)) for t, v in parts]
        rounds.append({"n": n, "power": points(val, False), "parts": pts if val is not None else parts,
                       "team": points(sum(vals) / len(vals), False) if vals else None,
                       "won": (tr.winner == team) if tr.winner else None, "how": how, "marks": mk.get(n, [])})
    return {"half": half, "weights": WEIGHTS, "econ_step": ECON_STEP, "low": LOW, "high": HIGH, "rounds": rounds}
