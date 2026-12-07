"""5.72: move a team to another Nexus server (Team settings › Export, Teams › Import). One JSON file: the team's
settings, players (by Riot ID, since player numbers differ between servers), strats, lineups and its own files
(scrims, check-ins, notes per opponent, reviews of the evening). Left out: Discord and Google connections (secrets,
connect them again), the goal pool (private) and anything per account."""
from __future__ import annotations

FORMAT = "nexus-team"
VERSION = 1
SYNC_DROP = {"gcal", "buy", "matchday", "mood_alert", "last_day", "last_try", "last_at", "veto_votes", "role_trial",
             "lineup_checks", "cal_token"}
FILES = ("scrims.json", "checkins.json", "opponent_notes.json")
MAX_STRATS = 1000
MAX_LINEUPS = 2000


def pack(team: dict, members: list[dict], riot: dict[int, str], strats: list[dict], lineups: list[dict],
         files: dict[str, object], version: str) -> dict:
    """team: {name, maps, meta, queue, premier, comp_method, sync}; riot: pid -> "Name#TAG"."""
    sync = {k: v for k, v in (team.get("sync") or {}).items() if k not in SYNC_DROP}
    ms = [{**{k: v for k, v in m.items() if k not in ("pid", "user_id", "discord_id")}, "riot_id": riot.get(m["pid"], "")}
          for m in members if riot.get(m.get("pid"))]
    ck = files.get("checkins.json")
    if isinstance(ck, dict):                       # check-ins are kept per player number: per Riot ID in the file
        files = {**files, "checkins.json": {mid: {riot.get(int(p), ""): a for p, a in ans.items() if str(p).isdigit() and riot.get(int(p))}
                                            for mid, ans in ck.items()}}
    on = files.get("opponent_notes.json")
    if isinstance(on, dict):                       # no account numbers in the file
        files = {**files, "opponent_notes.json": {k: [{**n, "uid": 0, "replies": [{**r, "uid": 0} for r in n.get("replies") or []]}
                                                      for n in v] for k, v in on.items()}}
    return {"format": FORMAT, "version": VERSION, "nexus": version,
            "team": {k: team.get(k) for k in ("name", "maps", "meta", "queue", "premier", "comp_method")} | {"sync": sync},
            "members": ms,
            "strats": [{k: s.get(k) for k in ("map", "side", "name", "data")} for s in strats][:MAX_STRATS],
            "lineups": [{k: x.get(k, "") for k in ("map", "agent", "ability", "side", "site", "title", "url", "notes")} for x in lineups][:MAX_LINEUPS],
            "files": {k: v for k, v in files.items() if k in FILES}}


def check(d) -> str | None:
    """None when it looks like a team file, else what's wrong."""
    if not isinstance(d, dict) or d.get("format") != FORMAT:
        return "That's not a Nexus team file."
    if int(d.get("version") or 0) > VERSION:
        return "That file is from a newer Nexus: update this one first."
    if not isinstance(d.get("team"), dict) or not str(d["team"].get("name") or "").strip():
        return "The file has no team in it."
    return None


def split_riot(rid: str) -> tuple[str, str] | None:
    name, _, tag = str(rid or "").partition("#")
    name, tag = name.strip()[:16], tag.strip()[:5]
    return (name, tag) if name and tag else None
