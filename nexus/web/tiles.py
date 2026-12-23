"""5.161.0: Home's big number boxes for other pages (templates/_ui.html numbers): the number, and an arrow for your
last games against the ones before, green when that's good and red when it isn't."""
from __future__ import annotations

from ..stats.aggregate import summary

LATELY = 20                  # Stats: the last ranked games against the ones before, like Home
MIN_BEFORE = 5               # fewer games before that: no arrow
DEATH_GAMES = 10             # Deaths: the last games against the DEATH_GAMES before
MIN_DEATHS = 15              # deaths on each side before an arrow says something


def tile(label: str, value: str, now=None, before=None, fmt: str = "{:.0f} %", better: bool | None = True, **more) -> dict:
    """better: higher is better (False: lower is better; None: neither, so no colour)."""
    out = {"label": label, "value": value, **more}
    if now is None or before is None or fmt.format(abs(now - before)) == fmt.format(0):
        return out
    up = now > before
    return {**out, "change": fmt.format(abs(now - before)), "up": up, "good": None if better is None else up == better}


def _pct(v) -> str:
    return "–" if v is None else f"{100 * v:.0f} %"


def stats(rows: list[dict], total: dict) -> dict:
    """{tiles, n, before}: the numbers of all rows (newest first), each with the arrow of the last LATELY games."""
    new, old = rows[:LATELY], rows[LATELY:2 * LATELY]
    a, b = (summary(new), summary(old)) if len(old) >= MIN_BEFORE else ({}, {})

    def p(d, k):
        return 100 * d[k] if d.get(k) is not None else None
    tiles = [
        {"label": "Games", "value": str(total["games"]), "sub": f"{total['full']} with round data"},
        tile("Win %", _pct(total["wr"]), p(a, "wr"), p(b, "wr")),
        tile("ACS", f"{total['acs']:.0f}", a.get("acs"), b.get("acs"), "{:.0f}"),
        tile("K/D", f"{total['kd']:.2f}", a.get("kd"), b.get("kd"), "{:.2f}"),
        tile("KAST", _pct(total.get("kast")), p(a, "kast"), p(b, "kast")),
        tile("Opening duels won", _pct(total.get("opening_wr")), p(a, "opening_wr"), p(b, "opening_wr"),
             tip=f"{total['fk']}–{total['fd']}" if total.get("fk") is not None else "")]
    return {"tiles": tiles, "n": len(new), "before": len(old) if a else 0}


def deaths(d: dict, rows: list[dict], looks: dict | None = None) -> dict:
    """{tiles, n, before} for the Deaths page: d is deathreview.review(), rows newest first."""
    order = [r["match_id"] for r in rows if r.get("match_id") in {x["match_id"] for x in d["items"]}]
    new, old = set(order[:DEATH_GAMES]), set(order[DEATH_GAMES:2 * DEATH_GAMES])
    a, b = [x for x in d["items"] if x["match_id"] in new], [x for x in d["items"] if x["match_id"] in old]
    ok = len(old) >= MIN_BEFORE and min(len(a), len(b)) >= MIN_DEATHS

    def share(xs, k):
        return 100 * sum(1 for x in xs if x[k]) / len(xs) if ok else None
    n = d["n"]
    tiles = [
        tile("Alone when you died", _pct(d["isolated"] / n), share(a, "isolated"), share(b, "isolated"), better=False,
             sub=f"{d['isolated']} of {n}"),
        tile("Traded", _pct(d["traded"] / n), share(a, "traded"), share(b, "traded"), sub=f"{d['traded']} of {n}"),
        tile("Deaths per game", f"{n / max(1, d['matches']):.1f}", len(a) / len(new) if ok else None,
             len(b) / len(old) if ok else None, "{:.1f}", better=False)]
    if d["cost_iso"] is not None:
        tiles.append({"label": "Cost of a death alone", "value": _pct(d["cost_iso"]),
                      "sub": f"{_pct(d['cost_rest'])} near a teammate" if d["cost_rest"] is not None else ""})
    if looks:
        tiles.append({"label": "Caught looking away", "value": _pct(looks["share"]), "sub": f"{looks['caught']} of {looks['fights']}"})
    return {"tiles": tiles, "n": len(new), "before": len(old) if ok else 0}


LATE = 20                    # Clutches & post-plants: the last rounds of a kind against the LATE before


def late(d: dict) -> dict:
    """{tiles, n} for Clutches & post-plants: d is latereview.review() (items newest first)."""
    tiles, n = [], 0
    for kind, label in (("clutch", "Clutches won"), ("postplant", "Post-plants won"), ("retake", "Retakes won")):
        won = [bool(x["won"]) for x in d["items"] if x["kind"] == kind]
        ok = len(won) >= 2 * LATE
        now, before = (100 * sum(won[:LATE]) / LATE, 100 * sum(won[LATE:2 * LATE]) / LATE) if ok else (None, None)
        n = LATE if ok else n
        t = tile(label, _pct(sum(won) / len(won)) if won else "–", now, before)
        tiles.append({**t, "more" if "change" in t else "sub": f"{sum(won)} of {len(won)}"})
    return {"tiles": tiles, "n": n}
