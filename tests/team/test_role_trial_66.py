"""5.66: the role swap week (two players swap roles for 7 days, then keep or go back) and roles over the season."""
from datetime import date, timedelta

from helpers import add_profile, setup_admin
from test_roles_day_by_day import row

from nexus.stats import roledays as rd
from nexus.stats import roletrial as rtl
from nexus.stats.games import GameStore


def _iso(d: date, mid: str, **kw):
    r = row(d.day, mid, month=d.month, **kw)
    r["started_at"] = f"{d.isoformat()}T19:00:00+00:00"
    return r


def test_window_and_player():
    start = date(2026, 11, 20)
    before = [_iso(start - timedelta(days=i), f"b{i}", style="entry") for i in range(2, 8)]
    during = [_iso(start + timedelta(days=i), f"d{i}", agent="Cypher", style="lurk") for i in range(4)]
    assert len(rtl.window(before + during, start, start + timedelta(days=6))) == 4
    p = rtl.player(before + during, start, start + timedelta(days=6), "Lurker", "Entry")
    assert p["before"]["games"] == 6 and p["during"]["games"] == 4
    assert p["fit_new_during"] is not None and p["fit_new_before"] is not None
    assert p["fit_new_during"] > p["fit_new_before"]


def test_verdict():
    g = lambda n, win=0.5, kast=0.7: {"games": n, "win": win, "kast": kast}   # noqa: E731
    p = lambda b, d, nb=50, nd=50: {"before": b, "during": d, "fit_new_before": nb, "fit_new_during": nd}  # noqa: E731
    assert rtl.verdict(p(g(10), g(1)), p(g(10), g(5)), g(10), g(5))["call"] == "wait"
    v = rtl.verdict(p(g(10), g(5), 40, 60), p(g(10), g(5), 40, 55), g(10, 0.4), g(5, 0.7))
    assert v["call"] == "keep" and any(w.startswith("a: fits the new role better") for w in v["why"])
    v = rtl.verdict(p(g(10, kast=0.8), g(5, kast=0.6), 60, 40), p(g(10), g(5)), g(10, 0.6), g(5, 0.2))
    assert v["call"] == "back"
    assert rtl.verdict(p(g(10), g(5)), p(g(10), g(5)), g(10), g(5))["call"] == "wait"


def test_team_games():
    d = date(2026, 11, 20)
    shared = [_iso(d, "m1"), _iso(d, "m2")]
    rows = {1: shared, 2: shared, 3: [_iso(d, "m1")], 4: [_iso(d, "solo")]}
    assert rtl.team_games(rows, d, d)["games"] == 1          # only m1 has 3 of us


def test_season():
    today = date(2026, 11, 30)
    m = {"label": "A", "kind": "starter", "assigned": ["Entry"],
         "rows": [_iso(today - timedelta(days=1), "x", agent="Cypher", style="lurk"), _iso(today - timedelta(days=15), "y")]}
    s = rd.season([m, {"label": "B", "kind": "sub", "assigned": [], "rows": []}], today=today, weeks=4)
    assert len(s["weeks"]) == 4 and s["weeks"][-1] == "2026-11-30"
    assert len(s["rows"]) == 1
    cells = s["rows"][0]["cells"]
    assert cells[-1] is None and cells[-2]["role"] == "Lurker" and cells[-3] is None and cells[-4]["role"] == "Entry"
    assert cells[-2]["games"] == 1


def test_pages(app):
    a = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    me = store.user_by_name("manuel")
    pa, pb = add_profile(a, "adv1ce", "#LFT"), add_profile(a, "Mate", "#EU1")
    tid = store.create_team(me.id, "Peek")
    store.update_team(tid, members=[{"pid": pa, "kind": "starter", "roles": ["Entry"]},
                                    {"pid": pb, "kind": "starter", "roles": ["Lurker", "Anchor"]}])
    today = date.today()
    for pid, style in ((pa, "entry"), (pb, "lurk")):
        rows = [_iso(today - timedelta(days=i), f"{pid}-{i}", style=style) for i in range(1, 6)]
        GameStore(store.profile_dir(pid) / "stats" / "games.json").save({"version": 1, "games": {r["match_id"]: r for r in rows}})
    page = a.get(f"/teams/{tid}/roles").data.decode()
    assert 'id="trial"' in page and "Start the swap week" in page
    url = f"/teams/{tid}/roles/trial"
    assert a.post(url, data={"act": "start", "a": pa, "b": pa}).status_code == 302
    assert "role_trial" not in store.team(tid).sync_info
    assert a.post(url, data={"act": "start", "a": "x", "b": pb}).status_code == 400
    a.post(url, data={"act": "start", "a": pa, "b": pb})
    t = store.team(tid)
    tr = t.sync_info["role_trial"]
    assert tr["a_roles"] == ["Entry"] and tr["end"] == (today + timedelta(days=6)).isoformat()
    roles = {m["pid"]: m["roles"] for m in t.member_list}
    assert roles[pa] == ["Lurker"] and roles[pb] == ["Entry", "Anchor"]
    page = a.get(f"/teams/{tid}/roles").data.decode()
    sec = page.split('id="trial"', 1)[1].split("</section>", 1)[0]
    assert "Role swap week" in sec and "7 days left" in sec and "Keep the swap" in sec and "Not clear yet" in sec
    a.post(url, data={"act": "back"})
    t = store.team(tid)
    assert "role_trial" not in t.sync_info and t.sync_info["role_trials"][0]["result"] == "back"
    assert {m["pid"]: m["roles"] for m in t.member_list} == {pa: ["Entry"], pb: ["Lurker", "Anchor"]}
    a.post(url, data={"act": "start", "a": pa, "b": pb})
    a.post(url, data={"act": "keep"})
    assert {m["pid"]: m["roles"][0] for m in store.team(tid).member_list} == {pa: "Lurker", pb: "Entry"}
    assert a.post(url, data={"act": "keep"}).status_code == 400
    days = a.get(f"/teams/{tid}/roles/days").data.decode()
    assert 'id="season"' in days and "Roles over the season" in days
