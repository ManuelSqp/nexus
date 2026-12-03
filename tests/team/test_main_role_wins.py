"""4.97.1: a main agent role wins in every comp mode (Most comfortable used to drown it out)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from test_comps_follow_roles import rows  # noqa: E402

from nexus.stats import roles  # noqa: E402
from nexus.stats.comp import Pool, best_comp, rate  # noqa: E402


def team():
    roles.load(None)
    me = Pool.from_rows("adv1ce", rows([("Clove", 40, 28), ("Omen", 20, 11), ("Jett", 3, 1)]))
    me.classes, me.main = {"Duelist", "Initiator", "Controller", "Sentinel"}, {"Duelist"}
    others = [Pool.from_rows(n, rows([(a, 30, 16), (b, 10, 5)])) for n, a, b in
              (("m1stake", "Cypher", "Brimstone"), ("Obi", "Sova", "Killjoy"), ("Burn", "Killjoy", "Skye"), ("Rico", "Brimstone", "Omen"))]
    others[0].classes, others[0].main = {"Controller", "Sentinel"}, {"Controller", "Sentinel"}
    others[1].classes, others[1].main = {"Initiator", "Sentinel"}, {"Initiator"}
    others[2].classes, others[2].main = {"Initiator", "Sentinel"}, {"Sentinel"}
    return [me] + others


def test_main_role_in_every_mode():
    ps = team()
    for comfort in (False, True):
        comp = best_comp(ps, "Ascent", comfort_only=comfort)
        assert comp["ok"] and roles.role_of(comp["picks"][0]["agent"]) == "Duelist", (comfort, comp["picks"][0])
    me = ps[0]
    me.pref = {"rank": {"Clove": 1, "Jett": 2}, "size": 2, "no": {"Reyna"}, "added": set()}      # pools followed
    comp = best_comp(ps, "Ascent", comfort_only=True)
    assert comp["picks"][0]["agent"] in ("Jett", "Phoenix", "Raze")
    assert rate(me, "Reyna", "Ascent")["score"] < 0                    # "won't play" still wins over the main role
