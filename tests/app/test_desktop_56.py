"""5.56: from VALORANT's files only: sens and crosshair changes with your games around them, "playing now" for the
team (from when VALORANT's log was written), and the warm-up when VALORANT starts."""
import json
import os
import sys
import time
from pathlib import Path
from types import SimpleNamespace as NS

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "desktop"))
from helpers import ADMIN_PW, add_profile, make_user, setup_admin  # noqa: E402

from nexus.stats import setupchanges as sc  # noqa: E402
from nexus.web import online  # noqa: E402
from nexus_desktop import app as dapp  # noqa: E402
from nexus_desktop import gamelog  # noqa: E402
from nexus_desktop.config import Settings  # noqa: E402

ROOT = Path(__file__).parents[2]


def row(day, acs, hs=(10, 40, 5)):
    return {"match_id": f"m{day}", "started_at": f"2026-11-{day:02d}T19:00:00+00:00", "acs": acs, "kills": 15, "deaths": 15,
            "rounds": 24, "kast": 16, "source": "full", "shots": list(hs)}


def test_setup_changes(tmp_path):
    t0 = 1_700_000_000
    assert sc.note(tmp_path, 0.35, {"c": 1}, "Main", now=t0)["sens"] == 0.35
    assert sc.note(tmp_path, 0.35, {"c": 1}, "Main", now=t0 + 10) is None             # nothing changed
    from datetime import datetime, timezone
    cut = datetime(2026, 11, 10, 12, tzinfo=timezone.utc).timestamp()
    assert sc.note(tmp_path, 0.3, {"c": 1}, "Main", now=cut)["sens"] == 0.3
    sc.note(tmp_path, 0.3, {"c": 2}, "Dot", now=cut + 86400 * 20)
    rows = [row(d, 180) for d in range(1, 10)] + [row(d, 220, (20, 30, 5)) for d in range(10, 20)]
    ef = sc.effects(sc.read(tmp_path), rows)
    assert len(ef) == 2 and ef[0]["what"] == ["crosshair → Dot"]
    e = ef[1]
    assert e["what"] == ["sens 0.35 → 0.3"] and e["before"]["games"] == 9 and e["after"]["games"] == 10 and e["enough"]
    assert (e["before"]["acs"], e["after"]["acs"], e["before"]["hs"], e["after"]["hs"]) == (180, 220, 18, 36)
    assert ef[0]["after"]["games"] == 0 and not ef[0]["enough"]


def test_game_state(tmp_path):
    logs = tmp_path / "VALORANT" / "Saved" / "Logs"
    logs.mkdir(parents=True)
    assert gamelog.state(tmp_path) == {"running": False, "match_at": None}
    f = logs / "ShooterGame.log"
    f.write_text("[2026.11.30-19.05.12:345][1]LogX: MatchID: 0f1e2d3c-4b5a-6978-8796-a5b4c3d2e1f0\n")
    from datetime import datetime
    seen = datetime(2026, 11, 30, 19, 5, 12).timestamp()
    os.utime(f, (seen + 600, seen + 600))
    st = gamelog.state(tmp_path, now=seen + 660)
    assert st == {"running": True, "match_at": seen}
    assert gamelog.state(tmp_path, now=seen + 600 + gamelog.RUNNING_S + 5)["running"] is False
    os.utime(f, (seen + gamelog.MATCH_S + 100, seen + gamelog.MATCH_S + 100))
    assert gamelog.state(tmp_path, now=seen + gamelog.MATCH_S + 120) == {"running": True, "match_at": None}   # a match long ago


def test_warmup_on_start():
    loaded, shown = [], []
    me = NS(s=Settings(server="https://n.example/", player_id=7, warmup_on_start=True, notify=False),
            window=NS(load_url=loaded.append, show=lambda: shown.append(1)), tray=None, logged_in=lambda: True)
    dapp.App.on_game_start(me)
    assert loaded == ["https://n.example/profiles/7/aim#warmup"] and shown == [1]
    me.s.warmup_on_start = False
    dapp.App.on_game_start(me)
    assert len(loaded) == 1
    assert "send_playing" in dapp.SWITCHES and "warmup_on_start" in dapp.SWITCHES
    assert Settings().send_playing is True and Settings().warmup_on_start is False


def test_playing_and_settings_history(app):
    a = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    me = store.user_by_name("manuel")
    pid = add_profile(a)
    mate = make_user(app, a, "mate")
    uid = store.user_by_name("mate").id
    tid = store.create_team(me.id, "Peek")
    store.add_team_access(tid, uid)
    anon = app.test_client()
    tok = anon.post("/api/companion/login", json={"username": "manuel", "password": ADMIN_PW, "device": "PC"}).get_json()["token"]
    h = {"Authorization": f"Bearer {tok}"}
    assert anon.post("/api/companion/playing", json={"running": True, "match_at": time.time() - 300}, headers=h).status_code == 200
    people = {p["name"]: p for p in mate.get(f"/api/teams/{tid}/online").get_json()["people"]}
    assert people["manuel"]["playing"] and people["manuel"]["online"] and people["manuel"]["match_at"]
    assert any(p.get("playing") for p in mate.get("/api/online").get_json()["people"] if p["name"] == "manuel")
    assert online.playing(store, me.id, now=time.time() + online.PLAYING_S + 5) is None
    anon.post("/api/companion/playing", json={"running": False}, headers=h)
    assert online.playing(store, me.id) is None
    # someone hidden doesn't show playing either
    store.update_user(me.id, prefs=json.dumps({"hide_online": True}))
    anon.post("/api/companion/playing", json={"running": True}, headers=h)
    assert not {p["name"]: p for p in mate.get(f"/api/teams/{tid}/online").get_json()["people"]}["manuel"]["playing"]
    # the settings the app sends land in the history
    from test_game_settings import game
    def g(sens):
        return game(floats={"MouseSensitivity": sens, "MouseSensitivityZoomed": 1.0})
    r = anon.post(f"/api/companion/players/{pid}/game-settings", json=g(0.4), headers=h)
    assert r.status_code == 200
    assert sc.read(store.profile_dir(pid) / "stats")[-1]["sens"] == 0.4
    anon.post(f"/api/companion/players/{pid}/game-settings", json=g(0.3), headers=h)
    page = a.get(f"/profiles/{pid}/trainer/insights").data.decode()
    assert 'id="setup-changes"' in page and "sens 0.4 → 0.3" in page


def test_texts_and_version():
    import nexus
    de = json.loads((ROOT / "nexus/i18n/de.json").read_text())
    for k in ("Your sens and crosshair changes", "Show my team when I'm playing VALORANT", "Open my warm-up when VALORANT starts"):
        assert k in de and "ß" not in de[k], k
    assert tuple(map(int, nexus.__version__.split("."))) >= (5, 56, 0)
    assert "## 5.56.0" in (ROOT / "CHANGELOG.md").read_text()
