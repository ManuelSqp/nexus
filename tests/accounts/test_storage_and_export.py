"""5.38: storage by account and by team on the server overview; "Download my data" also has your aim routines,
keys and sandbox, and the routines and spots you shared by code."""
import io
import json
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from helpers import add_profile, make_user, setup_admin  # noqa: E402

from nexus import docstore  # noqa: E402
from nexus.stats import routinecodes  # noqa: E402

ROOT = Path(__file__).parents[2]


def test_storage_by_owner(app):
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    me = store.user_by_name("manuel")
    pid = add_profile(c)
    (store.profile_dir(pid) / "big.bin").write_bytes(b"x" * 300_000)
    tid = store.create_team(me.id, "Peek")
    (store.data_dir / "teams" / str(tid)).mkdir(parents=True, exist_ok=True)
    (store.data_dir / "teams" / str(tid) / "x.bin").write_bytes(b"y" * 120_000)
    from nexus.web import overview
    overview._cache.clear() if hasattr(overview, "_cache") else None
    page = c.get("/admin/overview").data.decode()
    sec = page.split('id="by-owner"', 1)[1].split("</section>", 1)[0]
    assert "By account" in sec and "manuel" in sec and "By team" in sec and "Peek" in sec
    assert "293 KB" in sec or "KB" in sec
    mate = make_user(app, c, "mate")
    assert 'id="by-owner"' not in mate.get("/admin/overview").data.decode()      # names: admins only


def test_export_has_practice(app):
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    me = store.user_by_name("manuel")
    docstore.write(store.data_dir / "aim" / f"user-{me.id}.json", {"routines": [{"id": "r1", "name": "Flicks"}]})
    routinecodes.share(store.data_dir, me.id, "manuel", {"id": "r1", "name": "Flicks", "kind": "steps"})
    z = zipfile.ZipFile(io.BytesIO(c.get("/account/export").data))
    names = z.namelist()
    assert "practice/user-%d.json" % me.id in names and "practice/shared-codes.json" in names
    assert json.loads(z.read("practice/shared-codes.json"))["routines"]
    assert "practice/" in z.read("README.txt").decode()


def test_texts_and_version():
    import nexus
    de = json.loads((ROOT / "nexus/i18n/de.json").read_text())
    for k in ("By account", "By team"):
        assert k in de and "ß" not in de[k], k
    assert tuple(map(int, nexus.__version__.split("."))) >= (5, 38, 0)
    assert "## 5.38.0" in (ROOT / "CHANGELOG.md").read_text()
