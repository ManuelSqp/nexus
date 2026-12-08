"""Post-match check-ins (4.15): what the match data can't show.

Calling, comms and the team's mood aren't in any API. After a match the team played together, each player can
answer in about 20 seconds: who made most of the calls, how the comms were (1-5), how the mood was (1-5), and
one optional line. Everyone sees the team's answers.

Used by:
- the IGL suggestion (Player overview, Roles): the player named as caller in most check-ins, instead of the
  guess from the stats, once there are MIN_VOTES votes;
- the coach: the team's comms and mood per match (Premier reviews) and over the last matches (weekly focus,
  Ask the coach), with the notes.

Kept per team in teams/<tid>/checkins.json: {match_id: {pid: {caller, comms, mood, note, at}}}.
"""
from __future__ import annotations

import json
import time
from collections import Counter
from pathlib import Path

MIN_VOTES = 3
NOTE_MAX = 300
HABIT_MAX = 120               # 5.70: "what was our worst habit tonight?"
SCALE = {1: "bad", 2: "weak", 3: "ok", 4: "good", 5: "great"}


def path(team_dir: Path) -> Path:
    return Path(team_dir) / "checkins.json"


def load(team_dir: Path) -> dict:
    try:
        d = json.loads(path(team_dir).read_text())
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def save(team_dir: Path, data: dict) -> None:
    p = path(team_dir)
    p.parent.mkdir(parents=True, exist_ok=True)
    # keep the last 200 matches
    if len(data) > 200:
        keep = sorted(data, key=lambda m: max((a.get("at", 0) for a in data[m].values()), default=0))[-200:]
        data = {m: data[m] for m in keep}
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False))
    tmp.replace(p)


def _score(v) -> int | None:
    try:
        v = int(v)
    except (TypeError, ValueError):
        return None
    return v if 1 <= v <= 5 else None


def record(team_dir: Path, match_id: str, pid: int, caller: int | None, comms, mood, note: str = "",
           members: set[int] | None = None, habit: str = "", potm: int | None = None) -> dict:
    """Saves one player's check-in (replacing his earlier one for this match)."""
    data = load(team_dir)
    if members is not None and caller not in members:
        caller = None
    entry = {"caller": caller or 0, "comms": _score(comms), "mood": _score(mood),
             "note": (note or "").strip()[:NOTE_MAX], "habit": (habit or "").strip()[:HABIT_MAX], "at": time.time(),
             "potm": potm if (potm is not None and potm != pid and (members is None or potm in members)) else None}
    data.setdefault(str(match_id), {})[str(pid)] = entry
    save(team_dir, data)
    return entry


def summary(answers: dict) -> dict:
    """One match: {n, comms, mood (averages), caller (pid or None), votes {pid: n}, notes [(pid, text)]}."""
    vals = list(answers.values())
    comms = [a["comms"] for a in vals if a.get("comms")]
    mood = [a["mood"] for a in vals if a.get("mood")]
    votes = Counter(a["caller"] for a in vals if a.get("caller"))
    top = votes.most_common(1)
    habits = [(int(pid), a["habit"]) for pid, a in answers.items() if a.get("habit")]
    return {"n": len(vals), "comms": sum(comms) / len(comms) if comms else None,
            "mood": sum(mood) / len(mood) if mood else None, "habits": habits,
            "caller": top[0][0] if top and (len(votes) == 1 or top[0][1] > votes.most_common(2)[1][1]) else None,
            "votes": dict(votes), "notes": [(int(p), a["note"]) for p, a in answers.items() if a.get("note")]}


def caller_votes(data: dict, last: int = 20) -> Counter:
    """Who was named as caller over the team's last check-ins (one vote per answer)."""
    recent = sorted(data.items(), key=lambda kv: -max((a.get("at", 0) for a in kv[1].values()), default=0))[:last]
    return Counter(a["caller"] for _, ans in recent for a in ans.values() if a.get("caller"))


def igl(data: dict, names: dict[int, str]) -> dict | None:
    """{label, votes, total} for the player the team names as caller, or None below MIN_VOTES."""
    v = caller_votes(data)
    if not v:
        return None
    pid, n = v.most_common(1)[0]
    if n < MIN_VOTES or pid not in names:
        return None
    return {"label": names[pid], "votes": n, "total": sum(v.values())}


def of_player(data: dict, pid: int) -> list[dict]:
    out = []
    for mid, ans in data.items():
        a = ans.get(str(pid))
        if a:
            out.append({"match_id": mid, **a})
    return sorted(out, key=lambda a: -a.get("at", 0))


def player_facts(items: list[dict]) -> dict | None:
    """A player's own last 10 check-ins, for the coach."""
    items = sorted(items, key=lambda a: -a.get("at", 0))[:10]
    if not items:
        return None
    comms = [a["comms"] for a in items if a.get("comms")]
    mood = [a["mood"] for a in items if a.get("mood")]
    out = {"matches": len(items), "note": "the player's own answers after matches (1 = bad, 5 = great)"}
    if comms:
        out["comms_avg"] = round(sum(comms) / len(comms), 1)
    if mood:
        out["mood_avg"] = round(sum(mood) / len(mood), 1)
    notes = [a["note"] for a in items if a.get("note")][:4]
    if notes:
        out["their_notes"] = notes
    return out


def match_facts(answers: dict, names: dict[int, str]) -> dict | None:
    """One match, for a Premier review."""
    if not answers:
        return None
    s = summary(answers)
    out = {"answers": s["n"], "note": "the players' own answers after the match (1 = bad, 5 = great)"}
    if s["comms"] is not None:
        out["comms_avg"] = round(s["comms"], 1)
    if s["mood"] is not None:
        out["mood_avg"] = round(s["mood"], 1)
    if s["caller"] and s["caller"] in names:
        out["caller"] = names[s["caller"]]
    if s["notes"]:
        out["notes"] = [f"{names.get(p, '?')}: {t}" for p, t in s["notes"]][:5]
    return out


def team_facts(data: dict, names: dict[int, str], last: int = 10) -> dict | None:
    """The team's last matches with check-ins, for the weekly focus / plans."""
    recent = sorted(data.items(), key=lambda kv: -max((a.get("at", 0) for a in kv[1].values()), default=0))[:last]
    if not recent:
        return None
    comms = [s["comms"] for s in (summary(a) for _, a in recent) if s["comms"] is not None]
    mood = [s["mood"] for s in (summary(a) for _, a in recent) if s["mood"] is not None]
    out = {"matches": len(recent)}
    if comms:
        out["comms_avg"] = round(sum(comms) / len(comms), 1)
    if mood:
        out["mood_avg"] = round(sum(mood) / len(mood), 1)
    c = igl(data, names)
    if c:
        out["caller"] = f"{c['label']} ({c['votes']} of {c['total']} votes)"
    return out


def mood_results(data: dict, results: dict[str, float]) -> dict | None:
    """5.55: do you win more when comms and mood were good? data: the check-ins; results: {match id: won 1 / 0 / 0.5}.
    -> {"comms": [band], "mood": [band], "players": {pid: {"high": band, "low": band}}} with band = {label, n, won}
    (4-5 is good, 1-3 the rest), from the team's average per match and each player's own answers."""
    def band(label, ws):
        return {"label": label, "n": len(ws), "won": round(100 * sum(ws) / len(ws)) if ws else None}
    team = {"comms": ([], []), "mood": ([], [])}
    per: dict[str, tuple[list, list]] = {}
    for mid, ans in data.items():
        if mid not in results or not isinstance(ans, dict):
            continue
        w = results[mid]
        for k in ("comms", "mood"):
            vals = [a.get(k) for a in ans.values() if isinstance(a, dict) and a.get(k)]
            if vals:
                team[k][0 if sum(vals) / len(vals) >= 4 else 1].append(w)
        for pid, a in ans.items():
            if isinstance(a, dict) and a.get("mood"):
                per.setdefault(pid, ([], []))[0 if a["mood"] >= 4 else 1].append(w)
    if not any(team[k][0] or team[k][1] for k in team):
        return None
    return {"comms": [band("4–5", team["comms"][0]), band("1–3", team["comms"][1])],
            "mood": [band("4–5", team["mood"][0]), band("1–3", team["mood"][1])],
            "players": {int(p): {"high": band("4–5", h), "low": band("1–3", lo)} for p, (h, lo) in per.items() if len(h) + len(lo) >= 3}}


def habits(data: dict, match_ids: list[str] | None = None, limit: int = 12) -> list[tuple[str, int]]:
    """5.70: the worst habits named in the check-ins (newest matches first), the same one merged: [(habit, times)]."""
    rows = []
    for mid, answers in data.items():
        if match_ids is not None and mid not in match_ids:
            continue
        for a in answers.values():
            if a.get("habit"):
                rows.append((a.get("at", 0), a["habit"]))
    seen: dict[str, list] = {}
    for _at, h in sorted(rows, reverse=True):
        k = " ".join(h.lower().split())
        if k in seen:
            seen[k][1] += 1
        else:
            seen[k] = [h, 1]
    return [(h, n) for h, n in sorted(seen.values(), key=lambda x: -x[1])][:limit]


# ---------------------------------------------------------------- 5.72: the team's mood over the weeks
def weekly(data: dict, weeks: int = 8, now: float | None = None) -> list[dict]:
    """The team's average mood and comms per week (by when the check-ins were given), oldest first:
    [{week (Monday ISO), mood, comms, n}] for the last `weeks` weeks that have answers."""
    import datetime as _dt
    now_d = _dt.datetime.fromtimestamp(now or time.time()).date()
    start = now_d - _dt.timedelta(days=now_d.weekday() + 7 * (weeks - 1))
    by: dict[str, dict] = {}
    for answers in data.values():
        for a in answers.values():
            d = _dt.datetime.fromtimestamp(a.get("at") or 0).date()
            if d < start:
                continue
            wk = (d - _dt.timedelta(days=d.weekday())).isoformat()
            e = by.setdefault(wk, {"mood": [], "comms": []})
            if a.get("mood"):
                e["mood"].append(a["mood"])
            if a.get("comms"):
                e["comms"].append(a["comms"])
    out = []
    for wk in sorted(by):
        e = by[wk]
        out.append({"week": wk, "mood": round(sum(e["mood"]) / len(e["mood"]), 1) if e["mood"] else None,
                    "comms": round(sum(e["comms"]) / len(e["comms"]), 1) if e["comms"] else None, "n": len(e["mood"])})
    return out


def mood_dropping(weeks: list[dict], min_n: int = 2) -> bool:
    """The mood went down two weeks in a row (3 weeks with enough answers, each lower than the one before)."""
    ws = [w for w in weeks if w["mood"] is not None and w["n"] >= min_n][-3:]
    return len(ws) == 3 and ws[0]["mood"] > ws[1]["mood"] > ws[2]["mood"]



# ---------------------------------------------------------------- 5.82: player of the match
def potm(answers: dict) -> tuple[int, int] | None:
    """(pid, votes) with the most votes (a tie: none)."""
    c = Counter(a.get("potm") for a in answers.values() if a.get("potm") is not None)
    top = c.most_common(2)
    if not top or (len(top) > 1 and top[0][1] == top[1][1]):
        return None
    return int(top[0][0]), top[0][1]


def potm_table(data: dict) -> list[tuple[int, int]]:
    """How often each player was player of the match: [(pid, times)], most first."""
    c = Counter()
    for answers in data.values():
        w = potm(answers)
        if w:
            c[w[0]] += 1
    return c.most_common()
