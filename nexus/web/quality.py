"""5.11: Coach › Quality: label what really cost rounds in your matches, and score the coach against it.

- On a finished report's job page: *Label this match*: one line per thing that cost rounds
  ("7, 12: untraded: our entry died alone on B"). Kept per match and player.
- /quality lists the labelled matches and the last results, and runs the check with the findings alone (seconds).
- `nexus eval` runs it with the model too (one coaching call per match): `nexus eval --data data [--model NAME]`.
The scoring itself is in coach/quality.py."""
from __future__ import annotations

import json
import time

from flask import abort, flash, g, redirect, render_template, request, url_for

from ..coach import quality as q


def evaluate(store, use_llm: bool = False, model: str = "", log=print) -> dict:
    """Run the findings (and with use_llm the coaching) on every labelled match -> {rows, total, at, model}."""
    from .. import pipeline
    from ..coach.engine import analyse, findings_of
    rows = []
    llm_used = ""
    for s in store.quality_labels():
        p = store.profile(s["profile_id"]) if s.get("profile_id") else None
        if p is None:
            log(f"· {s['match_id'][:8]}: skipped (its profile is gone)")
            continue
        cfg = store.build_config(p)
        try:
            match = pipeline.load_match(cfg, s["match_id"])
            puuid = s["puuid"] if s["puuid"] in match.players else pipeline.focus_player(cfg, match)
            map_info = pipeline.get_map_info(cfg, match)
            an = analyse(match, puuid, map_info)
            if cfg.replay.source == "replay":
                rep = pipeline.replay_positions(cfg, match, puuid, map_info)
                if rep is not None:
                    an.minimap, an.self_paths, an.vod_others = rep["minimap"], rep["self_paths"], rep["others"]
                    an.positions = "replay"
            found = findings_of(an, p.mode)
            coaching = None
            if use_llm:
                from ..coach.findings_coach import coach
                from ..coach.llm import make_llm
                if model:
                    cfg.ollama.model = model
                llm = make_llm(cfg)
                llm.check()
                llm_used = llm.model
                me = match.players[puuid]
                team = match.team_of(puuid)
                score = f"{match.team_rounds_won.get(team, 0)}-{match.team_rounds_won.get(match.other_team(team), 0)}"
                coaching = coach(llm, found, f"{me.riot_id} ({me.agent})", cfg.coach.language, score)
            sc = q.score(s["labels"], found, coaching)
            sc.update(match_id=s["match_id"], map=match.map_name, player=match.players[puuid].riot_id,
                      findings=len(found), error=(coaching or {}).get("error", ""))
            rows.append(sc)
            log(f"· {match.map_name} {s['match_id'][:8]}: {sc['found_by_findings']}/{sc['labels']} by the findings"
                + (f", {sc['found_by_coaching']}/{sc['labels']} by the coaching, {sc['made_up']} made up" if use_llm else ""))
        except Exception as e:                               # noqa: BLE001 (one broken match doesn't stop the check)
            log(f"! {s['match_id'][:8]}: {e}")
    res = {"rows": rows, "total": q.total(rows), "at": time.strftime("%Y-%m-%d %H:%M"), "model": llm_used,
           "with_model": use_llm}
    store.set("quality_last" + ("_llm" if use_llm else ""), json.dumps(res))
    return res


def _puuid(store, profile, match_id: str, riot_id: str) -> str:
    """The reported player's id in the match (labels are per match and player); the Riot ID if the match is gone."""
    from .. import pipeline
    try:
        m = pipeline.load_match(store.build_config(profile), match_id)
        name, _, tag = riot_id.partition("#")
        pl = m.find_player(name, tag or None)
        return pl.puuid if pl else riot_id
    except Exception:                                        # noqa: BLE001
        return riot_id


def register(app, store, get_job) -> None:
    def last(key: str) -> dict | None:
        try:
            return json.loads(store.get(key) or "null")
        except ValueError:
            return None

    @app.route("/jobs/<jid>/labels", methods=["GET", "POST"])
    def job_labels(jid: str):
        j = get_job(jid)
        if j.status != "done" or not j.json_path:
            abort(404)
        try:
            rep = json.loads(open(j.json_path, encoding="utf-8").read())
        except OSError:
            abort(404)
        meta = rep.get("meta") or {}
        p = store.profile(j.profile_id)
        puuid = _puuid(store, p, j.match_id, meta.get("player") or "")
        if request.method == "POST":
            labels, bad = q.parse_labels(request.form.get("labels", ""))
            if bad:
                flash("Couldn't read: " + " · ".join(bad[:3]) + ". Write rounds, then a colon: \"7, 12: …\"", "error")
            store.set_quality_labels(j.match_id, puuid, j.profile_id, g.user.id, labels)
            flash(f"{len(labels)} thing{'' if len(labels) == 1 else 's'} saved for the quality check." if labels
                  else "Labels removed.", "ok")
            return redirect(url_for("job_labels", jid=jid))
        cur = store.quality_labels(j.match_id, puuid)
        rounds = [{"n": r["number"], "won": (r.get("team_facts") or {}).get("won"),
                   "side": (r.get("team_facts") or {}).get("side"),
                   "findings": [f for f in rep.get("findings") or [] if int(f.get("round") or 0) == r["number"]]}
                  for r in rep.get("rounds") or []]
        return render_template("quality_labels.html", j=j, p=p, meta=meta, rounds=rounds, kinds=q.LABEL_KINDS,
                               text=q.labels_text(cur[0]["labels"]) if cur else "", active_pid=j.profile_id)

    @app.route("/quality", methods=["GET", "POST"])
    def quality():
        if request.method == "POST":
            if not g.user.is_admin:
                abort(403)
            res = evaluate(store, use_llm=False, log=lambda *_: None)
            t = res["total"]
            flash(f"Checked {t['matches']} matches: the findings cover {t['found_by_findings']} of {t['labels']} "
                  "labelled issues.", "ok")
            return redirect(url_for("quality"))
        sets = store.quality_labels()
        mine = sets if g.user.is_admin else [s for s in sets if s.get("user_id") == g.user.id]
        from . import coachratings                      # 5.27: your 👍 / 👎 on the reports, and where the coach is weak
        ratings = coachratings.summary(coachratings.votes_of(store, g.user.id))
        return render_template("quality.html", sets=mine, last=last("quality_last"), last_llm=last("quality_last_llm"),
                               kinds=q.LABEL_KINDS, ratings=ratings)
