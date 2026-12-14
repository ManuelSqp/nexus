"""The last report's issues measured again in the next match (analysis/findings.py: focus_kinds, progress)."""
from nexus.analysis import findings as fnd


def f(fid, kind, lost=True):
    return {"id": fid, "kind": kind, "where": "", "lost": lost, "text": "x"}


def test_focus_comes_from_the_issues_else_from_lost_rounds():
    found = [f("F1", "untraded"), f("F2", "untraded"), f("F3", "opening"), f("F4", "buy", lost=False)]
    assert fnd.focus_kinds(found, {"issues": [{"findings": ["F3", "F1"]}, {"findings": ["F2"]}]}) == ["opening", "untraded"]
    assert fnd.focus_kinds(found, None) == ["untraded", "opening"]
    assert fnd.focus_kinds([], {"issues": []}) == []


def test_progress_compares_per_24_rounds(tmp_path):
    path = tmp_path / "findings_history.json"
    first = [f("F1", "untraded"), f("F2", "untraded"), f("F3", "untraded"), f("F4", "opening")]
    fnd.with_history(path, "m1", "Bind", first, rounds=12)            # 6.0 untraded and 2.0 opening per 24 rounds
    fnd.remember_focus(path, "m1", fnd.focus_kinds(first, None))
    assert fnd.progress(path, "m1") is None                           # nothing earlier to compare with
    second = [f("F1", "untraded"), f("F2", "opening"), f("F3", "opening")]
    fnd.with_history(path, "m2", "Ascent", second, rounds=24)
    p = fnd.progress(path, "m2")
    assert p["since"] == "m1" and p["map"] == "Bind"
    assert p["items"] == [
        {"kind": "untraded", "label": "Died untraded", "before": 6.0, "now": 1.0, "trend": "better"},
        {"kind": "opening", "label": "First death of the round", "before": 2.0, "now": 2.0, "trend": "same"}]


def test_old_history_without_counts_is_skipped(tmp_path):
    import json
    path = tmp_path / "findings_history.json"
    path.write_text(json.dumps([{"match_id": "old", "map": "Bind", "at": 1, "keys": ["untraded|"], "focus": ["untraded"]}]))
    fnd.with_history(path, "m2", "Bind", [f("F1", "untraded")], rounds=20)
    assert fnd.progress(path, "m2") is None


def test_the_report_shows_it(app, monkeypatch):
    import json
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).parents[1]))
    from helpers import setup_admin
    from test_findings import _run_with_model
    seen = {}
    real = fnd.progress

    def fake(path, match_id):
        seen["real"] = real(path, match_id)
        return {"since": "m0", "map": "Bind", "at": 1, "items": [
            {"kind": "untraded", "label": "Died untraded", "before": 6.0, "now": 2.5, "trend": "better"}]}
    monkeypatch.setattr(fnd, "progress", fake)
    c = setup_admin(app)
    app.extensions["nexus"]["store"].set("coach_engine", "findings")
    j, _ = _run_with_model(app, c, monkeypatch, lambda n: {"headline": "h", "issues": [
        {"title": "Trades", "findings": ["F1"], "what_happened": "x", "do_instead": "y", "practice": "z",
         "confidence": "early sign"}]})
    assert j.status == "done", j.error
    rep = json.loads(open(j.json_path).read())
    assert rep["progress"]["items"][0]["now"] == 2.5 and seen["real"] is None      # the first run has nothing before
    html = open(j.html_path).read()
    assert "Since your last report" in html and "6.0 → 2.5 per 24 rounds" in html
