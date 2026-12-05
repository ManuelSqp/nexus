"""5.25: share your own spots with a code (ABCD-EFGH); anyone on this server adds a copy to their spots."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from test_3d_comments_utility import _replay  # noqa: E402
from test_creator import spot  # noqa: E402
from test_game_files import _game_app  # noqa: E402
from test_general_drills import _spots  # noqa: E402
from helpers import add_profile, make_user, setup_admin  # noqa: E402,F401

from nexus import docstore  # noqa: E402
from nexus.stats import myspots as ms  # noqa: E402

ROOT = Path(__file__).parents[2]


def test_codes(tmp_path):
    assert ms.norm_code("abcd-efgh") == "ABCDEFGH" and ms.norm_code(" ab cd ef gh ") == "ABCDEFGH"
    assert ms.norm_code("OIL0-1234") == "01101234"                    # O = 0, I and L = 1
    assert ms.norm_code("ABC") == "" and ms.norm_code("ABCD-EFG!") == "" and ms.norm_code(None) == ""
    assert ms.show_code("ABCDEFGH") == "ABCD-EFGH" and ms.show_code("") == ""
    s = ms.clean(spot(), ["Ascent"])
    c1 = ms.share(tmp_path, 1, "burn", 7, "aaaaaaaaaa", s)
    assert len(c1) == 8 and all(ch in ms.CODE_ABC for ch in c1)
    assert ms.share(tmp_path, 1, "burn", 7, "aaaaaaaaaa", s) == c1                # the same spot: the same code
    c2 = ms.share(tmp_path, 1, "burn", 7, "bbbbbbbbbb", s)
    c3 = ms.share(tmp_path, 2, "bob", 9, "aaaaaaaaaa", s)
    assert len({c1, c2, c3}) == 3 and ms.codes_for(tmp_path, 7) == {"aaaaaaaaaa": c1, "bbbbbbbbbb": c2}
    ms.refresh(tmp_path, 7, "aaaaaaaaaa", {**s, "name": "Changed"})
    assert ms.by_code(tmp_path, ms.show_code(c1).lower())["spot"]["name"] == "Changed"
    assert ms.unshare(tmp_path, pid=7, sid="aaaaaaaaaa") == 1 and ms.by_code(tmp_path, c1) is None
    assert ms.unshare(tmp_path, uid=1) == 1 and ms.unshare(tmp_path, pid=9) == 1 and ms.codes_for(tmp_path, 9) == {}
    assert docstore.managed(ms.codes_path(tmp_path))


def test_share_add_and_stop(app, synthetic):  # noqa: F811
    _replay(app, synthetic)
    _game_app(app, synthetic)
    admin = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    data = Path(store.data_dir)
    pid = add_profile(admin)
    _spots(admin, pid)
    sid = admin.post(f"/api/profiles/{pid}/aim/myspots", json=spot(map="Testmap", name="B Long")).get_json()["id"]
    page = admin.get(f"/profiles/{pid}/aim/create").data.decode()
    assert f'id="spot-{sid}"' in page and f"/aim/myspots/{sid}/share" in page and "A spot from a friend" in page
    r = admin.post(f"/profiles/{pid}/aim/myspots/{sid}/share")
    assert r.status_code == 302 and r.headers["Location"].endswith(f"#spot-{sid}")
    code = ms.show_code(ms.code_of(data, pid, sid))
    page = admin.get(f"/profiles/{pid}/aim/create").data.decode()
    assert f"Code for B Long: {code}." in page and f'data-copy="{code}"' in page and "Stop sharing" in page
    admin.post(f"/api/profiles/{pid}/aim/myspots", json={**spot(map="Testmap", name="B Long v2"), "id": sid})
    assert ms.by_code(data, code)["spot"]["name"] == "B Long v2"                     # the code gives the new version
    # a friend adds it
    c = make_user(app, admin, "burn")
    their = add_profile(c, "burn", "#EU1")
    r = c.post(f"/profiles/{their}/aim/myspots/import", data={"code": code.lower().replace("-", " ")})
    assert r.status_code == 302
    mine = ms.read(data / "profiles" / str(their) / "stats")
    assert [x["name"] for x in mine] == ["B Long v2 (from manuel)"] and mine[0]["bots"] == ms.read(data / "profiles" / str(pid) / "stats")[0]["bots"]
    assert "Added B Long v2 (from manuel)." in c.get(f"/profiles/{their}/aim/create").data.decode()
    # wrong codes
    c.post(f"/profiles/{their}/aim/myspots/import", data={"code": "nope"})
    assert "A code has 8 letters and numbers" in c.get(f"/profiles/{their}/aim/create").data.decode()
    c.post(f"/profiles/{their}/aim/myspots/import", data={"code": "ZZZZ-ZZZZ"})
    assert "No spot has that code" in c.get(f"/profiles/{their}/aim/create").data.decode()
    for _ in range(20):
        c.post(f"/profiles/{their}/aim/myspots/import", data={"code": "ZZZZ-ZZZY"})
    c.post(f"/profiles/{their}/aim/myspots/import", data={"code": code})
    assert "Too many wrong codes" in c.get(f"/profiles/{their}/aim/create").data.decode()
    assert len(ms.read(data / "profiles" / str(their) / "stats")) == 1
    # others can't share, stop or import into someone else's player
    assert c.post(f"/profiles/{pid}/aim/myspots/{sid}/share").status_code in (403, 404)
    assert c.post(f"/profiles/{pid}/aim/myspots/{sid}/unshare").status_code in (403, 404)
    assert c.post(f"/profiles/{pid}/aim/myspots/import", data={"code": code}).status_code in (403, 404)
    # stop sharing: the code stops working, the friend's copy stays
    admin.post(f"/profiles/{pid}/aim/myspots/{sid}/unshare")
    assert ms.by_code(data, code) is None and len(ms.read(data / "profiles" / str(their) / "stats")) == 1
    # the code goes with the spot, the player and the account
    admin.post(f"/profiles/{pid}/aim/myspots/{sid}/share")
    admin.post(f"/profiles/{pid}/aim/myspots/{sid}/delete")
    assert ms.codes_for(data, pid) == {}
    sid2 = c.post(f"/api/profiles/{their}/aim/myspots", json=spot(map="Testmap", name="Mine")).get_json()["id"]
    c.post(f"/profiles/{their}/aim/myspots/{sid2}/share")
    assert ms.codes_for(data, their)
    c.post("/account/delete", data={"confirm": "burn", "password": "user-pass-123"})
    assert store.user_by_name("burn") is None and ms.codes_for(data, their) == {}


def test_texts_and_version():
    import nexus
    de = json.loads((ROOT / "nexus/i18n/de.json").read_text())
    for k in ("A spot from a friend", "Spot code", "Add it to my spots", "Share", "Stop sharing", "Copy", "Copied",
              "Code for {x}: {y}. Anyone on this server can add it to their spots.", "Added {x}.",
              "That code doesn't work any more. Spots others already added stay theirs.",
              "No spot has that code (or its map has no 3D view here).", "A code has 8 letters and numbers, like ABCD-EFGH.",
              "Too many wrong codes. Try again in a few minutes."):
        assert k in de and "ß" not in de[k], k
    assert tuple(map(int, nexus.__version__.split("."))) >= (5, 25, 0)
    assert "## 5.25.0" in (ROOT / "CHANGELOG.md").read_text()
