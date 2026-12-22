"""5.138.0: a warm-up from the last day's mistakes, and one chart for "does your training show in matches?"."""
import re
from datetime import date, timedelta
from types import SimpleNamespace as NS

from helpers import add_profile, setup_admin

from nexus.stats import lastday as ld
from nexus.stats import trainingeffect as te


def _kill(t, killer, victim, m, weapon="Vandal", kind="Weapon"):
    k = NS(t_round_ms=t, killer=killer, victim=victim, killer_team="Red" if killer == "me" else "Blue",
           victim_team="Red" if victim == "me" else "Blue", weapon=weapon, weapon_type=kind, victim_x=0.0, victim_y=0.0)
    k.loc_of = lambda p: NS(x=m * 100.0, y=0.0)
    return k


def _match(rounds):
    return NS(players={"me": NS(team="Red")}, rounds=[NS(kills=ks) for ks in rounds])


def test_duels_and_what_is_not_one():
    m = _match([[_kill(1000, "me", "a", 5), _kill(3000, "b", "me", 30)],
                [_kill(1000, "b", "me", 8, "Hunter's Fury", "Ability")], [_kill(9000, "x", "y", 9)]])
    assert ld.duels(m, "me") == [{"won": True, "m": 5.0, "first": True, "after": False},
                                 {"won": False, "m": 30.0, "first": False, "after": True}]
    assert ld.duels(m, "someone") == []


def _day(tmp_path, matches, hs=0.3):
    (tmp_path / "matches").mkdir(exist_ok=True)
    rows = []
    for i, (day, m) in enumerate(matches):
        (tmp_path / "matches" / f"m{i}.json").write_text("x" * (i + 1))
        rows.append({"match_id": f"m{i}", "source": "full", "started_at": f"{day}T18:00:00Z", "kills": 10, "deaths": 10})
    by = {f"m{i}": m for i, (_, m) in enumerate(matches)}
    return ld.analyse(rows, tmp_path, "me", lambda f: by[f.stem])


def test_the_costliest_mistakes_of_the_last_day(tmp_path):
    bad = _match([[_kill(1000, "b", "me", 5)]] * 5 + [[_kill(1000, "me", "b", 30)]])
    old = _match([[_kill(1000, "b", "me", 40)]] * 9)
    a = _day(tmp_path, [("2026-12-19", old), ("2026-12-21", bad)])
    assert a["day"] == "2026-12-21" and a["games"] == 1 and a["duels"] == 6
    assert [t["id"] for t in a["topics"]] == ["close", "first"]                      # not the long duels of the 19th
    assert a["topics"][0]["text"] == "You lost 5 of 5 duels under 10 m."
    p = ld.plan(a, [])
    assert p["kind"] == "warmup" and p["leveled"] and 9 <= sum(i["seconds"] + 5 for i in p["items"]) / 60 <= 10.5
    ids = [i["id"] for i in p["items"]]
    assert set(ids[2:]) <= set(ld.TOPICS["close"]) | set(ld.TOPICS["first"])
    assert not any(x == y for x, y in zip(ids, ids[1:]))


def test_a_good_day_needs_no_special_warmup(tmp_path):
    good = _match([[_kill(1000, "me", "b", 5)]] * 5)
    a = _day(tmp_path, [("2026-12-21", good)])
    assert a["topics"] == [] and ld.plan(a, []) is None and ld.analyse([], tmp_path, "me", None) is None


def _weeks(better: float):
    today, runs, rows = date(2026, 12, 20), [], []
    for w in range(8):
        d = today - timedelta(weeks=w)
        trained = w % 2 == 0
        if trained:
            runs += [{"s": "flick_mid", "d": d.isoformat(), "acc": 0.6, "hits": 24, "shots": 40, "ms": 450, "score": 900}] * 20
        k = 15 * (better if trained else 1)
        rows += [{"source": "stored", "started_at": f"{d.isoformat()}T18:00:00Z", "kills": k, "deaths": 15, "rounds": 20}] * 4
    return te.overview(runs, rows, today=today)


def test_one_chart_on_one_scale():
    up, same = _weeks(1.3), _weeks(1.0)
    assert up["verdict"] == "up" and up["diff"] > 15 and up["trained"] == up["rest"] == 4
    assert same["verdict"] == "same"
    assert up["weeks"][-1]["rounds"] == 20
    c = te.overview_chart(up)
    assert len(c["points"]["match"]) == 8 and len(c["points"]["train"]) == 4
    assert te.overview([], [], today=date(2026, 12, 20))["verdict"] is None
    assert te.overview_chart(te.overview([], [])) is None


def test_pages(app):
    c = setup_admin(app)
    pid = add_profile(c)
    assert 'id="tr-show"' not in c.get(f"/profiles/{pid}/trainer").get_data(as_text=True)      # nothing trained yet
    c.post(f"/profiles/{pid}/trainer/runs", json={"scenario": "six_shot", "score": 900, "seconds": 45, "hits": 30, "shots": 40, "ms": 400},
           headers={"Origin": "http://localhost"})
    page = c.get(f"/profiles/{pid}/trainer?plan=yesterday").get_data(as_text=True)
    assert "Too early to say." in page and re.search(r'id="tr-more" >', page)
    assert "From your last matches" in c.get(f"/profiles/{pid}/today").get_data(as_text=True)
