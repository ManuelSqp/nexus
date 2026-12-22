"""5.158.0: the coach's drafts in Ask the coach (assist/drafts.py): what they need to know, and what Save does.

Save does the same as the page's own form would, with the role you have in the team at that moment."""
from __future__ import annotations

from ..assist.drafts import Drafts, strat_tool
from .strats import SIDES, clean_board


def may_edit(store, tid: int, uid: int) -> bool:
    return store.team_role(tid, uid) not in (None, "spectator")


def tools(app, store, t, uid: int, drafts: Drafts, team, map_info) -> list:
    """The draft tools for someone who may change this team. team: the TeamLook of this question."""
    from ..maps import AgentRegistry
    from ..stats import roles
    if not may_edit(store, t.id, uid):
        return []

    def places(map_name: str) -> dict:
        mi = map_info("", map_name)
        out: dict = {}
        for c in (mi.callouts if mi else []):
            if c.label not in out:
                u, v = mi.to_uv(c.x, c.y)
                out[c.label] = (round(u * 1000), round(v * 1000))
        return out
    try:
        agents = {a["name"]: {ab["name"]: ab["slot"] for ab in a["abilities"]} for a in AgentRegistry(store.data_dir / "cache").load() if a.get("name")}
    except Exception:                                        # noqa: BLE001 (no agent data: agents without their abilities)
        agents = {}
    for n in roles.all_agents():
        agents.setdefault(n, {})
    return [strat_tool(drafts, app.extensions["nexus"]["strat_maps"](t), places, agents, team.strats, team.ability)]


def save(app, store, uid: int, d: dict) -> tuple[str, str]:
    """Write one draft down. -> (its page, "") or ("", what went wrong)."""
    from flask import url_for
    data = d["data"]
    tid = data.get("tid")
    if tid is not None and not may_edit(store, tid, uid):
        return "", "You can't change this team any more."
    if d["kind"] == "strat":
        if data["side"] not in SIDES:
            return "", "This draft doesn't fit any more."
        board = clean_board(data["board"])
        sid = data.get("sid")
        if sid is None:
            sid = store.create_strat(tid, uid, data["map"], data["side"], data["name"], board)
        else:
            old = store.strat(sid)
            if old is None or old["team_id"] != tid:
                return "", "This strat was deleted meanwhile."
            if str(old.get("updated_at") or "") != data["was"]:
                return "", "Someone changed this strat since the draft was made. Ask the coach again, so nothing gets lost."
            od = old["data"] if isinstance(old.get("data"), dict) else {}
            for k in ("style", "prep"):
                if k in od:
                    board[k] = od[k]
            store.keep_strat_version(sid, uid, force=True)              # the board before, under History
            store.update_strat(sid, uid, name=data["name"], data=board)
        return url_for("strat_edit", tid=tid, sid=sid), ""
    return "", "This draft doesn't fit any more."
