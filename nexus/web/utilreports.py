"""5.52: the Utility part (5.44) of a player's finished reports, for Progress and Ask the coach."""
from __future__ import annotations

import json


def report_utilities(store, pid: int, limit: int = 60) -> list[tuple[str, dict]]:
    """[(the match's start, report["utility"])] of the player's newest finished reports that have one."""
    out = []
    for j in store.jobs(pid, limit=limit):
        if j.status != "done" or not j.json_path:
            continue
        try:
            jp = store.resolve(j.json_path)
            ut = json.loads(jp.read_text()).get("utility") if jp else None
        except (OSError, ValueError, TypeError):
            continue
        if isinstance(ut, dict) and ut.get("players"):
            out.append((j.started_at_match or j.created_at, ut))
    return out
