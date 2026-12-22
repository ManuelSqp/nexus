"""5.158.0: the coach's drafts in Ask the coach (assist/drafts.py): what they need to know, and what Save does.

Save does the same as the page's own form would, with the role you have in the team at that moment."""
from __future__ import annotations

from ..assist.drafts import Drafts, strat_tool, team_tool, training_tool
from .strats import SIDES, clean_board


def may_edit(store, tid: int, uid: int) -> bool:
    return store.team_role(tid, uid) not in (None, "spectator")


def player_drafts(drafts: Drafts) -> list:
    """5.159.0: for someone who may change this player: the focus for the next match, an aim session."""
    from ..stats import nextfocus, trainer
    return [training_tool(drafts, nextfocus.FOCUS, trainer.SKILLS)]


def tools(app, store, t, uid: int, drafts: Drafts, team, map_info) -> list:
    """The draft tools for someone who may change this team. team: the TeamLook of this question."""
    from ..maps import AgentRegistry
    from ..stats import roles, teamrules
    ext = app.extensions["nexus"]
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
    maps = ext["strat_maps"](t)
    return [strat_tool(drafts, maps, places, agents, team.strats, team.ability),
            team_tool(drafts, maps, team.strats, lambda: ext["plan_days"](t), teamrules.CATS)]


def save(app, store, uid: int, d: dict, pid: int = 0) -> tuple[str, str]:
    """Write one draft down. -> (its page, "") or ("", what went wrong)."""
    from flask import url_for
    data, ext = d["data"], app.extensions["nexus"]
    if d["kind"] in ("focus", "aim"):                        # the player's own
        if not ext["view_profile"](pid)[1]:
            return "", "Only this player or the owner of the profile can change this."
        if d["kind"] == "aim":
            return url_for("trainer", pid=pid, plan="mix", mix=",".join(data["skills"]), min=data["minutes"]), ""
        if not ext["set_focus"](pid, data["key"]):
            return "", "That doesn't happen in your last matches: pick another one."
        return url_for("experiments_page", pid=pid), ""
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
    t = ext["get_team"](tid)                                 # sets your role for the functions below
    page = {"rule": ("team_rules", {}), "question": ("team_questions", {"map": data.get("map")}), "poll": ("team_polls", {}), "practice": ("team_practice", {})}.get(d["kind"])
    if page is None:
        return "", "This draft doesn't fit any more."
    if d["kind"] == "rule":
        err = ext["rule_add"](t, data["cat"], data["text"])
    elif d["kind"] == "question":
        err = ext["question_add"](t, data["map"], data["text"], data["sid"])
    elif d["kind"] == "poll":
        err = ext["poll_add"](t, data["q"], data["options"], data["days"])
    else:
        err = ext["plan_item_add"](t, data["day"], data["title"], data["detail"], data["minutes"])
    return ("", err) if err else (url_for(page[0], tid=tid, **page[1]), "")
