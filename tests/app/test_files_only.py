"""4.90: files only. The Nexus app reads VALORANT's own files and never the Riot Client: the settings (now with the
enemy highlight colour and the minimap) and the match IDs in VALORANT's log (custom games, scrims), which the server
loads from HenrikDev and matches to the team's scrims in Availability, each ready for a review evening."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "desktop"))
from test_game_settings import PROFILES, game  # noqa: E402
from helpers import ADMIN_PW, MATCH_ID, add_profile, setup_admin  # noqa: E402,F401

from nexus import docstore as ds  # noqa: E402
from nexus.stats import gamesettings as gs  # noqa: E402
from nexus_desktop import gamelog, sync, valsettings  # noqa: E402
from nexus_desktop.config import Settings  # noqa: E402

ROOT = Path(__file__).parents[2]
A = "0f1e2d3c-4b5a-6978-8796-a5b4c3d2e1f0"
B = "11111111-2222-3333-4444-555555555555"


def test_desktop_reads_files_only(tmp_path):
    src = (ROOT / "desktop/nexus_desktop/valsettings.py").read_text() + (ROOT / "desktop/nexus_desktop/gamelog.py").read_text()
    for bad in ("lockfile", "127.0.0.1", "http.client", "requests", "ssl", "pvp.net"):
        assert bad not in src.replace("Riot Client's lockfile", "").replace("its lockfile", ""), bad
    base = tmp_path / "Local"
    cfg = base / "VALORANT" / "Saved" / "Config" / "acc-eu"
    (cfg / "Windows").mkdir(parents=True)
    quoted = '"' + json.dumps(PROFILES).replace('"', '\\"') + '"'
    (cfg / "Windows" / "RiotUserSettings.ini").write_text(
        "[Settings]\nEAresFloatSettingName::MouseSensitivity=0.35\n"
        f"EAresStringSettingName::SavedCrosshairProfileData={quoted}\n"
        "EAresEnumSettingName::EnemyHighlightColor=EAresEnemyHighlightColor::Yellow_Deuteranopia\n"
        "EAresBoolSettingName::MinimapRotates=True\nEAresFloatSettingName::MinimapSize=1.1\nEAresFloatSettingName::OverallVolume=0.2\n")
    d = valsettings.read(base)
    assert d["extras"] == {"EnemyHighlightColor": "EAresEnemyHighlightColor::Yellow_Deuteranopia", "MinimapRotates": "True",
                           "MinimapSize": "1.1"}                                          # nothing else (no volume)
    # the log: match IDs and when
    logs = base / "VALORANT" / "Saved" / "Logs"
    logs.mkdir(parents=True)
    (logs / "ShooterGame-backup-2026.11.29-18.00.00.log").write_text(
        f"[2026.11.29-18.05.00:001][  1]LogX: Something MatchID: {A.upper()}\n"
        f"[2026.11.29-18.06.00:001][  2]LogX: again {A}\n")
    (logs / "ShooterGame.log").write_text(
        f"[2026.11.30-19.05.12:345][  3]LogHttp: GET https://x/core-game/v1/matches/{B} done\n"
        "[2026.11.30-19.06.00:000][  4]LogParty: party 22222222-3333-4444-5555-666666666666\n"           # not a match
        "[2026.11.30-19.07.00:000][  5]LogX: match id 00000000-0000-0000-0000-000000000000\n")
    import os
    import time
    os.utime(logs / "ShooterGame-backup-2026.11.29-18.00.00.log", (time.time() - 3600, time.time() - 3600))
    assert gamelog.read(base) == [{"id": A, "at": "2026-11-29T18:05:00"}, {"id": B, "at": "2026-11-30T19:05:12"}]
    sent = []

    class Api:
        def send_game_log(self, pid, ms):
            sent.append((pid, ms))
            return {"new": len(ms)}
    s = Settings(player_id=7)
    lines = []
    sync.game_log(s, Api(), lines.append, base=base)
    sync.game_log(s, Api(), lines.append, base=base)                   # once
    assert len(sent) == 1 and [x["id"] for x in sent[0][1]] == [A, B] and lines == ["VALORANT's log: 2 matches for Nexus to load (custom games too)"]
    s2 = Settings(player_id=7, send_game_log=False)
    sync.game_log(s2, Api(), lines.append, base=base)
    assert len(sent) == 1


def test_enemy_colour():
    g = gs.read(gs.clean(game(source="files", extras={"EnemyHighlightColor": "EAresEnemyHighlightColor::Purple_Tritanopia",
                                                       "MinimapRotates": "False"})))
    assert g["enemy_color"] == "#b44dff" and g["minimap"] == {"MinimapRotates": "False"}
    assert gs.enemy_color({"EnemyHighlightColor": "2"}) == (None, "2")                    # a number: not guessed
    assert "enemy colour purple" in gs.changes(g, {}, {})
    setup, _ = gs.apply(g, {"targets": {"bad": "#123456"}}, {})
    assert setup["targets"] == {"bad": "#123456", "enemy": "#b44dff", "color": "#b44dff"}
    red = gs.read(gs.clean(game(source="files", extras={"EnemyHighlightColor": "Red"})))
    assert gs.apply(red, {"targets": {"enemy": "#b44dff", "color": "#b44dff"}}, {})[0]["targets"] == {}
    assert "enemy colour red" not in " ".join(gs.changes(red, {}, {}))                    # red is the default: nothing to change
    assert gs.digest(gs.read(gs.clean(game()))) == gs.digest(dict(gs.read(gs.clean(game())), enemy_color=None))


def test_server(app, monkeypatch):  # noqa: F811 (fixture)
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    pid = add_profile(c)
    anon = app.test_client()
    token = anon.post("/api/companion/login", json={"username": "manuel", "password": ADMIN_PW, "device": "PC"}).get_json()["token"]
    H = {"Authorization": f"Bearer {token}"}
    # the settings with the colour: in the trainer
    r = anon.post(f"/api/companion/players/{pid}/game-settings", headers=H,
                  json=game(source="files", extras={"EnemyHighlightColor": "EAresEnemyHighlightColor::Yellow_Deuteranopia"})).get_json()
    assert r["applied"] and "enemy colour yellow" in r["changed"]
    page = c.get(f"/profiles/{pid}/trainer").data.decode()
    assert "Enemy colour" in page and "Yellow_Deuteranopia" in page and "from VALORANT&#39;s files" in page.replace("VALORANT's", "VALORANT&#39;s")
    sr = app.extensions["nexus"]["stats"]
    assert ds.read(sr.games(pid).path.parent / "trainer.json")["setup"]["targets"]["enemy"] == "#f2e63c"
    # the log's match IDs: kept, junk left out, only for the profile's owner
    r = anon.post(f"/api/companion/players/{pid}/game-log", headers=H, json={"matches": [{"id": B, "at": "2026-11-30T19:05:12"},
                                                                                       {"id": "nope"}, {"id": A, "at": "x"}]})
    assert r.get_json() == {"new": 2}
    assert anon.post(f"/api/companion/players/{pid}/game-log", headers=H, json={"matches": [{"id": A}]}).get_json() == {"new": 0}
    assert anon.post(f"/api/companion/players/{pid + 9}/game-log", headers=H, json={"matches": []}).status_code == 404
    from nexus.web import gamelog as gl
    kept = gl.read(store, pid)["matches"]
    assert set(kept) == {B, A} and kept[A]["at"] == "" and kept[B]["at"] == "2026-11-30T19:05:12"
    from nexus.web.replays import match_file
    match_file(store, B).write_text(match_file(store, MATCH_ID).read_text())          # B is loaded already
    # loading: a few at a time, through the replay files' fetch (HenrikDev)
    seen = []
    monkeypatch.setattr(gl, "fetch_match", lambda st, mid, region="": seen.append(mid) or False)
    store.set("henrik_api_key", "HDEV-test")
    app.extensions["nexus"]["gamelog_fetch"]()
    assert seen == [A]                                                       # B is cached already
    # a team's custom games: the synthetic match as a Custom with two of the team on one side
    raw = json.loads(match_file(store, MATCH_ID).read_text())
    d = raw.get("data", raw)
    d["metadata"]["queue"] = {"id": "custom", "name": "Custom"}
    match_file(store, A).write_text(json.dumps(raw))
    side = d["players"][0]["team_id"]
    mine = store.profile(pid).riot_id.lower()
    ours = sorted([pl for pl in d["players"] if pl["team_id"] == side], key=lambda pl: f"{pl['name']}#{pl['tag']}".lower() != mine)[:2]
    uid = store.user_by_name("manuel").id
    p2 = add_profile(c, name=ours[1]["name"], tag="#" + ours[1]["tag"])
    tid = store.create_team(uid, "Squad")
    store.update_team(tid, members=[{"pid": pid, "kind": "starter", "puuid": ours[0]["puuid"]},
                                    {"pid": p2, "kind": "starter", "puuid": ours[1]["puuid"]}], maps=["Bind"])
    t = store.team(tid)
    games = app.extensions["nexus"]["team_customs"](t, {ours[0]["puuid"]: pid, ours[1]["puuid"]: p2}, 100000)
    assert [x["match_id"] for x in games] == [A] and games[0]["ours"] == 2          # B is no custom game
    # in Availability: on the scrim of its day, with "Review it"
    info = t.sync_info
    info["events"] = [{"id": "a1b2c3d4", "date": games[0]["day"], "time": "19:00", "kind": "scrim", "title": "vs Rivals", "by": uid}]
    store.update_team(tid, sync=info)
    import datetime
    monkeypatch.setattr(gl, "date", type("D", (), {"today": staticmethod(lambda: datetime.date.fromisoformat(games[0]["day"]))}))
    page = c.get(f"/teams/{tid}/premier/availability").data.decode()
    assert "Custom games come from the Nexus app" in page and f'name="match_id" value="{A}"' in page
    # the app's page knows the switch
    assert 'data-key="send_game_log"' in c.get("/this-pc").data.decode()


def test_german_and_version():
    de = json.loads((ROOT / "nexus/i18n/de.json").read_text())
    for k in ("Review it", "Played (last 30 days)", "Custom games without an event", "Enemy colour",
              "Find my matches in VALORANT's log (custom games and scrims too)", "Minimap settings from VALORANT"):
        assert k in de, k
    assert not any("ß" in v for v in de.values())
    import nexus
    assert tuple(map(int, nexus.__version__.split("."))) >= (4, 90)
    assert "## 4.90" in (ROOT / "CHANGELOG.md").read_text()
    assert f"**Version {nexus.__version__}**" in (ROOT / "README.md").read_text()
