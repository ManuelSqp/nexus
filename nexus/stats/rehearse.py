"""5.75: strat rehearsal (a strat › Rehearse): pick your agent; step by step Nexus shows the step's name and counts
down while you say your next move out loud, then shows the call, your job and what your agent does in that step.
You say whether you knew it; that counts in the strat quiz's table. Plain data: a strat's board."""
from __future__ import annotations

NAMES = {"smoke": "smoke", "molly": "molly", "wall": "wall", "zone": "zone", "arrow": "move", "path": "move",
         "ab": "ability", "mark": "mark", "text": "note", "line": "line"}


def steps_for(data: dict, agent: str) -> list[dict]:
    """[{n, name, call, mine: [what your agent does there]}]"""
    out = []
    for n, st in enumerate(data.get("steps") or []):
        mine = []
        for it in st.get("items") or []:
            if not isinstance(it, dict) or it.get("a") != agent or (it.get("c") or "us") != "us":
                continue
            if it.get("t") == "agent":
                if it.get("label"):
                    mine.append(str(it["label"])[:60])
                continue
            mine.append(NAMES.get(str(it.get("t")), str(it.get("t") or "")) + (f": {it['label']}" if it.get("label") else ""))
        out.append({"n": n + 1, "name": st.get("name") or f"Step {n + 1}", "call": st.get("call") or "", "mine": mine[:6]})
    return out


def agents_of(data: dict) -> list[str]:
    seen = []
    for st in data.get("steps") or []:
        for it in st.get("items") or []:
            if isinstance(it, dict) and it.get("t") == "agent" and (it.get("c") or "us") == "us" and it.get("a") and it["a"] not in seen:
                seen.append(it["a"])
    return seen
