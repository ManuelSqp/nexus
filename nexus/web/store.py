"""SQLite storage for the web app: settings, user accounts, player profiles and coaching jobs.

Every profile belongs to one user (its workspace). Jobs belong to a profile, so
they belong to that profile's owner too. Server settings are shared.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import threading
import time
from dataclasses import dataclass, fields
from datetime import datetime, timedelta, timezone
from pathlib import Path

from werkzeug.security import check_password_hash, generate_password_hash

from ..safepath import safe_join
from ..config import (ClaudeCfg, CoachCfg, Config, HenrikCfg, OllamaCfg, PathsCfg, PlayerCfg, ReplayCfg,
                      VideoCfg, load_config)
from .. import atomic

PROFILES_TABLE = """
CREATE TABLE IF NOT EXISTS {name} (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  owner_id   INTEGER REFERENCES users(id) ON DELETE CASCADE,
  name       TEXT NOT NULL COLLATE NOCASE,
  tag        TEXT NOT NULL COLLATE NOCASE,
  region     TEXT NOT NULL DEFAULT 'eu',
  platform   TEXT NOT NULL DEFAULT 'pc',
  mode       TEXT NOT NULL DEFAULT 'both',
  language   TEXT NOT NULL DEFAULT 'English',
  playbook   TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  position   INTEGER NOT NULL DEFAULT 0,
  UNIQUE(owner_id, name, tag)
);
"""

SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (
  key   TEXT PRIMARY KEY,
  value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS users (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  username      TEXT NOT NULL UNIQUE COLLATE NOCASE,
  password_hash TEXT NOT NULL,
  is_admin      INTEGER NOT NULL DEFAULT 0,
  vod_dir       TEXT NOT NULL DEFAULT '',
  session_key   TEXT NOT NULL,
  disabled      INTEGER NOT NULL DEFAULT 0,
  created_at    TEXT NOT NULL,
  last_login    TEXT NOT NULL DEFAULT ''
);
""" + PROFILES_TABLE.format(name="profiles") + """
CREATE TABLE IF NOT EXISTS jobs (
  id          TEXT PRIMARY KEY,
  profile_id  INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
  match_id    TEXT NOT NULL,
  map         TEXT NOT NULL DEFAULT '',
  score       TEXT NOT NULL DEFAULT '',
  started_at_match TEXT NOT NULL DEFAULT '',
  mode        TEXT NOT NULL,
  vod_path    TEXT NOT NULL DEFAULT '',
  vod_name    TEXT NOT NULL DEFAULT '',
  options     TEXT NOT NULL DEFAULT '{}',
  status      TEXT NOT NULL DEFAULT 'queued',
  log         TEXT NOT NULL DEFAULT '',
  error       TEXT NOT NULL DEFAULT '',
  html_path   TEXT NOT NULL DEFAULT '',
  json_path   TEXT NOT NULL DEFAULT '',
  created_at  TEXT NOT NULL,
  started_at  TEXT NOT NULL DEFAULT '',
  finished_at TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS push_subs (
  endpoint   TEXT PRIMARY KEY,
  user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  keys       TEXT NOT NULL DEFAULT '{}',
  agent      TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS jobs_profile ON jobs(profile_id, created_at);
CREATE TABLE IF NOT EXISTS teams (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  owner_id   INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  name       TEXT NOT NULL,
  members    TEXT NOT NULL DEFAULT '[]',
  maps       TEXT NOT NULL DEFAULT '[]',
  meta       TEXT NOT NULL DEFAULT '',
  queue      TEXT NOT NULL DEFAULT 'all',
  created_at TEXT NOT NULL,
  premier    TEXT NOT NULL DEFAULT '{}',
  discord    TEXT NOT NULL DEFAULT '{}',
  sync       TEXT NOT NULL DEFAULT '{}',
  comp_method TEXT NOT NULL DEFAULT 'rules'
);
CREATE TABLE IF NOT EXISTS team_access (
  team_id    INTEGER NOT NULL REFERENCES teams(id) ON DELETE CASCADE,
  user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  created_at TEXT NOT NULL,
  PRIMARY KEY (team_id, user_id)
);
CREATE TABLE IF NOT EXISTS team_notes (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  team_id    INTEGER NOT NULL REFERENCES teams(id) ON DELETE CASCADE,
  author_id  INTEGER REFERENCES users(id) ON DELETE SET NULL,
  about_pid  INTEGER,
  map        TEXT NOT NULL DEFAULT '',
  text       TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS team_notes_team ON team_notes(team_id, created_at);
CREATE TABLE IF NOT EXISTS strats (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  team_id    INTEGER NOT NULL REFERENCES teams(id) ON DELETE CASCADE,
  author_id  INTEGER REFERENCES users(id) ON DELETE SET NULL,
  map        TEXT NOT NULL,
  side       TEXT NOT NULL DEFAULT 'attack',
  name       TEXT NOT NULL,
  data       TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  updated_by INTEGER
);
CREATE INDEX IF NOT EXISTS strats_team ON strats(team_id, map);
CREATE TABLE IF NOT EXISTS lineups (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  team_id    INTEGER NOT NULL REFERENCES teams(id) ON DELETE CASCADE,
  author_id  INTEGER REFERENCES users(id) ON DELETE SET NULL,
  map        TEXT NOT NULL,
  agent      TEXT NOT NULL,
  ability    TEXT NOT NULL DEFAULT '',
  side       TEXT NOT NULL DEFAULT '',
  site       TEXT NOT NULL DEFAULT '',
  title      TEXT NOT NULL,
  url        TEXT NOT NULL DEFAULT '',
  notes      TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS lineups_team ON lineups(team_id, map, agent);
CREATE TABLE IF NOT EXISTS drafts (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  team_id    INTEGER NOT NULL REFERENCES teams(id) ON DELETE CASCADE,
  author_id  INTEGER REFERENCES users(id) ON DELETE SET NULL,
  map        TEXT NOT NULL,
  name       TEXT NOT NULL,
  data       TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  updated_by INTEGER
);
CREATE INDEX IF NOT EXISTS drafts_team ON drafts(team_id, map);
CREATE TABLE IF NOT EXISTS strat_versions (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  strat_id   INTEGER NOT NULL REFERENCES strats(id) ON DELETE CASCADE,
  name       TEXT NOT NULL DEFAULT '',
  data       TEXT NOT NULL,
  saved_at   TEXT NOT NULL,
  saved_by   INTEGER
);
CREATE INDEX IF NOT EXISTS strat_versions_strat ON strat_versions(strat_id, id);
CREATE TABLE IF NOT EXISTS availability (
  team_id    INTEGER NOT NULL REFERENCES teams(id) ON DELETE CASCADE,
  pid        INTEGER NOT NULL,
  day        TEXT NOT NULL,
  state      TEXT NOT NULL,
  note       TEXT NOT NULL DEFAULT '',
  updated_by INTEGER,
  updated_at TEXT NOT NULL,
  PRIMARY KEY (team_id, pid, day)
);
CREATE TABLE IF NOT EXISTS inbox (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  title      TEXT NOT NULL,
  body       TEXT NOT NULL DEFAULT '',
  url        TEXT NOT NULL DEFAULT '',
  kind       TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  read_at    TEXT
);
CREATE INDEX IF NOT EXISTS inbox_user ON inbox(user_id, id);
CREATE TABLE IF NOT EXISTS devices (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  name        TEXT NOT NULL,
  token_hash  TEXT NOT NULL UNIQUE,
  session_key TEXT NOT NULL,
  created_at  TEXT NOT NULL,
  last_used   TEXT
);
CREATE TABLE IF NOT EXISTS team_log (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  team_id     INTEGER NOT NULL REFERENCES teams(id) ON DELETE CASCADE,
  user_id     INTEGER,
  kind        TEXT NOT NULL,
  what        TEXT NOT NULL,
  detail      TEXT NOT NULL DEFAULT '',
  n           INTEGER NOT NULL DEFAULT 1,
  at          TEXT NOT NULL,
  url         TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS team_log_team ON team_log(team_id, id);
CREATE TABLE IF NOT EXISTS api_tokens (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  name        TEXT NOT NULL,
  token_hash  TEXT NOT NULL UNIQUE,
  session_key TEXT NOT NULL,
  created_at  TEXT NOT NULL,
  last_used   TEXT,
  scope       TEXT NOT NULL DEFAULT ''
);
"""

DEFAULTS: dict[str, str] = {
    "henrik_api_key": "",
    "henrik_base_url": "https://api.henrikdev.xyz",
    # env var lets a container/service point at Ollama without touching the database
    "ollama_url": os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434"),
    "ollama_model": "qwen3.8:27b",
    "ollama_think": "off",
    "ollama_temperature": "0.3",
    "ollama_num_ctx": "16384",
    "ollama_parallel": "4",
    "ollama_timeout_s": "300",
    # Claude through Anthropic's API (optional): models offered next to the local one
    "claude_api_key": os.environ.get("ANTHROPIC_API_KEY", ""),
    "claude_models": "claude-haiku-5-5, claude-sonnet-5-5, claude-opus-5-5",
    "claude_budget_usd": "20",         # per month, 0 = no limit
    "claude_fallback": "1",            # API not usable -> local model answers
    "llm_auto": "",                    # model for jobs that run by themselves (nightly reviews, weekly focus)
    "backup_on": "1",                  # nightly backup of the data folder (Settings › Backups)
    "backup_dir": "",                  # empty = data/backups; better a NAS folder
    "backup_keep": "14",
    "backup_before_update": "day",     # 5.108: always | day (only if the last backup is older than 24 h) | never
    "backup_last": "",
    "minimap_roi": "0.012, 0.025, 0.215, 0.382",
    "killfeed_roi": "0.70, 0.08, 0.29, 0.25",
    "sample_fps": "4",
    # positions (4.9): "replay" = the game's replay file when there is one (else the VOD minimap),
    # "vod" = only the VOD minimap, as before 4.9
    "replay_source": "replay",
    "coach_tools": "1",                # 5.154.0: Ask the coach looks things up with tools
    "coach_engine": "rounds",
    "discord_client_secret": "",   # 5.14: log in with Discord (OAuth2)      # 5.11: "rounds" (a call per round) or "findings" (one call, claims checked)
    "vrfkit_path": "",             # empty = $NEXUS_VRFKIT, PATH or ~/.cargo/bin/vrfkit
    "comp_rules_yaml": "",         # optional: edited map rules for team comps (empty = built-in stats/comp_rules.yaml)
    "workers": "1",
    "allow_signup": "0",
    "max_upload_gb": "20",         # per uploaded VOD
    "companion_keep_days": "14",   # clips from the companion app that no report used yet
    "auto_clips": "1",             # 5.00: cut a report's highlights when it's done
    "storage_auto_days": "0",      # 5.00: delete uploaded videos and cut clips older than this, daily (0 = never)
    "storage_auto_last": "0",
    "max_jobs_per_user": "3",      # queued + running at the same time
    "youtube_api_key": "",         # optional: inline videos on the Pro & videos page
    # web search for the coach (Settings › Web search): "", "duckduckgo", "searxng" or "claude", plus a backup
    "search_provider": "duckduckgo",
    "search_backup": "searxng" if os.environ.get("SEARXNG_URL") else "",
    "searxng_url": os.environ.get("SEARXNG_URL", ""),
    "pros_yaml": "",               # optional: edited pro list (empty = built-in stats/pros.yaml)
    "secret_key": "",
    "vod_dir": "",                 # legacy (pre-accounts): moved to the first admin on setup
    "access_password_hash": "",    # legacy (pre-accounts): replaced by user accounts
}

REGIONS = ["eu", "na", "ap", "kr", "latam", "br"]
PLATFORMS = ["pc", "console"]
MODES = ["both", "team", "player"]
MIN_PASSWORD = 8


def _float(v, default: float = 0.0) -> float:
    try:
        return max(0.0, float(v))
    except (TypeError, ValueError):
        return default


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def parse_roi(text: str) -> list[float]:
    vals = [float(x) for x in text.replace(";", ",").split(",") if x.strip()]
    if len(vals) != 4 or not all(0 <= v <= 1 for v in vals) or vals[2] <= 0 or vals[3] <= 0:
        raise ValueError("needs 4 numbers between 0 and 1: x, y, width, height")
    return vals


def validate_username(name: str) -> str | None:
    if not 3 <= len(name) <= 32:
        return "Username must have 3 to 32 characters."
    if not all(c.isalnum() or c in "-_." for c in name):
        return "Username may only contain letters, digits, - _ and ."
    return None


def validate_password(pw: str) -> str | None:
    if len(pw) < MIN_PASSWORD:
        return f"Password must have at least {MIN_PASSWORD} characters."
    return None


@dataclass
class User:
    id: int
    username: str
    password_hash: str
    is_admin: int
    vod_dir: str
    session_key: str
    disabled: int
    created_at: str
    last_login: str
    display_name: str = ""     # in-game name, e.g. Name#TAG
    prefs: str = "{}"          # JSON: look & feel (style, animation switches)
    perms: str = ""            # extra rights an admin gave this user, comma separated (e.g. "overview")
    last_seen: str = ""        # last page or API call while logged in (updated at most once a minute)
    email: str = ""            # 5.5: for "Forgot your password?" (only used for that)
    totp_secret: str = ""      # 5.6: two-factor login (authenticator app); empty = off
    totp_backup: str = "[]"    # 5.6: hashes of the unused backup codes (JSON)
    totp_last: int = 0         # 5.6: the last 30-second step a code was used for (no code works twice)
    discord_id: str = ""       # 5.14: log in with Discord

    @property
    def two_factor(self) -> bool:
        return bool(self.totp_secret)

    def can(self, perm: str) -> bool:
        return bool(self.is_admin) or perm in {x.strip() for x in (self.perms or "").split(",")}

    @property
    def label(self) -> str:
        return self.display_name or self.username

    @property
    def ui(self) -> dict:
        """Look & feel with defaults filled in (see web/ui.py)."""
        from .ui import ui_prefs
        try:
            return ui_prefs(json.loads(self.prefs or "{}"))
        except ValueError:
            return ui_prefs({})


@dataclass
class Profile:
    id: int
    owner_id: int | None
    name: str
    tag: str
    region: str
    platform: str
    mode: str
    language: str
    playbook: str
    created_at: str
    position: int = 0

    @property
    def riot_id(self) -> str:
        return f"{self.name}#{self.tag}"


@dataclass
class Job:
    id: str
    profile_id: int
    match_id: str
    map: str
    score: str
    started_at_match: str
    mode: str
    vod_path: str
    vod_name: str
    options: str
    status: str
    log: str
    error: str
    html_path: str
    json_path: str
    created_at: str
    started_at: str
    finished_at: str
    share_token: str = ""           # read-only link /share/<token> (empty = not shared)

    @property
    def opts(self) -> dict:
        return json.loads(self.options or "{}")


@dataclass
class Team:
    id: int
    owner_id: int
    name: str
    members: str          # JSON [{"pid": 1, "kind": "starter" | "sub"}]
    maps: str             # JSON ["Ascent", ...]
    meta: str             # YAML, see stats/comp.py META_EXAMPLE
    queue: str
    created_at: str
    premier: str = "{}"   # JSON {name, tag, region, id, placement, stats, synced_at}
    discord: str = "{}"   # JSON {prep_url, focus_url, weekly_day, weekly_hour, last_focus_week}
    sync: str = "{}"      # JSON {nightly (default on), hour (default 2), last_day, last_try, last_at}
    comp_method: str = "rules"   # comp suggestions: "rules" = map rules + stats (4.9), "stats" = stats only (before 4.9)

    @property
    def sync_info(self) -> dict:
        try:
            d = json.loads(self.sync or "{}")
        except ValueError:
            d = {}
        d.setdefault("nightly", True)
        d.setdefault("hour", 2)
        return d

    @property
    def discord_info(self) -> dict:
        try:
            return json.loads(self.discord or "{}")
        except ValueError:
            return {}

    @property
    def premier_info(self) -> dict:
        try:
            return json.loads(self.premier or "{}")
        except ValueError:
            return {}

    @property
    def member_list(self) -> list[dict]:
        return json.loads(self.members or "[]")

    @property
    def map_list(self) -> list[str]:
        return json.loads(self.maps or "[]")


def roster_changes(old: list[dict], new: list[dict], profile) -> list[tuple[str, str]]:
    """5.48: what changed between two member lists: [(what, player name)] (joined, left, now a starter / a sub)."""
    def by(ms):
        return {m.get("pid"): m for m in ms if isinstance(m, dict) and m.get("pid") and m.get("kind") != "removed"}
    a, b = by(old), by(new)

    def name(pid):
        p = profile(pid)
        return p.name if p is not None else f"#{pid}"
    out = [("Joined the roster", name(pid)) for pid in b if pid not in a]
    out += [("Left the roster", name(pid)) for pid in a if pid not in b]
    for pid in a.keys() & b.keys():
        ka, kb = a[pid].get("kind") or "starter", b[pid].get("kind") or "starter"
        if ka != kb:
            out.append((f"Now a {'starter' if kb == 'starter' else 'sub'}" if kb in ("starter", "sub") else f"Now: {kb}", name(pid)))
    return out


def _load(cls, row):
    """Build a dataclass from a DB row. Columns this code version doesn't know are ignored,
    so a database touched by a newer/older version never crashes the app."""
    names = {f.name for f in fields(cls)}
    return cls(**{k: v for k, v in dict(row).items() if k in names})


def _adopt_old_db(data_dir: Path) -> None:
    """Up to 4.4 the database was valcoach.db: renamed once (with its -wal/-shm files) when nexus.db is missing."""
    old, new = data_dir / "valcoach.db", data_dir / "nexus.db"
    if old.exists() and not new.exists():
        for suffix in ("-wal", "-shm", ""):
            src = data_dir / f"valcoach.db{suffix}"
            if src.exists():
                src.rename(data_dir / f"nexus.db{suffix}")


class Store:
    def __init__(self, data_dir: Path):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        try:                                      # 5.160.1: password hashes and keys: not for other accounts on this computer
            self.data_dir.chmod(self.data_dir.stat().st_mode & 0o770)
        except OSError:                           # not ours to change (e.g. a mounted folder)
            pass
        self.db_path = self.data_dir / "nexus.db"
        _adopt_old_db(self.data_dir)
        self._lock = threading.RLock()
        self._local = threading.local()       # 4.96.1: one connection per thread, kept open (see _conn)
        self._migrate()
        if not self.get("secret_key"):
            self.set("secret_key", secrets.token_hex(32))

    # ---- connection / migration --------------------------------------------
    def _conn(self) -> sqlite3.Connection:
        """This thread's connection, opened once and then kept (4.96.1). Opening and closing one per query cost a
        WAL checkpoint (a wait for the disk) at every close: ~40 ms per page on a VM disk on network storage.
        synchronous=NORMAL (safe with WAL): a commit doesn't wait for the disk any more, only checkpoints do; after a
        power cut the last commits can be missing, the database is never damaged."""
        c = getattr(self._local, "conn", None)
        if c is None:
            c = sqlite3.connect(self.db_path, timeout=30)       # timeout = busy timeout: waits up to 30 s for a lock
            c.row_factory = sqlite3.Row
            c.execute("PRAGMA foreign_keys = ON")
            c.execute("PRAGMA synchronous = NORMAL")
            self._local.conn = c
        return c

    def _migrate(self) -> None:
        """5.12: numbered migrations (migrations.py); number 1 is the baseline below."""
        from . import migrations
        c = sqlite3.connect(self.db_path, timeout=30, isolation_level=None)
        try:
            self.migrated = migrations.run(c, self._baseline)
        finally:
            c.close()

    def _baseline(self, c: sqlite3.Connection) -> None:
        """Migration 1: everything up to 5.11, as checks that are safe to run on a database of any earlier version.
        Don't add to it: a new change is a new numbered migration in migrations.py."""
        # WAL: readers don't wait for a writer (pages keep loading while a job saves); stays set in the file
        try:
            c.execute("PRAGMA journal_mode = WAL")
        except sqlite3.OperationalError:          # e.g. a network share that can't do WAL: keep the default
            pass
        c.execute("PRAGMA foreign_keys = OFF")     # table rebuild must not cascade-delete jobs
        c.executescript(SCHEMA)
        cols = [r[1] for r in c.execute("PRAGMA table_info(profiles)")]
        if "owner_id" not in cols:
            # v2.1 database: profiles without owners -> rebuild, owners assigned at first setup
            c.execute("BEGIN")
            c.execute(PROFILES_TABLE.format(name="profiles_new"))
            c.execute("INSERT INTO profiles_new(id, owner_id, name, tag, region, platform, mode, language, "
                      "playbook, created_at) SELECT id, NULL, name, tag, region, platform, mode, language, "
                      "playbook, created_at FROM profiles")
            c.execute("DROP TABLE profiles")
            c.execute("ALTER TABLE profiles_new RENAME TO profiles")
            c.execute("COMMIT")
        tcols = [r[1] for r in c.execute("PRAGMA table_info(teams)")]
        if "premier" not in tcols:
            # v2.10 database: Premier team link (name, tag, region, placement)
            c.execute("ALTER TABLE teams ADD COLUMN premier TEXT NOT NULL DEFAULT '{}'")
        if "discord" not in tcols:
            # v2.11 database: Discord webhooks and the weekly schedule
            c.execute("ALTER TABLE teams ADD COLUMN discord TEXT NOT NULL DEFAULT '{}'")
        if "sync" not in tcols:
            # v2.15 database: nightly automatic sync
            c.execute("ALTER TABLE teams ADD COLUMN sync TEXT NOT NULL DEFAULT '{}'")
        if "comp_method" not in tcols:
            # v4.9 database: comp suggestions with map rules ("rules") or from the stats only ("stats", as before)
            c.execute("ALTER TABLE teams ADD COLUMN comp_method TEXT NOT NULL DEFAULT 'rules'")
        ucols = [r[1] for r in c.execute("PRAGMA table_info(users)")]
        if "email" not in ucols:
            # 5.5 database: an email address for "Forgot your password?"
            c.execute("ALTER TABLE users ADD COLUMN email TEXT NOT NULL DEFAULT ''")
        if "totp_secret" not in ucols:
            # 5.6 database: two-factor login
            c.execute("ALTER TABLE users ADD COLUMN totp_secret TEXT NOT NULL DEFAULT ''")
            c.execute("ALTER TABLE users ADD COLUMN totp_backup TEXT NOT NULL DEFAULT '[]'")
            c.execute("ALTER TABLE users ADD COLUMN totp_last INTEGER NOT NULL DEFAULT 0")
        c.execute("CREATE TABLE IF NOT EXISTS quality_labels (match_id TEXT NOT NULL, puuid TEXT NOT NULL, "
                  "profile_id INTEGER, user_id INTEGER, labels TEXT NOT NULL DEFAULT '[]', updated TEXT NOT NULL, "
                  "PRIMARY KEY(match_id, puuid))")                              # 5.11: the quality check
        c.execute("CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, "
                  "kind TEXT NOT NULL, user_id INTEGER, username TEXT NOT NULL DEFAULT '', ip TEXT NOT NULL DEFAULT '', "
                  "detail TEXT NOT NULL DEFAULT '')")                     # 5.8: the security log
        c.execute("CREATE INDEX IF NOT EXISTS events_at ON events(at)")
        c.execute("CREATE TABLE IF NOT EXISTS tokens (token_hash TEXT PRIMARY KEY, kind TEXT NOT NULL, "
                  "user_id INTEGER, team_id INTEGER, profile_id INTEGER, expires REAL NOT NULL, "
                  "used INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL)")     # 5.5: reset and invite links
        if "display_name" not in ucols:
            # v2.11 database: in-game name shown to teammates
            c.execute("ALTER TABLE users ADD COLUMN display_name TEXT NOT NULL DEFAULT ''")
        if "prefs" not in ucols:
            # v2.20 database: look & feel per user
            c.execute("ALTER TABLE users ADD COLUMN prefs TEXT NOT NULL DEFAULT '{}'")
        if "last_seen" not in ucols:
            # v2.23.1 database: when someone was last on the site
            c.execute("ALTER TABLE users ADD COLUMN last_seen TEXT NOT NULL DEFAULT ''")
        if "perms" not in ucols:
            # v2.21 database: rights an admin can give without making someone admin
            c.execute("ALTER TABLE users ADD COLUMN perms TEXT NOT NULL DEFAULT ''")
        tcols2 = [r[1] for r in c.execute("PRAGMA table_info(api_tokens)")]
        if tcols2 and "scope" not in tcols2:
            # 5.53 database: an access token for one player ("p:<id>") or one team ("t:<id>"), "" = everything
            c.execute("ALTER TABLE api_tokens ADD COLUMN scope TEXT NOT NULL DEFAULT ''")
        lcols = [r[1] for r in c.execute("PRAGMA table_info(team_log)")]
        if lcols and "url" not in lcols:
            # 5.51 database: a team history line links to what changed (the strat's versions, the playbook's)
            c.execute("ALTER TABLE team_log ADD COLUMN url TEXT NOT NULL DEFAULT ''")
        acols = [r[1] for r in c.execute("PRAGMA table_info(team_access)")]
        if "role" not in acols:
            # 5.2 database: people added to a team can view (member) or manage it like its owner (manager)
            c.execute("ALTER TABLE team_access ADD COLUMN role TEXT NOT NULL DEFAULT 'member'")
        jcols = [r[1] for r in c.execute("PRAGMA table_info(jobs)")]
        if "share_token" not in jcols:
            # v3.4 database: read-only links to a report
            c.execute("ALTER TABLE jobs ADD COLUMN share_token TEXT NOT NULL DEFAULT ''")
        cols = [r[1] for r in c.execute("PRAGMA table_info(profiles)")]
        if "position" not in cols:
            # v2.2 database: add the drag-and-drop order, starting alphabetical
            c.execute("ALTER TABLE profiles ADD COLUMN position INTEGER NOT NULL DEFAULT 0")
            rows = c.execute("SELECT id FROM profiles ORDER BY owner_id, name COLLATE NOCASE").fetchall()
            c.execute("BEGIN")
            for i, (pid,) in enumerate(rows):
                c.execute("UPDATE profiles SET position = ? WHERE id = ?", (i, pid))
            c.execute("COMMIT")

    def _exec(self, sql: str, params: tuple = ()) -> sqlite3.Cursor:
        with self._lock:
            c = self._conn()
            try:
                cur = c.execute(sql, params)
                c.commit()
                return cur
            except BaseException:
                c.rollback()                  # the kept connection must not stay inside a failed transaction
                raise

    def _all(self, sql: str, params: tuple = ()) -> list[sqlite3.Row]:
        with self._lock:
            return self._conn().execute(sql, params).fetchall()

    # ---- settings ---------------------------------------------------------
    def get(self, key: str) -> str:
        rows = self._all("SELECT value FROM settings WHERE key = ?", (key,))
        return rows[0]["value"] if rows else DEFAULTS.get(key, "")

    def kv_like(self, prefix: str) -> list[tuple[str, str]]:
        """5.53: every setting whose key starts with prefix (e.g. "rchal:")."""
        esc = prefix.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        return [(r["key"], r["value"]) for r in self._all("SELECT key, value FROM settings WHERE key LIKE ? ESCAPE '\\'", (esc + "%",))]

    def set(self, key: str, value: str) -> None:
        self._exec("INSERT INTO settings(key, value) VALUES(?, ?) "
                   "ON CONFLICT(key) DO UPDATE SET value = excluded.value", (key, str(value)))

    def settings(self) -> dict[str, str]:
        out = dict(DEFAULTS)
        for r in self._all("SELECT key, value FROM settings"):
            out[r["key"]] = r["value"]
        return out

    def is_seeded(self) -> bool:
        return bool(self._all("SELECT 1 FROM settings WHERE key = 'seeded'"))

    def seed_from_config(self, path: Path | None) -> None:
        """First start: take server settings (and the player as first profile) from config.toml.
        The profile has no owner yet; the admin created at setup gets it."""
        if self.is_seeded():
            return
        if path and path.exists():
            cfg = load_config(path)
            self.set("henrik_api_key", cfg.henrik.api_key)
            self.set("henrik_base_url", cfg.henrik.base_url)
            self.set("ollama_url", cfg.ollama.url)
            self.set("ollama_model", cfg.ollama.model)
            self.set("ollama_temperature", str(cfg.ollama.temperature))
            self.set("ollama_num_ctx", str(cfg.ollama.num_ctx))
            self.set("ollama_parallel", str(cfg.ollama.parallel))
            self.set("ollama_timeout_s", str(cfg.ollama.timeout_s))
            self.set("ollama_think", cfg.ollama.think)
            self.set("minimap_roi", ", ".join(str(v) for v in cfg.video.minimap_roi))
            self.set("killfeed_roi", ", ".join(str(v) for v in cfg.video.killfeed_roi))
            self.set("sample_fps", str(cfg.video.sample_fps))
            if cfg.player.name and cfg.player.tag and not self._all("SELECT 1 FROM profiles"):
                playbook = ""
                pb = cfg.path(cfg.coach.playbook)
                if pb.is_file():
                    playbook = pb.read_text()
                self.create_profile(None, cfg.player.name, cfg.player.tag, cfg.player.region,
                                    cfg.player.platform, cfg.coach.mode, cfg.coach.language, playbook)
        self.set("seeded", "1")

    # ---- users ------------------------------------------------------------
    def user_count(self) -> int:
        return int(self._all("SELECT COUNT(*) AS n FROM users")[0]["n"])

    def admin_count(self) -> int:
        return int(self._all("SELECT COUNT(*) AS n FROM users WHERE is_admin = 1 AND disabled = 0")[0]["n"])

    def users(self) -> list[User]:
        return [_load(User, r) for r in self._all("SELECT * FROM users ORDER BY username")]

    def user(self, uid: int) -> User | None:
        rows = self._all("SELECT * FROM users WHERE id = ?", (uid,))
        return _load(User, rows[0]) if rows else None

    def user_by_name(self, username: str) -> User | None:
        rows = self._all("SELECT * FROM users WHERE username = ?", (username.strip(),))
        return _load(User, rows[0]) if rows else None

    def create_user(self, username: str, password: str, is_admin: bool = False, vod_dir: str = "") -> int:
        cur = self._exec(
            "INSERT INTO users(username, password_hash, is_admin, vod_dir, session_key, created_at) "
            "VALUES(?, ?, ?, ?, ?, ?)",
            (username.strip(), generate_password_hash(password), int(is_admin), vod_dir,
             secrets.token_hex(16), now()))
        return int(cur.lastrowid)

    def verify_login(self, username: str, password: str) -> User | None:
        u = self.user_by_name(username)
        if u is None:
            # same work as a real check, so response time doesn't reveal which usernames exist
            check_password_hash(generate_password_hash("x"), password)
            return None
        if u.disabled or not check_password_hash(u.password_hash, password):
            return None
        self._exec("UPDATE users SET last_login = ? WHERE id = ?", (now(), u.id))
        return u

    def rename_user(self, uid: int, username: str) -> str | None:
        """5.133.0: a new login name. None when done, else why not (invalid or taken; "Manuel" and "manuel" are the
        same name: the column is UNIQUE COLLATE NOCASE). Sessions, teams and everything else go by the id."""
        username = username.strip()
        err = validate_username(username)
        if err:
            return err
        other = self.user_by_name(username)
        if other is not None and other.id != uid:
            return "This username is taken."
        try:
            self._exec("UPDATE users SET username = ? WHERE id = ?", (username, uid))
        except sqlite3.IntegrityError:
            return "This username is taken."
        return None

    def set_password(self, uid: int, password: str) -> str:
        """Change password and rotate the session key (logs out all other sessions)."""
        key = secrets.token_hex(16)
        self._exec("UPDATE users SET password_hash = ?, session_key = ? WHERE id = ?",
                   (generate_password_hash(password), key, uid))
        return key

    # ---- 5.11: labelled matches for the coaching quality check ---------------------------------------------
    def set_quality_labels(self, match_id: str, puuid: str, profile_id: int | None, user_id: int | None,
                           labels: list[dict]) -> None:
        if not labels:
            self._exec("DELETE FROM quality_labels WHERE match_id = ? AND puuid = ?", (match_id, puuid))
            return
        self._exec("INSERT INTO quality_labels(match_id, puuid, profile_id, user_id, labels, updated) "
                   "VALUES(?, ?, ?, ?, ?, ?) ON CONFLICT(match_id, puuid) DO UPDATE SET labels = excluded.labels, "
                   "profile_id = excluded.profile_id, user_id = excluded.user_id, updated = excluded.updated",
                   (match_id, puuid, profile_id, user_id, json.dumps(labels), now()))

    def quality_labels(self, match_id: str | None = None, puuid: str | None = None) -> list[dict]:
        sql, args = "SELECT * FROM quality_labels WHERE 1 = 1", []
        if match_id:
            sql += " AND match_id = ?"
            args.append(match_id)
        if puuid:
            sql += " AND puuid = ?"
            args.append(puuid)
        out = []
        for r in self._all(sql + " ORDER BY updated DESC", tuple(args)):
            d = dict(r)
            try:
                d["labels"] = json.loads(d["labels"] or "[]")
            except ValueError:
                d["labels"] = []
            out.append(d)
        return out

    # ---- 5.8: the security log ------------------------------------------------------------------------------
    EVENTS_KEEP_DAYS = 180

    def add_event(self, kind: str, user_id: int | None = None, username: str = "", ip: str = "", detail: str = "") -> None:
        self._exec("INSERT INTO events(at, kind, user_id, username, ip, detail) VALUES(?, ?, ?, ?, ?, ?)",
                   (now(), kind[:40], user_id, (username or "")[:64], (ip or "")[:64], (detail or "")[:300]))
        if secrets.randbelow(200) == 0:                     # now and then: forget what's older than half a year
            cut = (datetime.now(timezone.utc) - timedelta(days=self.EVENTS_KEEP_DAYS)).isoformat(timespec="seconds")
            self._exec("DELETE FROM events WHERE at < ?", (cut,))

    def events(self, limit: int = 300, kinds: list[str] | None = None, user_id: int | None = None,
               since: str = "") -> list[dict]:
        sql, args = "SELECT * FROM events WHERE 1 = 1", []
        if kinds:
            sql += f" AND kind IN ({', '.join('?' for _ in kinds)})"
            args += kinds
        if user_id is not None:
            sql += " AND user_id = ?"
            args.append(user_id)
        if since:
            sql += " AND at >= ?"
            args.append(since)
        return [dict(r) for r in self._all(sql + " ORDER BY id DESC LIMIT ?", (*args, limit))]

    # ---- 5.6: two-factor login ------------------------------------------------------------------------------
    def set_two_factor(self, uid: int, secret: str, backup: str = "[]") -> str:
        """Turn two-factor on (secret) or off (''). Rotates the session key: every other browser and the Nexus
        app log in again. -> the new session key."""
        key = secrets.token_hex(16)
        self._exec("UPDATE users SET totp_secret = ?, totp_backup = ?, totp_last = 0, session_key = ? WHERE id = ?",
                   (secret, backup if secret else "[]", key, uid))
        return key

    def two_factor_used(self, uid: int, step: int | None = None, backup: str | None = None) -> None:
        """A code was used: remember its step (so it can't be used again), or the backup codes left."""
        if step is not None:
            self._exec("UPDATE users SET totp_last = ? WHERE id = ? AND totp_last < ?", (step, uid, step))
        if backup is not None:
            self._exec("UPDATE users SET totp_backup = ? WHERE id = ?", (backup, uid))

    # ---- 5.5: one-time links (password reset, invites to a team), stored only as a hash --------------------
    def add_token(self, kind: str, ttl_s: float, user_id: int | None = None, team_id: int | None = None,
                  profile_id: int | None = None) -> str:
        token = secrets.token_urlsafe(24)
        self._exec("DELETE FROM tokens WHERE expires < ?", (time.time(),))
        self._exec("INSERT INTO tokens(token_hash, kind, user_id, team_id, profile_id, expires, created_at) "
                   "VALUES(?, ?, ?, ?, ?, ?, ?)",
                   (self._token_hash(token), kind, user_id, team_id, profile_id, time.time() + ttl_s, now()))
        return token

    def token(self, token: str, kind: str) -> dict | None:
        """The link's row while it's valid (right kind, not used, not expired), else None."""
        rows = self._all("SELECT * FROM tokens WHERE token_hash = ? AND kind = ?", (self._token_hash(token or ""), kind))
        if not rows or rows[0]["used"] or rows[0]["expires"] < time.time():
            return None
        return dict(rows[0])

    def use_token(self, token: str) -> None:
        self._exec("UPDATE tokens SET used = 1 WHERE token_hash = ?", (self._token_hash(token or ""),))

    def drop_tokens(self, kind: str, user_id: int | None = None, profile_id: int | None = None) -> None:
        """Older links of the same kind for the same person stop working when a new one is made."""
        if user_id is not None:
            self._exec("UPDATE tokens SET used = 1 WHERE kind = ? AND user_id = ?", (kind, user_id))
        if profile_id is not None:
            self._exec("UPDATE tokens SET used = 1 WHERE kind = ? AND profile_id = ?", (kind, profile_id))

    def user_by_email(self, email: str) -> User | None:
        e = (email or "").strip().lower()
        if not e:
            return None
        rows = self._all("SELECT * FROM users WHERE lower(email) = ?", (e,))
        return _load(User, rows[0]) if len(rows) == 1 else None

    # ---- devices (the companion app): a key per device, stored only as a hash ----------------------------
    @staticmethod
    def _token_hash(token: str) -> str:
        return hashlib.sha256(token.encode()).hexdigest()

    def add_device(self, uid: int, name: str) -> str:
        """A new key for one device of this user -> the key (shown once, only its hash is kept). Changing the
        password makes every device log in again (the key is bound to the account's session key)."""
        u = self.user(uid)
        token = "vc_" + secrets.token_urlsafe(32)
        self._exec("INSERT INTO devices(user_id, name, token_hash, session_key, created_at) VALUES(?, ?, ?, ?, ?)",
                   (uid, (name or "Device").strip()[:60] or "Device", self._token_hash(token), u.session_key, now()))
        return token

    def device_user(self, token: str) -> tuple[User, int] | None:
        """(user, device id) for a device key, or None (unknown, deleted, user disabled or password changed)."""
        if not token or not token.startswith("vc_") or len(token) > 100:
            return None
        rows = self._all("SELECT * FROM devices WHERE token_hash = ?", (self._token_hash(token),))
        if not rows:
            return None
        u = self.user(rows[0]["user_id"])
        if u is None or u.disabled or not hmac.compare_digest(u.session_key, rows[0]["session_key"]):
            return None
        last = rows[0]["last_used"]
        if not last or datetime.now(timezone.utc) - datetime.fromisoformat(last) > timedelta(minutes=5):
            self._exec("UPDATE devices SET last_used = ? WHERE id = ?", (now(), rows[0]["id"]))
        return u, int(rows[0]["id"])

    def devices(self, uid: int) -> list[dict]:
        return [dict(r) for r in self._all("SELECT id, name, created_at, last_used FROM devices WHERE user_id = ? "
                                           "ORDER BY id DESC", (uid,))]

    def delete_device(self, uid: int, device_id: int) -> bool:
        return self._exec("DELETE FROM devices WHERE id = ? AND user_id = ?", (device_id, uid)).rowcount > 0

    # 5.48: personal access tokens: read-only keys for your own scripts (Home Assistant, a stream overlay, …)
    API_TOKENS_MAX = 10

    def add_api_token(self, uid: int, name: str, scope: str = "") -> str | None:
        """A new read-only key ("nx_…", shown once; only its hash is kept), None at API_TOKENS_MAX. Like the app's
        keys it stops working when the password changes."""
        u = self.user(uid)
        if u is None or len(self.api_tokens(uid)) >= self.API_TOKENS_MAX:
            return None
        token = "nx_" + secrets.token_urlsafe(32)
        scope = scope if re.fullmatch(r"(p|t):\d{1,9}", scope or "") else ""
        self._exec("INSERT INTO api_tokens(user_id, name, token_hash, session_key, created_at, scope) VALUES(?, ?, ?, ?, ?, ?)",
                   (uid, (name or "Script").strip()[:60] or "Script", self._token_hash(token), u.session_key, now(), scope))
        return token

    def api_token_info(self, token: str) -> tuple[User, str] | None:
        """5.53: (the account, the token's scope: "" everything, "p:<pid>" one player, "t:<tid>" one team) or None."""
        u = self.api_token_user(token)
        if u is None:
            return None
        rows = self._all("SELECT scope FROM api_tokens WHERE token_hash = ?", (self._token_hash(token),))
        return u, (rows[0]["scope"] if rows else "")

    def rotate_session_key(self, uid: int) -> str:
        """5.53: log out everywhere: every session, the Windows app's keys and the access tokens stop."""
        key = secrets.token_hex(16)
        self._exec("UPDATE users SET session_key = ? WHERE id = ?", (key, uid))
        return key

    def api_token_user(self, token: str) -> User | None:
        """The account of a personal access token, or None (unknown, deleted, account disabled or password changed)."""
        if not token or not token.startswith("nx_") or len(token) > 100:
            return None
        rows = self._all("SELECT * FROM api_tokens WHERE token_hash = ?", (self._token_hash(token),))
        if not rows:
            return None
        u = self.user(rows[0]["user_id"])
        if u is None or u.disabled or not hmac.compare_digest(u.session_key, rows[0]["session_key"]):
            return None
        last = rows[0]["last_used"]
        if not last or datetime.now(timezone.utc) - datetime.fromisoformat(last) > timedelta(minutes=5):
            self._exec("UPDATE api_tokens SET last_used = ? WHERE id = ?", (now(), rows[0]["id"]))
        return u

    def api_tokens(self, uid: int) -> list[dict]:
        u = self.user(uid)
        return [{k: r[k] for k in ("id", "name", "created_at", "last_used", "scope")} |
                {"valid": bool(u) and hmac.compare_digest(u.session_key, r["session_key"])}
                for r in self._all("SELECT id, name, session_key, created_at, last_used, scope FROM api_tokens WHERE user_id = ? "
                                   "ORDER BY id DESC", (uid,))]

    def delete_api_token(self, uid: int, token_id: int) -> bool:
        return self._exec("DELETE FROM api_tokens WHERE id = ? AND user_id = ?", (token_id, uid)).rowcount > 0

    def touch_user(self, uid: int) -> None:
        self._exec("UPDATE users SET last_seen = ? WHERE id = ?", (now(), uid))

    def online_users(self, minutes: int = 5) -> list["User"]:
        """5.42: the accounts active in the last `minutes` (web/online.py decides who shows)."""
        cut = (datetime.now(timezone.utc) - timedelta(minutes=minutes)).isoformat(timespec="seconds")
        return [_load(User, r) for r in self._all("SELECT * FROM users WHERE last_seen >= ? AND disabled = 0 ORDER BY id", (cut,))]

    def online_count(self, minutes: int = 5) -> int:
        cut = (datetime.now(timezone.utc) - timedelta(minutes=minutes)).isoformat(timespec="seconds")
        return int(self._all("SELECT COUNT(*) AS n FROM users WHERE last_seen >= ? AND disabled = 0", (cut,))[0]["n"])

    def update_user(self, uid: int, **fields) -> None:
        allowed = {"is_admin", "vod_dir", "disabled", "display_name", "prefs", "perms", "email", "discord_id"}
        sets = {k: v for k, v in fields.items() if k in allowed}
        if not sets:
            return
        if sets.get("disabled"):
            sets["session_key"] = secrets.token_hex(16)     # kick out active sessions
        cols = ", ".join(f"{k} = ?" for k in sets)
        self._exec(f"UPDATE users SET {cols} WHERE id = ?", (*sets.values(), uid))

    def delete_user(self, uid: int) -> None:
        """The account (cascades to its players, reports, teams, team access, inbox, devices, push). 5.24: also what
        has no cascade: passkeys, reset and invite links, quality labels, the "seen this version" note. The
        security log keeps its lines (half a year, see EVENTS_KEEP_DAYS)."""
        for sql in ("DELETE FROM passkeys WHERE user_id = ?", "DELETE FROM tokens WHERE user_id = ?",
                    "DELETE FROM quality_labels WHERE user_id = ?", "DELETE FROM api_tokens WHERE user_id = ?"):
            try:
                self._exec(sql, (uid,))
            except sqlite3.OperationalError:            # a database from before that table
                pass
        self._exec("DELETE FROM settings WHERE key = ?", (f"seen_version:{int(uid)}",))
        self._exec("DELETE FROM users WHERE id = ?", (uid,))     # cascades to profiles + jobs

    def claim_orphans(self, uid: int) -> int:
        """Give profiles without owner (from before accounts existed) to this user."""
        return self._exec("UPDATE profiles SET owner_id = ? WHERE owner_id IS NULL", (uid,)).rowcount

    def resolve(self, stored: str) -> Path | None:
        """Find a file whose path was saved in the database.

        Reports and uploads live inside the data folder; if that folder moved (e.g. into a
        Docker volume mounted at /data), the old absolute path is re-based onto the current
        data folder. Other paths (recordings folders) are used as they are."""
        if not stored:
            return None
        p = Path(stored)
        if p.is_file():
            return p
        parts = p.parts
        for marker in ("reports", "uploads"):
            if marker in parts:
                i = len(parts) - 1 - parts[::-1].index(marker)
                cand = self.data_dir.joinpath(*parts[i:])
                if cand.is_file():
                    return cand
        return None

    def upload_dir(self, uid: int) -> Path:
        return self.data_dir / "uploads" / str(uid)

    # ---- profiles ---------------------------------------------------------
    def profiles(self, owner_id: int) -> list[Profile]:
        return [_load(Profile, r) for r in
                self._all("SELECT * FROM profiles WHERE owner_id = ? ORDER BY position, name COLLATE NOCASE",
                          (owner_id,))]

    def profile(self, pid: int) -> Profile | None:
        rows = self._all("SELECT * FROM profiles WHERE id = ?", (pid,))
        return _load(Profile, rows[0]) if rows else None

    def create_profile(self, owner_id: int | None, name: str, tag: str, region: str = "eu",
                       platform: str = "pc", mode: str = "both", language: str = "English",
                       playbook: str = "") -> int:
        last = self._all("SELECT COALESCE(MAX(position), -1) AS m FROM profiles WHERE owner_id IS ?", (owner_id,))
        cur = self._exec(
            "INSERT INTO profiles(owner_id, name, tag, region, platform, mode, language, playbook, created_at, position) "
            "VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (owner_id, name.strip(), tag.strip().lstrip("#"), region, platform, mode, language, playbook, now(),
             int(last[0]["m"]) + 1))
        pid = int(cur.lastrowid)
        self._write_playbook(pid, playbook)
        return pid

    def update_profile(self, pid: int, **fields) -> None:
        allowed = {"name", "tag", "region", "platform", "mode", "language", "playbook"}
        sets = {k: v for k, v in fields.items() if k in allowed}
        if "tag" in sets:
            sets["tag"] = sets["tag"].strip().lstrip("#")
        if not sets:
            return
        cols = ", ".join(f"{k} = ?" for k in sets)
        self._exec(f"UPDATE profiles SET {cols} WHERE id = ?", (*sets.values(), pid))
        if "playbook" in sets:
            self._write_playbook(pid, sets["playbook"])

    def reorder_profiles(self, owner_id: int, ordered_ids: list[int]) -> None:
        """Save the drag-and-drop order. Must contain exactly this owner's profiles."""
        own = {p.id for p in self.profiles(owner_id)}
        if len(ordered_ids) != len(set(ordered_ids)) or set(ordered_ids) != own:
            raise ValueError("order must list each of your players exactly once")
        with self._lock:
            c = self._conn()
            try:
                c.executemany("UPDATE profiles SET position = ? WHERE id = ? AND owner_id = ?",
                              [(i, pid, owner_id) for i, pid in enumerate(ordered_ids)])
                c.commit()
            except BaseException:
                c.rollback()
                raise

    def find_profile(self, owner_id: int, name: str, tag: str) -> Profile | None:
        rows = self._all("SELECT * FROM profiles WHERE owner_id = ? AND name = ? AND tag = ?",
                         (owner_id, name.strip(), tag.strip().lstrip("#")))
        return _load(Profile, rows[0]) if rows else None

    def delete_profile(self, pid: int) -> None:
        self._exec("DELETE FROM profiles WHERE id = ?", (pid,))

    def profile_dir(self, pid: int) -> Path:
        return safe_join(self.data_dir / "profiles", str(int(pid)))      # a number, inside data/profiles

    def _write_playbook(self, pid: int, text: str) -> None:
        p = self.profile_dir(pid) / "playbook.yaml"
        if text.strip():
            p.parent.mkdir(parents=True, exist_ok=True)
            atomic.write_text(p, text)
        elif p.exists():
            p.unlink()

    # ---- jobs -------------------------------------------------------------
    def create_job(self, job_id: str, profile_id: int, match_id: str, mode: str, vod_path: str = "",
                   vod_name: str = "", options: dict | None = None, map_name: str = "",
                   started_at_match: str = "") -> None:
        self._exec(
            "INSERT INTO jobs(id, profile_id, match_id, map, started_at_match, mode, vod_path, vod_name, "
            "options, created_at) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (job_id, profile_id, match_id, map_name, started_at_match, mode, vod_path, vod_name,
             json.dumps(options or {}), now()))

    def job(self, job_id: str) -> Job | None:
        rows = self._all("SELECT * FROM jobs WHERE id = ?", (job_id,))
        return _load(Job, rows[0]) if rows else None

    def job_by_share(self, token: str) -> Job | None:
        if not token or len(token) < 20:
            return None
        rows = self._all("SELECT * FROM jobs WHERE share_token = ?", (token,))
        return _load(Job, rows[0]) if rows else None

    # ---- push notifications (installed app / browser) -------------------------
    def push_subs(self, user_id: int | None = None) -> list[dict]:
        if user_id is None:
            return [dict(r) for r in self._all("SELECT * FROM push_subs")]
        return [dict(r) for r in self._all("SELECT * FROM push_subs WHERE user_id = ?", (user_id,))]

    def add_push_sub(self, user_id: int, endpoint: str, keys: dict, agent: str = "") -> None:
        self._exec("INSERT OR REPLACE INTO push_subs(endpoint, user_id, keys, agent, created_at) VALUES(?, ?, ?, ?, ?)",
                   (endpoint[:1000], user_id, json.dumps(keys)[:1000], agent[:200], now()))

    def remove_push_sub(self, endpoint: str, user_id: int | None = None) -> None:
        if user_id is None:
            self._exec("DELETE FROM push_subs WHERE endpoint = ?", (endpoint,))
        else:
            self._exec("DELETE FROM push_subs WHERE endpoint = ? AND user_id = ?", (endpoint, user_id))

    # ---- 4.92: the bell (every notification, also without a device that has push on) ------------------------
    INBOX_KEEP = 200

    def add_inbox(self, user_id: int, title: str, body: str = "", url: str = "", kind: str = "") -> int:
        new = self._exec("INSERT INTO inbox(user_id, title, body, url, kind, created_at) VALUES(?, ?, ?, ?, ?, ?)",
                         (user_id, title[:200], body[:1000], url[:500], kind[:30], now())).lastrowid
        keep = self._all("SELECT id FROM inbox WHERE user_id = ? ORDER BY id DESC LIMIT 1 OFFSET ?",
                         (user_id, self.INBOX_KEEP - 1))
        if keep:                                     # only the newest 200 per person
            self._exec("DELETE FROM inbox WHERE user_id = ? AND id < ?", (user_id, keep[0]["id"]))
        return int(new)

    def inbox(self, user_id: int, limit: int = 50, after: int = 0) -> list[dict]:
        rows = self._all("SELECT * FROM inbox WHERE user_id = ? AND id > ? ORDER BY id DESC LIMIT ?",
                         (user_id, after, limit))
        return [dict(r) for r in rows]

    def inbox_unread(self, user_id: int) -> int:
        rows = self._all("SELECT COUNT(*) AS n FROM inbox WHERE user_id = ? AND read_at IS NULL", (user_id,))
        return int(rows[0]["n"]) if rows else 0

    def inbox_read(self, user_id: int, upto: int | None = None) -> None:
        if upto is None:
            self._exec("UPDATE inbox SET read_at = ? WHERE user_id = ? AND read_at IS NULL", (now(), user_id))
        else:
            self._exec("UPDATE inbox SET read_at = ? WHERE user_id = ? AND id <= ? AND read_at IS NULL",
                       (now(), user_id, upto))

    def job_owner(self, job_id: str) -> int | None:
        rows = self._all("SELECT p.owner_id FROM jobs j JOIN profiles p ON p.id = j.profile_id WHERE j.id = ?",
                         (job_id,))
        return rows[0]["owner_id"] if rows else None

    def jobs(self, profile_id: int, limit: int = 50) -> list[Job]:
        rows = self._all("SELECT * FROM jobs WHERE profile_id = ? ORDER BY created_at DESC LIMIT ?",
                         (profile_id, limit))
        return [_load(Job, r) for r in rows]

    def job_count(self, profile_id: int, limit: int = 1000) -> int:
        """How many jobs a profile has (counted up to limit), without loading them and their logs (4.96.1)."""
        rows = self._all("SELECT COUNT(*) AS n FROM (SELECT 1 FROM jobs WHERE profile_id = ? LIMIT ?)",
                         (profile_id, limit))
        return int(rows[0]["n"])

    def jobs_for_owner(self, owner_id: int, limit: int = 50) -> list[Job]:
        rows = self._all("SELECT j.* FROM jobs j JOIN profiles p ON p.id = j.profile_id "
                         "WHERE p.owner_id = ? ORDER BY j.created_at DESC LIMIT ?", (owner_id, limit))
        return [_load(Job, r) for r in rows]

    def active_jobs_for_owner(self, owner_id: int) -> int:
        return int(self._all("SELECT COUNT(*) AS n FROM jobs j JOIN profiles p ON p.id = j.profile_id "
                             "WHERE p.owner_id = ? AND j.status IN ('queued', 'running')", (owner_id,))[0]["n"])

    def jobs_for_match(self, profile_id: int, match_id: str) -> list[Job]:
        rows = self._all("SELECT * FROM jobs WHERE profile_id = ? AND match_id = ? ORDER BY created_at DESC",
                         (profile_id, match_id))
        return [_load(Job, r) for r in rows]

    def jobs_with_status(self, *statuses: str) -> list[Job]:
        q = ",".join("?" * len(statuses))
        rows = self._all(f"SELECT * FROM jobs WHERE status IN ({q}) ORDER BY created_at", statuses)
        return [_load(Job, r) for r in rows]

    def jobs_using_vod(self, vod_path: str) -> list[Job]:
        return [_load(Job, r) for r in self._all("SELECT * FROM jobs WHERE vod_path = ?", (vod_path,))]

    def update_job(self, job_id: str, **fields) -> None:
        if not fields:
            return
        cols = ", ".join(f"{k} = ?" for k in fields)
        self._exec(f"UPDATE jobs SET {cols} WHERE id = ?", (*fields.values(), job_id))

    def claim_job(self, job_id: str) -> bool:
        """queued -> running in one statement; False if it wasn't queued (already taken, deleted)."""
        cur = self._exec("UPDATE jobs SET status = 'running', started_at = ? WHERE id = ? AND status = 'queued'",
                         (now(), job_id))
        return cur.rowcount == 1

    def append_log(self, job_id: str, line: str) -> None:
        self._exec("UPDATE jobs SET log = log || ? WHERE id = ?", (line.rstrip() + "\n", job_id))

    def delete_job(self, job_id: str) -> None:
        self._exec("DELETE FROM jobs WHERE id = ?", (job_id,))

    def queue_position(self, job_id: str) -> int:
        rows = self._all("SELECT id FROM jobs WHERE status = 'queued' ORDER BY created_at")
        ids = [r["id"] for r in rows]
        return ids.index(job_id) + 1 if job_id in ids else 0

    def usage_by_user(self) -> dict[int, dict]:
        out: dict[int, dict] = {}
        for r in self._all("SELECT u.id, COUNT(DISTINCT p.id) AS profiles, COUNT(j.id) AS jobs FROM users u "
                           "LEFT JOIN profiles p ON p.owner_id = u.id LEFT JOIN jobs j ON j.profile_id = p.id "
                           "GROUP BY u.id"):
            out[r["id"]] = {"profiles": r["profiles"], "jobs": r["jobs"]}
        return out

    # ---- teams --------------------------------------------------------------
    def teams(self, owner_id: int) -> list[Team]:
        return [_load(Team, r) for r in self._all("SELECT * FROM teams WHERE owner_id = ? ORDER BY name", (owner_id,))]

    def team(self, tid: int) -> Team | None:
        rows = self._all("SELECT * FROM teams WHERE id = ?", (tid,))
        return _load(Team, rows[0]) if rows else None

    def create_team(self, owner_id: int, name: str) -> int:
        cur = self._exec("INSERT INTO teams(owner_id, name, created_at) VALUES(?, ?, ?)", (owner_id, name.strip(), now()))
        return int(cur.lastrowid)

    def update_team(self, tid: int, **fields) -> None:
        allowed = {"name", "members", "maps", "meta", "queue", "premier", "discord", "sync", "comp_method"}
        sets = {k: (json.dumps(v) if k in ("members", "maps", "premier", "discord", "sync") and not isinstance(v, str) else v)
                for k, v in fields.items() if k in allowed}
        before = self.team(tid) if "members" in sets else None
        if sets:
            cols = ", ".join(f"{k} = ?" for k in sets)
            self._exec(f"UPDATE teams SET {cols} WHERE id = ?", (*sets.values(), tid))
        if before is not None:                         # 5.48: the roster's changes go into the team's history
            try:
                for what, detail in roster_changes(before.member_list, json.loads(sets["members"] or "[]"), self.profile):
                    self.add_team_log(tid, self.actor(), "roster", what, detail)
            except (ValueError, TypeError, sqlite3.Error):
                pass

    # 5.48: the team's history: who changed the strats, the playbook, the roster or the settings, and when
    TEAM_LOG_KEEP = 500
    TEAM_LOG_MERGE_MIN = 15

    @staticmethod
    def actor() -> int | None:                         # the web app puts the logged-in user here (web/teamlog.py)
        return None

    def add_team_log(self, tid: int, uid: int | None, kind: str, what: str, detail: str = "", url: str = "") -> None:
        """One line; the same change (to the same thing) by the same person within TEAM_LOG_MERGE_MIN minutes (a strat
        saved again and again while you draw) only moves the line's time and counts it."""
        what, detail = what[:160], detail[:300]
        last = self._all("SELECT * FROM team_log WHERE team_id = ? ORDER BY id DESC LIMIT 1", (tid,))
        if last and (last[0]["user_id"], last[0]["kind"], last[0]["what"], last[0]["detail"]) == (uid, kind, what, detail):
            try:
                age = datetime.now(timezone.utc) - datetime.fromisoformat(last[0]["at"])
            except ValueError:
                age = timedelta(days=1)
            if age <= timedelta(minutes=self.TEAM_LOG_MERGE_MIN):
                self._exec("UPDATE team_log SET at = ?, n = n + 1 WHERE id = ?", (now(), last[0]["id"]))
                return
        self._exec("INSERT INTO team_log(team_id, user_id, kind, what, detail, at, url) VALUES(?, ?, ?, ?, ?, ?, ?)",
                   (tid, uid, kind, what, detail, now(), url[:300]))
        self._exec("DELETE FROM team_log WHERE team_id = ? AND id NOT IN (SELECT id FROM team_log WHERE team_id = ? "
                   "ORDER BY id DESC LIMIT ?)", (tid, tid, self.TEAM_LOG_KEEP))

    def team_log(self, tid: int, kind: str | None = None, limit: int = 200) -> list[dict]:
        sql = ("SELECT l.*, COALESCE(NULLIF(u.display_name, ''), u.username) AS who FROM team_log l "
               "LEFT JOIN users u ON u.id = l.user_id WHERE l.team_id = ?")
        args: tuple = (tid,)
        if kind:
            sql += " AND l.kind = ?"
            args += (kind,)
        return [dict(r) for r in self._all(sql + " ORDER BY l.id DESC LIMIT ?", (*args, limit))]

    def delete_team(self, tid: int) -> None:
        self._exec("DELETE FROM teams WHERE id = ?", (tid,))
        for sql in ("DELETE FROM share_links WHERE team_id = ?", "DELETE FROM tokens WHERE team_id = ?"):   # 5.24
            try:
                self._exec(sql, (tid,))
            except sqlite3.OperationalError:
                pass

    def give_team(self, tid: int, to_uid: int) -> None:
        """5.24: a team to another account (its owner deletes theirs). Its players are the old owner's: each goes
        along (a player the new owner already has with that Riot ID: theirs is used, with its availability)."""
        t = self.team(tid)
        if t is None or t.owner_id == to_uid:
            return
        old = t.owner_id
        try:
            members = json.loads(t.members or "[]")
        except ValueError:
            members = []
        top = self._all("SELECT COALESCE(MAX(position), 0) AS n FROM profiles WHERE owner_id = ?", (to_uid,))[0]["n"]
        for m in members:
            p = self.profile(m.get("pid")) if isinstance(m, dict) else None
            if p is None or p.owner_id == to_uid:
                continue
            have = self.find_profile(to_uid, p.name, p.tag)
            if have is not None:
                self._exec("UPDATE OR IGNORE availability SET pid = ? WHERE team_id = ? AND pid = ?", (have.id, tid, p.id))
                m["pid"] = have.id
            elif p.owner_id == old:
                top += 1
                self._exec("UPDATE profiles SET owner_id = ?, position = ? WHERE id = ?", (to_uid, top, p.id))
            else:                                       # already went to someone else with another team: a copy
                m["pid"] = self.create_profile(to_uid, p.name, p.tag, p.region, p.platform, p.mode, p.language, p.playbook)
        self._exec("UPDATE teams SET owner_id = ?, members = ? WHERE id = ?", (to_uid, json.dumps(members), tid))
        self._exec("DELETE FROM team_access WHERE team_id = ? AND user_id = ?", (tid, to_uid))

    def all_teams(self) -> list["Team"]:
        return [_load(Team, r) for r in self._all("SELECT * FROM teams ORDER BY id")]

    # ---- 5.30: one coaching playbook per team ----------------------------------
    def team_playbook_path(self, tid: int) -> Path:
        return safe_join(self.data_dir / "teams", str(int(tid))) / "playbook.yaml"

    def team_playbook(self, tid: int) -> str:
        try:
            return self.team_playbook_path(tid).read_text()
        except OSError:
            return ""

    PLAYBOOK_VERSIONS_KEPT = 30

    def _playbook_versions_dir(self, tid: int) -> Path:
        return self.team_playbook_path(tid).parent / "playbook_versions"

    def playbook_versions(self, tid: int) -> list[dict]:
        """5.51: the team playbook as it was before each save, newest first: [{id, at (ISO), by (name), size}]."""
        d = self._playbook_versions_dir(tid)
        out = []
        for f in sorted(d.glob("*.yaml"), reverse=True) if d.exists() else []:
            m = re.fullmatch(r"(\d{13})-(\d+)", f.stem)
            if not m:
                continue
            u = self.user(int(m.group(2))) if int(m.group(2)) else None
            out.append({"id": f.stem, "at": datetime.fromtimestamp(int(m.group(1)) / 1000, timezone.utc).isoformat(timespec="seconds"),
                        "by": (u.display_name or u.username) if u else "", "size": f.stat().st_size})
        return out

    def playbook_version(self, tid: int, vid: str) -> str | None:
        if not re.fullmatch(r"\d{13}-\d+", vid or ""):
            return None
        try:
            return (self._playbook_versions_dir(tid) / f"{vid}.yaml").read_text()
        except OSError:
            return None

    def set_team_playbook(self, tid: int, text: str) -> None:
        p = self.team_playbook_path(tid)
        old = self.team_playbook(tid)
        if old.strip() and old.strip() != text.strip():          # 5.51: keep what it was
            d = self._playbook_versions_dir(tid)
            d.mkdir(parents=True, exist_ok=True)
            ms = int(time.time() * 1000)
            while list(d.glob(f"{ms}-*.yaml")):                  # two saves in the same millisecond
                ms += 1
            (d / f"{ms}-{self.actor() or 0}.yaml").write_text(old)
            for f in sorted(d.glob("*.yaml"))[:-self.PLAYBOOK_VERSIONS_KEPT]:
                f.unlink(missing_ok=True)
        if text.strip():
            p.parent.mkdir(parents=True, exist_ok=True)
            tmp = p.with_suffix(".tmp")
            tmp.write_text(text)
            tmp.replace(p)
        elif p.exists():
            p.unlink()

    def playbook_team(self, profile: "Profile") -> "Team | None":
        """5.30: the team whose playbook the coach uses for this player: a team of his owner that lists him, or a team
        this account was added to where it plays as the same Riot ID. The oldest such team that has a playbook."""
        return next((t for t in self._teams_of(profile) if self.team_playbook(t.id).strip()), None)

    def rules_team(self, profile: "Profile") -> "Team | None":
        """5.150.0: the same for the rulebook: the oldest team of this player with rules marked for the coach."""
        from ..coach.engine import rules_block
        return next((t for t in self._teams_of(profile) if rules_block(self.team_playbook_path(t.id).with_name("rules.json"))), None)

    def _teams_of(self, profile: "Profile") -> list["Team"]:
        """The teams this player is in, oldest first: his owner's, or one his account was added to as the same Riot ID."""
        if profile is None or profile.owner_id is None:
            return []
        rid = f"{profile.name}#{profile.tag}".lower()
        hits = []
        for t in self.teams_for_user(profile.owner_id):
            for m in t.member_list:
                if t.owner_id == profile.owner_id and m.get("pid") == profile.id:
                    hits.append(t)
                    break
                if t.owner_id != profile.owner_id and m.get("user_id") == profile.owner_id:
                    mp = self.profile(m.get("pid"))
                    if mp is not None and f"{mp.name}#{mp.tag}".lower() == rid:
                        hits.append(t)
                        break
        return sorted(hits, key=lambda t: t.id)

    # ---- team access (teammates with their own accounts) -------------------
    def teams_for_user(self, uid: int) -> list["Team"]:
        """Teams you own plus teams you were added to."""
        rows = self._all("SELECT t.* FROM teams t WHERE t.owner_id = ? OR t.id IN "
                         "(SELECT team_id FROM team_access WHERE user_id = ?) ORDER BY t.name", (uid, uid))
        return [_load(Team, r) for r in rows]

    def team_access(self, tid: int) -> list[User]:
        rows = self._all("SELECT u.* FROM users u JOIN team_access a ON a.user_id = u.id WHERE a.team_id = ? "
                         "ORDER BY u.username", (tid,))
        return [_load(User, r) for r in rows]

    def has_team_access(self, tid: int, uid: int) -> bool:
        return bool(self._all("SELECT 1 FROM team_access WHERE team_id = ? AND user_id = ?", (tid, uid)))

    TEAM_ROLES = ("member", "manager", "spectator")    # 5.69: spectator: a coach from outside, read only

    def team_role(self, tid: int, uid: int) -> str | None:
        """5.2: 'owner', 'manager' (may change the team like its owner, except deleting it and who has access),
        'member' (view, notes, availability) or None."""
        t = self.team(tid)
        if t is None:
            return None
        if t.owner_id == uid:
            return "owner"
        rows = self._all("SELECT role FROM team_access WHERE team_id = ? AND user_id = ?", (tid, uid))
        return (rows[0]["role"] or "member") if rows else None

    def team_roles(self, tid: int) -> dict[int, str]:
        return {int(r["user_id"]): r["role"] or "member"
                for r in self._all("SELECT user_id, role FROM team_access WHERE team_id = ?", (tid,))}

    def set_team_role(self, tid: int, uid: int, role: str) -> bool:
        if role not in self.TEAM_ROLES:
            return False
        return self._exec("UPDATE team_access SET role = ? WHERE team_id = ? AND user_id = ?", (role, tid, uid)).rowcount > 0

    def add_team_access(self, tid: int, uid: int) -> None:
        self._exec("INSERT OR IGNORE INTO team_access(team_id, user_id, created_at) VALUES(?, ?, ?)", (tid, uid, now()))

    def remove_team_access(self, tid: int, uid: int) -> None:
        self._exec("DELETE FROM team_access WHERE team_id = ? AND user_id = ?", (tid, uid))

    # ---- team notes ------------------------------------------------------------
    def team_notes(self, tid: int) -> list[dict]:
        rows = self._all("SELECT n.*, COALESCE(NULLIF(u.display_name, ''), u.username) AS author FROM team_notes n "
                         "LEFT JOIN users u ON u.id = n.author_id WHERE n.team_id = ? ORDER BY n.created_at DESC", (tid,))
        return [dict(r) for r in rows]

    def add_team_note(self, tid: int, author_id: int, text: str, about_pid: int | None = None, map_name: str = "") -> None:
        self._exec("INSERT INTO team_notes(team_id, author_id, about_pid, map, text, created_at) VALUES(?, ?, ?, ?, ?, ?)",
                   (tid, author_id, about_pid, map_name, text.strip()[:2000], now()))

    def team_note(self, nid: int) -> dict | None:
        rows = self._all("SELECT * FROM team_notes WHERE id = ?", (nid,))
        return dict(rows[0]) if rows else None

    def delete_team_note(self, nid: int) -> None:
        self._exec("DELETE FROM team_notes WHERE id = ?", (nid,))

    # ---- strat book ---------------------------------------------------------------
    def strats(self, tid: int) -> list[dict]:
        rows = self._all("SELECT s.id, s.team_id, s.author_id, s.map, s.side, s.name, s.created_at, s.updated_at, "
                         "LENGTH(s.data) AS size, COALESCE(NULLIF(u.display_name, ''), u.username) AS author "
                         "FROM strats s LEFT JOIN users u ON u.id = s.updated_by WHERE s.team_id = ? "
                         "ORDER BY s.map, s.side, s.name", (tid,))
        return [dict(r) for r in rows]

    def strat(self, sid: int) -> dict | None:
        rows = self._all("SELECT * FROM strats WHERE id = ?", (sid,))
        if not rows:
            return None
        d = dict(rows[0])
        try:
            d["data"] = json.loads(d["data"] or "{}")
        except ValueError:
            d["data"] = {}
        return d

    def create_strat(self, tid: int, author_id: int, map_name: str, side: str, name: str, data: dict | None = None) -> int:
        cur = self._exec("INSERT INTO strats(team_id, author_id, map, side, name, data, created_at, updated_at, updated_by) "
                         "VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?)",
                         (tid, author_id, map_name, side, name.strip()[:80], json.dumps(data or {}), now(), now(), author_id))
        return int(cur.lastrowid)

    VERSION_EVERY_S = 600         # a board saves every few seconds: keep one version per 10 minutes (or per editor)
    VERSIONS_KEPT = 40

    def strat_versions(self, sid: int) -> list[dict]:
        rows = self._all("SELECT v.id, v.name, v.saved_at, LENGTH(v.data) AS size, v.data, "
                         "COALESCE(NULLIF(u.display_name, ''), u.username) AS by FROM strat_versions v "
                         "LEFT JOIN users u ON u.id = v.saved_by WHERE v.strat_id = ? ORDER BY v.id DESC", (sid,))
        out = []
        for r in rows:
            d = dict(r)
            try:
                steps = json.loads(d.pop("data") or "{}").get("steps", [])
            except ValueError:
                steps = []
            d["steps"], d["items"] = len(steps), sum(len(x.get("items", [])) for x in steps)
            out.append(d)
        return out

    def strat_version(self, vid: int) -> dict | None:
        rows = self._all("SELECT * FROM strat_versions WHERE id = ?", (vid,))
        return dict(rows[0]) if rows else None

    def keep_strat_version(self, sid: int, user_id: int, force: bool = False) -> None:
        """Save the board as it is now as a version, unless the last version is recent and by the same person."""
        cur = self._all("SELECT name, data, updated_at, updated_by FROM strats WHERE id = ?", (sid,))
        if not cur:
            return
        cur = cur[0]
        last = self._all("SELECT data, saved_at, saved_by FROM strat_versions WHERE strat_id = ? ORDER BY id DESC LIMIT 1", (sid,))
        if last and last[0]["data"] == cur["data"]:
            return
        if not force and last and cur["updated_by"] == user_id:
            try:
                age = (datetime.now(timezone.utc) - datetime.fromisoformat(last[0]["saved_at"])).total_seconds()
            except ValueError:
                age = self.VERSION_EVERY_S
            if age < self.VERSION_EVERY_S:
                return
        self._exec("INSERT INTO strat_versions(strat_id, name, data, saved_at, saved_by) VALUES(?, ?, ?, ?, ?)",
                   (sid, cur["name"], cur["data"], cur["updated_at"] or now(), cur["updated_by"]))
        self._exec("DELETE FROM strat_versions WHERE strat_id = ? AND id NOT IN "
                   "(SELECT id FROM strat_versions WHERE strat_id = ? ORDER BY id DESC LIMIT ?)", (sid, sid, self.VERSIONS_KEPT))

    def update_strat(self, sid: int, user_id: int, **fields) -> None:
        sets = {k: v for k, v in fields.items() if k in ("name", "side", "data")}
        if "data" in sets and not isinstance(sets["data"], str):
            sets["data"] = json.dumps(sets["data"])
        sets.update(updated_at=now(), updated_by=user_id)
        cols = ", ".join(f"{k} = ?" for k in sets)
        self._exec(f"UPDATE strats SET {cols} WHERE id = ?", (*sets.values(), sid))

    def delete_strat(self, sid: int) -> None:
        self._exec("DELETE FROM strats WHERE id = ?", (sid,))

    # ---- lineups library (strat book) ---------------------------------------
    def lineups(self, tid: int, map_name: str | None = None) -> list[dict]:
        q = ("SELECT l.*, COALESCE(NULLIF(u.display_name, ''), u.username) AS author FROM lineups l "
             "LEFT JOIN users u ON u.id = l.author_id WHERE l.team_id = ?")
        args: tuple = (tid,)
        if map_name:
            q += " AND l.map = ?"
            args += (map_name,)
        return [dict(r) for r in self._all(q + " ORDER BY l.map, l.agent, l.ability, l.title", args)]

    def lineup(self, lid: int) -> dict | None:
        rows = self._all("SELECT * FROM lineups WHERE id = ?", (lid,))
        return dict(rows[0]) if rows else None

    def add_lineup(self, tid: int, author_id: int, **f) -> int:
        cur = self._exec("INSERT INTO lineups(team_id, author_id, map, agent, ability, side, site, title, url, notes, created_at) "
                         "VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                         (tid, author_id, f["map"], f["agent"], f.get("ability", ""), f.get("side", ""), f.get("site", ""),
                          f["title"], f.get("url", ""), f.get("notes", ""), now()))
        return int(cur.lastrowid)

    def delete_lineup(self, lid: int) -> None:
        self._exec("DELETE FROM lineups WHERE id = ?", (lid,))

    # ---- roster drafts (team tab "Drafts") -----------------------------------
    def drafts(self, tid: int, map_name: str | None = None) -> list[dict]:
        q = ("SELECT d.*, COALESCE(NULLIF(u.display_name, ''), u.username) AS editor FROM drafts d "
             "LEFT JOIN users u ON u.id = d.updated_by WHERE d.team_id = ?")
        args: tuple = (tid,)
        if map_name:
            q += " AND d.map = ?"
            args += (map_name,)
        out = []
        for r in self._all(q + " ORDER BY d.map, d.updated_at DESC", args):
            d = dict(r)
            try:
                d["data"] = json.loads(d["data"] or "{}")
            except ValueError:
                d["data"] = {}
            out.append(d)
        return out

    def draft(self, did: int) -> dict | None:
        rows = self._all("SELECT * FROM drafts WHERE id = ?", (did,))
        if not rows:
            return None
        d = dict(rows[0])
        try:
            d["data"] = json.loads(d["data"] or "{}")
        except ValueError:
            d["data"] = {}
        return d

    def create_draft(self, tid: int, author_id: int, map_name: str, name: str, data: dict | None = None) -> int:
        cur = self._exec("INSERT INTO drafts(team_id, author_id, map, name, data, created_at, updated_at, updated_by) "
                         "VALUES(?, ?, ?, ?, ?, ?, ?, ?)",
                         (tid, author_id, map_name, name.strip()[:80], json.dumps(data or {}), now(), now(), author_id))
        return int(cur.lastrowid)

    def update_draft(self, did: int, user_id: int, **fields) -> None:
        sets = {k: v for k, v in fields.items() if k in ("name", "data")}
        if "data" in sets and not isinstance(sets["data"], str):
            sets["data"] = json.dumps(sets["data"])
        sets.update(updated_at=now(), updated_by=user_id)
        cols = ", ".join(f"{k} = ?" for k in sets)
        self._exec(f"UPDATE drafts SET {cols} WHERE id = ?", (*sets.values(), did))

    def delete_draft(self, did: int) -> None:
        self._exec("DELETE FROM drafts WHERE id = ?", (did,))

    # ---- availability for match days (Premier tab) -----------------------------
    def availability(self, tid: int, days: list[str] | None = None) -> dict[tuple[int, str], dict]:
        """{(pid, "YYYY-MM-DD"): {"state": "yes"|"maybe"|"no", "note"}}"""
        q, args = "SELECT * FROM availability WHERE team_id = ?", (tid,)
        if days:
            q += f" AND day IN ({','.join('?' * len(days))})"
            args += tuple(days)
        return {(r["pid"], r["day"]): {"state": r["state"], "note": r["note"]} for r in self._all(q, args)}

    def set_availability(self, tid: int, pid: int, day: str, state: str, note: str, user_id: int) -> None:
        if state not in ("yes", "maybe", "no"):
            self._exec("DELETE FROM availability WHERE team_id = ? AND pid = ? AND day = ?", (tid, pid, day))
            return
        self._exec("INSERT INTO availability(team_id, pid, day, state, note, updated_by, updated_at) VALUES(?, ?, ?, ?, ?, ?, ?) "
                   "ON CONFLICT(team_id, pid, day) DO UPDATE SET state = excluded.state, note = excluded.note, "
                   "updated_by = excluded.updated_by, updated_at = excluded.updated_at",
                   (tid, pid, day, state, note[:80], user_id, now()))

    def prune_availability(self, before_day: str) -> None:
        self._exec("DELETE FROM availability WHERE day < ?", (before_day,))

    # ---- config for one run -------------------------------------------------
    def build_config(self, profile: Profile) -> Config:
        s = self.settings()
        pdir = self.profile_dir(profile.id)
        return Config(
            player=PlayerCfg(name=profile.name, tag=profile.tag, region=profile.region,
                             platform=profile.platform),
            henrik=HenrikCfg(api_key=s["henrik_api_key"], base_url=s["henrik_base_url"]),
            ollama=OllamaCfg(url=s["ollama_url"], model=s["ollama_model"],
                             temperature=float(s["ollama_temperature"]), num_ctx=int(s["ollama_num_ctx"]),
                             parallel=int(s["ollama_parallel"]), timeout_s=int(s["ollama_timeout_s"]),
                             think=s["ollama_think"]),
            claude=ClaudeCfg(api_key=s["claude_api_key"], budget_usd=_float(s["claude_budget_usd"]),
                             fallback=s["claude_fallback"] == "1"),
            coach=CoachCfg(mode=profile.mode, language=profile.language,
                           engine=s["coach_engine"] if s["coach_engine"] in ("rounds", "findings") else "rounds",
                           playbook=str(pdir / "playbook.yaml"), notes_dir=str(pdir / "notes"),
                           team_playbook=str(self.team_playbook_path(pt.id)) if (pt := self.playbook_team(profile) or self.rules_team(profile)) else ""),
            video=VideoCfg(minimap_roi=parse_roi(s["minimap_roi"]), killfeed_roi=parse_roi(s["killfeed_roi"]),
                           sample_fps=float(s["sample_fps"])),
            replay=ReplayCfg(source=s["replay_source"] if s["replay_source"] in ("replay", "vod") else "replay",
                             vrfkit=s["vrfkit_path"], dir=str(self.data_dir / "replays")),
            paths=PathsCfg(cache_dir=str(self.data_dir / "cache"), output_dir=str(self.data_dir / "reports")),
            root=self.data_dir,
        )
