"""5.106: an account without a player of its own uses the team player it's linked to ("plays as")."""
from helpers import add_profile, make_user, setup_admin

from nexus.stats import games
from nexus.pipeline import load_match_from_file


def test_home_today_for_the_linked_team_player(app, synthetic):
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    pid = add_profile(c)                                               # the owner adds the friend's player
    other = add_profile(c, "mate", "#EUW")
    friend = make_user(app, c, "friend")
    owner, fid = store.user_by_name("manuel").id, store.user_by_name("friend").id
    tid = store.create_team(owner, "Peek911")
    store.update_team(tid, members=[{"pid": pid, "kind": "starter", "user_id": fid}, {"pid": other, "kind": "starter"}])
    store.add_team_access(tid, fid)
    m = load_match_from_file(synthetic["match"])
    full = games.row_from_match(m, m.find_player("adv1ce", "LFT").puuid, None)
    app.extensions["nexus"]["stats"].games(pid).save({"version": 1, "updated": "", "puuid": "",
                                                      "games": {full["match_id"]: full}})
    page = friend.get("/").data.decode()
    assert 'aria-label="Peek911 this week"' in page and 'aria-label="Today"' in page and f"/profiles/{pid}/quiz" in page
    assert "Last games" in page and "Coach it" not in page and f"/coach/{full['match_id']}" not in page
    assert friend.get(f"/profiles/{pid}/games/{full['match_id']}/scoreboard").status_code == 200
    assert friend.post(f"/profiles/{pid}/stats/import").status_code == 302          # Update: their own player
    assert friend.post(f"/profiles/{other}/stats/import").status_code == 404        # a teammate's: no
    assert "Coach it" in c.get(f"/?p={pid}").data.decode()                        # the owner still coaches it


def test_home_says_when_henrikdev_is_down_and_retries(app, monkeypatch):
    from nexus import pipeline
    from nexus.web import statsjobs
    c = setup_admin(app)
    store, sr = app.extensions["nexus"]["store"], app.extensions["nexus"]["stats"]
    pid = add_profile(c)
    monkeypatch.setattr(pipeline, "get_client", lambda cfg: type("C", (), {"on_wait": None})())
    monkeypatch.setattr(sr, "follow_rename", lambda p, client, log: p)
    monkeypatch.setattr(sr, "save_account", lambda pid, client: None)
    monkeypatch.setattr(statsjobs, "import_games", lambda *a, **k: {"full": 0, "stored": 0, "total": 3, "offline": "down"})
    sr._import(f"import:{pid}", pid)
    st = sr._state[f"import:{pid}"]
    assert st["status"] == "done" and any("tries again by itself" in x for x in st["log"])
    assert store.get("henrik_down").isdigit() and pid in sr._retries
    sr._retries.pop(pid).cancel()
    assert "HenrikDev isn't answering" in c.get("/").data.decode()
    monkeypatch.setattr(statsjobs, "import_games", lambda *a, **k: {"full": 1, "stored": 0, "total": 4, "offline": ""})
    monkeypatch.setattr("nexus.henrik.mmr_history", lambda *a: [])
    monkeypatch.setattr("nexus.henrik.mmr_history_recent", lambda *a: [])
    sr._import(f"import:{pid}", pid)
    assert store.get("henrik_down") == "" and "HenrikDev isn't answering" not in c.get("/").data.decode()
