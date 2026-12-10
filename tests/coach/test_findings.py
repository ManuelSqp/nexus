"""5.11: the shared timeline, findings code finds, "Findings first" (Quick) coaching (every claim checked), the same
issues on top of round-by-round (Complete) reports, and the quality
check (labels, scoring, Coach › Quality, nexus eval)."""
import json

import pytest
from helpers import MATCH_ID, _run_with_model, setup_admin

from nexus import timeline
from nexus.analysis import findings as fnd
from nexus.coach import findings_coach as fc
from nexus.coach import quality as q
from nexus.pipeline import load_match_from_file


@pytest.fixture()
def match(synthetic):
    return load_match_from_file(synthetic["match"])


def test_timeline(match):
    tl = timeline.from_match(match)
    assert len(tl.rounds) == len(match.rounds) and tl.sources == ["henrik"]
    r = tl.rounds[0]
    k = match.rounds[0].kills[0]
    d = r.deaths()[0]
    assert d.target == k.victim and d.t == k.t_round_ms / 1000 and d.source == "henrik"
    assert r.at(k.victim, d.t).source == "kills" and r.at(k.victim, d.t + 60) is None
    assert set(r.buys) == set(match.teams) and r.buys[match.teams[0]] == "pistol"
    timeline.add_tracks(tl, "replay", {0: {k.victim: [(d.t - 0.2, 1.0, 2.0)]}, 99: {"x": [(1, 2, 3)]}})
    assert tl.sources == ["henrik", "replay"]
    s = r.at(k.victim, d.t - 0.2)
    assert s.source == "replay" and s.quality == 1.0
    assert json.dumps(tl.to_dict())                     # serialisable


def test_findings(match):
    tl = timeline.from_match(match)
    team = match.teams[0]
    fs = fnd.find(tl, team)
    assert fs and [f.id for f in fs] == [f"F{i}" for i in range(1, len(fs) + 1)]
    assert all(f.kind in fnd.KINDS and f.team == team for f in fs)
    deaths = [f for f in fs if f.players]
    assert deaths and all(tl.team_of[f.players[0]] == team for f in deaths)
    # one finding per death: never the same moment twice
    assert len({(f.round, f.t, tuple(f.players)) for f in deaths}) == len(deaths)
    untraded = next(f for f in fs if "untraded" in f.tags)
    assert "untraded" in untraded.text and untraded.line().startswith(f"{untraded.id} R{untraded.round} ")
    assert untraded.lost == (tl.rounds[untraded.round - 1].winner != team)
    me = deaths[0].players[0]
    mine = fnd.find(tl, team, focus=me)
    assert all(not f.players or me in f.players for f in mine)
    d = fnd.as_dicts(fs)
    assert d[0]["line"] == fs[0].line() and fnd.by_round(d)[fs[0].round][0]["id"] == "F1"


def test_verify_drops_what_has_no_finding():
    fs = [{"id": "F1", "round": 3}, {"id": "F2", "round": 3}, {"id": "F3", "round": 7}, {"id": "F4", "round": 9}]
    ans = {"headline": "Trades lost it", "issues": [
        {"title": "Untraded entries", "findings": ["F1", "F3", "f4", "F4", "F99"], "what_happened": "x", "do_instead": "y",
         "practice": "z", "confidence": "solid"},
        {"title": "Utility was bad", "findings": [], "what_happened": "made up", "do_instead": "", "practice": "",
         "confidence": "solid"},
        {"title": "Two in one round", "findings": ["F1, F2"], "what_happened": "x", "do_instead": "", "practice": "",
         "confidence": "solid"},
        "garbage"]}
    v = fc.verify(ans, fs)
    assert v["headline"] == "Trades lost it" and v["kept"] == 2 and v["dropped"] == ["Utility was bad"]
    a, b = v["issues"]
    assert a["findings"] == ["F1", "F3", "F4"] and a["rounds"] == [3, 7, 9] and a["confidence"] == "solid"
    assert b["findings"] == ["F1", "F2"] and b["rounds"] == [3] and b["confidence"] == "early sign"   # one round only
    assert fc.verify({}, fs) == {"headline": "", "issues": [], "dropped": [], "kept": 0}
    assert "F1" in fc.user_text([{"line": "F1 R3 0:20: x (round lost)"}], "5-13") and "none" in fc.user_text([], "0-0")


def test_findings_first_run(app, monkeypatch):  # noqa: F811 (fixture)
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    store.set("coach_engine", "findings")

    def answer(n):
        return {"headline": "Lost the trades", "issues": [
            {"title": "Untraded deaths", "findings": ["F1", "F2"], "what_happened": "in rounds 1 and 2",
             "do_instead": "play in pairs", "practice": "trade drills", "confidence": "solid"},
            {"title": "Comms", "findings": [], "what_happened": "nobody talked", "do_instead": "", "practice": "",
             "confidence": "solid"}]}
    j, calls = _run_with_model(app, c, monkeypatch, answer)
    assert j.status == "done", j.error
    rep = json.loads(open(j.json_path).read())
    assert rep["meta"]["engine"] == "findings" and rep["findings"] and rep["coaching"]["kept"] == 1
    assert rep["coaching"]["dropped"] == ["Comms"] and rep["match_review"] == {}
    assert all(not r["feedback"] for r in rep["rounds"])
    # one call for the match, one repair call for "Comms" (5.95; it still cites nothing, so it stays dropped),
    # and the team review, which is on in this helper, makes one per player
    assert len(calls) == 2 + len(rep["team_review"]["players"]) and rep["coaching"]["repaired"] == 0
    html = open(j.html_path).read()
    assert "What cost rounds" in html and "Untraded deaths" in html and "1 claim dropped" in html
    assert "What the data shows" in html                        # in the round cards
    assert "Findings: " in "\n".join(store.job(j.id).log.splitlines()) and "1 dropped" in store.job(j.id).log


def _kind(schema) -> str:
    """Which call this is, by its JSON schema: the findings coach, the match review, or a round (and the rest)."""
    props = (schema or {}).get("properties", {})
    return "issues" if "issues" in props else "review" if "practice_plan" in props else "round"


ROUND = {"summary": "s", "key_moment": {"time": "0:30", "what": "w"}, "importance": 1,
         "player": {"went_well": [], "mistakes": ["died alone"], "better_option": "b"},
         "team": {"went_well": [], "mistakes": ["no trade"], "better_option": "b"}}
REVIEW = {"headline": "Trade your entries", "strengths": ["post-plants in rounds 4 and 9"],
          "practice_plan": [{"drill": "Play the trade drill in pairs", "where": "Custom game", "minutes": 15,
                             "fixes": "untraded deaths"},
                            {"drill": "Review the first deaths of every round", "where": "VOD review", "minutes": 10,
                             "fixes": "first contact"}],
          "team_issues": [], "igl_notes": ["call the rotate earlier"], "player_issues": []}
ISSUES = {"headline": "Lost the trades", "issues": [
    {"title": "Untraded deaths", "findings": ["F1"], "what_happened": "in round 1", "do_instead": "play in pairs",
     "practice": "trade drills", "confidence": "solid"}]}


def test_complete_run_has_what_cost_rounds(app, monkeypatch):  # noqa: F811 (fixture)
    """"Complete" (round by round): the round texts, the match review and the checked issues, one extra call."""
    c = setup_admin(app)
    kinds = []

    def answer(n, schema):
        kinds.append(_kind(schema))
        return {"issues": ISSUES, "review": REVIEW}.get(kinds[-1], ROUND)
    j, calls = _run_with_model(app, c, monkeypatch, answer)
    assert j.status == "done", j.error
    rep = json.loads(open(j.json_path).read())
    assert rep["meta"]["engine"] == "rounds" and rep["coaching"]["kept"] >= 1
    assert all(r["feedback"].get("summary") == "s" for r in rep["rounds"])
    assert rep["match_review"]["practice_plan"] and "error" not in rep["match_review"]
    assert kinds.count("issues") == 1 and kinds.count("review") == 1
    # every round + the match review + the findings coach + the team review's one per player
    assert len(calls) == len(rep["rounds"]) + 1 + 1 + len(rep["team_review"]["players"])
    html = open(j.html_path).read()
    assert "What cost rounds" in html and "Untraded deaths" in html and "Play the trade drill in pairs" in html
    log = store_log(app, j.id)
    assert log.index("coached round") < log.index("ranked the findings") < log.index("Coaching: 1 issues kept")


def test_complete_run_without_findings_skips_the_call(app, monkeypatch):  # noqa: F811 (fixture)
    from nexus.coach import engine
    monkeypatch.setattr(engine, "findings_of", lambda *a, **k: [])
    c = setup_admin(app)
    kinds = []

    def answer(n, schema):
        kinds.append(_kind(schema))
        return {"issues": ISSUES, "review": REVIEW}.get(kinds[-1], ROUND)
    j, _calls = _run_with_model(app, c, monkeypatch, answer)
    assert j.status == "done", j.error
    rep = json.loads(open(j.json_path).read())
    assert "issues" not in kinds and rep["coaching"] is None and rep["match_review"]["practice_plan"]


def store_log(app, jid) -> str:
    return app.extensions["nexus"]["store"].job(jid).log


def test_classic_run_lists_findings(app, monkeypatch):  # noqa: F811 (fixture)
    c = setup_admin(app)
    from helpers import _run_with_model as run

    def answer(n):
        raise RuntimeError("model down")
    j, _calls = run(app, c, monkeypatch, answer)
    rep = json.loads(open(j.json_path).read()) if j.json_path else None
    if rep:                                                      # facts-only report: findings are there anyway
        assert rep["meta"]["engine"] == "rounds" and rep["findings"] and rep["coaching"] is None


def test_labels_and_scoring():
    labels, bad = q.parse_labels("7, 12: untraded: our entry died alone\n15-17: lead_thrown: 4v2 lost\n"
                                 "20: entry: no kind here\nno rounds\n\n3: other: wrong call")
    assert bad == ["no rounds"]
    assert labels[0] == {"rounds": [7, 12], "kind": "untraded", "text": "our entry died alone"}
    assert labels[1]["rounds"] == [15, 16, 17] and labels[2] == {"rounds": [20], "kind": "other", "text": "entry: no kind here"}
    assert q.parse_labels(q.labels_text(labels))[0] == labels
    fs = [{"id": "F1", "round": 7, "kind": "opening", "tags": ["opening", "untraded"]},
          {"id": "F2", "round": 16, "kind": "lead_thrown", "tags": ["lead_thrown"]},
          {"id": "F3", "round": 9, "kind": "buy", "tags": ["buy"]}]
    coaching = {"issues": [{"findings": ["F1"], "rounds": [7]}], "dropped": ["made up"]}
    s = q.score(labels, fs, coaching)
    assert s["labels"] == 4 and s["found_by_findings"] == 2 and s["found_by_coaching"] == 1
    assert s["claims"] == 2 and s["made_up"] == 1 and "wrong call" in s["missed"]
    t = q.total([s, s])
    assert t["labels"] == 8 and t["findings_pct"] == 50 and t["coaching_pct"] == 25 and t["made_up_pct"] == 50
    assert q.total([])["findings_pct"] is None


def test_scoring_splits_kindless_labels_and_reports_noise():
    """Freeze (stricter scoring): a label without a kind is found by any finding in its round, so labels with a kind
    are counted apart, and findings per match / issues per report show the noise behind "found"."""
    labels, _ = q.parse_labels("7: untraded: entry died alone\n9: other: bad call\n11: retake: no retake")
    fs = [{"id": "F1", "round": 7, "kind": "untraded", "tags": []},
          {"id": "F2", "round": 9, "kind": "buy", "tags": []},          # any finding in round 9 "finds" the other label
          {"id": "F3", "round": 13, "kind": "isolated", "tags": []}]
    s = q.score(labels, fs, None)
    assert s["found_by_findings"] == 2 and s["labels_kind"] == 2 and s["found_by_findings_kind"] == 1
    assert s["findings"] == 3 and s["issues"] == 0 and s["coached"] is False
    coaching = {"issues": [{"findings": ["F2"], "rounds": [9]}, {"findings": ["F3"], "rounds": [13]}], "dropped": []}
    s2 = q.score(labels, fs, coaching)
    assert s2["found_by_coaching"] == 1 and s2["found_by_coaching_kind"] == 0 and s2["issues"] == 2 and s2["coached"]

    t = q.total([s, s2])
    assert t["labels_kind"] == 4 and t["labels_other"] == 2
    assert t["findings_pct"] == 67 and t["findings_kind_pct"] == 50 and t["findings_other_pct"] == 100
    assert t["coaching_kind_pct"] == 0 and t["coaching_other_pct"] == 50
    assert t["findings_per_match"] == 3.0 and t["issues_per_report"] == 2.0     # only coached rows count for issues

    # rows saved before the stricter scoring (no new fields) still add up
    old = {"labels": 2, "found_by_findings": 1, "found_by_coaching": 0, "claims": 0, "made_up": 0}
    t_old = q.total([old])
    assert t_old["findings_pct"] == 50 and t_old["labels_other"] == 2 and t_old["findings_kind_pct"] is None
    assert t_old["findings_per_match"] is None and t_old["issues_per_report"] is None


def test_quality_pages_and_eval(app, monkeypatch, capsys):  # noqa: F811 (fixture)
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    j, _ = _run_with_model(app, c, monkeypatch, lambda n: {})
    assert "Label this match" in c.get(f"/jobs/{j.id}").data.decode()
    page = c.get(f"/jobs/{j.id}/labels").data.decode()
    assert "What really cost rounds" in page and "untraded" in page
    c.post(f"/jobs/{j.id}/labels", data={"labels": "1, 2: untraded: died without a trade\n3: other: bad call"})
    sets = store.quality_labels(MATCH_ID)
    assert len(sets) == 1 and len(sets[0]["labels"]) == 2 and sets[0]["profile_id"] == j.profile_id
    assert "1, 2: untraded: died without a trade" in c.get(f"/jobs/{j.id}/labels").data.decode()
    assert "Not run yet" in c.get("/quality").data.decode()
    r = c.post("/quality", follow_redirects=True).data.decode()
    assert "Checked 1 matches" in r and "Findings alone" in r and "%</b> of 2 labelled issues" in r
    assert "% of 1 · without a kind:" in r and "findings a match" in r
    last = json.loads(store.get("quality_last"))
    assert last["total"]["labels"] == 2 and last["rows"][0]["map"]
    from nexus import cli
    cli.main(["eval", "--data", str(store.data_dir), "--no-llm"])
    out = capsys.readouterr().out
    assert "1 matches, 2 labelled issues (1 with a kind, 1 without)" in out and "found by the findings" in out
    assert "with a kind" in out and "findings a match" in out
    c.post(f"/jobs/{j.id}/labels", data={"labels": ""})
    assert store.quality_labels(MATCH_ID) == []


def test_labels_stay_fast_on_odd_input():
    """5.15.1 (CodeQL): long or odd lines are cut or refused, never slow."""
    import time
    t = time.perf_counter()
    labels, bad = q.parse_labels(("1 " * 5000) + "\n" + ("7," * 3000) + ": x" + "\n" + ":" * 10000 + "\n7-9: " + "a" * 9000)
    assert time.perf_counter() - t < 0.5
    assert labels[-1]["rounds"] == [7, 8, 9] and len(labels[-1]["text"]) == 300 and len(bad) >= 2


# 5.95: utility only when a utility finding is there; the user's votes; one repair call for uncited issues
class _Seq:
    def __init__(self, *answers):
        self.answers, self.calls = list(answers), []

    def chat_json(self, system, user, schema):
        self.calls.append((system, user))
        return self.answers.pop(0)


_FS = [{"id": "F1", "round": 3, "kind": "untraded", "line": "F1 R3 0:20: died untraded"},
       {"id": "F2", "round": 7, "kind": "untraded", "line": "F2 R7 0:40: died untraded"}]


def _issue(title, ids):
    return {"title": title, "findings": ids, "what_happened": "x", "do_instead": "y", "practice": "z",
            "confidence": "early sign"}


def test_utility_rule_follows_the_findings():
    assert "Don't mention utility, comms or aim" in fc.system(_FS, "me", "English")
    util = _FS + [{"id": "F3", "round": 9, "kind": "utility", "line": "F3 R9: smoke late"}]
    s = fc.system(util, "me", "English")
    assert "Don't mention utility" not in s and "Utility only as far as a utility finding says it" in s


def test_votes_reach_the_findings_prompt():
    llm = _Seq({"headline": "h", "issues": [_issue("Trades", ["F1"])]})
    fc.coach(llm, _FS, "me", "English", "5-13", examples="\nmarked as NOT helpful:\n- be nicer\n")
    assert "be nicer" in llm.calls[0][0] and len(llm.calls) == 1


def test_repair_call_brings_back_uncited_issues():
    llm = _Seq({"headline": "h", "issues": [_issue("Trades", ["F1"]), _issue("Alone mid", [])]},
               {"headline": "", "issues": [_issue("Alone mid", ["F2"]), _issue("Trades", ["F1"])]})
    out = fc.coach(llm, _FS, "me", "English", "5-13")
    assert len(llm.calls) == 2 and "Alone mid" in llm.calls[1][1] and "F1, F2" in llm.calls[1][1]
    assert [i["title"] for i in out["issues"]] == ["Trades", "Alone mid"] and out["issues"][1]["rounds"] == [7]
    assert out["dropped"] == [] and out["kept"] == 2 and out["repaired"] == 1


def test_repair_that_fails_keeps_the_first_answer():
    llm = _Seq({"headline": "h", "issues": [_issue("Trades", ["F1"]), _issue("Made up", ["F99"])]},
               {"headline": "", "issues": [_issue("Made up", [])]})
    out = fc.coach(llm, _FS, "me", "English", "5-13")
    assert len(llm.calls) == 2 and out["dropped"] == ["Made up"] and out["kept"] == 1 and out["repaired"] == 0
    clean = _Seq({"headline": "h", "issues": [_issue("Trades", ["F1"])]})
    fc.coach(clean, _FS, "me", "English", "5-13")
    assert len(clean.calls) == 1                    # nothing dropped: no second call
