"""5.75: today's aim targets (Practice › Today): for the scenarios you play most, a score to beat today that follows
your form. In good form (your last 3 above your usual), a little above your recent best; in bad form, just your
usual: a target you can reach on a bad day keeps you going. Plain data: trainer runs [{s, score, t}]."""
from __future__ import annotations

from collections import Counter

RECENT = 10
TOP = 3


def _median(xs: list[float]) -> float:
    xs = sorted(xs)
    n = len(xs)
    return xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2


def targets(runs: list[dict], names: dict[str, str] | None = None) -> list[dict]:
    """[{s, name, target, usual, form: up|down|steady, runs}] for the scenarios played most in the last 60 runs."""
    runs = [r for r in runs if isinstance(r, dict) and r.get("s") and isinstance(r.get("score"), (int, float))]
    runs.sort(key=lambda r: r.get("t") or 0)
    common = Counter(r["s"] for r in runs[-60:]).most_common(TOP)
    out = []
    for s, _n in common:
        xs = [r["score"] for r in runs if r["s"] == s][-RECENT:]
        if len(xs) < 4:
            continue
        usual = _median(xs)
        last3 = sum(xs[-3:]) / 3
        if last3 >= usual * 1.02:
            form, target = "up", max(xs[-3:]) * 1.02
        elif last3 <= usual * 0.97:
            form, target = "down", usual
        else:
            form, target = "steady", usual * 1.03
        out.append({"s": s, "name": (names or {}).get(s, s), "target": round(target), "usual": round(usual), "form": form, "runs": len(xs)})
    return out
