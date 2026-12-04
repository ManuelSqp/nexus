"""5.11: the coaching quality check.

You label your own matches: per match, the 3 to 5 things that really cost rounds, each with its rounds and, if it
fits, a kind (the finding kinds: opening, untraded, isolated, lead_thrown, post_plant, retake, buy; or "other").
A run of the coach on those matches is then scored on two numbers:

- **found**: how many labelled issues the run covers. A label counts as found when something in the run is in one
  of its rounds and of its kind (any kind for "other"). Counted twice: by the findings alone (what code sees) and
  by the coaching (what the model kept).
- **made up**: how many of the model's claims had no finding behind them (dropped by the check).

`nexus eval` runs it for every labelled match (with the model, or `--no-llm` for the findings only); Coach › Quality
shows the labels and the last results. A change to findings, prompts or the model should raise "found" and not
raise "made up"."""
from __future__ import annotations

from ..analysis.findings import KINDS

LABEL_KINDS = [*KINDS, "other"]
MAX_LINE = 500


def _rounds(spec: str) -> list[int] | None:
    """"7, 12" or "15-17" -> round numbers; None if it isn't a round list."""
    out: list[int] = []
    for part in spec.replace(",", " ").replace("–", "-").split():
        lo, dash, hi = part.partition("-")
        if dash and lo.isdigit() and hi.isdigit():
            a, b = int(lo), int(hi)
            out += list(range(min(a, b), max(a, b) + 1))
        elif part.isdigit():
            out.append(int(part))
        else:
            return None
    return out


def parse_labels(text: str) -> tuple[list[dict], list[str]]:
    """Lines like "7, 12: untraded: our entry died alone on B" (kind optional) -> (labels, lines it couldn't read).
    5.15.1: plain splitting at the colons, no regular expression over the line (CodeQL: no slow backtracking)."""
    labels, bad = [], []
    for raw in (text or "").splitlines()[:200]:
        line = raw.strip()[:MAX_LINE]
        if not line:
            continue
        spec, colon, rest = line.partition(":")
        rounds = _rounds(spec) if colon else None
        rest = rest.strip()
        if not rounds or not rest:
            bad.append(line)
            continue
        kind, colon2, after = rest.partition(":")
        kind = kind.strip().lower()
        if colon2 and kind in LABEL_KINDS and after.strip():
            text_ = after.strip()
        else:                                              # "7: entry: died" -> no kind, all of it is the text
            kind, text_ = "", rest
        labels.append({"rounds": sorted(set(r for r in rounds if 0 < r < 60)), "kind": kind or "other", "text": text_[:300]})
    return labels, bad


def labels_text(labels: list[dict]) -> str:
    return "\n".join(f"{', '.join(map(str, lab['rounds']))}: {lab['kind'] + ': ' if lab.get('kind') and lab['kind'] != 'other' else ''}"
                     f"{lab['text']}" for lab in labels)


def _covers(label: dict, rounds: set[int], kinds: set[str]) -> bool:
    return bool(set(label["rounds"]) & rounds) and (label["kind"] == "other" or label["kind"] in kinds)


def score(labels: list[dict], findings: list[dict], coaching: dict | None) -> dict:
    """One match: how many labels the findings and the coaching cover, and how many claims were made up."""
    fmap = {f["id"]: f for f in findings}
    by_findings = [lab for lab in labels
                   if any(_covers(lab, {int(f["round"])}, {f["kind"], *f.get("tags", [])}) for f in findings)]
    by_coaching = []
    for lab in labels:
        for it in (coaching or {}).get("issues") or []:
            cited = [fmap[i] for i in it.get("findings") or [] if i in fmap]
            kinds = {k for f in cited for k in (f["kind"], *f.get("tags", []))}
            if _covers(lab, set(it.get("rounds") or []), kinds):
                by_coaching.append(lab)
                break
    kept = len((coaching or {}).get("issues") or [])
    dropped = len((coaching or {}).get("dropped") or [])
    return {"labels": len(labels), "found_by_findings": len(by_findings), "found_by_coaching": len(by_coaching),
            "claims": kept + dropped, "made_up": dropped,
            "missed": [lab["text"] for lab in labels if lab not in by_findings]}


def total(rows: list[dict]) -> dict:
    """All matches together (percentages of all labels / all claims)."""
    n = sum(r["labels"] for r in rows)
    c = sum(r["claims"] for r in rows)
    return {"matches": len(rows), "labels": n,
            "found_by_findings": sum(r["found_by_findings"] for r in rows),
            "found_by_coaching": sum(r["found_by_coaching"] for r in rows),
            "claims": c, "made_up": sum(r["made_up"] for r in rows),
            "findings_pct": round(100 * sum(r["found_by_findings"] for r in rows) / n) if n else None,
            "coaching_pct": round(100 * sum(r["found_by_coaching"] for r in rows) / n) if n else None,
            "made_up_pct": round(100 * sum(r["made_up"] for r in rows) / c) if c else None}
