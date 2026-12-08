"""5.91: Wrapped, the trophy shelf, the season report."""
from helpers import add_profile, setup_admin

from nexus.stats import wrapped as wr
from nexus.stats.games import GameStore


def g(i, won=1, acs=200, agent="Jett", map_="Bind", kills=18):
    return {"match_id": f"m{i}", "started_at": f"2026-0{1 + i % 9}-1{i % 9}T19:00:00+00:00", "won": won, "acs": acs, "agent": agent,
            "map": map_, "kills": kills, "deaths": 12, "rounds": 22, "fk": 2, "shots": [20, 60, 20]}


def test_build():
    rows = [g(i, won=1 if i < 4 else 0, acs=200 + i, kills=10 + i) for i in range(8)] + [g(99, acs=999)]
    rows[-1]["started_at"] = "2025-05-01T19:00:00+00:00"
    w = wr.build(rows, 2026, ["2026-01-02", "2025-12-31"], [{"d": "2026-02-02"}])
    assert w["games"] == 8 and w["wins"] == 4 and w["streak"] == 4 and w["hs"] == 20 and w["best_game"]["acs"] == 207
    assert w["most_kills"]["kills"] == 17 and w["practice_days"] == 1 and w["trainer_runs"] == 1 and w["agents"][0] == ("Jett", 8)
    assert wr.build(rows, 2025) is None and wr.years(rows) == [2026]


def test_pages(app):
    a = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    me = store.user_by_name("manuel")
    pa = add_profile(a, "adv1ce", "#LFT")
    GameStore(store.profile_dir(pa) / "stats" / "games.json").save({"version": 1, "games": {f"m{i}": g(i) for i in range(6)}})
    page = a.get(f"/profiles/{pa}/wrapped").data.decode()
    assert "Wrapped 2026" in page and "6 games" in page
    tid = store.create_team(me.id, "Peek")
    store.update_team(tid, members=[{"pid": pa, "kind": "starter"}])
    a.post(f"/teams/{tid}/trophies", data={"title": "Swiss Cup", "place": "1st", "at": "2026-11-02", "icon": "🥇"})
    assert "Swiss Cup" in a.get(f"/teams/{tid}/trophies").data.decode()
    a.post(f"/teams/{tid}/season-goals", data={"act": "add", "text": "Reach Contender"})
    store.update_team(tid, sync=dict(store.team(tid).sync_info, season_goals=dict(store.team(tid).sync_info["season_goals"], since="2026-01-01")))
    rep = a.get(f"/teams/{tid}/season-report").data.decode()
    assert "Season report" in rep and "Reach Contender" in rep and "Swiss Cup" in rep and "adv1ce" in rep
