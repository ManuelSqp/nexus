"""5.32: utility in the findings (replay file casts): dying without having used any ability in a lost round, taking the
first fight on attack before anyone used an ability; and "rounds like this one": a finding that also happened in
earlier matches on the map says so."""
import json
from types import SimpleNamespace

from nexus import timeline
from nexus.analysis import findings as fnd
from nexus.pipeline import load_match_from_file
from nexus.timeline import Event, Timeline, TRound

ROOT = __import__("pathlib").Path(__file__).parents[2]


def _tl(casts):
    r = TRound(1, "B", "A", "Elimination", buys={"A": "full buy", "B": "full buy"})
    r.events = [Event(20.0, "kill", "e1", "p1", 100, 100, "B"), Event(30.0, "kill", "e1", "p2", 200, 200, "B")]
    r.casts = casts
    return Timeline("m1", "Ascent", ["A", "B"], {"p1": "A", "p2": "A", "e1": "B"},
                    {"p1": "One (Jett)", "p2": "Two (Omen)", "e1": "Foe (Sage)"}, [r], ["henrik", "replay"])


def test_utility_findings():
    fs = fnd.as_dicts(fnd.find(_tl({"p2": [25.0], "e1": [3.0]}), "A"))
    util = [f for f in fs if f["kind"] == "utility"]
    assert {tuple(f["tags"]) for f in util} == {("utility", "dry"), ("utility", "unused")}
    dry = next(f for f in util if "dry" in f["tags"])
    assert dry["t"] == 20.0 and "before any of us used an ability" in dry["text"]
    unused = next(f for f in util if "unused" in f["tags"])
    assert unused["players"] == ["p1"] and "One (Jett) died without having used any ability" in unused["text"]
    # a buy-phase setup (negative time) counts as utility used; the first cast before the first fight: no "dry"
    fs = fnd.as_dicts(fnd.find(_tl({"p1": [-5.0], "p2": [12.0]}), "A"))
    assert not [f for f in fs if f["kind"] == "utility"]
    # no casts for the round (no replay file): nothing about utility
    assert not [f for f in fnd.as_dicts(fnd.find(_tl({}), "A")) if f["kind"] == "utility"]


def test_casts_from_the_replay_file_reach_the_timeline(synthetic):
    m = load_match_from_file(synthetic["match"])
    p = next(iter(m.players))
    an = SimpleNamespace(match=m, positions="replay", self_paths={}, focus_puuid=p,
                         vod_others={0: {"allies": {}, "players": {}, "casts": [[5000, p, 1], [-2000, p, 0]]}})
    tl = timeline.from_analysis(an)
    assert tl.rounds[0].casts[p] == [5.0, -2.0] and tl.rounds[1].casts == {}


def test_rounds_like_this_one(tmp_path):
    hist = tmp_path / "findings_history.json"

    def run(mid, map_name="Ascent"):
        return fnd.with_history(hist, mid, map_name, fnd.as_dicts(fnd.find(_tl({"p2": [25.0]}), "A")))
    run("m1")
    assert not any("similar" in f["numbers"] for f in run("m2"))      # once before: not yet a pattern
    run("m2")                                                          # the same match again: replaced, not counted
    assert len(json.loads(hist.read_text())) == 2
    fs = run("m3")
    f = next(f for f in fs if "unused" in f["tags"])
    assert f["numbers"]["similar"] == [2, 2] and f["line"].endswith("[also in 2 of your last 2 matches on Ascent]")
    assert not any("similar" in f["numbers"] for f in run("m4", "Bind"))   # another map: its own history
    for k in range(40):
        run(f"x{k}")
    assert len(json.loads(hist.read_text())) == fnd.HISTORY_MAX


def test_texts_and_version():
    import nexus
    assert tuple(map(int, nexus.__version__.split("."))) >= (5, 32, 0)
    assert "## 5.32.0" in (ROOT / "CHANGELOG.md").read_text() and "utility" in fnd.KINDS
