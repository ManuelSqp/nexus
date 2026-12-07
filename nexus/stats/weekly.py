"""Weekly focus: one thing per player to work on this week, from their recent numbers and team role."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import yaml

from ..coach.prompts import field_guide

from .aggregate import by_map, map_detail, summary
from .evidence import confidence
from .progress import METRICS

SYSTEM = """You are a Valorant coach giving one player ONE focus for this week of matches.
Pick the thing that would help the team most, judged against the player's team role(s).
Use only the numbers given and cite them. The focus must be something they can do in normal
matches (no aim-trainer homework). Write in {language}.
- Numbers marked "early sign" rest on few games or rounds: don't build the focus on one alone.
- "goals" are earlier goals and whether they were met. A goal that was missed needs a different
  approach, not the same advice again; a goal that was reached can move on to the next weakness.
- The number to watch must be one of the listed metric keys, with a target the player can reach
  in about 10 games."""


def schema() -> dict:
    return {"type": "object", "properties": {
        "focus": {"type": "string", "description": "short title, e.g. 'Fall back after the first kill on B'"},
        "why": {"type": "string", "description": "1-2 sentences with the numbers"},
        "in_game": {"type": "array", "items": {"type": "string"}, "minItems": 2, "maxItems": 3,
                    "description": "what to do differently in matches, concrete"},
        "number_to_watch": {"type": "object", "properties": {
            "metric": {"type": "string"},
            "metric_key": {"type": "string", "enum": list(METRICS),
                           "description": "which tracked number: " + ", ".join(f"{k} = {v[0]}" for k, v in METRICS.items())},
            "now": {"type": "string"}, "goal": {"type": "string"}},
            "required": ["metric", "metric_key", "now", "goal"]},
    }, "required": ["focus", "why", "in_game", "number_to_watch"]}


def week_id(now: datetime | None = None) -> str:
    y, w, _ = (now or datetime.now()).isocalendar()
    return f"{y}-W{w:02d}"


def _recent(rows: list[dict], days: int) -> tuple[list[dict], list[dict]]:
    cut = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    return [r for r in rows if (r.get("started_at") or "") >= cut], [r for r in rows if (r.get("started_at") or "") < cut]


def player_facts(name: str, rows: list[dict], roles: list[str], role_scores: dict, tips: list[str],
                 notes: list[str]) -> dict:
    recent, older = _recent(rows, 14)
    full = [r for r in rows if r.get("source") == "full"]

    def block(rs):
        s = summary(rs)
        if not s.get("games"):
            return None
        fr = [r for r in rs if r.get("source") == "full"]
        deaths = sum(r["deaths"] for r in fr)
        return {"games": s["games"], "confidence": confidence(s["games"], 10), "win_rate": f"{s['wr']:.0%}", "acs": round(s["acs"]), "kd": round(s["kd"], 2),
                "kast": None if s.get("kast") is None else f"{s['kast']:.0%}",
                "opening_duels_won": None if s.get("opening_wr") is None else f"{s['opening_wr']:.0%}",
                "deaths_traded": None if not deaths else f"{sum(r.get('traded_deaths', 0) for r in fr) / deaths:.0%}"}
    findings = []
    for m in by_map(full)[:3]:
        findings += [f"{m['map']}: {o['text']}" for o in map_detail(full, m["map"])["observations"] if o["kind"] == "bad"]
    return {"player": name, "team_roles": roles or ["not set"],
            "role_fit": {r: v["score"] for r, v in role_scores.items()} if role_scores else None,
            "last_2_weeks": block(recent), "before": block(older), "findings": findings[:6],
            "team_patterns": tips[:4], "team_notes_about_them": notes[:5]}


def write_focus(llm, facts: dict, language: str = "English") -> dict:
    user = "Player (YAML):\n" + yaml.safe_dump(facts, sort_keys=False, allow_unicode=True)
    out = llm.chat_json(SYSTEM.format(language=language) + field_guide(schema()), user, schema())
    out["_model"] = getattr(llm, "model", "")
    return out


# ---------------------------------------------------------------- 5.62: a focus without the model
FALLBACK_AFTER = 3            # failed tries (an hour apart) before the week's focus is written from the numbers alone


def _pct(v) -> float | None:
    try:
        return float(str(v).rstrip("%")) / 100
    except (TypeError, ValueError):
        return None


def fallback_focus(facts: dict) -> dict:
    """The weekest number of the last two weeks as the focus, with a goal, when the model can't be reached. Same
    fields as write_focus; "fallback": True."""
    b = facts.get("last_2_weeks") or facts.get("before") or {}
    checks = [  # (metric_key, name, value, below this it's the focus, goal, title, why, in game)
        ("kast", "KAST", _pct(b.get("kast")), 0.70, "72%", "Be useful every round",
         "a kill, an assist, surviving or being traded", ["Don't take the first duel alone: wait for a teammate to trade you",
                                                          "When you're the last one, play for time and information"]),
        ("traded", "Deaths traded", _pct(b.get("deaths_traded")), 0.35, "40%", "Die where you can be traded",
         "of your deaths a teammate pays back", ["Stay within a few metres of a teammate when you take space",
                                                 "Call where you die and who killed you, right away"]),
        ("first_duels", "Opening duels won", _pct(b.get("opening_duels_won")), 0.45, "50%", "Pick your first fights",
         "of the round's first duels", ["Take the first duel only with utility or a teammate ready to trade",
                                        "Otherwise hold an angle and let them come"]),
        ("kd", "K/D", b.get("kd"), 0.95, "1.0", "Trade better than you are traded",
         "kills per death", ["Pre-aim the common spots instead of running into them", "Reset after a kill instead of chasing"]),
    ]
    for key, name, v, low, goal, title, what, tips in checks:
        if isinstance(v, (int, float)) and v < low:
            now = f"{v:.0%}" if key != "kd" else f"{v:.2f}"
            return {"focus": title, "why": f"{name}: {now} in the last two weeks ({what}); aim for {goal}.",
                    "in_game": tips, "number_to_watch": {"metric": name, "metric_key": key, "now": now, "goal": goal},
                    "fallback": True}
    f = (facts.get("findings") or [None])[0]
    if f:
        return {"focus": f.split(": ", 1)[-1][:80], "why": f, "in_game": ["Talk it through before the first match", "Watch for it in your next review"],
                "number_to_watch": {"metric": "Win rate", "metric_key": "win_rate", "now": str(b.get("win_rate") or "–"), "goal": "+5 points"},
                "fallback": True}
    return {"focus": "Keep your form", "why": "Nothing stands out in the last two weeks.", "in_game": ["Same routine as last week", "Warm up before you play"],
            "number_to_watch": {"metric": "ACS", "metric_key": "acs", "now": str(b.get("acs") or "–"), "goal": str(b.get("acs") or "–")},
            "fallback": True}
