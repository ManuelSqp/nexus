"""5.20: the Creator: your own spots on a real map (boxes, walls, enemies with a role, where you stand), played as
drills; the boxes block sight, shots and walking."""
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from test_3d_comments_utility import _replay  # noqa: E402
from test_game_files import _game_app  # noqa: E402
from test_general_drills import _spots  # noqa: E402
from helpers import add_profile, setup_admin  # noqa: E402,F401

from nexus import docstore  # noqa: E402
from nexus.stats import drills as dr  # noqa: E402
from nexus.stats import myspots as ms  # noqa: E402

ROOT = Path(__file__).parents[2]
STATIC = ROOT / "nexus/web/static"
GF = STATIC / "gunfeel.js"
NODE = shutil.which("node")
needs_node = pytest.mark.skipif(not NODE, reason="needs node")


def spot(**kw):
    d = {"map": "Ascent", "name": "  A Main:   two peekers ", "stand": [1, 0, 2], "yaw": 7.0,
         "bots": [{"p": [5, 0, 5], "yaw": 1, "role": "peek"}, {"p": [6, 0, 9], "yaw": 0, "role": "hold", "crouch": True}],
         "boxes": [{"c": [3, 0, 4], "s": [1, 1, 1]}]}
    d.update(kw)
    return d


def test_clean():
    x = ms.clean(spot(), ["Ascent"])
    assert x["name"] == "A Main: two peekers" and x["stand"] == [1.0, 0.0, 2.0]
    assert abs(x["yaw"] - math.atan2(math.sin(7), math.cos(7))) < 1e-3                    # kept between -pi and pi
    assert x["bots"][1] == {"p": [6.0, 0.0, 9.0], "yaw": 0.0, "role": "hold", "crouch": True}
    assert x["boxes"] == [{"c": [3.0, 0.0, 4.0], "s": [1.0, 1.0, 1.0]}]
    assert ms.clean(spot(name=""), ["Ascent"])["name"] == "My spot"
    bad = [spot(map="Nowhere"), spot(bots=[]), spot(bots=[{"p": [1, 0, 1], "role": "hold"}] * 9),
           spot(boxes=[{"c": [0, 0, 0], "s": [1, 1, 1]}] * 41), spot(bots=[{"p": [1, 0, 1], "role": "camp"}]),
           spot(stand=[1, float("nan"), 2]), spot(stand=[True, 0, 0]), spot(boxes=[{"c": [0, 0, 0], "s": [0.1, 1, 1]}]),
           spot(boxes=[{"c": [0, 0, 0], "s": [1, 13, 1]}]), spot(yaw="x"), "nope"]
    for b in bad:
        assert ms.clean(b, ["Ascent"]) is None, b


def test_save_read_delete(tmp_path):
    sd = tmp_path / "stats"
    x = ms.clean(spot(), ["Ascent"])
    sid = ms.save(sd, x)
    assert ms.ID.match(sid) and ms.get(sd, sid)["name"] == "A Main: two peekers"
    assert ms.save(sd, {**x, "name": "Renamed"}, sid) == sid and [y["name"] for y in ms.read(sd)] == ["Renamed"]
    assert ms.summary(ms.get(sd, sid)) == "1 peeker · 1 holder · 1 box"
    assert ms.drill_id(sid) == f"c-{sid}" and ms.DRILL_ID.match(f"c-{sid}")
    assert ms.delete(sd, sid) and not ms.delete(sd, sid) and ms.read(sd) == [] and ms.get(sd, "../x") is None
    assert docstore.managed(sd / "myspots.json")                                         # in the database (5.12)
    assert dr.KINDS["custom"] == "s" and dr.MODE_NAMES["custom"] == "Your own spots"
    assert dr.clean_run({"kind": "custom", "reps": [44.5, None]})["reps"] == [44.5, None]   # up to the 45 s


@needs_node
def test_boxes_in_the_way():
    got = json.loads(subprocess.run([NODE, "-e", f"""
      const GF = require({json.dumps(str(GF))});
      const boxes = [{{c: [0, 0, -5], s: [2, 1, 2]}}, {{c: [0, 0, -10], s: [4, 3, 0.4]}}];
      const g = GF.worldBoxes(boxes.map(b => ({{...b, col: [0.5, 0.5, 0.5]}})).concat([{{c: [9, 0, 9], s: [1, 1, 1], col: [1, 0, 0]}}]));
      console.log(JSON.stringify({{groups: g.length, verts: g.map(x => x.P.length / 3), top: Math.max(...g[0].P.filter((v, i) => i % 3 === 2)),
        low: GF.boxRay(boxes, [0, 0.5, 0], [0, 0, -1]), high: GF.boxRay(boxes, [0, 2, 0], [0, 0, -1]), over: GF.boxRay(boxes, [0, 3.5, 0], [0, 0, -1]),
        short: GF.boxRay(boxes, [0, 0.5, 0], [0, 0, -1], 3), inside: GF.boxRay(boxes, [0, 0.5, -5], [1, 0, 0]),
        side: GF.boxRay(boxes, [5, 0.5, -5], [-1, 0, 0])}}));
    """], capture_output=True, text=True, timeout=30).stdout)
    assert got["groups"] == 2 and got["verts"] == [72, 36] and got["top"] == 3          # 36 corners a box; y up to 3 m
    assert got["low"] == [4, 0] and got["high"][1] == 1 and abs(got["high"][0] - 9.8) < 1e-9
    assert got["over"] is None and got["short"] is None and got["inside"] == [0, 0] and got["side"] == [4, 0]


def test_create_save_play(app, synthetic):  # noqa: F811
    _replay(app, synthetic)
    _game_app(app, synthetic)
    c = setup_admin(app)
    pid = add_profile(c)
    _spots(c, pid)                                    # the map's spots: where the editor starts
    page = c.get(f"/profiles/{pid}/aim/create").data.decode()
    assert "Open the editor" in page and "No spots yet." in page and '<option translate="no">Testmap</option>' in page
    assert "/aim/create" in c.get(f"/profiles/{pid}/aim/maps").data.decode()
    r = c.get(f"/profiles/{pid}/aim/create/new?map=testmap")
    assert r.status_code == 302 and r.headers["Location"].endswith("/aim/create/testmap")

    def boot(url):
        r = c.get(url)
        assert r.status_code == 200, url
        return json.loads(r.data.decode().split("window.NEXUS_MAP3D = ", 1)[1].split(";</script>", 1)[0])
    b = boot(f"/profiles/{pid}/aim/create/testmap")
    assert b["mode"] == "create" and b["myspot"] is None and len(b["start"]) == 4 and b["can_save"] is False
    assert b["roles"] == ["hold", "peek", "strafe", "rush"] and b["max_bots"] == 8
    api = b["save_api"]
    assert c.post(api, json=spot(map="Testmap", bots=[])).status_code == 400
    d = c.post(api, json=spot(map="Testmap")).get_json()
    sid = d["id"]
    assert d["play"].endswith(f"/aim/custom/{sid}")
    assert c.post(api, json={**spot(map="Testmap", name="Second go"), "id": sid}).get_json()["id"] == sid   # saved over
    b = boot(f"/profiles/{pid}/aim/create/testmap?id={sid}")
    assert b["myspot"]["name"] == "Second go" and b["start"] == [1.0, 0.0, 2.0, b["myspot"]["yaw"]]
    p = boot(f"/profiles/{pid}/aim/custom/{sid}?skill=radiant&gun=Sheriff&reps=3")
    assert p["mode"] == "custom" and p["myspot"]["id"] == sid and p["gun"]["name"] == "Sheriff"
    assert p["opts"]["skill"] == "radiant" and p["opts"]["react"] == 0.22 and p["opts"]["reps"] == 3 and p["drill"]["id"] == f"c-{sid}"
    assert boot(f"/profiles/{pid}/aim/custom/{sid}?skill=")["opts"]["skill"] == ""          # classic
    assert boot(f"/profiles/{pid}/aim/custom/{sid}")["opts"]["skill"] == "gold"            # they shoot back by default
    r = c.post(f"/api/profiles/{pid}/aim/drill/c-{sid}/runs", json={"kind": "hold", "reps": [1.25, None]})
    assert r.status_code == 200 and r.get_json()["history"]["best"] == 1.25
    runs = dr.read_runs(Path(app.extensions["nexus"]["store"].data_dir) / "profiles" / str(pid) / "stats")
    assert runs[f"c-{sid}"][0]["kind"] == "custom"
    page = c.get(f"/profiles/{pid}/aim/create").data.decode()
    assert "Second go" in page and "your best 1.25 s" in page and "1 peeker · 1 holder · 1 box" in page
    assert c.post(f"/api/profiles/{pid}/aim/drill/c-0000000000/runs", json={"reps": [1]}).status_code == 404
    assert c.get(f"/profiles/{pid}/aim/custom/0000000000").status_code == 404
    assert c.get(f"/profiles/{pid}/aim/create/nomap").status_code == 404
    assert c.get(f"/profiles/{pid}/aim/create/testmap?id=0000000000").status_code == 200    # no such spot: a new one
    r = c.post(f"/profiles/{pid}/aim/myspots/{sid}/delete")
    assert r.status_code == 302 and c.get(f"/profiles/{pid}/aim/custom/{sid}").status_code == 404


def test_scripts():
    js = (STATIC / "drill.js").read_text()
    for x in ("const CREATE = MODE === 'create', CUSTOM = MODE === 'custom';", "function put()", "function takeAway()",
              "function saveSpot()", "function creatorPanel(el)", "const clear = (a, b) => V().visible(a, b) && !throughSmoke(a, b) && !boxBetween(a, b);",
              "const seeFrom = (a, p) => V().visible(a, p) && !boxBetween(a, p);", "!inBox(x, z, m.y)", "GF.boxRay(BOXES, o, d, hit[2])",
              "V().setLayer({tick, models, objects, radar, viewmodel, boxes,", "peekPath(b.p, b.role === 'peek' ? 'wide' : b.role, delay)",
              "if (CREATE && locked() && /^Digit[1-8]$/.test(e.code))", "if (CREATE) { setTool(S.tool + (e.deltaY < 0 ? TOOLS.length - 1 : 1)); return; }"):
        assert x in js, x
    m3 = (STATIC / "map3d.js").read_text()
    assert "function drawBoxes(bx)" in m3 and "if (layer && layer.boxes) drawBoxes(layer.boxes());" in m3


def test_texts_and_version():
    import nexus
    de = json.loads((ROOT / "nexus/i18n/de.json").read_text())
    for k in ("Creator", "Open the editor", "Your spots", "Cleared", "Try it", "Build on", "Box", "Tall box", "Wall",
              "Holds", "Peeks", "Strafes", "Rushes", "Your spot", "click: put it there · right click: take away · Esc: save",
              "enemies · boxes", "Build your spot", "Your own spots"):
        assert k in de and "ß" not in de[k], k
    assert tuple(map(int, nexus.__version__.split("."))) >= (5, 20, 0)
    assert "## 5.20.0" in (ROOT / "CHANGELOG.md").read_text()
