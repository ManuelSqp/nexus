"""5.12: numbered migrations and the practice files in the database (docstore)."""
import json
import sqlite3
import threading

from helpers import add_profile, setup_admin

from nexus import docstore as ds
from nexus.web import migrations
from nexus.web.store import Store


def test_migrations(tmp_path):
    s = Store(tmp_path)
    assert s.migrated == [1, *(n for n, _, _ in migrations.MIGRATIONS)]
    c = sqlite3.connect(tmp_path / "nexus.db")
    assert migrations.version(c) == migrations.latest()
    assert c.execute("SELECT name FROM sqlite_master WHERE name = 'docs'").fetchone()
    assert Store(tmp_path).migrated == []                       # once
    # a database from before 5.12 (no schema_version): the baseline runs, then the new ones
    c.execute("DROP TABLE schema_version")
    c.execute("DROP TABLE docs")
    c.commit()
    assert Store(tmp_path).migrated == [1, *(n for n, _, _ in migrations.MIGRATIONS)]
    # a migration that fails leaves the version where it was
    calls = []

    def bad(conn):
        calls.append(1)
        conn.execute("CREATE TABLE half (x)")
        raise RuntimeError("boom")
    top = migrations.latest()
    migrations.MIGRATIONS.append((99, "test", bad))
    try:
        try:
            Store(tmp_path)
            raise AssertionError("should fail")
        except RuntimeError:
            pass
        assert migrations.version(c) == top and not c.execute("SELECT name FROM sqlite_master WHERE name = 'half'").fetchone()
    finally:
        migrations.MIGRATIONS.pop()


def test_docstore(tmp_path):
    Store(tmp_path)
    f = tmp_path / "profiles" / "4" / "stats" / "trainer.json"
    f.parent.mkdir(parents=True)
    f.write_text(json.dumps({"runs": [1, 2]}))
    assert ds.read(f, {}) == {"runs": [1, 2]}                    # moved over on the first read
    assert not f.exists() and (f.parent / "trainer.json.moved").exists() and ds.exists(f)
    ds.write(f, {"runs": [3]})
    assert ds.read(f) == {"runs": [3]} and not f.exists()
    u = tmp_path / "aim" / "user-7.json"
    ds.write(u, {"routines": []})
    assert ds.exists(u) and not u.exists() and ds.read(u) == {"routines": []}
    # not a practice file (match cache, listed folders): stays a file
    m = tmp_path / "cache" / "matches" / "abc.json"
    ds.write(m, {"x": 1})
    assert m.exists() and json.loads(m.read_text()) == {"x": 1} and ds.read(m) == {"x": 1}
    # outside a data folder: a file
    other = tmp_path.parent / f"{tmp_path.name}-x" / "trainer.json"
    ds.write(other, {"y": 2})
    assert other.exists() and ds.read(other) == {"y": 2}
    assert ds.under(tmp_path / "profiles" / "4") == [("stats/trainer.json", {"runs": [3]})]
    assert ds.delete_under(tmp_path / "profiles" / "4") == 1 and not ds.exists(f) and ds.read(f, "gone") == "gone"
    ds.delete(u)
    assert not ds.exists(u)
    # many threads writing at once: no lost or broken document
    g = tmp_path / "teams" / "1" / "aimboard.json"

    def w(i):
        for k in range(20):
            ds.write(g, {"by": i, "k": k})
    ts = [threading.Thread(target=w, args=(i,)) for i in range(6)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert set(ds.read(g)) == {"by", "k"}


def test_practice_files_in_the_database_and_export(app):  # noqa: F811 (fixture)
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    pid = add_profile(c)
    f = store.profile_dir(pid) / "stats" / "sound.json"
    ds.write(f, {"runs": [{"score": 9}]})
    assert not f.exists() and ds.exists(f)
    r = c.post("/account/export")
    if r.status_code == 200 and r.data[:2] == b"PK":
        import io
        import zipfile
        z = zipfile.ZipFile(io.BytesIO(r.data))
        assert any(n.endswith("/files/stats/sound.json") for n in z.namelist())
    from nexus.web.ops import export_user
    import zipfile
    dest = store.data_dir / "x.zip"
    export_user(store, store.user_by_name("manuel"), dest)
    names = zipfile.ZipFile(dest).namelist()
    assert any(n.endswith("/files/stats/sound.json") for n in names)
    c.post(f"/profiles/{pid}/delete")
    if store.profile(pid) is None:
        assert not ds.exists(f)
