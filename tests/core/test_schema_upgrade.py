"""5.60: a database from an old version, brought up to date, has every table, column and index a new one has.

5.48 and 5.51/5.53 added tables and columns to the baseline (Store._baseline), which only runs on a database that has
none yet, so older databases never got them (5.59.1: "no such table: api_tokens"). This test starts from the database
5.12 made (schema_5_12.sql, at migration 2) and opens it with today's code: anything new that isn't a numbered
migration (migrations.py) shows up here as missing."""
import sqlite3
from pathlib import Path

from nexus.web import migrations
from nexus.web.store import Store

OLD = Path(__file__).with_name("schema_5_12.sql")


def shape(db: Path) -> dict:
    c = sqlite3.connect(db)
    try:
        tables = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'")]
        out = {t: sorted(r[1] for r in c.execute(f"PRAGMA table_info({t})")) for t in tables}
        out["(indexes)"] = sorted(r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type = 'index' AND sql IS NOT NULL"))
        return out
    finally:
        c.close()


def test_old_database_upgrades_to_the_same_shape(tmp_path):
    new = Store(tmp_path / "new")
    old_dir = tmp_path / "old"
    old_dir.mkdir()
    db = old_dir / Path(new.db_path).name
    c = sqlite3.connect(db)
    c.executescript(OLD.read_text())
    c.execute("CREATE TABLE schema_version (version INTEGER NOT NULL)")
    c.execute("INSERT INTO schema_version(version) VALUES(2)")
    c.commit()
    c.close()
    up = Store(old_dir)
    assert Path(up.db_path) == db
    assert migrations.version(sqlite3.connect(db)) == migrations.latest()
    want, got = shape(new.db_path), shape(db)
    missing = {t: sorted(set(cols) - set(got.get(t, []))) for t, cols in want.items() if set(cols) - set(got.get(t, []))}
    assert not missing, f"An old database doesn't get these after the upgrade (add a numbered migration): {missing}"
