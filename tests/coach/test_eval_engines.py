"""nexus eval --engine both: both coaching engines scored on the same yardstick."""
from nexus.coach import quality as q


def test_rounds_in():
    assert q.rounds_in("Lost R7, R12 and R3 to the same push") == {3, 7, 12}
    assert q.rounds_in("rounds 3, 7 and 9") == {3, 7, 9}
    assert q.rounds_in("Round 14") == {14}
    assert q.rounds_in("you lost 2 duels") == set()


def test_same_yardstick_for_both():
    findings = [{"id": "F1", "round": 7, "kind": "untraded"}, {"id": "F2", "round": 12, "kind": "late_rotate"}]
    labels = [{"rounds": [7], "kind": "untraded", "text": "a"}, {"rounds": [20], "kind": "other", "text": "b"}]
    rounds_report = {"rounds": [{"number": 7, "feedback": {"player": {"mistakes": ["Died alone in B Main"]}}},
                                {"number": 3, "feedback": {"team": {"mistakes": ["Too slow"]}}}],
                     "match_review": {"player_issues": [{"issue": "Dry peeks", "evidence": "R12 and R15", "fix": "x"}],
                                      "team_issues": [{"issue": "No plan", "evidence": "most rounds", "fix": "y"}]}}
    c = q.claims_of_rounds(rounds_report)
    s = q.same_yardstick(labels, findings, c)
    assert s == {"labels": 2, "found": 1, "claims": 4, "unbacked": 2}        # R3 and "most rounds" have nothing behind them
    coaching = {"issues": [{"title": "Untraded", "findings": ["F1"], "rounds": [7]}], "dropped": ["Bad vibes"]}
    s2 = q.same_yardstick(labels, findings, q.claims_of_findings(coaching, findings))
    assert s2 == {"labels": 2, "found": 1, "claims": 2, "unbacked": 1}
    t = q.same_total([s, s2])
    assert t["found_pct"] == 50 and t["unbacked_pct"] == 50 and t["claims_per_match"] == 3.0


def test_evaluate_both_engines(app, monkeypatch):
    """nexus eval --engine both: the same labelled match through each engine, scored on the same yardstick."""
    import re

    from nexus.coach.ollama import Ollama
    from nexus.web import quality

    from test_compare_models import _labelled

    c, store = _labelled(app, monkeypatch)

    def chat_json(self, system, user, schema=None, **k):
        props = (schema or {}).get("properties") or {}
        if "issues" in props:                                     # findings first
            return {"headline": "h", "issues": [{"title": "real", "findings": re.findall(r"\bF\d+\b", user), "what_happened": "x",
                                                 "do_instead": "y", "practice": "z", "confidence": "solid"}]}
        if "practice_plan" in props:                              # round by round: the match review
            return {"headline": "h", "strengths": ["s"], "practice_plan": [], "player_issues": [
                {"issue": "made up", "evidence": "R25", "fix": "f"}], "team_issues": [], "igl_notes": []}
        return {"summary": "s", "importance": 1, "player": {"went_well": [], "mistakes": ["died alone"], "better_option": "b"},
                "team": {"went_well": [], "mistakes": [], "better_option": "b"}}
    monkeypatch.setattr(Ollama, "check", lambda self: None)
    monkeypatch.setattr(Ollama, "chat_json", chat_json)
    from nexus.coach import quality as q
    real = q.claims_of_findings
    issue_claims = []

    def spy(coaching, found):
        out = real(coaching, found)
        issue_claims.extend(out)
        return out
    monkeypatch.setattr(q, "claims_of_findings", spy)
    r = quality.evaluate(store, use_llm=True, engine="rounds", log=lambda m: None)
    assert issue_claims                     # "Complete" reports carry the checked issues, and they're scored too
    f = quality.evaluate(store, use_llm=True, engine="findings", log=lambda m: None)
    rs, fs = r["total"]["same"], f["total"]["same"]
    assert r["engine"] == "rounds" and rs["claims"] > fs["claims"] and rs["unbacked_pct"] > 0
    assert fs["unbacked_pct"] == 0 and fs["found_pct"] is not None
    assert store.get("quality_last_llm_rounds") and store.get("quality_last_llm")
