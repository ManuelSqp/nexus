"""5.49: Roles day by day: what everyone played and like which role each day, their numbers against their usual,
the roles they do best in over the days, role switches that fit better, and the fit now against 30 days ago."""
import json
from datetime import date
from pathlib import Path

from helpers import add_profile, setup_admin

from nexus.stats import roledays as rd
from nexus.stats.games import ROW_VERSION, GameStore
from nexus.stats.teamroles import PRIMARY

ROOT = Path(__file__).parents[2]


def row(day, mid, agent="Jett", won=1.0, style="entry", kast=15, month=11):
    """A game with round data that looks like an entry, a lurker or an anchor."""
    entry, lurk, anchor = style == "entry", style == "lurk", style == "anchor"
    return {
        "match_id": mid, "started_at": f"2026-{month:02d}-{day:02d}T19:00:00+00:00", "queue": "competitive",
        "map": "Ascent", "agent": agent, "won": won, "score": "13-9", "rounds": 24,
        "kills": 18, "deaths": 15, "assists": 4, "acs": 230.0 if entry else 190.0, "source": "full", "v": ROW_VERSION,
        "fk": 4 if entry else 1, "fd": 3 if entry else 1, "kast": kast, "adr": 140.0, "traded_deaths": 2,
        "sides": {"attack": [12, 7], "defense": [12, 6]},
        "openings": [["attack", "A", 1]] * (4 if entry else 0) + [["defense", "B", 0]],
        "deaths_at": [], "kills_at": [], "trade_kills": 2,
        "op_rounds": 0, "op_kills": 0,
        "first_in": {"attack": 6 if entry else 1, "defense": 2},
        "survived": {"attack": 3, "defense": 8 if anchor else 3},
        "iso": {"attack": [10, 6 if lurk else 1, 8, 5 if lurk else 1], "defense": [8, 1, 7, 1]},
        "def_zones": ["B"] * (8 if anchor else 2) + ["A"] * (0 if anchor else 2),
        "own_agents": [], "opp_agents": [], "shots": [10, 40, 5], "duels": [], "clutch": {},
        "retake": [0, 0], "postplant": [0, 0], "tier": "", "patch": "", "own_tier": 0, "opp_tier": 0,
        "no_util": None, "casts": None, "econ": [], "mates": []}


def adv1ce_rows():
    """Entry on four days (KAST 58 %, 1 of 4 won), Lurker on four days (KAST 83 %, 3 of 4 won)."""
    rows = [row(d, f"e{d}", "Jett", 1.0 if d == 2 else 0.0, "entry", kast=14) for d in (2, 3, 4, 5)]
    rows += [row(d, f"l{d}", "Cypher", 0.0 if d == 9 else 1.0, "lurk", kast=20) for d in (6, 7, 8, 9)]
    return rows


def test_played_like_and_tendencies():
    assert rd.played_like([row(2, "a", style="entry")])["role"] == "Entry"
    assert rd.played_like([row(2, "a", "Cypher", style="lurk")])["role"] == "Lurker"
    assert rd.played_like([row(2, "a", "Killjoy", style="anchor")])["role"] == "Anchor"
    assert rd.played_like([{**row(2, "a"), "source": "basic"}]) is None
    from nexus.stats.teamroles import metrics
    usual = metrics([row(d, f"e{d}") for d in range(2, 9)])
    day = metrics([row(9, "x", "Cypher", style="lurk")])
    t = rd.tendencies(day, usual)
    assert t and any(x.startswith("fought far from the team more than usual (") for x in t)
    assert any(x.startswith("less often first in on attack than usual") for x in t)
    assert rd.tendencies(usual, usual) == []


def test_perf():
    p = rd.perf([row(2, "a", won=1.0, kast=18), row(3, "b", won=0.0, kast=12)])
    assert p["games"] == 2 and p["wins"] == 1 and p["win"] == 0.5 and p["kast"] == 30 / 48
    assert p["acs"] == 230 and round(p["kd"], 2) == 1.2 and p["fk"] == 8 and p["fd"] == 6
    assert rd.perf([]) == {"games": 0}


def test_days_by_role_and_verdict():
    a = {"label": "adv1ce", "pid": 1, "kind": "starter", "rows": adv1ce_rows(), "assigned": ["Entry", "IGL"]}
    b = {"label": "Mate", "pid": 2, "kind": "starter", "assigned": [],
         "rows": [row(d, f"e{d}" if d < 6 else f"m{d}", "Killjoy", 0.0 if d < 6 else 1.0, "anchor", kast=19) for d in (3, 4, 5, 7)]}
    checkins = {"e3": {"1": {"caller": 2, "comms": 4, "mood": 5}, "2": {"caller": 2, "comms": 3, "mood": 4}}}
    days = rd.days([a, b], checkins, {1: "adv1ce", 2: "Mate"})
    assert [d["day"] for d in days][:2] == [date(2026, 11, 9), date(2026, 11, 8)] and len(days) == 8
    d3 = next(d for d in days if d["day"] == date(2026, 11, 3))
    assert d3["together"] == {"games": 1, "wins": 0, "losses": 1}
    assert (d3["comms"], d3["mood"], d3["caller"]) == (3.5, 4.5, "Mate")
    pa = next(p for p in d3["players"] if p["label"] == "adv1ce")
    assert pa["like"]["role"] == "Entry" and pa["assigned"] == "Entry" and pa["agents"][0]["agent"] == "Jett"
    assert pa["agents"][0]["role"] == "Duelist" and pa["together"] == 1 and pa["perf"]["games"] == 1
    d8 = next(d for d in days if d["day"] == date(2026, 11, 8))
    assert [p["label"] for p in d8["players"]] == ["adv1ce"] and d8["players"][0]["like"]["role"] == "Lurker"
    assert d8["together"]["games"] == 0 and d8["comms"] is None
    assert len(rd.days([a, b], None, limit=3)) == 3
    br = rd.by_role(a)
    assert br["main"] == "Entry" and br["roles"]["Entry"]["days"] == 4 and br["roles"]["Lurker"]["days"] == 4
    v = br["verdict"]
    assert v["role"] == "Lurker" and v["from"] == "Entry" and v["better"]["kast"] > v["now"]["kast"]
    # too few days in the other role: no verdict
    a3 = {**a, "rows": a["rows"][:6]}
    assert rd.by_role(a3)["verdict"] is None
    # no role set: the role played on most days is the main one
    assert rd.by_role({**b, "assigned": []})["main"] == "Anchor"


def test_swaps():
    def sc(**kw):
        return {r: {"score": kw.get(r.replace(" ", "_"), 30), "evidence": [f"{r} ev1", f"{r} ev2", "x"]} for r in PRIMARY + ["Operator", "IGL", "Flex"]}
    ps = [{"label": "A", "role": "Entry", "scores": sc(Entry=40, Lurker=80)},
          {"label": "B", "role": "Lurker", "scores": sc(Entry=75, Lurker=45)},
          {"label": "C", "role": "Anchor", "scores": sc(Anchor=70)},
          {"label": "D", "role": None, "scores": sc()}]
    out = rd.swaps(ps)
    assert len(out) == 1
    s = out[0]
    assert (s["a"], s["a_to"], s["b"], s["b_to"], s["gain"]) == ("A", "Lurker", "B", "Entry", 70)
    assert s["a_fit"] == (40, 80) and s["b_fit"] == (45, 75)
    assert s["why"] == [("A", ["Lurker ev1", "Lurker ev2"]), ("B", ["Entry ev1", "Entry ev2"])]
    assert rd.swaps([{**p, "scores": sc()} for p in ps]) == []          # nothing to gain


def test_fit_trend():
    old = [row(d, f"o{d}", style="entry", month=10) for d in range(1, 11)]
    new = [row(d, f"n{d}", "Cypher", style="lurk", month=11) for d in range(20, 30)]
    tr = rd.fit_trend(old + new, today=date(2026, 11, 30))
    assert set(tr) == set(PRIMARY + ["Operator"])
    assert tr["Lurker"][0] > tr["Lurker"][1] + 10 and tr["Entry"][0] < tr["Entry"][1] - 10
    assert rd.fit_trend(new, today=date(2026, 11, 30)) is None        # nothing from 30 days ago


def test_page(app):
    a = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    me = store.user_by_name("manuel")
    pa, pb = add_profile(a, "adv1ce", "#LFT"), add_profile(a, "Mate", "#EU1")
    tid = store.create_team(me.id, "Peek")
    store.update_team(tid, members=[{"pid": pa, "kind": "starter", "roles": ["Entry"]},
                                    {"pid": pb, "kind": "starter", "roles": ["Lurker"]}])
    rows_b = [row(d, f"e{d}", "Killjoy", 1.0, "entry", kast=19) for d in (3, 4, 5, 6, 7)]
    for pid, rows in ((pa, adv1ce_rows()), (pb, rows_b)):
        GameStore(store.profile_dir(pid) / "stats" / "games.json").save({"version": 1, "games": {r["match_id"]: r for r in rows}})
    assert f"/teams/{tid}/roles/days" in a.get(f"/teams/{tid}/roles").data.decode()
    page = a.get(f"/teams/{tid}/roles/days").data.decode()
    assert 'id="day-by-day"' in page and 'id="over-the-days"' in page
    assert "Monday" in page and "09.11.2026" in page and "may fit better than" in page
    sec = page.split('id="role-switches"', 1)[1].split("</section>", 1)[0]
    assert "→ <b>Lurker</b>" in sec and "→ <b>Entry</b>" in sec
    assert a.get(f"/teams/{tid}/roles/days?days=30").status_code == 200
    assert a.get(f"/teams/{tid}/roles/days?days=x").status_code == 200
    # an empty team
    tid2 = store.create_team(me.id, "Empty")
    assert "No games yet." in a.get(f"/teams/{tid2}/roles/days").data.decode()


def test_texts_and_version():
    import nexus
    de = json.loads((ROOT / "nexus/i18n/de.json").read_text())
    for k in ("Roles day by day", "Day by day", "Played like", "Role switches worth trying", "Over the days",
              "may fit better than", "fought far from the team more than usual (#%, usually #%)",
              "Different from usual", "# games together", "Fit now (# days ago):"):
        assert k in de and "ß" not in de[k], k
    assert tuple(map(int, nexus.__version__.split("."))) >= (5, 49, 0)
    assert "## 5.49.0" in (ROOT / "CHANGELOG.md").read_text()
