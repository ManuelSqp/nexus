"""Home as a player profile: the match score on game rows (stats/power.py), the header, the rating card with the
W/L strip, and the match history by day with each game's coaching state."""
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).parents[1]))
from helpers import add_profile, setup_admin  # noqa: E402

from nexus.pipeline import load_match_from_file  # noqa: E402
from nexus.stats import games, power  # noqa: E402


def _rows(synthetic):
    m = load_match_from_file(synthetic["match"])
    full = games.row_from_match(m, m.find_player("adv1ce", "LFT").puuid, None)
    stored = {"match_id": "old-1", "started_at": "2026-01-02T20:00:00Z", "queue": "competitive", "map": "Bind",
              "agent": "Jett", "won": 0.0, "score": "9-13", "rounds": 22, "kills": 12, "deaths": 16, "assists": 3,
              "acs": 190.0, "source": "stored"}
    return full, stored


def test_rows_carry_the_match_score(synthetic):
    full, _ = _rows(synthetic)
    pw = full["power"]
    assert full["v"] == games.ROW_VERSION == 14 and pw["rounds"] > 0
    assert abs(sum(pw["parts"].values()) - pw["score"]) < 0.05           # the score is the sum of its parts
    assert set(pw["parts"]) <= {"kill", "first kill", "trade kill", "died", "first death", "died untraded",
                                "survived", "planted", "defused", "round won", "assist"}


def test_home_shows_the_profile(app, synthetic, monkeypatch):
    c = setup_admin(app)
    pid = add_profile(c)
    full, stored = _rows(synthetic)
    sr = app.extensions["nexus"]["stats"]
    sr.games(pid).save({"version": 1, "updated": "2026-12-10T18:00:00+00:00", "puuid": "",
                        "games": {full["match_id"]: full, "old-1": stored}})
    page = c.get("/").data.decode()
    assert 'class="pf"' in page and "adv1ce" in page and f'action="/profiles/{pid}/stats/import"' in page
    assert "Last games" in page and "Last updated" in page and 'class="pf-wl"' in page
    assert f'href="/profiles/{pid}/coach/{full["match_id"]}">Coach it' in page        # a full match can be coached
    assert "/coach/old-1" not in page and ">–</b>" in page                            # a summary row: no score
    rate = power.row_rating(full)
    assert rate and "<b>%d</b><span class=\"li-s\">%s</span>" % (rate["rating"], power.place_text(rate)) in page
    # a coached match links its report instead
    store = app.extensions["nexus"]["store"]
    monkeypatch.setattr(store, "jobs", lambda p, n=50: [SimpleNamespace(match_id=full["match_id"], status="done", id="j1", json_path="")])
    page = c.get(f"/?p={pid}").data.decode()
    assert 'href="/jobs/j1/report"' in page and "Coach it" not in page
    assert "Your players" in page                                                     # the rest of Home stays


def test_rating_is_against_the_lobby():
    assert power.rating(50, [50] * 9) == {"rating": 500, "place": 1, "of": 10}          # an average game: 500
    r = power.rating(60, [50] * 9)                                                     # 10 points above the lobby
    assert r["rating"] == 500 + power.RATING_STEP * 9 and r["place"] == 1
    assert power.rating(40, [50, 60, 45, 30, 20])["place"] == 4
    assert power.rating(0, [100] * 9)["rating"] == 0 and power.rating(100, [0] * 9)["rating"] == 1000   # clamped
    assert power.rating(50, [50, 50]) is None and power.rating(None, [50] * 9) is None             # too few, no score
    assert [power.place_text({"place": n, "of": 10}) for n in (1, 2, 3, 4, 10)] == \
        ["1st of 10", "2nd of 10", "3rd of 10", "4th of 10", "10th of 10"]


def test_score_summary_averages_ratings_and_compares():
    lo, hi = power.LOW, power.HIGH                                    # 0 and 100 points

    def row(power_, peer):
        return {"power": {"score": power_, "rounds": 20}, "peers": [[15] + [0] * 9 + [peer]] * 9}
    mid = (lo + hi) / 2                                                  # 50 points
    rows = [row(mid, 40)] * 3 + [row(mid, 50)] * 5                     # newest first
    s = power.summary(rows, n=3, min_before=3)
    assert s["score"] == power.rating(50, [40] * 9)["rating"] == 680 and s["games"] == 3 and s["before"] == 3
    assert s["change"] == 180 and s["mid"] == 500
    s = power.summary([row(mid, 50), {"power": None}, {}, {"power": {"score": mid}}], n=20)
    assert s["score"] == 500 and s["games"] == 1 and s["change"] is None   # rows without a lobby: left out
    assert power.summary([{"power": None}]) is None


def test_assists_count_in_the_round_score():
    from nexus.timeline import Event, TRound
    team_of = {"me": "A", "m2": "A", "e1": "B", "e2": "B"}
    tr = TRound(number=1, winner="A", attackers="A", result="Elimination", buys={}, credits={})
    tr.events = [Event(10, "kill", "m2", "e1", team="A", helpers=("me",)), Event(20, "kill", "me", "e2", team="A")]
    val, parts = power.round_power(tr, "me", team_of)
    assert ("1 assist", power.WEIGHTS["assist"]) in parts and "assist" == power.part_key("2 assists")
    tr.events[0] = Event(10, "kill", "m2", "e1", team="A")                       # the same round without the assist
    assert power.round_power(tr, "me", team_of)[0] == round(val - power.WEIGHTS["assist"], 2)


def test_home_score_and_agents(app, synthetic):
    c = setup_admin(app)
    pid = add_profile(c)
    full, stored = _rows(synthetic)
    app.extensions["nexus"]["stats"].games(pid).save({"version": 1, "updated": "", "puuid": "",
                                                      "games": {full["match_id"]: full, "old-1": stored}})
    page = c.get("/").data.decode()
    assert "Your score" in page and '<div class="pf-score"><b>%d</b>' % power.row_rating(full)["rating"] in page and "(an early sign)" in page
    assert "500 is the lobby's average" in page and "/100" not in page
    assert "Top agents" in page and f'<b>{full["agent"]}</b>' in page


def test_home_order_profile_then_week(app, synthetic):
    c = setup_admin(app)
    pid = add_profile(c)
    store = app.extensions["nexus"]["store"]
    tid = store.create_team(store.user_by_name("manuel").id, "Squad")
    store.update_team(tid, members=[{"pid": pid, "kind": "starter"}])
    page = c.get("/").data.decode()
    # 5.121: now (warm-up, quiz) and this week first, then how you play, then the last games
    assert (page.index('class="pf"') < page.index('aria-label="Today"') < page.index('aria-label="Squad this week"')
            < page.index('aria-label="Last games"'))                       # no games yet: no "How you play"
    assert "Recent reports" not in page and "Last report" not in page and "streak" in page


def test_points_scale():
    assert power.points(power.LOW) == 0 and power.points(power.HIGH) == 100 and round(power.BASE) == 36
    assert power.points(-5) == 0 and power.points(9) == 100 and power.points(9, clamp=False) > 100
    assert power.points(None) is None


def test_player_card_banner_and_level(app, synthetic):
    c = setup_admin(app)
    pid = add_profile(c)
    sr = app.extensions["nexus"]["stats"]
    sr.games(pid).save({"version": 1, "updated": "", "puuid": "pu-1", "games": {}})
    card = "9fb348bc-41a0-91ad-8a3e-818035c4e561"

    class Client:
        def _get(self, path):
            assert path.endswith("/pu-1")
            return {"data": {"card": card.upper(), "account_level": 469}}
    sr.save_account(pid, Client())
    assert sr.games(pid).load()["account"] == {"card": card, "level": 469}
    page = c.get("/").data.decode()
    assert f'src="/card-art/{card}/small"' in page and f'src="/card-art/{card}/wide"' in page and ">469</span>" in page
    sr._accounts[pid] = {"card": {"id": "../../etc", "small": "x"}, "account_level": 5}   # not a card id: no banner
    sr.save_account(pid, Client())
    assert sr.games(pid).load()["account"]["card"] == "" and "/card-art/" not in c.get("/").data.decode()
    assert c.get("/card-art/not-a-card/small").status_code == 404
    assert c.get(f"/card-art/{card}/huge").status_code == 404


def test_overview_numbers_and_changes():
    from nexus.web.home import overview

    def g(won, kills):
        return {"won": won, "kills": kills, "deaths": 15, "assists": 5, "rounds": 22, "acs": 200.0, "adr": 140.0,
                "shots": [20, 70, 10], "source": "stored"}
    rows = [g(1.0, 20)] * 20 + [g(0.0, 15)] * 6
    ov = overview(rows)
    t = {x["label"]: x for x in ov["tiles"]}
    assert ov["games"] == 20 and ov["before"] == 6 and ov["wins"] == 20
    assert t["K/D"]["value"] == "1.33" and t["K/D"]["up"] is True and t["K/D"]["change"] == "0.33"
    assert t["Headshot %"]["value"] == "20.0 %" and t["Headshot %"]["up"] is None      # unchanged: no arrow
    assert t["Kills"]["change"] is None and "KAST" not in t                            # counts: no arrow; no KAST data
    assert overview(rows[:24])["before"] == 0 and overview([]) is None                 # under 5 games before: no arrows


def test_home_power_graph_is_the_skill_radar(app, synthetic):
    c = setup_admin(app)
    pid = add_profile(c)
    full, _ = _rows(synthetic)
    sr = app.extensions["nexus"]["stats"]
    sr.games(pid).save({"version": 1, "updated": "", "puuid": "", "games": {full["match_id"]: full}})
    assert 'id="skills"' not in c.get("/").data.decode()            # nobody of your rank to grade against yet
    tier = full["tier"]
    from nexus.stats.rank import tier_id
    t = tier_id(tier)
    others = {f"g{i}": {"match_id": f"g{i}", "source": "full", "queue": "competitive", "rounds": 20, "won": 1.0,
                        "started_at": "2026-01-01T00:00:00Z", "map": "Bind", "agent": "Jett", "kills": 1, "deaths": 1,
                        "assists": 1, "acs": 1.0, "score": "13-1", "kast": 14, "fk": 1, "fd": 1,
                        "peers": [[t, 150 + i, 0.7, 0.7, 0.3, 140.0, 0.2, 0.7, 1, 1, 50]]} for i in range(40)}
    sr.games(pid).save({"version": 1, "updated": "", "puuid": "", "games": {full["match_id"]: {**full, "queue": "competitive"},
                                                                            **others}})
    page = c.get("/").data.decode()
    assert '<section class="panel pf-graph sk" id="skills">' in page and "<h2>Power graph</h2>" in page
    assert 'class="sk-shape"' in page and "ranked games, each graded against" in page and ">Aim<" in page


def test_scoreboard_opens_from_the_history(app, synthetic):
    c = setup_admin(app)
    pid = add_profile(c)
    full, stored = _rows(synthetic)
    app.extensions["nexus"]["stats"].games(pid).save({"version": 1, "updated": "", "puuid": "",
                                                      "games": {full["match_id"]: full, "old-1": stored}})
    page = c.get("/").data.decode()
    url = f"/profiles/{pid}/games/{full['match_id']}/scoreboard"
    assert f'<details class="pf-g" data-sb="{url}">' in page and '<details class="pf-g" data-sb="">' in page
    sb = c.get(url).data.decode()
    assert sb.count('class="pf-sbt"') == 2 and "Your team" in sb and "Enemy team" in sb
    assert sb.count('<tr class="pf-me">') == 1 and "adv1ce#LFT" in sb and sb.count("<tr") == 2 + 10
    # the synthetic match has one party id for everyone: per team that is a 5-stack, never one party across teams
    assert all(h in sb for h in (">DDΔ</th>", ">KAST</th>", ">MK</th>"))             # 5.107: tracker.gg's columns
    assert sb.count(" %</td>") >= 10                                                    # KAST for all 10
    assert sb.count("· 5-stack") == 2 and sb.count('class="pf-pt pf-p1"') == 5 and sb.count('class="pf-pt pf-p2"') == 5
    assert "only a summary" in c.get(f"/profiles/{pid}/games/old-1/scoreboard").data.decode()
    assert "only a summary" in c.get(f"/profiles/{pid}/games/a.b/scoreboard").data.decode()   # not a match id: no file read
    assert c.get(f"/profiles/{pid + 99}/games/{full['match_id']}/scoreboard").status_code == 404


def test_kast_and_multi_kills(synthetic):
    m = load_match_from_file(synthetic["match"])
    k, mk = games.kast_rounds(m), games.multi_kills(m)
    assert set(k) <= set(m.players) and all(0 <= v <= len(m.rounds) for v in k.values())
    for pu, p in m.players.items():                     # a round you survived counts, and you can't survive more
        survived = sum(1 for r in m.rounds if not any(x.victim == pu for x in r.kills))
        assert k.get(pu, 0) >= survived
    assert all(v <= len(m.rounds) for v in mk.values())
    three = sum(1 for r in m.rounds for pu in m.players if sum(1 for x in r.kills if x.killer == pu
                                                               and x.victim_team != x.killer_team) >= 3)
    assert sum(mk.values()) == three


def test_party_marks_group_who_queued_together():
    from nexus.web.home import mark_parties

    def team(*pids):
        return {"players": [{"name": f"p{i}", "_pid": pid, "party": None} for i, pid in enumerate(pids)]}
    ours, theirs = team("a", "b", "a", "b", "c"), team("x", "", "y", "x", "x")
    mark_parties([ours, theirs])
    got = [(r["party"] or {}).get("n") for r in ours["players"] + theirs["players"]]
    assert got == [1, 2, 1, 2, None, 3, None, None, 3, 3]          # solo (or no party id): no mark
    assert ours["players"][0]["party"] == {"n": 1, "size": "Duo", "with": ["p2"]}
    assert theirs["players"][0]["party"]["size"] == "Trio" and "_pid" not in theirs["players"][1]
    many = [team("a", "a", "b", "b", "c"), team("d", "d", "e", "e", "f")]
    mark_parties(many)
    assert [r["party"]["n"] for r in many[1]["players"][:4]] == [3, 3, 4, 4]


def test_header_card_comes_from_the_newest_game(app, synthetic):
    import json as _json

    from nexus.parse import parse_match
    raw = _json.loads(Path(synthetic["match"]).read_text())
    newest = "8edf22c5-4489-ab41-769a-07adb4c454d6"
    for p in raw["data"]["players"]:
        p["customization"] = {"card": newest.upper(), "title": ""}
        p["account_level"] = 470
    m = parse_match(raw)
    row = games.row_from_match(m, m.find_player("adv1ce", "LFT").puuid, None)
    assert row["card"] == newest and row["level"] == 470
    raw["data"]["players"][0]["customization"]["card"] = "../../etc/passwd"         # not a card id: left out
    assert all(games.CARD_RE.fullmatch(r["card"]) or r["card"] == "" for r in
               [games.row_from_match(parse_match(raw), p, None) for p in parse_match(raw).players])
    c = setup_admin(app)
    pid = add_profile(c)
    sr = app.extensions["nexus"]["stats"]
    old = {**row, "match_id": "older", "started_at": "2020-01-01T00:00:00Z", "card": "", "level": 300}
    sr.games(pid).save({"version": 1, "updated": "", "puuid": "", "games": {"older": old, row["match_id"]: row},
                        "account": {"card": "9fb348bc-41a0-91ad-8a3e-818035c4e561", "level": 469}})
    page = c.get("/").data.decode()
    assert f'src="/card-art/{newest}/small"' in page and "9fb348bc" not in page and ">470</span>" in page
    assert page.count(f'<img class="av-img" src="/card-art/{newest}/small"') == 2      # the menu: you and the player picker
    sr.games(pid).save({"version": 1, "updated": "", "puuid": "", "games": {"older": old},
                        "account": {"card": "9fb348bc-41a0-91ad-8a3e-818035c4e561", "level": 469}})
    assert 'src="/card-art/9fb348bc-41a0-91ad-8a3e-818035c4e561/small"' in c.get("/").data.decode()   # no game card: the lookup's


def test_home_how_you_play_and_last_five(app, synthetic):
    """5.121: five headline numbers (the rest behind More, raw totals gone), five games, setup as one line."""
    import json
    from nexus import demo
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    demo.create(store, app.extensions["nexus"]["stats"], store.user_by_name("manuel").id, seed=1)
    page = c.get("/").data.decode()
    head = page[page.index('class="pf-head5"'):page.index("More numbers")]
    assert [x for x in ("Win %", "K/D", "Damage / round", "KAST", "Opening duels won") if x in head] == \
        ["Win %", "K/D", "Damage / round", "KAST", "Opening duels won"]
    more = page[page.index("More numbers"):page.index('aria-label="Last games"')]
    assert "Headshot %" in more and ">Kills<" not in more and ">Deaths<" not in more and ">Assists<" not in more
    games = page[page.index('aria-label="Last games"'):]
    assert games.count('class="pf-g"') == 5 and "noscore" in page            # demo games have no score
    assert '<details class="card onb"' in page and "Setup " in page and "Next: <b>" in page
    pid = json.loads(store.get("demo"))["pids"][0]
    assert f'href="/profiles/{pid}/agents"' in page or "pf-fit" not in page   # the fit box links to Agents & roles
    assert page.index('aria-label="Today"') < page.index('aria-label="How you play"') < page.index('aria-label="Last games"')


def test_home_last_report_in_now(app):
    """5.121: the newest finished report shows under Now."""
    import json
    from nexus import demo
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    sr = app.extensions["nexus"]["stats"]
    demo.create(store, sr, store.user_by_name("manuel").id, seed=1)
    pid = json.loads(store.get("demo"))["pids"][0]
    newest = sr.games(pid).rows()[0]
    assert "Last report:" not in c.get("/").data.decode()
    store.create_job("jr1", pid, newest["match_id"], "full", map_name=newest["map"])
    store.update_job("jr1", status="done")
    page = c.get("/").data.decode()
    now = page[page.index('aria-label="Today"'):page.index('aria-label="How you play"')]
    assert f"Last report: {newest['map']}" in now and "/jobs/jr1/report" in now
