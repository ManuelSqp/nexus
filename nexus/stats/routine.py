"""5.67: the team's daily 10 minutes (Discord /today): a 3-minute aim warm-up, 3 minutes on the week's map (it turns
by weekday: callouts, lineups, walking the map) and 4 minutes on the strat of the week (its calls, out loud)."""
from __future__ import annotations

from datetime import date

MAP_PARTS = [("callouts", "Callouts quiz", "name the spots of {map} until you get 10 right in a row"),
             ("lineup", "Lineups", "throw your agent's lineups on {map} in the 3D map"),
             ("walk", "Walk the map", "walk {map}'s routes for your side in the 3D map")]


def routine(day: date, map_name: str | None, strat: dict | None, calls: list[dict] | None = None) -> list[dict]:
    """[{mins, kind, title, detail}] for the day, 10 minutes in all."""
    out = [{"mins": 3, "kind": "aim", "title": "Aim warm-up", "detail": "your warm-up in the aim trainer (Practice › Today)"}]
    if map_name:
        kind, title, detail = MAP_PARTS[day.toordinal() % len(MAP_PARTS)]
        out.append({"mins": 3, "kind": kind, "title": f"{title}: {map_name}", "detail": detail.format(map=map_name)})
    else:
        out.append({"mins": 3, "kind": "callouts", "title": "Callouts quiz", "detail": "any map, until you get 10 right in a row"})
    if strat:
        lines = "; ".join(f"{c['step']}: {c['call']}" for c in (calls or [])[:3])
        out.append({"mins": 4, "kind": "strat", "title": f"Strat of the week: {strat['name']}",
                    "detail": "say your job and the calls out loud" + (f" ({lines})" if lines else "")})
    else:
        out[0]["mins"] = 5
        out[1]["mins"] = 5
    return out
