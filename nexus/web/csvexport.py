"""5.152.0: download your numbers as CSV (stats/csvexport.py): Stats › CSV."""
from __future__ import annotations

import re

from flask import Response, abort, g, request

from .. import docstore
from ..stats import csvexport as cx


def register(app, store, sr, view_profile, get_team) -> None:
    def ranks(pid: int) -> list[dict]:
        from ..stats import rank as rk
        return rk.series(rk.RankStore(sr.rank_path(pid)).load(), sr.games(pid).rows())[0]

    def match_rows(pid: int, queue: str, since, until) -> list[list]:
        rows = sr.games(pid).rows()
        if queue in ("competitive", "premier", "unrated"):
            rows = [r for r in rows if r.get("queue") == queue]
        by_id = {x["match_id"]: x for x in ranks(pid) if x.get("match_id")}
        return [cx.match_row(d, r, by_id) for d, r in cx.within(rows, lambda r: r.get("started_at"), since, until)]

    def rank_rows(pid: int, since, until) -> list[list]:
        blank = lambda v: "" if v is None else v      # noqa: E731
        return [[d.strftime("%Y-%m-%d"), d.strftime("%H:%M"), x.get("map") or "", x["name"], blank(x.get("rr")), blank(x.get("change")), x.get("match_id") or ""]
                for d, x in cx.within(ranks(pid), lambda x: x["date"], since, until)]

    def aim_rows(pid: int, since, until) -> list[list]:
        from ..stats.trainer import SCENARIOS
        runs = (docstore.read(sr.games(pid).path.parent / "trainer.json", {}) or {}).get("runs") or []
        out = []
        for d, x in cx.within([r for r in runs if isinstance(r, dict)], lambda r: r.get("t"), since, until):
            sc = SCENARIOS.get(x.get("s")) or {}
            out.append([d.strftime("%Y-%m-%d"), d.strftime("%H:%M"), sc.get("name") or x.get("s") or "", sc.get("group") or "", x.get("score", ""),
                        round(100 * x["acc"], 1) if isinstance(x.get("acc"), (int, float)) else "", x.get("ms", ""), x.get("sec", ""), x.get("sens", "")])
        return out

    @app.get("/profiles/<int:pid>/export.csv")
    def stats_csv(pid: int):
        """?what=matches|rank|aim&range=30|90|365|all|own&from=&to=&queue=&sep=semicolon&team=<tid> (everyone in the team, matches)."""
        p, _ = view_profile(pid)
        a = request.args
        what = a.get("what", "matches")
        if what not in cx.WHAT:
            abort(400)
        since, until = cx.bounds(a.get("range", "all"), a.get("from", ""), a.get("to", ""))
        name = f"{p.name}-{what}"
        tid = a.get("team", type=int)
        if what == "matches" and tid:
            t = get_team(tid)
            rows, header = [], ["player"] + cx.MATCH
            for m in t.member_list:
                q = store.profile(m["pid"])
                if q is not None:
                    rows += [[q.name, *r] for r in match_rows(q.id, a.get("queue", ""), since, until)]
            rows.sort(key=lambda r: (r[1], r[2]), reverse=True)
            name = f"{t.name}-{what}"
        elif what == "matches":
            header, rows = cx.MATCH, match_rows(pid, a.get("queue", ""), since, until)
        elif what == "rank":
            header, rows = cx.RANK, rank_rows(pid, since, until)
        else:
            header, rows = cx.AIM, aim_rows(pid, since, until)
        span = "all" if not since and not until else f"{since or 'start'}-to-{until or 'today'}"
        file = re.sub(r"[^A-Za-z0-9._-]+", "-", f"nexus-{name}-{span}").strip("-") + ".csv"
        return Response(cx.text(header, rows, a.get("sep") == "semicolon"), mimetype="text/csv; charset=utf-8",
                        headers={"Content-Disposition": f'attachment; filename="{file}"', "Cache-Control": "no-store"})

    def csv_form(pid: int) -> dict:
        """For the form on the stats page: what, ranges, and the teams this player is in."""
        return {"what": cx.WHAT, "ranges": cx.RANGES,
                "teams": [{"id": t.id, "name": t.name} for t in store.teams_for_user(g.user.id) if any(m["pid"] == pid for m in t.member_list)]}
    app.extensions["nexus"]["csv_form"] = csv_form
