"""5.151.0: what your last losses were lost on, and what to practise for it.

Your last LOSSES lost matches with three or more of you (ranked counts like a scrim). Every lost round gets one cause,
the first that fits: a lead of two players thrown, the post-plant, the retake, a full buy lost against a cheap one, the
first death untraded, someone dying alone. The two most common ones become items in this week's practice."""
from __future__ import annotations

from collections import Counter, defaultdict

LOSSES = 5
MIN_ROUNDS = 3              # a cause needs this many lost rounds ...
MIN_SHARE = 0.15            # ... and this share of all of them
REFS = 6

# cause: (title, what happened, drill title, drill, minutes)
CAUSES = {
    "lead": ("Leads thrown", "you were two players up and still lost the round",
             "Playing with more players", "5v3 and 4v2 in a custom game: the bigger team wins only if nobody peeks alone. Hold, trade, let them come. Swap after 5 rounds."),
    "postplant": ("Post-plants lost", "you planted and lost the round",
                  "Post-plants", "Plant, then everyone goes to his agreed spot and nobody chases. The others retake. 10 rounds, swap sides after 5."),
    "retake": ("Retakes lost", "they planted, and you had at least as many players",
               "Retakes", "The spike is down, the defenders start from the other site: gather first, utility together, go in on one call. 10 rounds per site."),
    "buy": ("Full buys lost against cheap ones", "you had rifles, they had saved or forced",
            "Against cheap buys", "One team with pistols and Sheriffs, the other with rifles: keep your distance, nobody alone, trade every fight. 8 rounds."),
    "first": ("First fights lost", "your first death came early and nobody traded it",
              "First fights in pairs", "2v2 from your usual spots: one peeks with utility, the other is 1 to 2 seconds behind. Swap roles every 3 rounds."),
    "alone": ("Deaths on your own", "someone died with nobody near him",
              "Staying together", "5v5 without utility: before every peek say who's with you. Whoever dies alone sits out the next round."),
}


def causes_of(found: list[dict], team: str) -> dict[int, tuple[str, str]]:
    """{lost round: (cause, site or "")} from analysis/findings.py's findings about this team in one match."""
    by: dict[int, list] = defaultdict(list)
    for f in found:
        if f["lost"] and f["team"] == team:
            by[int(f["round"])].append(f)
    out = {}
    for n, fs in by.items():
        k = {f["kind"]: f for f in fs}
        tags = {t for f in fs for t in f["tags"]}
        lead = k.get("lead_thrown")
        if lead and (lead.get("numbers") or {}).get("lead", 0) >= 2:
            out[n] = ("lead", "")
        elif "post_plant" in k:
            out[n] = ("postplant", k["post_plant"].get("where") or "")
        elif "retake" in k:
            out[n] = ("retake", k["retake"].get("where") or "")
        elif "buy" in k:
            out[n] = ("buy", "")
        elif any("opening" in f["tags"] and "untraded" in f["tags"] for f in fs):
            out[n] = ("first", "")
        elif "isolated" in tags:
            out[n] = ("alone", "")
    return out


def analyse(matches: list, find) -> dict | None:
    """matches: [(Match, team)] newest first; find(match, team) -> findings as dicts. None without a lost match.
    -> {"matches": [{map, score, id, at}], "rounds", "causes": [{key, title, what, n, share, sites, refs}], "other"}"""
    lost = []
    for m, team in matches:
        us = m.team_rounds_won.get(team, 0)
        them = m.team_rounds_won.get(m.other_team(team), 0)
        if us < them and len(m.rounds) >= 10:
            lost.append((m, team, f"{us}–{them}"))
        if len(lost) >= LOSSES:
            break
    if not lost:
        return None
    n, sites, refs, rounds, maps = Counter(), defaultdict(Counter), defaultdict(list), 0, Counter()
    for m, team, _s in lost:
        maps[m.map_name] += 1
        cs = causes_of(find(m, team), team)
        for r in m.rounds:
            if r.winning_team == team:
                continue
            rounds += 1
            c = cs.get(r.number)
            if c is None:
                continue
            n[c[0]] += 1
            if c[1]:
                sites[c[0]][c[1]] += 1
            refs[c[0]].append((m.match_id, r.number, m.map_name))
    out = []
    for key, k in n.most_common():
        title, what, *_ = CAUSES[key]
        top = sites[key].most_common(1)
        out.append({"key": key, "title": title, "what": what, "n": k, "share": k / rounds if rounds else 0,
                    "site": top[0][0] if top and top[0][1] >= 3 and top[0][1] / k >= 0.6 else "", "refs": refs[key][:REFS]})
    return {"matches": [{"id": m.match_id, "map": m.map_name, "score": s, "at": str(getattr(m, "started_at", "") or "")[:10]} for m, _t, s in lost],
            "rounds": rounds, "causes": out, "other": rounds - sum(n.values()), "map": maps.most_common(1)[0][0]}


def items(d: dict | None, limit: int = 2) -> list[dict]:
    """The practice items for the most common causes: [{key, title, detail, minutes}]."""
    out = []
    for c in (d or {}).get("causes") or []:
        if c["n"] < MIN_ROUNDS or c["share"] < MIN_SHARE or len(out) >= limit:
            continue
        _t, _w, title, how = CAUSES[c["key"]]
        why = f"{c['n']} of your {d['rounds']} lost rounds in the last {len(d['matches'])} losses."
        out.append({"key": c["key"], "title": f"{title}{' on ' + c['site'] if c['site'] else ''} (from your losses)", "detail": f"{how} Why: {why}", "minutes": 20})
    return out
