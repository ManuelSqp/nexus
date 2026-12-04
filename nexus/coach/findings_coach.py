"""5.11: "Findings first" coaching: one model call per match, every claim checked.

Code finds the mistakes (analysis/findings.py); the model ranks them, links them into patterns and writes the text.
Each issue the model writes must cite finding ids (F3, F7…). After the call, code checks every issue:

- an issue without a valid finding id is dropped (it rests on nothing in the data);
- its rounds are the rounds of the findings it cites, never what the model says;
- "solid" needs at least 3 findings in at least 2 rounds; anything less is written as an early sign.

What was dropped is counted in the report ("2 claims dropped: no finding behind them") and in the quality check."""
from __future__ import annotations

import re

from . import prompts

SYSTEM = """You are a professional Valorant coach writing the review of one match for {who}.
You get a numbered list of FINDINGS: facts code has checked against the match data (deaths, trades, leads, plants,
buys), each with its round, round time and place. You do not get anything else, and nothing else is true.

Your job:
- Pick the 2 to 5 issues that cost the most rounds. Link findings that are the same problem into one issue
  (the same place, the same kind of death, the same player).
- Every issue cites the finding ids it rests on in "findings" (e.g. ["F3", "F9"]). An issue without findings is
  thrown away, so never write one.
- Say what happened (with the rounds), what to do instead, and one thing to practise this week (doable in a scrim,
  a custom game or the range).
- An issue seen in only one or two rounds is an early sign: say "in rounds X and Y", never "you always".
- A missing number is unknown, not zero. Don't mention utility, comms or aim: the findings don't contain them.
- Short, direct sentences. Write in {language}.
{playbook}{fields}"""

SCHEMA = {
    "type": "object",
    "properties": {
        "headline": {"type": "string", "description": "One sentence: what decided this match."},
        "issues": {
            "type": "array", "description": "2 to 5 issues, the most costly first.",
            "items": {"type": "object", "properties": {
                "title": {"type": "string", "description": "The issue in a few words."},
                "findings": {"type": "array", "items": {"type": "string"},
                             "description": "The finding ids this rests on, e.g. [\"F3\", \"F9\"]."},
                "what_happened": {"type": "string", "description": "What happened, with the rounds."},
                "do_instead": {"type": "string", "description": "What to do instead next time."},
                "practice": {"type": "string", "description": "One thing to practise this week."},
                "confidence": {"type": "string", "enum": ["early sign", "solid"]},
            }, "required": ["title", "findings", "what_happened", "do_instead", "practice", "confidence"]},
        },
    },
    "required": ["headline", "issues"],
}
ID = re.compile(r"F\d+")
SOLID_MIN_FINDINGS, SOLID_MIN_ROUNDS = 3, 2


def user_text(findings: list[dict], score: str, side_note: str = "") -> str:
    lines = [f"Score {score}." + (f" {side_note}" if side_note else ""), "FINDINGS"]
    lines += [f["line"] for f in findings] or ["(none: nothing in the data stood out)"]
    return "\n".join(lines)


def verify(answer: dict, findings: list[dict]) -> dict:
    """Keep only what the findings support (see the module docstring). -> {headline, issues, dropped, kept}"""
    known = {f["id"]: f for f in findings}
    kept, dropped = [], []
    for it in (answer or {}).get("issues") or []:
        if not isinstance(it, dict):
            continue
        ids = []
        for x in it.get("findings") or []:
            for m in ID.findall(str(x)):
                if m in known and m not in ids:
                    ids.append(m)
        if not ids:
            dropped.append(str(it.get("title") or "")[:120])
            continue
        rounds = sorted({int(known[i]["round"]) for i in ids})
        solid = len(ids) >= SOLID_MIN_FINDINGS and len(rounds) >= SOLID_MIN_ROUNDS
        kept.append({
            "title": str(it.get("title") or "").strip(),
            "findings": ids, "rounds": rounds,
            "what_happened": str(it.get("what_happened") or "").strip(),
            "do_instead": str(it.get("do_instead") or "").strip(),
            "practice": str(it.get("practice") or "").strip(),
            "confidence": "solid" if solid and it.get("confidence") == "solid" else "early sign",
        })
    return {"headline": str((answer or {}).get("headline") or "").strip(), "issues": kept,
            "dropped": dropped, "kept": len(kept)}


def coach(llm, findings: list[dict], who: str, language: str, score: str, playbook: str = "") -> dict:
    """One call; the checked result (or {"error"} when the model failed)."""
    try:
        ans = llm.chat_json(SYSTEM.format(who=who, language=language, playbook=playbook,
                                          fields=prompts.field_guide(SCHEMA)),
                            user_text(findings, score), SCHEMA)
    except Exception as e:                      # noqa: BLE001 (the report keeps the findings)
        return {"error": str(e) or e.__class__.__name__, "issues": [], "dropped": [], "kept": 0}
    return verify(ans, findings)
