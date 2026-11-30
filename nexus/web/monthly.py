"""4.95: Practice › Monthly report and the practice streak (stats/monthly.py). The streak counts every day you
practised (aim trainer, drills on the maps, sound, callouts, or ticked under Training) and shows on Today and the home
page; the report puts one month next to the one before."""
from __future__ import annotations

import json

from flask import render_template, request

from ..stats import drills as dr
from ..stats import monthly as mo
from ..stats import trainer as tr
from .aim import _read


def register(app, store, sr, view_profile) -> None:
    def files(pid: int) -> dict:
        base = sr.games(pid).path.parent
        try:
            ticked = json.loads((store.profile_dir(pid) / "stats" / "training.json").read_text()).get("done", [])
        except (OSError, ValueError):
            ticked = []
        return {"trainer": _read(base / "trainer.json", {}).get("runs", []), "drills": dr.read_runs(base),
                "sound": _read(base / "sound.json", {}).get("runs", []),
                "callouts": _read(base / "callouts.json", {}).get("runs", []), "ticked": ticked}

    def days_of(pid: int, f: dict | None = None) -> dict:
        f = f or files(pid)
        return mo.practice_days(f["trainer"], f["drills"], f["sound"], f["callouts"], f["ticked"])

    def streak_of(pid: int) -> dict:
        return mo.streak(days_of(pid))
    app.extensions["nexus"]["practice_streak"] = streak_of
    app.extensions["nexus"]["practice_days"] = days_of         # 4.99: badges, the team's letter

    @app.get("/profiles/<int:pid>/month")
    def month_report(pid: int):
        p, _e = view_profile(pid)
        f = files(pid)
        days = days_of(pid, f)
        m = mo.month_of(request.args.get("m"))
        rep = mo.report(m, sr.games(pid).rows(), f["trainer"], f["drills"], days,
                        names={k: v["name"] for k, v in tr.SCENARIOS.items()}, drill_names=dr.MODE_NAMES, higher=dr.HIGHER)
        return render_template("month_report.html", p=p, active_pid=pid, r=rep, streak=mo.streak(days))
