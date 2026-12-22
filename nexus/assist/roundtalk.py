"""5.146.0: the coach asks before it gives its opinion.

About one round of yours: code picks the question from what happened (alone when you died, ahead when you peeked, the
last one alive ...), so it's there at once. You say what your plan was. Then the model answers, with the round's facts
and your answer: what's right about the plan, what the data shows, what to do next time. What you heard or were told
isn't in the match data, so the coach takes it as true instead of guessing.

Stored per player in stats/roundtalk.json: {"ask": the round asked about after your last match, "talks": [...]}."""
from __future__ import annotations

import json
import time
from pathlib import Path

import yaml

from .. import atomic
from ..coach.prompts import field_guide
from ..stats import deathreview

MAX_ANSWER = 600
KEEP = 60
ASK_DAYS = 3
VERDICTS = ("good plan", "good plan, wrong moment", "another plan was better", "can't tell")

SYSTEM = """You are {player}'s Valorant coach. You asked them about one round of theirs, they answered. Now give your
opinion, in {language}, speaking to them directly.
- Start from THEIR plan: say what is right about it before what isn't. If it was a good plan that failed, say so.
- The facts below come from the match data and are the only facts you have. What the player says they heard, saw or were
  told is not in the data: take it as true, never contradict it. If a fact contradicts their memory of the kills, times or
  numbers, say which fact, kindly.
- Never invent positions, utility, sounds or comms that neither the facts nor the player mention.
- "next_time": one concrete thing to do in the same situation, tied to their plan. No general advice.
- Short: 1-3 sentences per field.
{playbook}{fields}"""
SCHEMA = {"type": "object", "properties": {
    "plan": {"type": "string", "description": "what is right about their plan"},
    "facts": {"type": "string", "description": "what the round's facts show about it (numbers alive, distance, time, spike)"},
    "next_time": {"type": "string", "description": "one concrete thing to do in the same situation"},
    "verdict": {"type": "string", "enum": list(VERDICTS)}},
    "required": ["plan", "facts", "next_time", "verdict"]}


def _alive(match, rnd, team: str, t_ms: int) -> tuple[int, int]:
    """Alive just before t_ms: yours, theirs."""
    us = len(match.players_on(team))
    them = len(match.players) - us
    for k in rnd.kills:
        if k.t_round_ms < t_ms:
            us, them = (us - 1, them) if k.victim_team == team else (us, them - 1)
    return us, them


def question(match, rnd, puuid: str, area=None) -> dict:
    """{"key", "text"}: what the coach wants to know about this round. area: (x, y) -> callout or ""."""
    me = match.players[puuid]
    won = rnd.winning_team == me.team
    death = next((k for k in rnd.kills if k.victim == puuid), None)
    q = lambda key, text: {"key": key, "text": text}      # noqa: E731
    if death is None:
        if won:
            return q("won", "You won this round and stayed alive. What was the plan, and what made it work?")
        return q("survived", "You survived, but the round was lost. What were you waiting for?")
    d = next(x for x in deathreview.deaths(match, puuid, None, area) if x["round"] == rnd.index + 1)
    us, them = _alive(match, rnd, me.team, death.t_round_ms)
    where = f" at {d['where']}" if d["where"] else ""
    s = death.t_round_ms // 1000
    if us == 1 and them:
        return q("last", f"You were the last one alive against {them}{where}. What was your plan?")
    if us > them:
        return q("ahead", f"It was {us} against {them} for you when you died{where}. What were you going for?")
    if d["isolated"] and d["near"] is not None:
        return q("alone", f"You died{where}, {round(d['near'])} m from your nearest teammate. What was the plan, and did your team know?")
    if min(rnd.kills, key=lambda k: k.t_round_ms) is death:
        return q("first", f"You took the first fight of the round{where} after {s} seconds. What did you want from it?")
    if not d["traded"]:
        return q("untraded", f"You died{where} and nobody traded you. Did a teammate know you were fighting?")
    return q("death", f"You died{where} after {s} seconds. What did you know about them at that moment?")


def facts(match, rnd, puuid: str, area=None) -> dict:
    """The round for the model: only what the match data says, seen from this player."""
    me = match.players[puuid]
    place = lambda x, y: (area(x, y) if area else "") or "?"      # noqa: E731
    name = lambda p: "you" if p == puuid else (f"{match.players[p].agent} ({'yours' if match.players[p].team == me.team else 'theirs'})"  # noqa: E731
                                               if p in match.players else "?")
    before = [r for r in match.rounds if r.number < rnd.number]
    ours = sum(r.winning_team == me.team for r in before)
    line = []
    for k in sorted(rnd.kills, key=lambda k: k.t_round_ms):
        us, them = _alive(match, rnd, me.team, k.t_round_ms + 1)
        line.append(f"{k.t_round_ms // 1000}s: {name(k.killer)} killed {name(k.victim)} at {place(k.victim_x, k.victim_y)}"
                    + (f" with {k.weapon}" if k.weapon else "") + f" -> {us}v{them}")
    out = {"map": match.map_name, "side": rnd.side_of(me.team), "round": rnd.number, "score_before": f"{ours}-{len(before) - ours}",
           "you_play": me.agent, "kills": line or ["none"]}
    if rnd.plant:
        out["spike"] = f"planted on {rnd.plant.site or '?'} after {rnd.plant.t_round_ms // 1000}s"
    death = next((k for k in rnd.kills if k.victim == puuid), None)
    if death is not None:
        d = next(x for x in deathreview.deaths(match, puuid, None, area) if x["round"] == rnd.index + 1)
        dead = {k.victim for k in rnd.kills if k.t_round_ms < death.t_round_ms}
        out["your_death"] = {"at_s": death.t_round_ms // 1000, "where": d["where"] or "?", "nearest_teammate_m": d["near"],
                             "traded": d["traded"],
                             "teammates_then": [f"{match.players[pl.puuid].agent} at {place(pl.x, pl.y)}" for pl in death.player_locations
                                                if pl.team == me.team and pl.puuid not in dead | {puuid} and pl.puuid in match.players]}
    out["result"] = ("won" if rnd.winning_team == me.team else "lost") + (f" ({rnd.result.lower()})" if rnd.result else "")
    return out


def reply(llm, player: str, language: str, fact: dict, asked: str, said: str, playbook: str = "") -> dict:
    system = SYSTEM.format(player=player, language=language, playbook=playbook, fields=field_guide(SCHEMA))
    user = ("The round (YAML):\n" + yaml.safe_dump(fact, sort_keys=False, allow_unicode=True, width=120)
            + f"\nYou asked: {asked}\nThe player answered: {said}\n\nYour opinion:")
    out = llm.chat_json(system, user, SCHEMA)
    r = {k: str(out.get(k) or "").strip()[:900] for k in ("plan", "facts", "next_time")}
    if not any(r.values()):
        from ..coach.llm import NoAnswer
        raise NoAnswer("the model gave no answer")
    r["verdict"] = out.get("verdict") if out.get("verdict") in VERDICTS else "can't tell"
    return r


class Talks:
    def __init__(self, path: Path):
        self.path = Path(path)

    def load(self) -> dict:
        try:
            d = json.loads(self.path.read_text())
            return d if isinstance(d, dict) and isinstance(d.get("talks"), list) else {"ask": None, "talks": []}
        except (OSError, ValueError):
            return {"ask": None, "talks": []}

    def save(self, d: dict) -> None:
        d["talks"] = d["talks"][-KEEP:]
        self.path.parent.mkdir(parents=True, exist_ok=True)
        atomic.write_json(self.path, d, ensure_ascii=False)

    def get(self, match_id: str, number: int) -> dict | None:
        return next((x for x in reversed(self.load()["talks"]) if x["match_id"] == match_id and x["round"] == number), None)

    def put(self, talk: dict) -> None:
        d = self.load()
        d["talks"] = [x for x in d["talks"] if (x["match_id"], x["round"]) != (talk["match_id"], talk["round"])] + [talk]
        if d.get("ask") and (d["ask"]["match_id"], d["ask"]["round"]) == (talk["match_id"], talk["round"]):
            d["ask"] = None
        self.save(d)

    def ask_about(self, match, puuid: str, table=None, area=None, now: float | None = None) -> dict | None:
        """After a match: the round to ask about, your costliest death in a lost round (once per match)."""
        d = self.load()
        if match.match_id in {x["match_id"] for x in d["talks"]} | {(d.get("ask") or {}).get("match_id")}:
            return None
        ds = [x for x in deathreview.deaths(match, puuid, table) if not x["won"]]
        if not ds:
            return None
        rnd = match.rounds[max(ds, key=lambda x: x["cost"])["round"] - 1]
        d["ask"] = {"match_id": match.match_id, "round": rnd.number, "map": match.map_name, "t": now or time.time(),
                    "text": question(match, rnd, puuid, area)["text"]}
        self.save(d)
        return d["ask"]

    def open_ask(self, now: float | None = None) -> dict | None:
        a = self.load().get("ask")
        return a if a and (now or time.time()) - float(a.get("t") or 0) < ASK_DAYS * 86400 else None
