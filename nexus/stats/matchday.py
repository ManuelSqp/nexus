"""5.70: more for the match screen while you play (all from what the team taps; Nexus doesn't read the game):

- the half-time recap: at round 13 (or any time: "so far"), the rounds you lost and what kind they were, the
  longest losing run, and what the scouting says about the side the opponent plays next;
- the enemy ult tracker: their comp (typed at agent select) and a tap when an ult is used; from the rounds since,
  Nexus guesses who probably has it again (about ULT_RATE points a round: the round itself plus orbs and kills);
- their comp at agent select: whether they played that comp before (scouting), who plays what;
- the pistol plan per map and side, big on the phone;
- who calls this half.

Plain data: the tracker is the buy tracker's rounds ([{won, plant}], stats/buycalc.py)."""
from __future__ import annotations

from .buycalc import HALF, side_of

# Ultimate points (approximate; Riot changes them now and then). Anyone not listed: DEFAULT_ULT.
ULT = {"Astra": 7, "Breach": 8, "Brimstone": 8, "Chamber": 8, "Clove": 8, "Cypher": 6, "Deadlock": 7, "Fade": 8,
       "Gekko": 8, "Harbor": 7, "Iso": 7, "Jett": 8, "KAY/O": 8, "Killjoy": 9, "Neon": 8, "Omen": 7, "Phoenix": 6,
       "Raze": 8, "Reyna": 6, "Sage": 8, "Skye": 8, "Sova": 8, "Tejo": 8, "Viper": 9, "Vyse": 8, "Waylay": 8, "Yoru": 8}
DEFAULT_ULT = 8
ULT_RATE = 1.4
MAX_COMP = 5


def kind_of(n: int, rounds: list[dict]) -> str:
    """What kind of round n (1-based) probably was for you: pistol, after the pistol, or a normal buy round."""
    if n in (1, HALF + 1):
        return "pistol"
    if n in (2, 3, HALF + 2, HALF + 3):
        first = rounds[0 if n <= HALF else HALF] if len(rounds) > (0 if n <= HALF else HALF) else {}
        return "after a won pistol" if first.get("won") else "after a lost pistol"
    return "buy round"


def halftime(rounds: list[dict], start: str, their_lines: dict[str, list[str]] | None = None) -> dict | None:
    """{score, lost: [{n, side, kind}], run (longest losing run), lines (what to change), next_side, them_next: [str]}
    for the first half (or what's played of it). None before 3 rounds."""
    first = rounds[:HALF]
    if len(first) < 3:
        return None
    us = sum(1 for r in first if r.get("won"))
    lost = [{"n": i, "side": side_of(i, start), "kind": kind_of(i, rounds), "plant": bool(r.get("plant"))}
            for i, r in enumerate(first, 1) if not r.get("won")]
    run = best = 0
    for r in first:
        run = 0 if r.get("won") else run + 1
        best = max(best, run)
    lines = []
    if any(x["kind"] == "pistol" for x in lost):
        lines.append("Lost the pistol: plan the second one now (the Pistol card).")
    if sum(1 for x in lost if x["kind"].startswith("after")) >= 2:
        lines.append("Lost the rounds after the pistol: decide together when to save.")
    if best >= 3:
        lines.append(f"{best} losses in a row at one point: next time call a timeout after the second one.")
    buys = [x for x in lost if x["kind"] == "buy round"]
    if len(buys) >= 4:
        lines.append(f"{len(buys)} buy rounds lost: change the default or the setup that isn't working.")
    if start == "attack":
        planted = sum(1 for x in lost if x["plant"])
        if lost and planted >= len(lost) / 2:
            lines.append("Most lost rounds had a plant: the post-plant is the problem, not the entry.")
        elif len(lost) >= 4 and planted <= 1:
            lines.append("Few plants in the lost rounds: the entries fail. Trade the first contact or hit with more utility.")
    nxt = "defense" if start == "attack" else "attack"
    their = "attack" if nxt == "defense" else "defense"           # the side they play next
    return {"score": f"{us}–{len(first) - us}", "played": len(first), "lost": lost, "run": best, "lines": lines,
            "next_side": nxt, "them_next": list((their_lines or {}).get(their) or [])[:4], "full": len(first) >= HALF}


def their_lines(lines: list[str]) -> dict[str, list[str]]:
    """Scouting lines (stats/scouting.map_lines) sorted by the side they're about: {attack, defense}."""
    out = {"attack": [], "defense": []}
    for x in lines or []:
        low = x.lower()
        if " defense" in low or "retake" in low:
            out["defense"].append(x)
        elif " attack" in low or "plant" in low or "execute" in low or "hit" in low:
            out["attack"].append(x)
    return out


def ults(comp: list[str], used: dict[str, int], now_round: int) -> list[dict]:
    """[{agent, cost, est (points), up: yes|close|no, since}]: est counts from the match start or the last use.
    used: {agent: the round it was used}."""
    out = []
    for a in comp[:MAX_COMP]:
        cost = ULT.get(a, DEFAULT_ULT)
        since = now_round - used[a] if a in used else now_round - 1
        est = round(max(0, since) * ULT_RATE, 1)
        out.append({"agent": a, "cost": cost, "est": est, "since": since,
                    "up": "yes" if est >= cost else "close" if est >= cost - 2 else "no"})
    return out


def comp_info(scouted: dict | None, map_name: str, comp: list[str]) -> dict:
    """Their comp at agent select against the scouting: {seen (games with exactly this comp on the map / anywhere),
    players: [(agent, player name or "")], new: [agents they didn't play before]}."""
    s = scouted or {}
    want = sorted(comp)
    mp = (s.get("maps") or {}).get(map_name) or {}
    on_map = next((c["games"] for c in mp.get("comps") or [] if sorted(c["agents"]) == want), 0)
    anywhere = next((c["games"] for c in s.get("comps") or [] if sorted(c["agents"]) == want), 0)
    who, known = [], set()
    for a in comp:
        p = next((p for p in s.get("players") or [] if any(x["agent"] == a for x in p.get("agents") or [])), None)
        who.append((a, p["name"] if p else ""))
        if p:
            known.add(a)
    return {"on_map": on_map, "anywhere": anywhere, "players": who, "new": [a for a in comp if a not in known]}


def clean_comp(agents: list, known: set[str]) -> list[str]:
    out = []
    for a in agents or []:
        a = str(a)
        if a in known and a not in out:
            out.append(a)
    return out[:MAX_COMP]


# ---------------------------------------------------------------- 5.73: the timeout card
def timeout(rounds: list[dict], start: str) -> dict | None:
    """When someone calls a timeout: the last 3 rounds, the losing run and one thing to say. None before round 2."""
    from .buycalc import state
    if len(rounds) < 1:
        return None
    st = state(rounds, start)
    last = ["W" if r.get("won") else "L" for r in rounds[-3:]]
    run = 0
    for r in reversed(rounds):
        if r.get("won"):
            break
        run += 1
    if run >= 3:
        say = "Breathe. Forget the last rounds: one simple plan, trade the first contact, play together."
    elif run == 2:
        say = "Two in a row: change one thing (the site, the timing or the setup), not everything."
    elif last and last[-1] == "W":
        say = "Keep doing what works; tell them what worked in one line."
    else:
        say = "One lost round: same plan, better trades."
    if st["side"] == "attack" and run >= 2:
        say += " Attack: hit the site they don't expect, with all the utility."
    elif st["side"] == "defense" and run >= 2:
        say += " Defense: change one setup and play for info, not kills."
    return {"last": last, "run": run, "say": say, "side": st["side"], "round": st["round"]}


# ---------------------------------------------------------------- 5.79: before and at the end of the match
def star(scouted: dict | None) -> dict | None:
    """Their best player (the highest ACS with 2+ games): {name, agent, acs, kd, first_duel_share, first_duels_won, line}."""
    ps = [p for p in (scouted or {}).get("players") or [] if p.get("games", 0) >= 2]
    if not ps:
        return None
    p = max(ps, key=lambda x: x.get("acs") or 0)
    agent = (p.get("agents") or [{}])[0].get("agent", "")
    fs, fw = p.get("first_duel_share"), p.get("first_duels_won")
    if fs and fs >= 0.25:
        line = f"Takes {round(fs * 100)}% of their first duels" + (f" and wins {round(fw * 100)}%" if fw is not None else "") + \
            ": don't give him the first fight alone, trade him or play off utility."
    else:
        line = "Plays for the late round: track him with info utility and don't chase him."
    return {"name": p.get("name", "?"), "agent": agent, "acs": p.get("acs"), "kd": p.get("kd"), "line": line}


def last_on_map(items: list, map_name: str, n: int = 3) -> list[dict]:
    """Your last n games together on this map, newest first: [{score, won, day, numbers}] (stats/postmatch)."""
    from .postmatch import numbers
    ms = sorted([(m, t) for m, t in items if m.map_name == map_name], key=lambda mt: str(getattr(mt[0], "started_at", "")))[-n:]
    out = []
    for m, t in reversed(ms):
        us = sum(1 for r in m.rounds if r.winning_team == t)
        out.append({"score": f"{us}–{len(m.rounds) - us}", "won": us > len(m.rounds) - us,
                    "day": str(getattr(m, "started_at", ""))[:10], **numbers(m, t)})
    return out


def overtime(rounds: list[dict]) -> bool:
    """12–12 (or later in overtime): show the overtime card."""
    us = sum(1 for r in rounds if r.get("won"))
    return len(rounds) >= 24 and us >= 12 and len(rounds) - us >= 12


OT_TIPS = ["Every overtime round starts with 5,000 credits: full buy, every round, no saving.",
           "One side each round: say before each round which default you play, nothing new.",
           "Ults: count them now. Use them; there's no later.",
           "Calm comms: one caller, short info."]
