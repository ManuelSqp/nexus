"""5.63: the map pool changes (a new act swaps maps). Nexus reads the pool from the Premier stage (each week's map),
notices when a map left it or joined it, and from that:

- the team's map pool follows (Team settings), the team hears it (push), and
- the strat book flags what's on maps that left (strats, lineups, game plans) and lists what a new map is missing;
- a new map gets a prep checklist on the practice page that ticks itself where Nexus can see it (strats drawn,
  lineups saved, games played on it, the 3D map built) and by hand where it can't (everyone walked its callouts)."""
from __future__ import annotations

MIN_POOL = 5                  # a schedule with fewer maps isn't a whole pool (a short stage, a test)
NEW_FOR_DAYS = 28             # a new map's checklist shows this long
GAMES_WANTED = 3              # games on the new map (any queue) for the "played it" item
STRATS_WANTED = 2             # one attack, one defense
LINEUPS_WANTED = 3


def pool_of(sched: dict | None) -> list[str]:
    """The maps of a stage's weeks (and its playoffs), sorted; [] when that's not a whole pool."""
    maps = {w.get("map") for w in (sched or {}).get("weeks") or [] if w.get("map")}
    maps |= set(((sched or {}).get("playoffs") or {}).get("maps") or [])
    return sorted(maps) if len(maps) >= MIN_POOL else []


def change(old: list[str] | None, new: list[str]) -> dict | None:
    """{added, removed} between the pool Nexus knew and the new one; None when nothing changed (or no pool yet)."""
    if not old or not new:
        return None
    added, removed = sorted(set(new) - set(old)), sorted(set(old) - set(new))
    return {"added": added, "removed": removed} if added or removed else None


def checklist(map_name: str, strats: list[dict], lineups: int, games: dict[str, int], walked: list[str],
              players: list[str], has_3d: bool) -> list[dict]:
    """The new map's prep: [{id, text, done, detail}]. strats: the team's strats on the map ({side}); games: player
    -> games on the map since it came in; walked: players who ticked "walked the callouts"."""
    sides = {s.get("side") for s in strats}
    played = [p for p in players if games.get(p, 0) >= GAMES_WANTED]
    return [
        {"id": "walk", "text": f"Everyone walks {map_name}'s callouts (Practice › Aim on maps › Walk the map)",
         "done": bool(players) and set(players) <= set(walked), "detail": f"{len(set(walked) & set(players))} of {len(players)}",
         "manual": True},
        {"id": "lineups", "text": f"{LINEUPS_WANTED} lineups saved for {map_name}", "done": lineups >= LINEUPS_WANTED,
         "detail": f"{lineups} of {LINEUPS_WANTED}"},
        {"id": "strats", "text": f"An attack and a defense strat on {map_name}", "done": len(strats) >= STRATS_WANTED and {"attack", "defense"} <= sides,
         "detail": f"{len(strats)} strat{'s' if len(strats) != 1 else ''}"},
        {"id": "games", "text": f"Everyone plays {GAMES_WANTED} games on {map_name} (customs count)",
         "done": bool(players) and len(played) == len(players), "detail": f"{len(played)} of {len(players)}"},
        {"id": "3d", "text": f"The 3D map of {map_name} (for drills and replays)", "done": has_3d,
         "detail": "ready" if has_3d else "needs replay files or the game's files on the server"},
    ]
