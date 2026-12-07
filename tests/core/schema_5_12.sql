CREATE TABLE availability (
  team_id    INTEGER NOT NULL REFERENCES teams(id) ON DELETE CASCADE,
  pid        INTEGER NOT NULL,
  day        TEXT NOT NULL,
  state      TEXT NOT NULL,
  note       TEXT NOT NULL DEFAULT '',
  updated_by INTEGER,
  updated_at TEXT NOT NULL,
  PRIMARY KEY (team_id, pid, day)
);
CREATE TABLE devices (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  name        TEXT NOT NULL,
  token_hash  TEXT NOT NULL UNIQUE,
  session_key TEXT NOT NULL,
  created_at  TEXT NOT NULL,
  last_used   TEXT
);
CREATE TABLE docs (key TEXT PRIMARY KEY, body TEXT NOT NULL, updated TEXT NOT NULL);
CREATE TABLE drafts (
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
CREATE TABLE events (id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, kind TEXT NOT NULL, user_id INTEGER, username TEXT NOT NULL DEFAULT '', ip TEXT NOT NULL DEFAULT '', detail TEXT NOT NULL DEFAULT '');
CREATE TABLE inbox (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  title      TEXT NOT NULL,
  body       TEXT NOT NULL DEFAULT '',
  url        TEXT NOT NULL DEFAULT '',
  kind       TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  read_at    TEXT
);
CREATE TABLE jobs (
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
, share_token TEXT NOT NULL DEFAULT '');
CREATE TABLE lineups (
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
CREATE TABLE profiles (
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
CREATE TABLE push_subs (
  endpoint   TEXT PRIMARY KEY,
  user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  keys       TEXT NOT NULL DEFAULT '{}',
  agent      TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL
);
CREATE TABLE quality_labels (match_id TEXT NOT NULL, puuid TEXT NOT NULL, profile_id INTEGER, user_id INTEGER, labels TEXT NOT NULL DEFAULT '[]', updated TEXT NOT NULL, PRIMARY KEY(match_id, puuid));
CREATE TABLE settings (
  key   TEXT PRIMARY KEY,
  value TEXT NOT NULL
);
CREATE TABLE strat_versions (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  strat_id   INTEGER NOT NULL REFERENCES strats(id) ON DELETE CASCADE,
  name       TEXT NOT NULL DEFAULT '',
  data       TEXT NOT NULL,
  saved_at   TEXT NOT NULL,
  saved_by   INTEGER
);
CREATE TABLE strats (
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
CREATE TABLE team_access (
  team_id    INTEGER NOT NULL REFERENCES teams(id) ON DELETE CASCADE,
  user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  created_at TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'member',
  PRIMARY KEY (team_id, user_id)
);
CREATE TABLE team_notes (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  team_id    INTEGER NOT NULL REFERENCES teams(id) ON DELETE CASCADE,
  author_id  INTEGER REFERENCES users(id) ON DELETE SET NULL,
  about_pid  INTEGER,
  map        TEXT NOT NULL DEFAULT '',
  text       TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE TABLE teams (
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
CREATE TABLE tokens (token_hash TEXT PRIMARY KEY, kind TEXT NOT NULL, user_id INTEGER, team_id INTEGER, profile_id INTEGER, expires REAL NOT NULL, used INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL);
CREATE TABLE users (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  username      TEXT NOT NULL UNIQUE COLLATE NOCASE,
  password_hash TEXT NOT NULL,
  is_admin      INTEGER NOT NULL DEFAULT 0,
  vod_dir       TEXT NOT NULL DEFAULT '',
  session_key   TEXT NOT NULL,
  disabled      INTEGER NOT NULL DEFAULT 0,
  created_at    TEXT NOT NULL,
  last_login    TEXT NOT NULL DEFAULT ''
, email TEXT NOT NULL DEFAULT '', totp_secret TEXT NOT NULL DEFAULT '', totp_backup TEXT NOT NULL DEFAULT '[]', totp_last INTEGER NOT NULL DEFAULT 0, display_name TEXT NOT NULL DEFAULT '', prefs TEXT NOT NULL DEFAULT '{}', last_seen TEXT NOT NULL DEFAULT '', perms TEXT NOT NULL DEFAULT '');
CREATE INDEX drafts_team ON drafts(team_id, map);
CREATE INDEX events_at ON events(at);
CREATE INDEX inbox_user ON inbox(user_id, id);
CREATE INDEX jobs_profile ON jobs(profile_id, created_at);
CREATE INDEX lineups_team ON lineups(team_id, map, agent);
CREATE INDEX strat_versions_strat ON strat_versions(strat_id, id);
CREATE INDEX strats_team ON strats(team_id, map);
CREATE INDEX team_notes_team ON team_notes(team_id, created_at);
