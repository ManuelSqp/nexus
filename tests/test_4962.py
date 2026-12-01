"""4.96.2: agent roles as Main or Also; the comps give a player his main role first."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from test_4961 import rows  # noqa: E402
from test_web import add_profile, app, setup_admin, synthetic  # noqa: E402,F401

from nexus.stats import roles  # noqa: E402
from nexus.stats.comp import Pool, best_comp, rate  # noqa: E402
from nexus.stats.teamroles import class_plan  # noqa: E402


def test_class_plan():
    assert class_plan({"roles": ["Entry"]}) == (["Duelist", "Initiator"], ["Duelist"], "roles")
    assert class_plan({"classes": ["Duelist"], "also": ["Controller"]}) == (["Duelist", "Controller"], ["Duelist"], "set")
    assert class_plan({"classes": ["Duelist", "Controller"]}) == (["Duelist", "Controller"], ["Duelist", "Controller"], "set")
    assert class_plan({"also": ["Sentinel"]}) == (["Sentinel"], ["Sentinel"], "set")
    assert class_plan({"roles": ["Support", "Anchor"]})[1] == ["Initiator", "Sentinel"]


def test_main_role_first():
    roles.load(None)
    me = Pool.from_rows("adv1ce", rows([("Clove", 40, 28), ("Omen", 10, 6), ("Jett", 3, 1)]))
    me.classes, me.main = {"Duelist", "Controller"}, {"Duelist"}
    assert "Phoenix" in me.agents()                                   # few duelist games: the easy ones too
    j, c = rate(me, "Jett", "Ascent"), rate(me, "Clove", "Ascent")
    assert j["score"] > c["score"] and any("main role" in w for w in j["why"])
    others = [Pool.from_rows(n, rows([(a, 20, 12)])) for n, a in (("A", "Cypher"), ("B", "Sova"), ("C", "Brimstone"), ("D", "Skye"))]
    comp = best_comp([me] + others, "Ascent")
    assert roles.role_of(comp["picks"][0]["agent"]) == "Duelist"
    me.main = {"Duelist", "Controller"}                                # both main: no preference between them
    assert rate(me, "Clove", "Ascent")["score"] > rate(me, "Jett", "Ascent")["score"]


def test_roles_form(app):  # noqa: F811 (fixture)
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    pid = add_profile(c)
    tid = store.create_team(store.user_by_name("manuel").id, "Squad")
    store.update_team(tid, members=[{"pid": pid, "kind": "starter", "roles": ["Entry"]}])
    page = c.get(f"/teams/{tid}/roles").data.decode()
    assert "<b>Duelist</b>, also Initiator" in page and f'name="cls_{pid}_Duelist"' in page
    c.post(f"/teams/{tid}/roles", data={"what": "classes", f"cls_{pid}_Duelist": "main", f"cls_{pid}_Controller": "also",
                                        f"cls_{pid}_Sentinel": "bogus"})
    m = store.team(tid).member_list[0]
    assert m["classes"] == ["Duelist"] and m["also"] == ["Controller"]
    assert "<b>Duelist</b>, also Controller" in c.get(f"/teams/{tid}/roles").data.decode()
