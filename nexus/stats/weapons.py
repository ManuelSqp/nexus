"""Weapon stats: per weapon you bought, the rounds you had it, how many your team won, your kills per round and your
headshot share. From the game rows' "weapons" (games.py, v12): {weapon: [rounds, won, kills, head, body, legs]}.
A round counts for the weapon Riot lists as your loadout that round; shots are that round's shots."""
from __future__ import annotations

MIN_ROUNDS = 5


def by_weapon(rows: list[dict], min_rounds: int = MIN_ROUNDS) -> list[dict]:
    tot: dict[str, list[int]] = {}
    for r in rows:
        for w, v in (r.get("weapons") or {}).items():
            t = tot.setdefault(w, [0] * 6)
            for i, x in enumerate(v[:6]):
                t[i] += x
    out = []
    for w, (n, won, kills, head, body, legs) in tot.items():
        if n < min_rounds:
            continue
        shots = head + body + legs
        out.append({"weapon": w, "rounds": n, "wr": won / n, "kpr": kills / n,
                    "hs": head / shots if shots else None})
    return sorted(out, key=lambda x: -x["rounds"])
