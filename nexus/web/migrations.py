"""5.12: numbered database migrations.

`schema_version` holds the number of the last migration applied. On start, every migration with a higher number runs
once, in order, each in its own transaction, and the number is written after it. Migration 1 is everything up to 5.11
(the CREATE TABLE / ALTER TABLE checks that used to run on every start, in Store._baseline); new changes are new
functions at the end of MIGRATIONS, never edits to an old one.

    def m3_something(c):           # c: sqlite3 connection (isolation_level=None, inside BEGIN … COMMIT)
        c.execute("ALTER TABLE …")
"""
from __future__ import annotations

import sqlite3


def m2_docs(c: sqlite3.Connection) -> None:
    """JSON documents that used to be files in the data folder (docstore.py)."""
    c.execute("CREATE TABLE IF NOT EXISTS docs (key TEXT PRIMARY KEY, body TEXT NOT NULL, updated TEXT NOT NULL)")


def m3_share_links(c: sqlite3.Connection) -> None:
    """5.13: read-only links to a strat, a map's strats or the prep against an opponent (sharelinks.py)."""
    c.execute("CREATE TABLE IF NOT EXISTS share_links (token TEXT PRIMARY KEY, kind TEXT NOT NULL, team_id INTEGER NOT NULL, "
              "ref TEXT NOT NULL, created_by INTEGER, created TEXT NOT NULL, views INTEGER NOT NULL DEFAULT 0)")
    c.execute("CREATE INDEX IF NOT EXISTS share_links_team ON share_links(team_id)")


def m4_passkeys_discord(c: sqlite3.Connection) -> None:
    """5.14: passkeys, and a Discord account linked to a Nexus account (log in with Discord)."""
    c.execute("CREATE TABLE IF NOT EXISTS passkeys (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, "
              "cred_id TEXT NOT NULL UNIQUE, public_key BLOB NOT NULL, sign_count INTEGER NOT NULL DEFAULT 0, "
              "name TEXT NOT NULL DEFAULT '', created TEXT NOT NULL, last_used TEXT NOT NULL DEFAULT '')")
    cols = [r[1] for r in c.execute("PRAGMA table_info(users)")]
    if "discord_id" not in cols:
        c.execute("ALTER TABLE users ADD COLUMN discord_id TEXT NOT NULL DEFAULT ''")


def m5_tokens_team_log(c: sqlite3.Connection) -> None:
    """5.57: the access tokens (5.48, scope 5.53) and the team history (5.48, url 5.51) were added to the baseline,
    which only runs on a database that has none yet: a database from before 5.48 never got them (Account: "no such
    table: api_tokens"). Created here when missing, with every column."""
    c.execute("CREATE TABLE IF NOT EXISTS team_log (id INTEGER PRIMARY KEY AUTOINCREMENT, "
              "team_id INTEGER NOT NULL REFERENCES teams(id) ON DELETE CASCADE, user_id INTEGER, kind TEXT NOT NULL, "
              "what TEXT NOT NULL, detail TEXT NOT NULL DEFAULT '', n INTEGER NOT NULL DEFAULT 1, at TEXT NOT NULL, "
              "url TEXT NOT NULL DEFAULT '')")
    c.execute("CREATE INDEX IF NOT EXISTS team_log_team ON team_log(team_id, id)")
    if "url" not in [r[1] for r in c.execute("PRAGMA table_info(team_log)")]:
        c.execute("ALTER TABLE team_log ADD COLUMN url TEXT NOT NULL DEFAULT ''")
    c.execute("CREATE TABLE IF NOT EXISTS api_tokens (id INTEGER PRIMARY KEY AUTOINCREMENT, "
              "user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, name TEXT NOT NULL, "
              "token_hash TEXT NOT NULL UNIQUE, session_key TEXT NOT NULL, created_at TEXT NOT NULL, last_used TEXT, "
              "scope TEXT NOT NULL DEFAULT '')")
    if "scope" not in [r[1] for r in c.execute("PRAGMA table_info(api_tokens)")]:
        c.execute("ALTER TABLE api_tokens ADD COLUMN scope TEXT NOT NULL DEFAULT ''")


# (number, name, function). Number 1 is the baseline (Store._baseline), always run first.
MIGRATIONS = [
    (2, "documents table (JSON files into the database)", m2_docs),
    (3, "share links", m3_share_links),
    (4, "passkeys, Discord login", m4_passkeys_discord),
    (5, "access tokens and team history on older databases", m5_tokens_team_log),
]


def version(c: sqlite3.Connection) -> int:
    c.execute("CREATE TABLE IF NOT EXISTS schema_version (version INTEGER NOT NULL)")
    row = c.execute("SELECT version FROM schema_version").fetchone()
    return int(row[0]) if row else 0


def _set(c: sqlite3.Connection, v: int) -> None:
    if c.execute("SELECT 1 FROM schema_version").fetchone():
        c.execute("UPDATE schema_version SET version = ?", (v,))
    else:
        c.execute("INSERT INTO schema_version(version) VALUES(?)", (v,))


def run(c: sqlite3.Connection, baseline) -> list[int]:
    """Bring the database up to date. -> the numbers applied this time."""
    done = []
    if version(c) < 1:
        baseline(c)                      # idempotent checks: safe on a database from any earlier version
        _set(c, 1)
        done.append(1)
    for n, _name, fn in MIGRATIONS:
        if n <= version(c):
            continue
        c.execute("BEGIN")
        try:
            fn(c)
            _set(c, n)
            c.execute("COMMIT")
        except Exception:
            c.execute("ROLLBACK")
            raise
        done.append(n)
    return done


def latest() -> int:
    return max([1, *(n for n, _, _ in MIGRATIONS)])
