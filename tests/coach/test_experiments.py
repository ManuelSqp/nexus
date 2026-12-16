"""5.117: every focus as an experiment."""
from helpers import add_profile, setup_admin

from nexus.pipeline import load_match_from_file
from nexus.stats import experiments as ex
from nexus.stats import games


def test_z_test_and_verdicts():
    d, p = ex.z_test([50, 100], [30, 100])
    assert round(d, 2) == -0.2 and p < 0.01
    assert ex.verdict("isolated", [50, 100], [30, 100])["kind"] == "better"      # lower is better here
    assert ex.verdict("isolated", [10, 20], [8, 20])["kind"] == "maybe"
    assert ex.verdict("post_plant", [10, 20], [5, 20])["kind"] == "worse"        # higher is better
    assert ex.verdict("opening", [10, 100], [10, 100])["kind"] == "same"
    assert ex.z_test([0, 0], [1, 2]) == (0.0, 1.0)


def test_experiment_lifecycle(tmp_path):
    e = ex.Experiments(tmp_path / "x.json")
    x = e.start("isolated", "from a report", now=1000)
    assert x and e.start("isolated") is None and e.start("bogus") is None          # one per metric at a time
    before = [(t, {"isolated": [3, 6]}) for t in range(0, 15)]
    after = [(1000 + t, {"isolated": [1, 6]}) for t in range(0, 14)]
    assert e.update(before + after)[0]["status"] == "running"
    xs = e.update(before + after + [(2000, {"isolated": [1, 6]})])
    assert xs[0]["status"] == "done" and xs[0]["result"]["kind"] == "better" and xs[0]["games_before"] == 15
    v = ex.view(xs[0])
    assert v["before_pct"] == 50 and v["after_pct"] == 17 and v["left"] == 0
    e.start("opening", now=3000)
    e.stop([x for x in e.load() if x["metric"] == "opening"][0]["id"])
    assert [x["status"] for x in e.load()] == ["done", "stopped"]


def test_counts_and_page(app, synthetic):
    m = load_match_from_file(synthetic["match"])
    me = m.find_player("adv1ce", "LFT")
    c = ex.counts(m, me.puuid)
    assert c["isolated"][1] == c["untraded"][1] == me.deaths and c["opening"][1] == len(m.rounds)
    cl = setup_admin(app)
    pid = add_profile(cl)
    row = dict(games.row_from_match(m, me.puuid, None), queue="competitive")
    app.extensions["nexus"]["stats"].games(pid).save({"version": 1, "updated": "", "puuid": me.puuid, "games": {row["match_id"]: row}})
    assert "No experiments yet" in cl.get(f"/profiles/{pid}/experiments").data.decode()
    cl.post(f"/profiles/{pid}/experiments", data={"metric": "untraded"})
    page = cl.get(f"/profiles/{pid}/experiments").data.decode()
    assert "Untraded deaths" in page and "running" in page and "Before (1 game)" in page


def test_from_report(tmp_path):
    (tmp_path / "notes").mkdir()
    (tmp_path / "notes" / "findings_history.json").write_text(
        '[{"match_id": "m1", "focus": ["nothing_measurable", "' + next(iter(ex.FROM_FINDING)) + '"]}, {"match_id": "m2"}]')
    x = ex.from_report(tmp_path, "m1", "Bind")
    assert x and x["metric"] == ex.FROM_FINDING[next(iter(ex.FROM_FINDING))] and "Bind" in x["why"]
    assert ex.from_report(tmp_path, "m1") is None                     # already running for that metric
    assert ex.from_report(tmp_path, "m2") is None and ex.from_report(tmp_path / "none", "m1") is None
