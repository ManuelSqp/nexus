"""5.33: the team playbook reaches Ask the coach, the weekly letter, the team review and the game plans; and the
playbook's economy_rules are checked against the buys in every report ("against the playbook" findings)."""
from types import SimpleNamespace

import pytest

from nexus.analysis import findings as fnd
from nexus.assist import askcoach, letter
from nexus.coach import engine, teamreview
from nexus.pipeline import load_match_from_file
from nexus.stats import gameplans
from nexus.timeline import Timeline, TRound

ROOT = __import__("pathlib").Path(__file__).parents[2]
TEAM = """principles: ["Trade every entry."]
maps:
  Ascent: {executes: ["A split at 0:45"]}
  Bind: {executes: ["B long fast"]}
economy_rules: {min_credits_to_force: 15000, save_after_lost_pistol: true}
"""


class Capture:
    def __init__(self, answer=None):
        self.system, self.answer = [], answer or {}

    def chat_json(self, system, user, schema=None, **k):
        self.system.append(system)
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer


def _cfg(tmp_path, own="", team=TEAM):
    (tmp_path / "own.yaml").write_text(own)
    (tmp_path / "team.yaml").write_text(team)
    return SimpleNamespace(coach=SimpleNamespace(playbook=str(tmp_path / "own.yaml"), team_playbook=str(tmp_path / "team.yaml")),
                           path=lambda p: p)


def test_playbook_for_picks_the_map_from_the_question(tmp_path):
    cfg = _cfg(tmp_path)
    pb = engine.playbook_for(cfg, hint="how do we take bind b site?")
    assert "B long fast" in pb and "A split" not in pb and "Trade every entry." in pb and engine.PLAYBOOK_RULE in pb
    pb = engine.playbook_for(cfg, hint="what should I practise?")
    assert "Trade every entry." in pb and "B long fast" not in pb and "A split" not in pb
    assert "A split at 0:45" in engine.playbook_for(cfg, "Ascent")
    assert engine.playbook_for(_cfg(tmp_path, team="")) == ""


def test_it_reaches_every_prompt(tmp_path, synthetic):
    pb = engine.playbook_for(_cfg(tmp_path), "Ascent")
    llm = Capture({"answer": "ok"})
    askcoach.answer(llm, "Ka", "English", "how do we play Ascent?", [], {"games": 1}, playbook=pb)
    assert "A split at 0:45" in llm.system[0]
    llm = Capture({"letter": "x", "this_week": [], "drill": "y"})
    letter.write(llm, "Ka", "English", {"week": "2026-W49"}, playbook=pb)
    assert "Trade every entry." in llm.system[0]
    m = load_match_from_file(synthetic["match"])
    llm = Capture({})
    teamreview.review(m, m.teams[0], None, llm, playbook=pb, parallel=1)
    assert llm.system and all("A split at 0:45" in s for s in llm.system)
    llm = Capture(RuntimeError("stop here"))
    with pytest.raises(RuntimeError):
        gameplans.write_plans(llm, "Ascent", {}, [{"player": "Ka", "agent": "Jett", "roles": []}], [], [], [], playbook=pb)
    assert "A split at 0:45" in llm.system[0] and "Build the plans on the playbook" in llm.system[0]


def _round(n, buy, winner, credits=20000):
    return TRound(n, winner, "A", "Elimination", buys={"A": buy, "B": "full buy"}, credits={"A": credits, "B": 20000})


def test_economy_rules(tmp_path):
    assert fnd.rules_of({"economy_rules": {"min_credits_to_force": 15000, "save_after_lost_pistol": "yes",
                                           "force_last_round_of_half": True, "other": 1}}) == \
        {"min_credits_to_force": 15000, "force_last_round_of_half": True}
    assert fnd.rules_of(None, "x", {"economy_rules": [1]}) == {}
    rounds = [_round(1, "pistol", "B"), _round(2, "light buy", "B", 9000),          # bought after a lost pistol
              _round(3, "force/half buy", "B", 9000),                                  # forced below 15000
              _round(4, "force/half buy", "A", 16000),                                 # forced with enough: fine
              _round(5, "eco", "B"), _round(6, "pistol", "A")]                         # saved the last round of the half
    tl = Timeline("m", "Ascent", ["A", "B"], {}, {}, rounds)
    rules = {"min_credits_to_force": 15000, "save_after_lost_pistol": True, "force_last_round_of_half": True}
    plan = [f for f in fnd.as_dicts(fnd.find(tl, "A", rules=rules)) if f["kind"] == "plan"]
    assert [(f["round"], f["tags"][1]) for f in plan] == [(2, "save"), (3, "force"), (5, "last_round")]
    assert "about 9000 team credits" in plan[1]["text"] and plan[1]["numbers"]["credits"] == 9000
    assert not [f for f in fnd.as_dicts(fnd.find(tl, "A")) if f["kind"] == "plan"]       # no rules: nothing
    own, team = tmp_path / "own.yaml", tmp_path / "team.yaml"
    team.write_text(TEAM)
    own.write_text("economy_rules: {min_credits_to_force: 12000}\n")
    assert engine.playbook_rules(own, team) == {"min_credits_to_force": 12000, "save_after_lost_pistol": True}
    assert engine.playbook_rules(None, None) == {}


def test_example_and_version():
    import yaml

    import nexus
    ex = yaml.safe_load((ROOT / "nexus/web/playbook_example.yaml").read_text())
    assert fnd.rules_of(ex) == {"min_credits_to_force": 15000, "save_after_lost_pistol": True, "force_last_round_of_half": True}
    assert tuple(map(int, nexus.__version__.split("."))) >= (5, 33, 0)
    assert "## 5.33.0" in (ROOT / "CHANGELOG.md").read_text()
