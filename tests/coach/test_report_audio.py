"""5.147.0: listen to a report: the two-minute text (assist/spoken.py) and the button on every report."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from helpers import _run_with_model, setup_admin  # noqa: E402

from nexus.assist import spoken as sp  # noqa: E402

ISSUE = {"title": "Dying alone on B", "findings": ["F3"], "rounds": [3, 7], "what_happened": "In R3 and R7 you were 24 m away (F3, F9) and it was 4v2.",
         "do_instead": "Wait for Omen. Then go.", "practice": "Entry pairs, 10 minutes.", "confidence": "solid"}
REP = {"meta": {"map": "Haven", "score": "13-9", "agent": "Sova"}, "coaching": {"headline": "You lost the B holds.", "issues": [ISSUE] * 5},
       "strengths": [{"label": "Trades made", "n": 6, "rounds": [1]}]}


def test_the_text_is_short_and_made_for_the_ear():
    s = sp.script(REP, "English", {"title": "Don't die alone", "do": "Wait for a teammate."})
    text = " ".join(s["parts"])
    assert s["lang"] == "en-US" and text.startswith("Haven, won 13 to 9, as Sova. You lost the B holds. What cost you the most: Dying alone on B.")
    assert "In round 3 and round 7 you were 24 metres away and it was 4 against 2." in text and "F3" not in text
    assert text.count("Dying alone on B") == 3 and "What went well: Trades made, 6 times." in text
    assert text.endswith("Your focus for the next match: Don't die alone. Wait for a teammate.")
    assert all(p[-1] in ".!?…:" for p in s["parts"]) and s["seconds"] < 150
    long = {**ISSUE, "what_happened": "You were far from everyone in this round. " * 30}
    assert sp.script({**REP, "coaching": {"headline": "x.", "issues": [long] * 3}})["words"] < 420     # the first one always, the rest only if it fits


def test_german_another_language_and_nothing_to_say():
    de = sp.script(REP, "German", {"title": "Don't die alone", "do": ""})
    text = " ".join(de["parts"])
    assert de["lang"] == "de-DE" and "13 zu 9 gewonnen" in text and "Runde 3" in text and "Nicht allein sterben" in text
    fr = " ".join(sp.script(REP, "French")["parts"])
    assert fr.startswith("You lost the B holds.") and "What cost you" not in fr
    old = {"meta": {}, "match_review": {"headline": "Slow start.", "player_issues": [{"issue": "Late", "evidence": "R2", "fix": "Go"}],
                                        "practice_plan": [{"drill": "Play retakes"}]}}
    assert "Play retakes." in sp.script(old)["parts"][-1]
    assert sp.script({}) is None and sp.script({"meta": {"score": "13-2"}}) is None


def test_the_button_is_on_the_report(app, monkeypatch):
    c = setup_admin(app)

    def answer(n, schema):
        props = schema.get("properties", {})
        if "issues" in props:
            return {"headline": "You lost the B holds.", "issues": [{**ISSUE, "findings": ["F1"]}]}
        if "practice_plan" in props:
            return {"headline": "Slow start.", "strengths": ["x"], "practice_plan": [], "player_issues": [], "team_issues": [], "igl_notes": []}
        return {}
    j, _ = _run_with_model(app, c, monkeypatch, answer)
    html = c.get(f"/jobs/{j.id}/report").get_data(as_text=True)
    assert "report_audio.js" in html
    a = json.loads(html.split("window.VALCOACH_FB = ")[1].split(";</script>")[0].replace("<\\/", "</"))["audio"]
    assert a["parts"] and a["text"]["listen"].startswith("▶ Listen (")
