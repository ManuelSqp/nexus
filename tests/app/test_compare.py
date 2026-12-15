"""5.113: compare two players side by side."""
from helpers import add_profile, make_user, setup_admin

from nexus.pipeline import load_match_from_file
from nexus.stats import games


def _rows(synthetic, name, tag):
    m = load_match_from_file(synthetic["match"])
    p = m.find_player(name, tag) or next(iter(m.players.values()))
    r = games.row_from_match(m, p.puuid, None)
    r["queue"] = "competitive"
    return {r["match_id"]: r}


def test_compare_page_and_links(app, synthetic):
    c = setup_admin(app)
    store, sr = app.extensions["nexus"]["store"], app.extensions["nexus"]["stats"]
    me = add_profile(c)
    mate = add_profile(c, "m1stake", "#2go")
    for pid in (me, mate):
        sr.games(pid).save({"version": 1, "updated": "", "puuid": "", "games": _rows(synthetic, "adv1ce", "LFT")})
    page = c.get(f"/compare?a={me}&b={mate}").data.decode()
    assert "adv1ce#LFT" in page and "m1stake#2go" in page and "Last 20 ranked games" in page and "K/D" in page
    assert "Maps you both played" in page and f'href="/compare?a={mate}&amp;b={me}"' in page        # swap
    assert c.get("/compare").status_code == 200                                                    # defaults
    assert f'/compare?a={me}' in c.get("/").data.decode()                                          # Home's button
    # a friend linked to "m1stake" in a shared team: Compare next to him in the online list, his page works for him
    friend = make_user(app, c, "friend")
    owner, fid = store.user_by_name("manuel").id, store.user_by_name("friend").id
    tid = store.create_team(owner, "Peek")
    store.update_team(tid, members=[{"pid": me, "kind": "starter", "user_id": owner},
                                    {"pid": mate, "kind": "starter", "user_id": fid}])
    store.add_team_access(tid, fid)
    friend.get("/")                                                                                 # he's online now
    people = c.get("/api/online").get_json()["people"]
    assert any(p["compare"] == f"/compare?b={mate}" for p in people if not p["you"])
    team = c.get(f"/api/teams/{tid}/online").get_json()["people"]
    assert any(p["compare"] == f"/compare?b={mate}" for p in team)
    assert friend.get(f"/compare?a={mate}&b={me}").status_code == 200                              # both in his team
    other = add_profile(c, "stranger", "#X")
    store.update_team(tid, members=[{"pid": mate, "kind": "starter", "user_id": fid}])
    assert friend.get(f"/compare?a={mate}&b={other}").status_code == 404                           # not his to see


def test_radar_overlays_both_and_table_marks_the_lead():
    from nexus.web import compare
    sk = lambda vals: {"skills": [{"name": n, "pct": v} for n, v in zip(("Aim", "Precision", "Movement", "Impact"), vals)]}   # noqa: E731
    r = compare.radar(sk([50, 60, 70, 80]), sk([60, None, 40, 90]))
    assert r["names"] == ["Aim", "Precision", "Movement", "Impact"] and all(r["shapes"])
    assert r["shapes"][1].count(",") == 3 and r["pcts"][1][1] is None          # ungraded: no corner
    assert compare.radar(None, sk([1, 2, 3, 4]))["shapes"][0] == "" and compare.radar(None, None) is None
    A = {"nums": {"kd": 1.2, "acs": 200.0, "kills": 10}}
    B = {"nums": {"kd": 1.0, "acs": 210.0, "kills": 12}}
    t = {x["label"]: x for x in compare.rows_table(A, B)}
    assert t["K/D"]["lead"] == 0 and t["ACS"]["lead"] == 1 and t["Kills"]["lead"] is None
