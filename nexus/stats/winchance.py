"""5.55: a round's win chance as it goes (review evenings): from the players alive on both sides and whether the
spike is down. A small logistic model with numbers in the range public Valorant round data shows (5v5 before a
plant: the attackers win a bit under half; each player up is worth a lot; a plant swings it to the attackers).
static/evening.js has the same formula (winChance) for the page; this is its twin for the tests and the server."""
from __future__ import annotations

import math

PER_PLAYER = 0.62          # logit per player more alive
PLANTED = 0.9              # logit for the attackers once the spike is down
BASE = -0.1                # 5v5 before a plant: the attackers a little under 50 %
NOBODY_PLANTED = 0.55      # every attacker dead but the spike down: they win if it isn't defused in time


def attack_chance(att: int, dfn: int, planted: bool) -> float:
    """The attackers' chance to win the round from here (0..1)."""
    if dfn <= 0:
        return 1.0
    if att <= 0:
        return NOBODY_PLANTED if planted else 0.0
    x = PER_PLAYER * (att - dfn) + (PLANTED if planted else BASE)
    return 1 / (1 + math.exp(-x))


def swings(kills: list[dict], side: str, plant_s: float | None, start: tuple[int, int] = (5, 5)) -> list[dict]:
    """kills: [{ms, ours (our player killed)}] in order; side: our side ("attack"/"defense"). -> per kill our chance
    before and after (0..100) and the change."""
    us, them = start
    out = []
    def ours_chance(planted):
        att, dfn = (us, them) if side == "attack" else (them, us)
        p = attack_chance(att, dfn, planted)
        return p if side == "attack" else 1 - p
    for k in kills:
        planted = plant_s is not None and k.get("ms", 0) / 1000 >= plant_s
        before = ours_chance(planted)
        if k.get("ours"):
            them = max(0, them - 1)
        else:
            us = max(0, us - 1)
        after = ours_chance(planted)
        out.append({"before": round(100 * before), "after": round(100 * after), "change": round(100 * (after - before))})
    return out
