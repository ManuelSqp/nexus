"""5.157.0: what Ask the coach may look up about the team, the buys and the training of a player (assist/teamtools.py).

Built while the question comes in (team_of needs to know who's asking); the functions inside run later, in the background."""
from __future__ import annotations

import json

from ..assist.coachtools import Look
from ..assist.teamtools import TeamLook, own_tools


def team_of(store, uid: int, pid: int, nav_tid=None):
    """The team these questions are about: one the person asking is in, with this player on it (the one picked in the menu first)."""
    ts = [t for t in store.teams_for_user(uid) if any(m["pid"] == pid for m in t.member_list)]
    return next((t for t in ts if t.id == nav_tid), ts[0] if ts else None)


def team_look(app, store, sr, look: Look, t, p, map_info) -> TeamLook:
    from ..pipeline import load_match_from_file
    from ..stats import stratrates, teammate as tm
    from ..stats.aggregate import by_agent
    from ..stats.weekly import week_id
    ext = app.extensions["nexus"]
    c = ext["team_context"](t)
    members = [{"pid": m["pid"], "name": c["byid"][m["pid"]].name, "me": m["pid"] == p.id, "kind": m.get("kind", ""),
                "roles": ", ".join(m.get("roles") or []), "agents": ", ".join(a["agent"] for a in by_agent(c["rows_by"][m["pid"]])[:4])} for m in c["members"]]

    def strats() -> list[dict]:
        rows = store.strats(t.id)
        rates = ext["strat_rates"](t.id, rows) if "strat_rates" in ext else {}
        out = []
        for s in rows:
            data = (store.strat(s["id"]) or {}).get("data")
            data = data if isinstance(data, dict) else {}
            if not (data.get("prep") or {}).get("auto"):           # boards Nexus made against opponents by itself: not theirs
                out.append({**s, "data": data, "rate": stratrates.text(rates.get(s["id"])) or ""})
        return out

    def week() -> dict:
        m = ext["week_map"](t) if "week_map" in ext and t.premier_info.get("tag") else None
        return {"map": m} if m else {}

    def questions(m: str) -> list[str]:
        v = ext["strat_questions_view"](t, m)
        return [f"{x['strat'] + ': ' if x['strat'] else ''}{' '.join(b for _, b in x['parts'])}" for x in v["found"][:15]] + \
               [f"{x['by']} asks{' about ' + x['strat'] if x.get('strat') else ''}: {x['text']}" for x in v["asked"] if not x.get("answer")][:15]

    def together(pid: int) -> dict | None:
        mine, his = sr.games(p.id).load(), sr.games(pid).load()
        both = sorted(((r.get("started_at") or "", k) for k, r in his["games"].items() if k in mine["games"] and r.get("source") == "full"), reverse=True)
        if not (mine.get("puuid") and his.get("puuid")):
            return None
        return tm.together([k for _, k in both], store.data_dir / "cache", mine["puuid"], his["puuid"], load_match_from_file)

    def practice() -> list[dict]:
        try:
            plan = json.loads((sr.team_dir(t.id) / "practice" / f"{week_id()}.json").read_text())
        except (OSError, ValueError):
            return []
        return [{"day": f"{d.get('label')} {d.get('time')}", "items": [f"{i.get('minutes', '?')} min {i.get('title', '')}{' (done)' if i.get('done') else ''}" for i in d.get("items") or []]}
                for d in plan.get("days") or []]

    def where(map_name: str, x: float, y: float) -> str:
        mi = map_info("", map_name)
        return mi.area(*mi.from_uv(x / 1000, y / 1000)) if mi and mi.callouts else "?"

    names: dict[tuple, str] = {}

    def ability(agent: str, slot: str) -> str:
        if not names:
            from ..maps import AgentRegistry
            try:
                names.update({(a["name"], ab["slot"].lower()): ab["name"] for a in AgentRegistry(store.data_dir / "cache").load() for ab in a["abilities"]})
            except Exception:                                # noqa: BLE001 (no agent data: the slot will do)
                names[("", "")] = ""
        return names.get((agent, str(slot or "").lower())) or str(slot or "")
    return TeamLook(look, t.name, members, strats=strats, comp=lambda m: ext["team_comp"](t, m),
                    rules=lambda: [r["text"] for r in ext["team_rules_of"](t.id) if r.get("in")][:40], questions=questions,
                    notes=lambda: [f"{n['author']}{' on ' + n['map'] if n['map'] else ''}: {n['text'][:300]}" for n in store.team_notes(t.id)[:12]],
                    week=week, practice=practice, together=together, where=where, ability=ability)


def player_tools(app, store, sr, look: Look, p, buy_marks) -> list:
    """Buys and training of this player. buy_marks(pid) -> the marked buys of the Buys page."""
    def training() -> dict:
        from ..stats import drills as dr, smartsession as ss, trainer as tr
        from .trainer import trainer_data
        v = sr.focus_view(p.id)
        out: dict = {}
        if v["now"]:
            out["focus_for_the_next_match"] = {"focus": v["now"]["title"], "what": v["now"]["what"], "what_to_do": v["now"]["do"], "checked_after_matches": v["now"]["checks"]}
        if v["past"]:
            out["focus_history"] = [f"{x['title']}: kept in {x['kept']} of {x['matches']} matches, {x['change']}" for x in v["past"][:4]]
        d = trainer_data(sr, p.id)
        runs = d.get("runs") or []
        if runs:
            out["aim_skills_0_to_100"] = {k: r.get("rating") for k, r in tr.skill_ratings(runs).items() if r.get("rating") is not None}
            weak = tr.weakest_skill(runs)
            if weak:
                out["weakest_aim_skill"] = weak
        if d.get("smart"):
            out["last_aim_sessions"] = [f"{x['n']} of {x['of']} rounds played" + (f", got worse after {x['fade']} min" if x.get("fade") is not None else "") for x in d["smart"][-5:]]
            out["next_session_minutes"] = ss.suggest_minutes(d["smart"])["minutes"]
        dp = dr.coach_facts(dr.read_runs(sr.games(p.id).path.parent))
        if dp:
            out["drills_on_maps"] = dp
        return out
    return own_tools(look, buys=lambda: {"marks": buy_marks(p.id)[0]}, training=training)
