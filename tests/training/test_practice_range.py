"""5.26: the practice range: walk a real map, enemies keep coming in front of you (holding, peeking, strafing,
rushing), shooting back if you like; your gun on 1, your sidearm on 2; kills, time to kill, accuracy, headshots."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from test_3d_comments_utility import _replay  # noqa: E402
from test_game_files import _game_app  # noqa: E402
from helpers import add_profile, setup_admin  # noqa: E402,F401

from nexus.stats import drills as dr  # noqa: E402

ROOT = Path(__file__).parents[2]
JS = ROOT / "nexus/web/static/drill.js"


def test_settings():
    o = dr.range_opts({})
    assert o == {"bots": 3, "roles": ["hold", "peek", "strafe"], "secs": 120, "skill": "gold", "gun": "Vandal", "side": "Classic",
                 "strict": False}
    o = dr.range_opts({"bots": "5", "roles": "rush,nope,peek", "secs": "300", "skill": "", "gun": "Phantom", "side": "Sheriff"})
    assert o == {"bots": 5, "roles": ["rush", "peek"], "secs": 300, "skill": "", "gun": "Phantom", "side": "Sheriff",
                 "strict": False}
    o = dr.range_opts({"bots": "99", "roles": "x", "secs": "7", "skill": "god", "gun": "Laser", "side": "Vandal"})
    assert (o["bots"], o["roles"], o["secs"], o["skill"], o["gun"], o["side"]) == (3, ["hold", "peek", "strafe"], 120, "", "Vandal", "Classic")
    assert dr.range_id("Ascent") == dr.range_id("ascent") and dr.range_id("Ascent").startswith("r-") and len(dr.range_id("Ascent")) == 12
    assert dr.KINDS["range"] == "s" and dr.MODE_NAMES["range"] == "Practice range"
    assert dr.ACTIONS["primary"] == ("Primary gun", "Digit1") and dr.ACTIONS["sidearm"] == ("Sidearm", "Digit2")
    assert dr.default_keys()["sidearm"][0] == "Digit2" and set(dr.SIDEARMS) <= set(dr.GUNS)


def test_range_page_and_runs(app, synthetic):  # noqa: F811
    _replay(app, synthetic)
    _game_app(app, synthetic)
    c = setup_admin(app)
    pid = add_profile(c)
    page = c.get(f"/profiles/{pid}/aim/maps").data.decode()
    assert 'id="am-range"' in page and "Start the range" in page and 'data-base="/profiles/' in page and '<option value="Testmap"' in page
    r = c.get(f"/profiles/{pid}/aim/range/testmap?bots=2&roles=strafe,rush&secs=60&skill=radiant&gun=Phantom&side=Sheriff")
    assert r.status_code == 200
    b = json.loads(r.data.decode().split("window.NEXUS_MAP3D = ", 1)[1].split(";</script>", 1)[0])
    assert b["mode"] == "range" and b["map"] == "Testmap" and b["start"] is None and b["drill"]["id"] == dr.range_id("Testmap")
    assert b["opts"]["bots"] == 2 and b["opts"]["roles"] == ["strafe", "rush"] and b["opts"]["secs"] == 60
    assert b["opts"]["skill"] == "radiant" and b["opts"]["react"] == 0.22 and b["opts"]["reps"] == 1
    assert b["gun"]["name"] == "Phantom" and b["sidearm"]["name"] == "Sheriff" and b["list"].endswith("#am-range")
    assert c.get(f"/profiles/{pid}/aim/range/Nowhere").status_code == 404
    run = {"kind": "death", "reps": [0.61, 1.2, 0.9], "detail": {"shots": 40, "hits": 12, "heads": 5, "acc": 30, "hs": 41.7, "secs": 60, "deaths": 1}}
    r = c.post(b["runs_api"], json=run)
    assert r.status_code == 200 and r.get_json()["history"]["best"] == 0.61
    runs = dr.read_runs(Path(app.extensions["nexus"]["store"].data_dir) / "profiles" / str(pid) / "stats")[dr.range_id("Testmap")]
    assert runs[0]["kind"] == "range" and runs[0]["detail"]["hs"] == 41.7 and runs[0]["detail"]["deaths"] == 1
    assert c.post(f"/api/profiles/{pid}/aim/drill/r-zzzzzzzzzz/runs", json=run).status_code == 404
    week = c.get(f"/profiles/{pid}/aim/maps").data.decode()
    assert "Practice range" in week


def test_script():
    js = JS.read_text()
    for x in ("const RANGE = MODE === 'range';", "|| CREATE || CUSTOM || RANGE;", "let gun = C.gun;",
              "const HP = C.hp || 150, PRIMARY = C.gun, SIDE = C.sidearm || null;", "function rangeSpot()", "function rangeFoe()",
              "function rangeTick()", "function rangeDown(part)", "function rangeEnd()", "function switchGun(which)",
              "S.range.ttk.push(Math.max(0, S.t - (f.seen ?? f.born ?? S.t)));",
              "if (RANGE && S.range) { S.range.shots++; if (hit) { S.range.hits++; if (part === 'head') S.range.heads++; } }",
              "if (S.hp <= 0 && RANGE) { rangeDown(part); return true; }", "if (RANGE && S.phase === 'run') rangeTick();",
              "else if (a === 'primary' || a === 'sidearm') switchGun(a);", "f.born = at; f.harmless = !SKILL;",
              "if (S.t - f.born > 25 || Math.hypot(p[0] - S.me.x, p[2] - S.me.z) > 50) f.gone = S.t;",
              "S.mags[gun.name] = S.ammo;", "range: 'The practice range: walk the map as you like."):
        assert x in js, x


def test_texts_and_version():
    import nexus
    de = json.loads((ROOT / "nexus/i18n/de.json").read_text())
    for k in ("Practice range", "Start the range", "At once", "Sidearm", "How long", "Primary gun", "Kills and hits",
              "kills · hit · head", "median time to kill", "Enemies keep coming in front of you", "strafing", "rushing"):
        assert k in de and "ß" not in de[k], k
    assert tuple(map(int, nexus.__version__.split("."))) >= (5, 26, 0)
    assert "## 5.26.0" in (ROOT / "CHANGELOG.md").read_text()
