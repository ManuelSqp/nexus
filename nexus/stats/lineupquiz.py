"""5.71: the lineup quiz (Team › Lineups › Quiz): a frame of one of your team's lineup clips (the YouTube picture),
and you pick which lineup it is from four of the same map. Plain data: lineups with a "thumb" (web/lineups.clip_info)."""
from __future__ import annotations

import random

OPTIONS = 4


def question(lineups: list[dict], rnd: random.Random | None = None, map_name: str | None = None) -> dict | None:
    """{id, thumb, url, map, agent, ability, options: [{id, title, site}]} or None (fewer than 2 lineups with a picture)."""
    rnd = rnd or random.Random()
    pool = [x for x in lineups if x.get("thumb") and (not map_name or x["map"] == map_name)]
    if len(pool) < 2:
        return None
    q = rnd.choice(pool)
    same = [x for x in lineups if x["map"] == q["map"] and x["id"] != q["id"]]
    rnd.shuffle(same)
    # the same agent first: harder, and closer to what you'd mix up
    same.sort(key=lambda x: x.get("agent") != q.get("agent"))
    opts = [q] + same[:OPTIONS - 1]
    rnd.shuffle(opts)
    return {"id": q["id"], "thumb": q["thumb"], "url": q.get("url", ""), "map": q["map"], "agent": q.get("agent", ""),
            "ability": q.get("ability", ""), "options": [{"id": o["id"], "title": o["title"], "site": o.get("site", "")} for o in opts]}
