"""5.143.0: one round of one of your matches on a page of its own: played back on the minimap, its kills, and what the
coach said about it. Every tip links to the rounds it rests on, also for matches without a report or a replay file."""
from __future__ import annotations

import json

from flask import abort, flash, g, jsonify, redirect, render_template, request, url_for

from .. import pipeline, replayfile


def coach_said(store, pid: int, match_id: str, number: int) -> dict | None:
    """What the newest report of this match says about one round: {summary, mistakes, better, url}."""
    for j in store.jobs_for_match(pid, match_id):
        if j.status != "done":
            continue
        jp = store.resolve(j.json_path)
        try:
            rep = json.loads(jp.read_text()) if jp else {}
        except (OSError, ValueError):
            continue
        r = next((x for x in rep.get("rounds") or [] if int(x.get("number", 0)) == number), None)
        fb = (r or {}).get("feedback") or {}
        if fb.get("summary") or (fb.get("player") or {}).get("mistakes"):
            pl = fb.get("player") or {}
            return {"summary": fb.get("summary") or "", "mistakes": (pl.get("mistakes") or [])[:3],
                    "better": pl.get("better_option") or "", "url": url_for("job_report", jid=j.id)}
    return None


def kills(m, rnd, me: str, table=None) -> list[dict]:
    """The round's kills in order: [{t, killer, killer_agent, victim, victim_agent, weapon, ours, you, alive}]."""
    team = m.team_of(me)
    left = {t: len(m.players_on(t)) for t in m.teams}
    out = []
    for k in sorted(rnd.kills, key=lambda k: k.t_round_ms):
        if k.victim_team in left:
            left[k.victim_team] -= 1
        a, b = m.players.get(k.killer), m.players.get(k.victim)
        out.append({"t": k.t_round_ms // 1000, "ms": k.t_round_ms, "killer": a.name if a else "", "killer_agent": a.agent if a else "",
                    "victim": b.name if b else "?", "victim_agent": b.agent if b else "", "weapon": k.weapon or "",
                    "ours": k.victim_team != team, "you": "kill" if k.killer == me and k.victim != me else ("death" if k.victim == me else ""),
                    "alive": f"{left.get(team, 0)}v{sum(v for t, v in left.items() if t != team)}"})
    return out


def register(app, store, sr, view_profile) -> None:
    cache = store.data_dir / "cache"

    def find(pid: int, match_id: str, number: int):
        """-> (profile, can edit, match, round, me): only matches this player played."""
        p, can_edit = view_profile(pid)
        if not pipeline.valid_match_id(match_id):
            abort(404)
        try:
            m = pipeline.load_match_from_file(cache / "matches" / f"{match_id}.json")
        except Exception:                                # noqa: BLE001 (not cached, or broken)
            abort(404)
        me = m.players.get((sr.games(pid).load() or {}).get("puuid") or "") or m.find_player(p.name, p.tag)
        rnd = next((r for r in m.rounds if r.number == number), None)
        if me is None or rnd is None:
            abort(404)
        return p, can_edit, m, rnd, me

    @app.get("/profiles/<int:pid>/round/<match_id>/<int:number>")
    def round_page(pid: int, match_id: str, number: int):
        p, can_edit, m, rnd, me = find(pid, match_id, number)
        won = lambda r: r.winning_team == me.team     # noqa: E731
        before = [r for r in m.rounds if r.number < number]
        job = next((j for j in store.jobs_for_match(pid, match_id) if j.status == "done"), None) if can_edit else None
        ks = kills(m, rnd, me.puuid)
        t = request.args.get("t", type=float)
        if t is None:                                    # start a little before your death, else before the first kill
            at = next((k["t"] for k in ks if k["you"] == "death"), ks[0]["t"] if ks else 0)
            t = max(0, at - 8)
        from ..assist import roundtalk as rt                     # 5.146.0: the coach asks first
        talk = sr.talks(pid).get(match_id, number) if can_edit else None
        key = f"talk:{pid}:{match_id}:{number}"
        return render_template("round.html", talk=talk, talk_key=key, talk_status=sr.status(key) if can_edit else None,
                               can_edit=can_edit, asked=rt.question(m, rnd, me.puuid, sr.callouts(m)), max_answer=rt.MAX_ANSWER, p=p, active_pid=pid, m=m, me=me, n=number, rounds=len(m.rounds), kills=ks,
                               won=won(rnd), side=rnd.side_of(me.team), result=rnd.result or "", start_t=t,
                               score=(sum(map(won, before)), len(before) - sum(map(won, before))),
                               plant=rnd.plant, coach=coach_said(store, pid, match_id, number) if can_edit else None,
                               coach_url=url_for("coach", pid=pid, match_id=match_id) if p.owner_id == g.user.id else "",
                               report=url_for("job_report", jid=job.id) + f"#r{number}" if job else "",
                               replay=url_for("replay_view", pid=pid, match_id=match_id, round=rnd.index)
                               if can_edit and g.user and replayfile.has_replay(store.data_dir / "replays", match_id.lower()) else "")

    @app.post("/profiles/<int:pid>/round/<match_id>/<int:number>")
    def round_talk(pid: int, match_id: str, number: int):
        """5.146.0: your answer to the coach's question; its opinion is written in the background."""
        from ..assist import roundtalk as rt
        from .models import picked
        _p, can_edit, m, _r, me = find(pid, match_id, number)
        if not can_edit:
            abort(403)
        said = " ".join(str(request.form.get("said") or "").split())[:rt.MAX_ANSWER]
        if said:
            sr.submit_talk(pid, m, number, me.puuid, said, picked(store))
        else:
            flash("Write a sentence about your plan first.", "error")
        return redirect(url_for("round_page", pid=pid, match_id=match_id, number=number) + "#talk")

    @app.get("/api/profiles/<int:pid>/round/<match_id>/<int:number>")
    def round_playback(pid: int, match_id: str, number: int):
        p, _e, _m, _r, me = find(pid, match_id, number)
        fn = app.extensions["nexus"].get("playback")
        try:
            data = fn(match_id, focus=me.puuid, only={number}, riot_id=(p.name, p.tag)) if fn else {"rounds": {}}
        except Exception:                                # noqa: BLE001 (the page works without the playback)
            app.logger.exception("round playback")
            data = {"rounds": {}}
        if not data.get("map") or str(number) not in {str(k) for k in data["rounds"]}:
            return jsonify(error="no playback for this round"), 404
        return jsonify(replay=data, round=str(number))
