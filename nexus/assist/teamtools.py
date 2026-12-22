"""5.157.0: what the coach can look up about the player's team, their teammates, buys and training (Ask the coach).

Everything comes in as functions from the web layer (web/coachteam.py), which has checked what the person asking may see. Read only."""
from __future__ import annotations

from ..coach.gamepick import _norm
from ..coach.tooluse import Tool, ToolError
from ..stats import stratbook as sbk
from .coachtools import Look, pct

BUY_LINES = 10


def strat_facts(s: dict, where=None, full: bool = True, ability=lambda a, slot: slot) -> dict:
    """One board in words. where(map, x, y) -> callout, for what stands where; ability(agent, slot) -> its name."""
    data = s.get("data") or {}
    out = {"strat": s["name"], "map": s["map"], "side": s["side"], "kind": sbk.kind_of(data, s["name"], s["side"])[0]}
    if s.get("rate"):
        out["how_it_went"] = s["rate"]
    if not full:
        return out
    steps = []
    for st in data.get("steps") or []:
        at = []
        for it in st.get("items") or []:
            who = it.get("a") if it.get("t") == "agent" else f"{it.get('a')} {ability(it.get('a'), it.get('s'))}" if it.get("t") == "ab" else ""
            if who and where:
                at.append(f"{'enemy ' if it.get('c') == 'them' else ''}{who}: {where(s['map'], it.get('x') or 0, it.get('y') or 0)}")
        steps.append({k: v for k, v in {"step": st.get("name"), "call": st.get("call"), "on_the_board": at[:16]}.items() if v})
    out.update({k: v for k, v in {"steps": steps, "jobs": sbk.clean_jobs(data.get("jobs")), "notes": str(data.get("notes") or "")[:800]}.items() if v})
    return out


class TeamLook:
    def __init__(self, look: Look, name: str, members: list[dict], strats=lambda: [], comp=lambda m: {}, rules=lambda: [],
                 questions=lambda m: [], notes=lambda: [], week=lambda: {}, practice=lambda: {}, together=lambda pid: None, where=None,
                 ability=lambda a, slot: slot):
        """members: [{"pid", "name", "kind", "roles", "agents"}], without the player himself marked by "me"."""
        self.look, self.name, self.members = look, name, members
        self.strats, self.comp, self.rules, self.questions, self.notes = strats, comp, rules, questions, notes
        self.week, self.practice, self.together, self.where, self.ability = week, practice, together, where, ability

    def look_at_team(self, a: dict) -> dict:
        what, m = a.get("what") or "overview", a.get("map") or ""
        if what == "rules":
            return {"rules": self.rules() or "the team has no rules written down"}
        if what == "notes":
            return {"team_notes": self.notes() or "none"}
        if what == "practice":
            return {"practice_plan": self.practice() or "no plan for this week yet"}
        if what in ("comp", "open_questions"):
            m = m or self.week().get("map") or ""
            if not m:
                raise ToolError("Which map? Give the map.")
            return {"map": m, **({"comp": self.comp(m) or "no comp chosen for this map yet"} if what == "comp" else {"open_questions": self.questions(m) or "none"})}
        by: dict[str, int] = {}
        for s in self.strats():
            by[f"{s['map']} {s['side']}"] = by.get(f"{s['map']} {s['side']}", 0) + 1
        return {"team": self.name, "players": [{k: v for k, v in x.items() if v and k != "pid"} for x in self.members],
                **{k: v for k, v in {"this_week": self.week(), "strats_per_map_and_side": by}.items() if v}}

    def look_at_strats(self, a: dict) -> dict:
        every = self.strats()
        if not every:
            raise ToolError("The team's strat book is empty.")
        maps = {_norm(x) for x in a.get("maps") or []}
        ss = [s for s in every if (not maps or _norm(s["map"]) in maps) and (not a.get("side") or s["side"] == a["side"])]
        if a.get("name"):
            w = _norm(a["name"])
            ss = [s for s in ss if _norm(s["name"]) == w] or [s for s in ss if w in _norm(s["name"])]
        if not ss:
            raise ToolError("No such strat. There are: " + ", ".join(f"{s['name']} ({s['map']} {s['side']})" for s in every[:30]))
        full = len(ss) <= 3
        return {"strats": [strat_facts(s, self.where, full, self.ability) for s in ss[:30]], **({} if full else {"note": "give a name for the steps, jobs and notes of one"})}

    def look_at_teammate(self, a: dict) -> dict:
        w = _norm(a["name"])
        others = [x for x in self.members if not x.get("me")]
        m = next((x for x in others if _norm(x["name"]) == w), None) or next((x for x in others if w and w in _norm(x["name"])), None)
        if m is None:
            raise ToolError("Not on the team. Teammates: " + ", ".join(x["name"] for x in others))
        d = self.together(m["pid"])
        if not d:
            raise ToolError(f"No matches with {m['name']} that have round data.")
        tr = lambda x: f"{x['traded']} of {x['n']} ({pct(x['traded'], x['n'])})"      # noqa: E731
        ref = lambda xs: [f"{self.look.mark(i, mp)} R{n}" for i, n, mp in xs[:5]]      # noqa: E731
        return {"teammate": m["name"], "matches_together": d["matches"], "won": d["won"], "lost": d["lost"],
                "he_died_near_the_player_and_was_traded_by_him": tr(d["you_trade"]), "not_traded_in": ref(d["you_trade"]["refs"]),
                "the_player_died_near_him_and_was_traded": tr(d["he_trades"]), "the_player_not_traded_in": ref(d["he_trades"]["refs"]),
                "agents_together": [f"{' + '.join(x['key'])}: {x['won']} of {x['n']} won" for x in d["agents"]],
                "maps_together": [f"{x['key']}: {x['won']} of {x['n']} won" for x in d["maps"]]}

    def tools(self) -> list[Tool]:
        from .coachtools import FILTERS, SIDE
        names = ", ".join(x["name"] for x in self.members if not x.get("me"))
        out = [Tool("look_at_team", f"The player's team {self.name}: overview (players, this week's match), comp of a map, rules, open questions about a map's strats, practice plan, team notes.",
                    self.look_at_team, {"what": {"type": "string", "enum": ["overview", "comp", "rules", "open_questions", "practice", "notes"]},
                                        "map": {"type": "string", "description": "for comp and open_questions; empty = this week's map"}},
                    ("what",), doing="Reading your team's page", label="Team", detail=lambda a: ", ".join(x for x in (a.get("what", "").replace("_", " "), a.get("map")) if x)),
               Tool("look_at_strats", "The team's strat book: which strats there are per map and side, how they went, and one strat in full (steps, calls, jobs, notes) by its name.",
                    self.look_at_strats, {"maps": FILTERS["maps"], "side": SIDE, "name": {"type": "string", "description": "a strat's name"}},
                    doing="Reading your strat book", label="Strats", detail=lambda a: ", ".join(x for x in (*a.get("maps", []), a.get("side"), a.get("name")) if x))]
        if names:
            out.append(Tool("look_at_teammate", f"How the player and one teammate play together: wins, who trades whom, best agents and maps. Teammates: {names}.",
                            self.look_at_teammate, {"name": {"type": "string"}}, ("name",), doing="Looking at your matches together", label="Teammate", detail=lambda a: a["name"]))
        return out


def own_tools(look: Look, buys=None, training=None) -> list[Tool]:
    """buys() -> {"summary", "marks": [{match_id, map, date, round, line, verdict}]}; training() -> {...}."""
    from .coachtools import FILTERS

    def check_buys(a: dict) -> dict:
        d = buys()
        maps = {str(x).lower() for x in a.get("maps") or []}
        ms = [m for m in d["marks"] if not maps or m["map"].lower() in maps]
        if not ms:
            raise ToolError("No buy decisions to judge in the newest games" + (" on that map." if maps else "."))
        n = {v: sum(m["verdict"] == v for m in ms) for v in ("good", "risky", "bad")}
        return {"team_buys_judged": len(ms), "by_verdict": n, "against": "the win rates of the same choice at this rank",
                "worst_first": [f"{look.mark(m['match_id'], m['map'], m['date'])} R{m['round']} {m['map']}: {m['line']}" for m in ms[:BUY_LINES]]}
    out = []
    if buys is not None:
        out.append(Tool("check_buys", "The team buys in the player's newest 20 games (save, force, full buy) against what usually wins at their rank, the worst decisions first.",
                        check_buys, {"maps": FILTERS["maps"]}, doing="Checking your buys", label="Buys", detail=lambda a: ", ".join(a.get("maps", []))))
    if training is not None:
        out.append(Tool("look_at_training", "What the player trains and how it goes: the focus for the next match and how it went before, aim training sessions, drills, experiments, goals.",
                        lambda a: training() or "nothing trained in Nexus yet", {}, doing="Looking at your training", label="Training"))
    return out
