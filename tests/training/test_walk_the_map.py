"""4.94: map prep on the real map. "Walk the map" (drill.js "walk": the map's callouts, walked to on the 3D map), and
a map prep queue: walk, the map's angles, its site, a retake and a post-plant from the replays, the lineups. The old
abstract "Map angles" and the trainer's map prep are gone."""
import json
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).parent))
from test_3d_comments_utility import _replay  # noqa: E402
from test_game_files import _game_app  # noqa: E402
from test_drills_entry_retake import _with_retakes  # noqa: E402
from test_general_drills import _spots  # noqa: E402
from helpers import add_profile, setup_admin  # noqa: E402,F401

from nexus.stats import drills as dr  # noqa: E402
from nexus.stats import trainer as tr  # noqa: E402

ROOT = Path(__file__).parents[2]
JS = (ROOT / "nexus/web/static/drill.js").read_text()


def _boot(r):
    return json.loads(r.data.decode().split("window.NEXUS_MAP3D = ", 1)[1].split(";</script>", 1)[0])


def test_queue():
    sp = {"angles": [{"id": "a" * 10}, {"id": "b" * 10}, {"id": "c" * 10}], "sites": [{"id": "d" * 10}],
          "retakes": [{"id": "e" * 10}, {"id": "f" * 10}]}
    q = dr.map_prep(sp, "Lotus", True)
    assert q == ["walk@Lotus", f"g-hold-{'a' * 10}@Lotus", f"g-hold-{'b' * 10}@Lotus", f"g-entry-{'d' * 10}@Lotus",
                 f"g-retake-{'e' * 10}@Lotus", f"g-postplant-{'e' * 10}@Lotus", "lineup@Lotus"]
    assert dr.map_prep(None, "Lotus", False) == ["walk@Lotus"]                 # no replays on it: walking only
    assert dr.walk_id("Lotus") == dr.walk_id("lotus") and dr.walk_id("Lotus").startswith("w-")
    assert dr.clean_run({"kind": "walk", "reps": [12.5, None, 80.0]})["reps"] == [12.5, None, 80.0]
    assert dr.KINDS["walk"] == "s" and dr.MODE_NAMES["walk"] == "Walk the map"


def test_walk_and_prep_routes(app, synthetic):  # noqa: F811 (fixture)
    _replay(app, synthetic)
    _game_app(app, synthetic)
    c = setup_admin(app)
    pid = add_profile(c)
    _with_retakes(app, c, pid)
    d = _spots(c, pid)
    name = d["map"]
    # map prep: a queue that starts with walking the map
    r = c.get(f"/profiles/{pid}/aim/prep?map={name}")
    assert r.status_code == 302
    u = urlparse(r.headers["Location"])
    assert u.path == f"/profiles/{pid}/aim/walk/{name}"
    qs = parse_qs(u.query)
    assert qs["queue"][0].split(",")[0].startswith("g-hold-") and int(qs["wt"][0]) >= 4
    b = _boot(c.get(r.headers["Location"]))
    assert b["mode"] == "walk" and b["drill"]["id"] == dr.walk_id(name) and b["step"].startswith("1/")
    assert b["next"].startswith(f"/profiles/{pid}/aim/play/hold/{name}/")
    # the runs of walking a map are kept
    res = c.post(b["runs_api"], json={"kind": "death", "reps": [9.5, 14.25, None]}).get_json()
    assert res["ok"] and res["history"]["kind"] == "walk" and res["history"]["best"] == 9.5
    assert c.get(f"/profiles/{pid}/aim/walk/Nowhere").status_code == 404
    assert c.get(f"/profiles/{pid}/aim/prep?map=").status_code == 302
    page = c.get(f"/profiles/{pid}/aim/maps").data.decode()
    assert 'id="am-prep"' in page and "Only walk the map" in page and f'value="{name}"' in page


def test_old_map_prep_is_gone(app):  # noqa: F811 (fixture)
    c = setup_admin(app)
    pid = add_profile(c)
    page = c.get(f"/profiles/{pid}/trainer").data.decode()
    assert "Start map prep" not in page and 'id="tr-angles"' not in page and "Map prep on the map" in page
    assert not hasattr(tr, "plan_prep") and "map_angles" in tr.HIDDEN
    assert c.get(f"/profiles/{pid}/trainer?plan=prep&map=Lotus").headers["Location"].endswith(f"/profiles/{pid}/aim/prep?map=Lotus")


def test_drill_js():
    assert "const WALKS = MODE === 'walk'" in JS and "function walkTick()" in JS and "function walkTarget()" in JS
    assert "WALK_HINT = 20, WALK_OUT = 60" in JS and "if (WALKS) return;" in JS          # nothing to shoot
    import nexus
    assert tuple(map(int, nexus.__version__.split("."))) >= (4, 94, 0)
