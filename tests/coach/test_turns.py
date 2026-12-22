"""5.140.0: how matches turn (stats/turns.py): thrown rounds, tipping scores and the moments for a timeout."""
from types import SimpleNamespace as NS

from helpers import add_profile, setup_admin

from nexus.stats import turns as tn


def _k(t, victim):
    return NS(t_round_ms=t, victim=victim)


def _match(won, kills=None, mid="m", at="2026-12-20T20:00:00Z", me="me"):
    ps = [NS(puuid=p, name=p.upper(), team="Red") for p in (me, "a", "b", "c", "d")]
    rounds = [NS(winning_team="Red" if w else "Blue", number=i + 1, plant=None, kills=(kills or {}).get(i, []), side_of=lambda t: "attack")
              for i, w in enumerate(won)]
    r = sum(won)
    return NS(match_id=mid, map_name="Haven", started_at=at, rounds=rounds, team_rounds_won={"Red": r, "Blue": len(won) - r},
              players_on=lambda t: ps, team_of=lambda p: "Red")


def test_a_thrown_round_and_who_died_next():
    up = [_k(1000, "x"), _k(2000, "y"), _k(9000, "me"), _k(20000, "a")]            # 5v3, then two of ours, far apart
    fast = [_k(1000, "x"), _k(2000, "y"), _k(9000, "a"), _k(10000, "b")]
    x = tn.one(_match([0, 0, 1] + [0] * 11, {0: up, 1: fast, 2: up}), "Red", "me")
    assert x["up"] == 3 and [t["round"] for t in x["thrown"]] == [1, 2]             # round 3 was won: not thrown
    a, b = x["thrown"]
    assert a["best"] == "5v3" and a["me_first"] and a["why"] == "you died one after the other"
    assert not b["me_first"] and b["first"] == "A" and b["why"] == "two or more died within 4 seconds"
    assert tn.one(_match([1, 1, 1, 1, 1, 0]), "Red") is None                        # Swiftplay: other rules


def test_tipping_scores_and_timeouts():
    lost = [1] * 8 + [0] * 5 + [1] * 3 + [0] * 8                                    # 8–0, then lost 11–13
    win = [1] * 13 + [0] * 3
    ms = [tn.one(_match(lost, mid=f"l{i}"), "Red") for i in range(3)] + [tn.one(_match(win, mid=f"w{i}"), "Red") for i in range(3)]
    d = tn.analyse(ms)
    assert next(x for x in d["leads"] if x["lead"] == 7) == {"lead": 7, "n": 6, "won": 3, "share": 0.5}
    assert d["behind"] == [] and any("still lost 3 of 6" in line for line in d["lines"])
    t = d["timeouts"][0]
    assert (t["run"], t["round"], t["score"], t["before"], t["final"]) == (8, 19, "11–8", "11–5", "11–13")
    assert d["runs"]["n"] > 0 and d["runs"]["lost"] > d["runs"]["base"]
    assert tn.analyse([]) is None


def test_the_page(app):
    c = setup_admin(app)
    pid = add_profile(c)
    page = c.get(f"/profiles/{pid}/rounds")
    assert page.status_code == 200 and 'id="tip"' not in page.get_data(as_text=True)
