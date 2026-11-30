"""4.93: the match review's analysis (stats/matchreview.py): round timeline, first deaths, trades with the distance to
the nearest teammate, ultimates, clutches, and this evening against the last three; on the review evening page and in
its practice items."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from test_web import MATCH_ID, add_profile, app, setup_admin, synthetic  # noqa: E402,F401

from nexus.models import Kill, Match, Player, PlayerLoc, PlayerRound, Round, SpikeEvent  # noqa: E402
from nexus.parse import parse_match  # noqa: E402
from nexus.stats import matchreview as mr  # noqa: E402

ROOT = Path(__file__).parent.parent


def P(pu, team, agent="Jett"):
    return Player(pu, pu.upper(), "T", team, agent, "", "", 0, 0, 0, 0, 0, 0, 0, 0, 0, {})


def K(rnd, t, killer, kt, victim, vt, vx=0.0, vy=0.0, locs=()):
    return Kill(rnd, t, t, killer, kt, victim, vt, [], "Vandal", "Weapon", vx, vy, [PlayerLoc(*x) for x in locs])


def stats(ult=()):
    out = {}
    for pu in ["a", "b", "c", "d", "e"]:
        out[pu] = PlayerRound(pu, "Blue", 0, 0, 0, 0, 0, 3900, 0, "Vandal", "", 0, {}, {"ultimate": 1 if pu in ult else 0})
    return out


def build():
    players = {pu: P(pu, "Blue", "Sova" if pu == "a" else "Jett") for pu in "abcde"}
    players.update({pu: P(pu, "Red", "Raze") for pu in "vwxyz"})
    rounds = []
    # R1: a dies first at 0:10 (b 2 m away trades at 0:11); then it goes 1v2 for e, who loses
    r1 = [K(0, 10000, "v", "Red", "a", "Blue", 0, 0, [("b", "Blue", 200, 0), ("c", "Blue", 3000, 0)]),
          K(0, 11000, "b", "Blue", "v", "Red"),
          K(0, 20000, "w", "Red", "b", "Blue", 0, 0, [("c", "Blue", 5000, 0)]),
          K(0, 21000, "w", "Red", "c", "Blue", 5000, 0, []),
          K(0, 22000, "w", "Red", "d", "Blue", 0, 0, [("e", "Blue", 4000, 0)]),
          K(0, 40000, "x", "Red", "e", "Blue")]
    rounds.append(Round(0, "Red", "Elimination", "", "Blue", None, None, stats(), r1))
    # R2..R11: a dies first every time, never traded; we win the even ones; "a" piles up points, no ult
    for i in range(1, 11):
        ks = [K(i, 5000, "v", "Red", "a", "Blue", 0, 0, [("b", "Blue", 2500, 0)])]
        plant = SpikeEvent("plant", 50000, "A", "b", "Blue", 0, 0) if i == 2 else None
        rounds.append(Round(i, "Blue" if i % 2 == 0 else "Red", "Elimination", "", "Blue", plant, None,
                            stats(ult=("b",) if i == 3 else ()), ks))
    return Match("M", "Lotus", "", "2026-11-28T19:00:00Z", "premier", 0, "eu", players, ["Blue", "Red"],
                 {"Blue": 5, "Red": 6}, rounds, [k for r in rounds for k in r.kills])


def test_analyse():
    an = mr.analyse(build(), "Blue", area=lambda x, y: "A Main" if x < 1000 else "Mid")
    assert an["rounds"] == 11 and an["v"] == mr.V
    # first deaths: a, every round; 6 of 11 lost; at A Main, against Raze
    fd = an["first_deaths"]
    assert fd["rows"][0]["name"] == "A" and fd["rows"][0]["n"] == 11 and fd["rows"][0]["lost"] == 6
    assert fd["rows"][0]["where"] == [("A Main", 11)] and fd["rows"][0]["by"] == [("Raze", 11)]
    assert fd["opening"] == {"won": 0, "lost": 11}
    # trades: R1's first death traded (b 2 m away); the others not, nearest b 25 m -> too far
    tr = an["trades"]
    a = next(r for r in tr["rows"] if r["name"] == "A")
    assert a["deaths"] == 11 and a["traded"] == 1 and a["untraded"] == 10 and a["far"] == 10
    x = next(u for u in tr["untraded"] if u["n"] == 2)
    assert x["near"] == "B" and x["m"] == 25 and x["far"] and x["where"] == "A Main"
    c = next(u for u in tr["untraded"] if u["victim"] == "C")
    assert c["near"] == "" and c["m"] is None                               # nobody of us alive near
    # timeline of R1
    tl = an["timeline"][1]
    lane = next(l for l in tl["lanes"] if l["name"] == "A")
    assert lane["contact"] == 10000 and lane["death"] == 10000 and tl["first"] == 10000 and tl["span"] >= 43000
    assert tl["lanes"][0]["ours"] and not tl["lanes"][-1]["ours"]
    assert an["timeline"][3]["plant"] == 50000 and an["timeline"][3]["plant_ours"]
    # clutches: e 1v4 in R1 (lost)
    cl = an["clutches"]
    assert cl["ours"] == 1 and cl["won"] == 0 and cl["rows"][0]["who"] == "E" and cl["rows"][0]["vs"] == 4
    # ults: b in R4 (round index 3); a has a death a round -> 9 points after R9, flagged from R10
    ul = {r["name"]: r for r in an["ults"]["rows"]}
    assert ul["B"]["used"] == [4] and ul["A"]["used"] == [] and ul["A"]["idle"] == [10, 11] and ul["A"]["left"] == 11
    # practice items: A dies first a lot; few trades
    items = mr.plan_items(an)
    assert items[0]["title"] == "From the review evening: first-death check for A" and "11 of 11 rounds, mostly at A Main, against Raze" in items[0]["detail"]
    assert any(i["title"] == "From the review evening: trade drill" and "nobody within 15 m" in i["detail"] for i in items)


def test_compare():
    def rounds(op_won, untraded, tags):
        return [{"first": {"ours": i < op_won}, "untraded": ["x"] * (1 if i < untraded else 0), "tags": tags if i < 2 else [],
                 "won": True} for i in range(10)]
    cur = {"label": "This one", "rounds": rounds(3, 6, ["opening_lost"])}
    old = [{"label": f"E{i}", "rounds": rounds(6, 2, ["opening_lost"] if i < 2 else [])} for i in range(3)]
    c = mr.compare(cur, old)
    assert c["cols"] == ["This one", "E0", "E1", "E2"] and c["n"] == 4
    op = next(r for r in c["rows"] if r["key"] == "opening")
    assert op["values"] == [30, 60, 60, 60] and op["trend"] == "worse"
    un = next(r for r in c["rows"] if r["key"] == "untraded")
    assert un["values"][0] == 0.6 and un["trend"] == "worse"
    assert c["back"] == [{"tag": "opening_lost", "text": "opening duels lost", "in": 3}]


def test_page(app):  # noqa: F811 (fixture)
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    m = parse_match(json.loads((store.data_dir / "cache" / "matches" / f"{MATCH_ID}.json").read_text()))
    side = m.teams[0]
    ours = [p for p in m.players.values() if p.team == side][:2]
    pids = [add_profile(c, name=p.name, tag="#" + p.tag) for p in ours]
    uid = store.user_by_name("manuel").id
    tid = store.create_team(uid, "Squad")
    store.update_team(tid, members=[{"pid": pid, "kind": "starter", "puuid": p.puuid} for pid, p in zip(pids, ours)],
                      maps=[m.map_name])
    evs = [c.post(f"/teams/{tid}/review-evening", data={"match_id": MATCH_ID}).headers["Location"].rstrip("/").split("/")[-1]
           for _ in range(2)]
    page = c.get(f"/teams/{tid}/review-evening/{evs[1]}").data.decode()
    assert 'id="analysis"' in page and "First deaths" in page and "Ultimates" in page and "Clutches" in page
    assert 'id="tlc"' in page and "Compared" in page                    # the earlier evening of the same match
    boot = json.loads(page.split('id="ev-boot">')[1].split("</script>")[0])
    assert boot["timeline"] and "lanes" in boot["timeline"]["1"]
    d = store.data_dir / "teams" / str(tid) / "evenings"
    assert (d / f"{evs[1]}.review.json").exists()
    # the evening list doesn't take the analysis for an evening; deleting removes it
    assert c.get(f"/teams/{tid}/review-evening").status_code == 200
    c.post(f"/teams/{tid}/review-evening/{evs[1]}/delete")
    assert not (d / f"{evs[1]}.review.json").exists()


def test_version():
    import nexus
    assert tuple(map(int, nexus.__version__.split("."))) >= (4, 93, 0)
    assert "renderTimeline" in (ROOT / "nexus/web/static/evening.js").read_text()
