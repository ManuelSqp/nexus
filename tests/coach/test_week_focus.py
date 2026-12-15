"""The week across coached matches (analysis/findings.py: week) and its card on Today."""
import json
import time

from nexus.analysis import findings as fnd

DAY = 86400


def entry(mid, days_ago, rounds, counts, now):
    return {"match_id": mid, "map": "Bind", "at": int(now - days_ago * DAY), "keys": [], "counts": counts, "rounds": rounds}


def test_week_against_the_week_before(tmp_path):
    now = time.time()
    path = tmp_path / "findings_history.json"
    path.write_text(json.dumps([
        entry("old1", 10, 24, {"untraded": 8, "opening": 2}, now),          # the week before: 8 / 2 per 24 rounds
        entry("m1", 1, 12, {"untraded": 2, "buy": 3}, now),
        entry("m2", 3, 12, {"untraded": 1, "opening": 2}, now),
        entry("ancient", 30, 24, {"untraded": 20}, now),                     # older than two weeks: not counted
        {"match_id": "nocount", "at": int(now - DAY), "keys": []},           # before reports counted rounds
    ]))
    w = fnd.week(path, now)
    assert w["matches"] == 2 and w["rounds"] == 24 and w["before_matches"] == 1
    by = {x["kind"]: x for x in w["items"]}
    assert by["untraded"] == {"kind": "untraded", "label": "Died untraded", "now": 3.0, "before": 8.0,
                              "trend": "better", "matches": 2}
    assert by["buy"]["now"] == 3.0 and by["buy"]["before"] == 0.0 and by["buy"]["trend"] == "worse"
    assert by["opening"]["trend"] == "same"
    assert w["focus"]["kind"] == "untraded"          # in both matches, ahead of buy (3.0 too, but only once)


def test_needs_two_matches_this_week(tmp_path):
    now = time.time()
    path = tmp_path / "h.json"
    path.write_text(json.dumps([entry("m1", 1, 20, {"untraded": 2}, now), entry("old", 9, 20, {"untraded": 4}, now)]))
    assert fnd.week(path, now) is None
    assert fnd.week(tmp_path / "missing.json", now) is None


def test_today_shows_it(app):
    from helpers import add_profile, setup_admin
    c = setup_admin(app)
    pid = add_profile(c)
    store = app.extensions["nexus"]["store"]
    notes = store.profile_dir(pid) / "notes"
    notes.mkdir(parents=True, exist_ok=True)
    now = time.time()
    (notes / "findings_history.json").write_text(json.dumps([
        entry("m1", 1, 12, {"untraded": 2}, now), entry("m2", 2, 12, {"untraded": 1}, now)]))
    page = c.get(f"/profiles/{pid}/today").data.decode()
    assert 'id="week-focus"' in page and "Focus for next week:</b> Died untraded" in page and "3.0" in page
