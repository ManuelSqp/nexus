"""5.71: the counter-strafe drill (Trainer › Counter-strafe). Hold A or D to run, then stop and click: in VALORANT
you're only accurate when you're (almost) standing. Letting go of the key stops you slowly; tapping the other key
(the counter-strafe) stops you at once. The page models that (the numbers are close to the game's, not exact)
and sends each shot: when you clicked after your stop input, how fast you still were, and whether you
counter-strafed. Plain data in, the summary out."""
from __future__ import annotations

ACCURATE = 0.3            # speed (share of running speed) at which a shot counts as accurate
SLOW_MS = 250             # later than this after stopping: accurate, but slow
SHOTS = 20
MAX_KEEP = 60


def judge(shot: dict) -> str:
    """early (still moving), good, or slow."""
    v = float(shot.get("v") or 0)
    ms = float(shot.get("ms") or 0)
    if v > ACCURATE:
        return "early"
    return "slow" if ms > SLOW_MS else "good"


def summary(shots: list[dict]) -> dict:
    n = len(shots)
    if not n:
        return {"n": 0}
    kinds = [judge(s) for s in shots]
    good = [s for s, k in zip(shots, kinds) if k == "good"]
    cs = [s for s in shots if s.get("counter")]
    return {"n": n, "good": round(100 * kinds.count("good") / n), "early": round(100 * kinds.count("early") / n),
            "slow": round(100 * kinds.count("slow") / n),
            "ms": round(sum(float(s.get("ms") or 0) for s in good) / len(good)) if good else None,
            "counter": round(100 * len(cs) / n)}


def clean(shots: list) -> list[dict]:
    out = []
    for s in (shots or [])[:SHOTS * 2]:
        try:
            out.append({"ms": max(-2000, min(5000, round(float(s.get("ms"))))), "v": max(0.0, min(1.0, round(float(s.get("v")), 2))),
                        "counter": bool(s.get("counter"))})
        except (TypeError, ValueError, AttributeError):
            continue
    return out
