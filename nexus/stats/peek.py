"""5.81: the peek timing drill (Aim trainer › Peek timing). Two kinds of peek against a held angle:

- wide swing: run out past the corner and shoot; the defender reacts after REACT ms (random, a bit slower to a
  fast-moving target: WIDE_BONUS), so you win when your shot comes first;
- jiggle: tap out and back for info; you're safe when you're back behind the corner before he reacts.

The page simulates it and sends each peek: {mode, exposed (ms out in the open), shot (ms from exposed to your click,
or None), react (ms the defender needed)}. The numbers are close to a good player's, not the game's."""
from __future__ import annotations

REACT = (190, 300)
WIDE_BONUS = 70
PEEKS = 10
MAX_KEEP = 60


def won(p: dict) -> bool:
    if p.get("mode") == "jiggle":
        return float(p.get("exposed") or 0) < float(p.get("react") or 0)
    shot = p.get("shot")
    return shot is not None and float(shot) < float(p.get("react") or 0)


def summary(peeks: list[dict]) -> dict:
    out = {}
    for mode in ("wide", "jiggle"):
        xs = [p for p in peeks if p.get("mode") == mode]
        if not xs:
            continue
        w = [p for p in xs if won(p)]
        shots = [float(p["shot"]) for p in xs if p.get("shot") is not None]
        out[mode] = {"n": len(xs), "won": round(100 * len(w) / len(xs)),
                     "ms": round(sum(shots) / len(shots)) if shots and mode == "wide" else
                     round(sum(float(p.get("exposed") or 0) for p in xs) / len(xs))}
    return out


def clean(peeks: list) -> list[dict]:
    out = []
    for p in (peeks or [])[:PEEKS * 4]:
        try:
            mode = "jiggle" if p.get("mode") == "jiggle" else "wide"
            shot = p.get("shot")
            out.append({"mode": mode, "exposed": max(0, min(5000, round(float(p.get("exposed") or 0)))),
                        "shot": None if shot is None else max(0, min(5000, round(float(shot)))),
                        "react": max(100, min(600, round(float(p.get("react") or 250))))})
        except (TypeError, ValueError, AttributeError):
            continue
    return out
