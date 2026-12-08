"""5.11: the coaching quality check.

You label your own matches: per match, the 3 to 5 things that really cost rounds, each with its rounds and, if it
fits, a kind (the finding kinds: opening, untraded, isolated, lead_thrown, post_plant, retake, buy; or "other").
A run of the coach on those matches is then scored on two numbers:

- **found**: how many labelled issues the run covers. A label counts as found when something in the run is in one
  of its rounds and of its kind (any kind for "other"). Counted twice: by the findings alone (what code sees) and
  by the coaching (what the model kept).
- **made up**: how many of the model's claims had no finding behind them (dropped by the check).

"found" is generous in two ways, so the scoring also reports (freeze, stricter scoring):
- **with a kind / without**: a label without a kind ("other") counts as found by *any* finding in one of its rounds,
  and with several findings per round that happens by chance. Labels with a kind are the number to trust.
- **noise**: findings per match and issues per report. More findings find more labels by chance; a change that
  raises "found" by also raising these a lot hasn't made the coaching better.

`nexus eval` runs it for every labelled match (with the model, or `--no-llm` for the findings only); Coach › Quality
shows the labels and the last results. A change to findings, prompts or the model should raise "found" (with a kind)
without raising "made up" or the noise much."""
from __future__ import annotations

import re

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

    def kinded(labs: list[dict]) -> int:
        return sum(1 for lab in labs if lab["kind"] != "other")
    return {"labels": len(labels), "found_by_findings": len(by_findings), "found_by_coaching": len(by_coaching),
            "claims": kept + dropped, "made_up": dropped,
            "missed": [lab["text"] for lab in labels if lab not in by_findings],
            # labels with a kind vs "other" (scored loosely), and the noise behind the numbers
            "labels_kind": kinded(labels), "found_by_findings_kind": kinded(by_findings),
            "found_by_coaching_kind": kinded(by_coaching),
            "findings": len(findings), "issues": kept, "coached": coaching is not None}


def _pct(part: int, whole: int) -> int | None:
    return round(100 * part / whole) if whole else None


def total(rows: list[dict]) -> dict:
    """All matches together (percentages of all labels / all claims), labels with a kind apart, and the noise.
    Rows saved before the stricter scoring lack the new fields: they count as 0 / unknown there."""
    n = sum(r["labels"] for r in rows)
    c = sum(r["claims"] for r in rows)
    nk = sum(r.get("labels_kind", 0) for r in rows)
    ff, fc = sum(r["found_by_findings"] for r in rows), sum(r["found_by_coaching"] for r in rows)
    ffk = sum(r.get("found_by_findings_kind", 0) for r in rows)
    fck = sum(r.get("found_by_coaching_kind", 0) for r in rows)
    counted = [r["findings"] for r in rows if r.get("findings") is not None]
    coached = [r.get("issues", 0) for r in rows if r.get("coached")]
    return {"matches": len(rows), "labels": n,
            "found_by_findings": ff, "found_by_coaching": fc,
            "claims": c, "made_up": sum(r["made_up"] for r in rows),
            "findings_pct": _pct(ff, n), "coaching_pct": _pct(fc, n), "made_up_pct": _pct(sum(r["made_up"] for r in rows), c),
            "labels_kind": nk, "labels_other": n - nk,
            "found_by_findings_kind": ffk, "found_by_coaching_kind": fck,
            "found_by_findings_other": ff - ffk, "found_by_coaching_other": fc - fck,
            "findings_kind_pct": _pct(ffk, nk), "coaching_kind_pct": _pct(fck, nk),
            "findings_other_pct": _pct(ff - ffk, n - nk), "coaching_other_pct": _pct(fc - fck, n - nk),
            "findings_per_match": round(sum(counted) / len(counted), 1) if counted else None,
            "issues_per_report": round(sum(coached) / len(coached), 1) if coached else None}


# ---------------------------------------------------------------------------- both engines, one yardstick
# "Round by round" writes free text without citing findings, so the strict check above (findings cited, kinds
# matched) can't score it. This one works for both engines alike: a claim is something the coaching says went wrong,
# with the rounds it names. A labelled issue counts as found when a claim names one of its rounds; a claim counts as
# unbacked when code found nothing in any of its rounds (or it names no round at all).
_ROUND_RE = re.compile(r"\b(?:R|rounds?\s*)(\d{1,2})((?:\s*(?:,|and|&|/)\s*R?\d{1,2})*)", re.I)


def rounds_in(text: str) -> set[int]:
    """'R7, R12' / 'rounds 3, 7 and 9' / 'Round 14' -> {numbers}."""
    out: set[int] = set()
    for m in _ROUND_RE.finditer(text or ""):
        out.add(int(m.group(1)))
        out.update(int(x) for x in re.findall(r"\d{1,2}", m.group(2) or ""))
    return {n for n in out if 1 <= n <= 40}


def claims_of_rounds(report: dict) -> list[dict]:
    """Every claim of a "round by round" report: each round's mistakes (that round) and the match review's issues
    (the rounds their evidence names)."""
    out = []
    for r in report.get("rounds") or []:
        fb = r.get("feedback") or {}
        for side in ("team", "player"):
            for text in ((fb.get(side) or {}).get("mistakes") or []):
                if str(text).strip():
                    out.append({"text": str(text), "rounds": {int(r["number"])}})
    mr = report.get("match_review") or {}
    for key in ("team_issues", "player_issues"):
        for it in mr.get(key) or []:
            text = f"{it.get('issue', '')} {it.get('evidence', '')}"
            out.append({"text": it.get("issue", ""), "rounds": rounds_in(text)})
    return out


def claims_of_findings(coaching: dict | None, findings: list[dict]) -> list[dict]:
    """Every claim of a "findings first" coaching: kept issues (their rounds and their findings' rounds) and the
    dropped ones (they cited no finding, so they count with no rounds)."""
    fmap = {f["id"]: f for f in findings}
    out = []
    for it in (coaching or {}).get("issues") or []:
        rs = {int(x) for x in it.get("rounds") or []} | {int(fmap[i]["round"]) for i in it.get("findings") or [] if i in fmap}
        out.append({"text": it.get("title") or it.get("issue") or "", "rounds": rs})
    for it in (coaching or {}).get("dropped") or []:
        out.append({"text": (it or {}).get("issue", "") if isinstance(it, dict) else str(it), "rounds": set()})
    return out


def same_yardstick(labels: list[dict], findings: list[dict], claims: list[dict]) -> dict:
    found_rounds = {int(f["round"]) for f in findings}
    found = sum(1 for lab in labels if any(set(lab["rounds"]) & c["rounds"] for c in claims))
    unbacked = sum(1 for c in claims if not (c["rounds"] & found_rounds))
    return {"labels": len(labels), "found": found, "claims": len(claims), "unbacked": unbacked}


def same_total(rows: list[dict]) -> dict:
    n = sum(r["labels"] for r in rows)
    c = sum(r["claims"] for r in rows)
    return {"matches": len(rows), "labels": n, "claims": c,
            "found_pct": round(100 * sum(r["found"] for r in rows) / n) if n else None,
            "unbacked_pct": round(100 * sum(r["unbacked"] for r in rows) / c) if c else None,
            "claims_per_match": round(c / len(rows), 1) if rows else None}
