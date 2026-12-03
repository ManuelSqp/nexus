"""5.3.1: Miks (Controller, March 2026) in the agent quiz, the agent roles and the comp styles."""
from nexus.stats import agentquiz as aq
from nexus.stats import compstyle, roles


def test_miks():
    assert roles.FALLBACK["Miks"] == "Controller" and "Miks" in aq.TRAITS
    assert all(t in aq.T for t in aq.TRAITS["Miks"])
    ans = {q["id"]: max(range(len(q["a"])), key=lambda i: q["a"][i][1].get("team_util", 0) + q["a"][i][1].get("smokes_far", 0))
           for q in aq.QUESTIONS}
    s = aq.scores(ans)
    ctrl = sorted((a for a in s if roles.FALLBACK.get(a) == "Controller"), key=lambda a: -s[a])
    assert ctrl[0] == "Miks"
    res = aq.result(ans, ["Controller"], {})
    assert not next(r for r in res["by_class"]["Controller"] if r["agent"] == "Miks")["new"]
    assert all("Miks" in compstyle.FIT[k] for k in compstyle.FIT)
