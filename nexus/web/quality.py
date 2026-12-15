"""5.11: Coach › Quality: label what really cost rounds in your matches, and score the coach against it.

- On a finished report's job page: *Label this match*: one line per thing that cost rounds
  ("7, 12: untraded: our entry died alone on B"). Kept per match and player.
- /quality lists the labelled matches and the last results, and runs the check with the findings alone (seconds).
- `nexus eval` runs it with the model too (one coaching call per match): `nexus eval --data data [--model NAME]`.
- 5.31: *Compare models* (admins): pick up to 3 models (Ollama's and, with the key, Claude's); the server coaches every
  labelled match with each, one after the other in the background, and keeps each model's latest result: how many
  labelled issues it found, how much it made up, seconds per match, next to your 👍 share for that model (5.27).
  *Make default* sets a local model as the coaching model. `nexus eval --model A,B` does the same from the shell.
The scoring itself is in coach/quality.py."""
from __future__ import annotations

import json
import threading
import time
from pathlib import Path

from flask import abort, flash, g, jsonify, redirect, render_template, request, url_for

from ..analysis.findings import KINDS as _KINDS
from ..coach import quality as q

KIND_NAMES = {**_KINDS, "other": "Something else"}


COMPARE_MAX = 3                     # 5.31: models per comparison
RUNS_MAX = 6                        # 5.34: runs per comparison (models × variants)
VARIANTS = {"think": (("think=off", "reasoning off"), ("think=on", "reasoning on")),
            "playbook": (("", ""), ("pb=0", "no playbook"))}


def variant_label(var: str) -> str:
    """5.34: "think=on,pb=0" -> "reasoning on · no playbook"."""
    names = {v: label for opts in VARIANTS.values() for v, label in opts if v}
    return " · ".join(names[x] for x in var.split(",") if x in names)


def runs_of(choices: list[str], variants: list[str]) -> list[str]:
    """5.34: every picked model with every picked variant ("ollama:x|think=on,pb=0"); Claude has no reasoning switch."""
    out = []
    for ch in choices:
        combos = [[]]
        for v in variants:
            opts = [o for o, _ in VARIANTS.get(v, ())]
            if v == "think" and ch.startswith("claude:"):
                continue
            combos = [c + ([o] if o else []) for c in combos for o in opts] if opts else combos
        out += [ch + ("|" + ",".join(c) if c else "") for c in combos]
    return out
COMPARE_KEY = "quality_models"      # their latest results: {model name: {...}}


def evaluate(store, use_llm: bool = False, model: str = "", log=print, stop=None, engine: str = "findings") -> dict:
    """Run the findings (and with use_llm the coaching) on every labelled match -> {rows, total, at, model, secs}.
    model: an Ollama model's name, or the model picker's "ollama:<name>" / "claude:<name>" (5.31); "" the default;
    5.34: "|think=on|off" sets the reasoning, "|pb=0" leaves the playbook out (else the coach gets it, 5.33).
    stop (5.31): checked before each match; True ends the run there.
    engine: "findings" (findings first) or "rounds" (round by round, the older engine). With the model both are also
    scored on the same yardstick (coach/quality.py same_yardstick) so they can be compared: rows[i]["same"],
    total["same"]."""
    from .. import pipeline
    from ..coach.engine import analyse, findings_of
    rows = []
    llm_used = ""
    model, _, var = (model or "").partition("|")
    opts = dict(x.split("=", 1) for x in var.split(",") if "=" in x)
    for s in store.quality_labels():
        if stop is not None and stop():
            log("· stopped")
            break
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
            from ..coach.engine import playbook_rules
            found = findings_of(an, p.mode, playbook_rules(
                Path(cfg.coach.playbook) if cfg.coach.playbook else None,
                Path(cfg.coach.team_playbook) if cfg.coach.team_playbook else None))
            coaching = None
            secs = None
            if use_llm:
                from ..coach.engine import playbook_for
                from ..coach.findings_coach import coach
                from ..coach.llm import make_llm
                if opts.get("think") in ("on", "off"):
                    cfg.ollama.think = opts["think"]
                if model.startswith(("ollama:", "claude:")):
                    llm = make_llm(cfg, choice=model)
                else:
                    if model:
                        cfg.ollama.model = model
                    llm = make_llm(cfg)
                llm.check()
                llm_used = llm.model
                me = match.players[puuid]
                team = match.team_of(puuid)
                score = f"{match.team_rounds_won.get(team, 0)}-{match.team_rounds_won.get(match.other_team(team), 0)}"
                t0 = time.time()
                if engine == "rounds":                  # the older engine, as a coaching job runs it
                    from ..coach.engine import run_coach
                    pb = opts.get("pb") != "0"
                    rep = run_coach(an, llm, mode=p.mode, language=cfg.coach.language,
                                    playbook_path=cfg.path(cfg.coach.playbook) if pb and cfg.coach.playbook else None,
                                    team_playbook_path=cfg.path(cfg.coach.team_playbook) if pb and cfg.coach.team_playbook else None,
                                    parallel=cfg.ollama.parallel, engine="rounds")
                    claims = q.claims_of_rounds({"rounds": rep.rounds, "match_review": rep.match_review})
                    if rep.coaching:            # "Complete" starts with the checked issues too: score the whole report
                        coaching = rep.coaching
                        claims += q.claims_of_findings(rep.coaching, found)
                else:
                    coaching = coach(llm, found, f"{me.riot_id} ({me.agent})", cfg.coach.language, score,
                                     "" if opts.get("pb") == "0" else playbook_for(cfg, match.map_name))
                    claims = q.claims_of_findings(coaching, found)
                secs = round(time.time() - t0, 1)
            sc = q.score(s["labels"], found, coaching)
            if use_llm:
                sc["same"] = q.same_yardstick(s["labels"], found, claims)
            sc.update(match_id=s["match_id"], map=match.map_name, player=match.players[puuid].riot_id,
                      findings=len(found), error=(coaching or {}).get("error", ""), secs=secs)
            rows.append(sc)
            log(f"· {match.map_name} {s['match_id'][:8]}: {sc['found_by_findings']}/{sc['labels']} by the findings"
                + (f", {sc['found_by_coaching']}/{sc['labels']} by the coaching, {sc['made_up']} made up" if use_llm else ""))
        except Exception as e:                               # noqa: BLE001 (one broken match doesn't stop the check)
            log(f"! {s['match_id'][:8]}: {e}")
    timed = [r["secs"] for r in rows if r.get("secs") is not None]
    total = q.total(rows)
    if use_llm:
        total["same"] = q.same_total([r["same"] for r in rows if "same" in r])
    res = {"rows": rows, "total": total, "at": time.strftime("%Y-%m-%d %H:%M"), "model": llm_used,
           "with_model": use_llm, "secs": round(sum(timed) / len(timed), 1) if timed else None,
           "variant": variant_label(var), "engine": engine}
    store.set("quality_last" + ("_llm" if use_llm else "") + ("_rounds" if engine == "rounds" else ""), json.dumps(res))
    return res


# ---------------------------------------------------------------------------- 5.31: comparing models
def compared(store) -> dict:
    """{model name: {"choice", "total", "secs", "at", "rows": [per match]}}: each model's latest comparison."""
    try:
        d = json.loads(store.get(COMPARE_KEY) or "{}")
        return d if isinstance(d, dict) else {}
    except ValueError:
        return {}


def compare(store, choices: list[str], log=print, stop=None) -> dict:
    """Coach every labelled match with each model (one after the other), keeping each one's result -> compared()."""
    for ch in choices[:RUNS_MAX]:
        if stop is not None and stop():
            break
        base, _, var = ch.partition("|")
        log(f"· {base.split(':', 1)[-1] or 'the default model'}" + (f" ({variant_label(var)})" if var else "") + ":")
        try:
            res = evaluate(store, use_llm=True, model=ch, log=log, stop=stop)
        except Exception as e:                               # noqa: BLE001 (a model that won't load: the next one)
            log(f"! {ch}: {e}")
            continue
        if not res["rows"] or not res["model"]:
            log(f"! {ch or 'the default model'}: no match could be coached")
            continue
        keep = ("match_id", "map", "labels", "found_by_coaching", "claims", "made_up", "secs", "error")
        out = compared(store)
        name = res["model"] + (f" · {res['variant']}" if res.get("variant") else "")
        out[name] = {"choice": ch, "base": res["model"], "variant": res.get("variant", ""), "total": res["total"],
                     "secs": res["secs"], "at": res["at"], "rows": [{k: r.get(k) for k in keep} for r in res["rows"]]}
        store.set(COMPARE_KEY, json.dumps(out))
        t = res["total"]
        log(f"✓ {name}: {t['found_by_coaching']}/{t['labels']} found, {t['made_up']} of {t['claims']} made up"
            + (f", {res['secs']} s a match" if res["secs"] is not None else ""))
    return compared(store)


def table(results: dict, ratings: dict | None = None) -> list[dict]:
    """The comparison as rows, best first (most found, then least made up, then fastest), with your 👍 share."""
    liked = {x["name"]: x for x in (ratings or {}).get("model") or []}
    rows = []
    for name, r in results.items():
        t = r.get("total") or {}
        base = r.get("base") or name
        rows.append({"name": name, "base": base, "variant": r.get("variant", ""), "choice": r.get("choice", ""),
                     "found": t.get("coaching_pct"),
                     "found_n": t.get("found_by_coaching", 0), "labels": t.get("labels", 0),
                     "found_kind": t.get("coaching_kind_pct"), "issues": t.get("issues_per_report"),
                     "made_up": t.get("made_up_pct"), "made_up_n": t.get("made_up", 0), "claims": t.get("claims", 0),
                     "matches": t.get("matches", 0), "secs": r.get("secs"), "at": r.get("at", ""),
                     "liked": liked.get(base, {}).get("pct"), "liked_n": liked.get(base, {}).get("n", 0),
                     "local": not str(r.get("choice", "")).startswith("claude:")})
    rows.sort(key=lambda x: (-(x["found"] or 0), x["made_up"] if x["made_up"] is not None else 101,
                             x["secs"] if x["secs"] is not None else 1e9))
    for k, better in (("found", max), ("made_up", min), ("secs", min)):
        vals = [x[k] for x in rows if x[k] is not None]
        for x in rows:
            x[f"best_{k}"] = len(rows) > 1 and x[k] is not None and x[k] == better(vals)
    return rows


def per_match(results: dict) -> tuple[list[str], list[dict]]:
    """(model names, [{match_id, map, labels, by: {model: "found/labels · made up"}}]) to see where models differ."""
    names = list(results)
    by: dict[str, dict] = {}
    for name, r in results.items():
        for row in r.get("rows") or []:
            m = by.setdefault(row["match_id"], {"match_id": row["match_id"], "map": row.get("map", ""),
                                                "labels": row.get("labels", 0), "by": {}})
            m["by"][name] = row
    return names, list(by.values())


class Comparison:
    """One comparison at a time, in its own thread (a few minutes per model: the stats jobs keep running)."""

    def __init__(self, store):
        self.store = store
        self.lock = threading.Lock()
        self.state = {"status": "none", "log": [], "models": [], "t": 0.0}
        self.stopping = False

    def running(self) -> bool:
        return self.state["status"] == "running"

    def status(self) -> dict:
        with self.lock:
            return dict(self.state, log=list(self.state["log"]))

    def _log(self, m: str) -> None:
        with self.lock:
            self.state["log"] = (self.state["log"] + [m])[-60:]

    def start(self, choices: list[str], uid: int | None = None) -> bool:
        with self.lock:
            if self.state["status"] == "running":
                return False
            self.state = {"status": "running", "log": [], "models": choices[:RUNS_MAX], "t": time.time()}
            self.stopping = False

        def run():
            try:
                compare(self.store, choices, log=self._log, stop=lambda: self.stopping)
                with self.lock:
                    self.state["status"] = "stopped" if self.stopping else "done"
                if uid is not None and not self.stopping:          # 5.37: tell whoever started it
                    try:
                        from . import push
                        push.send(self.store, uid, "Model comparison done", "Open Coach › Quality to see the results.",
                                  url="/quality#compare", tag="compare", kind="report")
                    except Exception:                              # noqa: BLE001
                        pass
            except Exception as e:                           # noqa: BLE001
                self._log(f"! {e}")
                with self.lock:
                    self.state["status"] = "error"
        threading.Thread(target=run, name="nexus-compare", daemon=True).start()
        return True

    def stop(self) -> None:
        self.stopping = True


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


def _report_json(j) -> dict | None:
    if j.status != "done" or not j.json_path:
        return None
    try:
        return json.loads(open(j.json_path, encoding="utf-8").read())
    except (OSError, ValueError):
        return None


def quick_boot(store, j) -> dict:
    """For the report page: where the one-click labels go and which rounds already have one (a label on exactly
    that round): {"labels_url", "labels": {round: kind}, "label_kinds": [[kind, name]]}."""
    rep = _report_json(j)
    if rep is None:
        return {}
    p = store.profile(j.profile_id)
    puuid = _puuid(store, p, j.match_id, (rep.get("meta") or {}).get("player") or "")
    cur = store.quality_labels(j.match_id, puuid)
    marked = {lab["rounds"][0]: lab["kind"] for lab in (cur[0]["labels"] if cur else []) if len(lab["rounds"]) == 1}
    return {"labels_url": url_for("job_label_round", jid=j.id), "labels": marked,
            "label_kinds": [[k, KIND_NAMES.get(k, k)] for k in q.LABEL_KINDS]}


def register(app, store, get_job) -> None:
    def last(key: str) -> dict | None:
        try:
            return json.loads(store.get(key) or "null")
        except ValueError:
            return None

    @app.post("/jobs/<jid>/labels/round")
    def job_label_round(jid: str):
        """One click in the report: {"round": 7, "kind": "untraded"} marks what cost round 7, "kind": "" unmarks it.
        It's a label like the ones on the label page (one round), so `nexus eval` counts it."""
        j = get_job(jid)
        rep = _report_json(j)
        if rep is None:
            abort(404)
        d = request.get_json(silent=True) or {}
        try:
            rnd = int(d.get("round"))
        except (TypeError, ValueError):
            abort(400)
        kind = str(d.get("kind") or "")
        numbers = {int(r.get("number") or 0) for r in rep.get("rounds") or []}
        if rnd not in numbers or (kind and kind not in q.LABEL_KINDS):
            abort(400)
        meta = rep.get("meta") or {}
        puuid = _puuid(store, store.profile(j.profile_id), j.match_id, meta.get("player") or "")
        cur = store.quality_labels(j.match_id, puuid)
        labels = [lab for lab in (cur[0]["labels"] if cur else []) if lab["rounds"] != [rnd]]
        if kind:
            labels.append({"rounds": [rnd], "kind": kind, "text": KIND_NAMES.get(kind, kind)})
        labels.sort(key=lambda lab: (lab["rounds"], lab["kind"]))
        store.set_quality_labels(j.match_id, puuid, j.profile_id, g.user.id, labels)
        return jsonify(ok=True, labels=len(labels))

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

    cmp_run = Comparison(store)
    app.extensions["nexus"]["compare"] = cmp_run          # for tests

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
        from .models import choices
        ratings = coachratings.summary(coachratings.votes_of(store, g.user.id))
        results = compared(store)
        names, matches = per_match(results)
        return render_template("quality.html", sets=mine, last=last("quality_last"), last_llm=last("quality_last_llm"),
                               kinds=q.LABEL_KINDS, ratings=ratings, cmp=table(results, ratings), cmp_names=names,
                               cmp_matches=matches, cmp_state=cmp_run.status(), cmp_max=COMPARE_MAX,
                               cmp_choices=choices(store, g.user) if g.user.is_admin else [],
                               default_model=store.get("ollama_model"), labelled=len(sets), runs_max=RUNS_MAX,
                               cmp_runs=[(c.partition("|")[0].split(":", 1)[-1] or store.get("ollama_model"))
                                         + (f" ({variant_label(c.partition('|')[2])})" if "|" in c else "")
                                         for c in cmp_run.status()["models"]])

    @app.post("/quality/compare")
    def quality_compare():
        """5.31: start or stop a comparison, forget the results, or make a compared local model the default."""
        if not g.user.is_admin:
            abort(403)
        from .models import choices, local_models
        what = request.form.get("what", "start")
        if what == "stop":
            cmp_run.stop()
            flash("Stopping after the match it's on.", "ok")
        elif what == "clear":
            store.set(COMPARE_KEY, "{}")
            flash("Comparison results removed.", "ok")
        elif what == "default":
            name = request.form.get("model", "")
            r = compared(store).get(name)
            base = (r or {}).get("base") or name
            if r is None or base not in local_models(store.get("ollama_url")):
                flash("Only a compared model that's installed in Ollama can be the default.", "error")
            else:
                store.set("ollama_model", base)
                think = dict(x.split("=", 1) for x in str(r.get("choice", "")).partition("|")[2].split(",") if "=" in x)
                if think.get("think") in ("on", "off"):          # 5.34: with the reasoning it was compared with
                    store.set("ollama_think", think["think"])
                flash(f"{name} is now the coaching model (Settings › Ollama › Model).", "ok")
        else:
            allowed = {c["value"] for c in choices(store, g.user)}
            picked = [c for c in request.form.getlist("model") if c in allowed]
            runs = runs_of(picked, [v for v in request.form.getlist("variant") if v in VARIANTS])
            if not store.quality_labels():
                flash("Label some matches first: open a finished report's job page and click Label this match.", "error")
            elif not picked:
                flash("Pick one to three models to compare.", "error")
            elif len(picked) > COMPARE_MAX:
                flash(f"At most {COMPARE_MAX} models at once.", "error")
            elif len(runs) > RUNS_MAX:
                flash(f"At most {RUNS_MAX} runs at once: fewer models, or one switch less.", "error")
            elif not cmp_run.start(runs, g.user.id):
                flash("A comparison is already running.", "error")
            else:
                flash("Comparison started: each model coaches every labelled match, one after the other.", "ok")
        return redirect(url_for("quality") + "#compare")

    @app.get("/quality/compare/status")
    def quality_compare_status():
        if not g.user.is_admin:
            abort(403)
        return jsonify(cmp_run.status())
