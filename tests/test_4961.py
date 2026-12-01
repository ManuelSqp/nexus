"""4.96.1: the comps follow the agent roles each player plays (ticked on the Roles page, else from the team roles)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from test_web import add_profile, app, setup_admin, synthetic  # noqa: E402,F401

from nexus.stats import roles  # noqa: E402
from nexus.stats.comp import Pool, best_comp, rate  # noqa: E402
from nexus.stats.teamroles import classes_for  # noqa: E402


def rows(agent_games):
    out = []
    for agent, n, won in agent_games:
        out += [{"agent": agent, "map": "Ascent", "won": 1 if i < won else 0, "acs": 230, "kills": 15, "deaths": 14,
                 "assists": 4, "started_at": f"2026-11-{1 + i % 28:02d}T20:00:00", "rank": "", "queue": "premier"}
                for i in range(n)]
    return out


def test_classes_for():
    assert classes_for({}) == ([], "")
    assert classes_for({"roles": ["Entry"]}) == (["Duelist", "Initiator"], "roles")
    assert classes_for({"roles": ["Entry", "IGL"]}) == (["Duelist", "Initiator"], "roles")      # a hat doesn't widen it
    assert classes_for({"roles": ["IGL"]}) == (["Controller", "Initiator"], "roles")
    assert classes_for({"roles": ["Flex"]}) == ([], "")
    assert classes_for({"roles": ["Entry"], "classes": ["Duelist"]}) == (["Duelist"], "set")
    assert classes_for({"classes": ["Sentinel", "Duelist", "x"]}) == (["Duelist", "Sentinel"], "set")


def test_comp_follows_classes():
    roles.load(None)
    me = Pool.from_rows("Manuel", rows([("Clove", 30, 20), ("Jett", 4, 2)]))
    assert "Clove" in me.agents()
    me.classes = {"Duelist"}
    assert me.agents() == ["Jett", "Phoenix", "Reyna", "Raze"]                 # few duelist games: the easy ones added
    r = rate(me, "Clove", "Ascent")
    assert r["score"] < -100 and any("plays Duelist only" in w for w in r["why"])
    others = [Pool.from_rows(n, rows([(a, 20, 12)])) for n, a in (("A", "Omen"), ("B", "Sova"), ("C", "Killjoy"), ("D", "Fade"))]
    comp = best_comp([me] + others, "Ascent")
    assert comp["ok"] and comp["picks"][0]["agent"] in ("Jett", "Phoenix", "Reyna", "Raze")


def test_roles_page(app):  # noqa: F811 (fixture)
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    pid = add_profile(c)
    uid = store.user_by_name("manuel").id
    tid = store.create_team(uid, "Squad")
    store.update_team(tid, members=[{"pid": pid, "kind": "starter", "roles": ["Entry"]}])
    page = c.get(f"/teams/{tid}/roles").data.decode()
    assert "Agent roles each player plays" in page and "Duelist, Initiator" in page and "(from Entry)" in page
    r = c.post(f"/teams/{tid}/roles", data={"what": "classes", f"classes_{pid}": ["Duelist"]})
    assert r.status_code == 302 and r.headers["Location"].endswith("#classes")
    m = store.team(tid).member_list[0]
    assert m["classes"] == ["Duelist"] and m["roles"] == ["Entry"]
    c.post(f"/teams/{tid}/roles", data={f"roles_{pid}": ["Anchor"]})                   # the roles form keeps the classes
    m = store.team(tid).member_list[0]
    assert m["roles"] == ["Anchor"] and m["classes"] == ["Duelist"]
    import nexus
    assert tuple(map(int, nexus.__version__.split("."))) >= (4, 96, 1)
