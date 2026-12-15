[← README](../README.md)

# Install and run

## Install

```bash
git clone https://github.com/ManuelSqp/nexus.git && cd nexus
python3 -m venv .venv          # Python 3.11 or newer
source .venv/bin/activate
pip install -e ".[dev]"
pytest -q -n auto             # ~700 tests in tests/<area>/, about 7 minutes on two cores (see AGENTS.md)
ollama pull qwen3.8:27b       # default; alternatives below
```

**Update:** `git pull`, then `pip install -e .` and restart the app (`sudo systemctl restart nexus`,
or `docker compose up -d --build`). Your `data/` folder and `config.toml` aren't in git, so they stay as they are.

## What the server needs

- **The model is the heavy part.** The suggested models are 16–19 GB. The coaching is fast when the whole model
  fits in GPU memory (NVIDIA or Apple Silicon unified memory); if only part of it fits, Ollama runs the rest on the
  CPU and every report takes much longer. The *Server* page shows how much of the model is on the GPU. A smaller model
  or Claude (no GPU needed, see [Which model](#which-model)) are the alternatives.
- **The video part** (sync, minimap, clips) runs on the CPU with OpenCV and ffmpeg; a faster CPU just means
  the VOD step finishes sooner.
- **Disk space:** VODs are several GB each. Uploaded VODs are stored in `data/`, so plan space for them or delete
  old ones.
- **ffmpeg** for clips (`sudo apt install ffmpeg` / `brew install ffmpeg`); without it, everything else still works.

## Which model

Any Ollama model works; set it in *Settings → Ollama → Model*. Some good choices:

| Model | Download | Notes |
|---|---|---|
| `qwen3.8:27b` (default) | ~18 GB | Dense, newest Qwen |
| `gemma4:26b` | ~16 GB | MoE, only ~4B active per token, so much faster per round |
| `gemma4:31b` | ~19 GB | Dense; the bigger Gemma |

Both families are reasoning models. *Settings → Reasoning* is **Off** by
default (fast; the task is turning facts into feedback, not puzzle-solving).
Try **On** if the feedback is shallow. To compare models on your own matches,
use *Coach › Quality › Compare models* (5.31, below), or coach the same match
with each and use *Run again*.

**Claude (optional).** With an Anthropic API key under *Settings → Claude*,
Claude Haiku, Sonnet and Opus show up in the model picker next to every button
that runs the model (coaching, tips, game plans, weekly focus, reviews, quiz,
what to watch). The local model stays the default; each user's last pick is
remembered. Admins can use Claude; other users only after *Users → Can use
Claude*. A monthly budget stops Claude when it's spent, and with fallback on the
local model finishes the job if the API can't be used. Nightly reviews and the
weekly focus use *Model for automatic jobs*. Costs per day and month are on the
server overview. The key can also come from `ANTHROPIC_API_KEY`.

**Web search (optional).** Under *Settings → Web search* the coach can look things up instead of guessing (patch
changes, abilities, pros, KovaaK's playlists and share codes) in *Ask the coach*, in the questions about a round of a
report and on the Aim page; answers list the pages they used. Pick a main search and a backup, which takes over
when the main one fails or finds nothing:
- **DuckDuckGo**: free, nothing to set up. DuckDuckGo has no official search API, so Nexus reads its plain HTML
  results page, and DuckDuckGo often refuses searches that don't come from a browser (sometimes the very first one).
  Fine as a backup; for the main search SearXNG is the reliable choice.
- **SearXNG**, your own search server (free, nothing leaves your network except the searches). It has to answer
  JSON: in SearXNG's `settings.yml` set `search: formats: [html, json]` and restart it. Enter its URL (or set
  `SEARXNG_URL`, which also makes it the backup).
- **Claude's web search** with the Anthropic key: US$ 10 per 1,000 searches plus tokens, counted in the Claude budget.

*Test* checks the main search and the backup one by one. Set the main search to *Off* to turn web search off.

The model decides per question whether to search (at most three searches) and reads the top pages. Pages are only
fetched from public addresses, never from the server itself or your LAN.


## Run it permanently

**Option A: systemd** (simplest, uses your existing `.venv`)

```bash
sudo deploy/install-services.sh nexus         # in the Nexus folder: puts in your user and this folder
sudo systemctl enable --now nexus
journalctl -u nexus -f                        # logs
```

The files in `deploy/` use `User=nexus` and `/opt/nexus` as placeholders; `install-services.sh` replaces them with
the user who ran `sudo` and the folder Nexus is in (`NEXUS_USER=...` / `NEXUS_DIR=...` to pick others). Copying a
file by hand instead, change `User=`, `Group=` and every `/opt/nexus` yourself. Running it again overwrites the
installed file, so put your own changes in `sudo systemctl edit nexus` (they survive), not in the file.

After an update: `git pull`, `pip install -e .` in the venv, then `sudo systemctl restart nexus`.

**Updates**: *Admin › Server* or *Settings › Update* › **Update now** installs the newest release (a `vX.Y.Z` tag,
never plain main commits) any time and restarts Nexus, and the same runs once a week by itself (Monday 04:00). Both
go through `deploy/nexus-self-update.service`: a backup first, a start check after `pip install -e .`, a restart only
if that worked, and back to the version before if anything fails; it waits while a coaching job runs and doesn't
touch a repo with local changes. The web app itself can't update (its sandbox makes the code read-only and allows no
sudo), so Update now only leaves a request that `nexus-self-update.path` passes to the service. Install all three:
`sudo deploy/install-services.sh nexus-self-update`, then
`sudo systemctl enable --now nexus-self-update.timer nexus-self-update.path`. Another day for the weekly one:
`sudo systemctl edit nexus-self-update.timer`. On the command line: `nexus self-update --dry-run` shows whether there
is a new release.

**Coaching jobs in their own process (optional, 5.10).** Normally the web app also runs the coaching jobs and the
scheduled work, so restarting it stops a coaching run in the middle. With a second service, `nexus worker` runs them
instead and a restart of the site doesn't touch them:

```bash
sudo deploy/install-services.sh nexus-worker
sudo systemctl edit nexus                             # add: [Service] and Environment=NEXUS_WORKER=external
sudo systemctl enable --now nexus-worker
sudo systemctl restart nexus
```

The health page (Server › Health) shows whether the worker checks in. Stopping or restarting `nexus-worker` waits
for a running coaching job (up to 30 minutes). Without `NEXUS_WORKER=external` everything stays in one process.
The service may only write to `data/`; if a recordings folder lives somewhere
else, it still works (read-only is enough). Backups to another folder (Settings › Backups) need that folder
added to the service as `ReadWritePaths=/path/to/backups`; it must be inside `/mnt`, `/media`, `/srv`, `/home`,
`/backup(s)` or `/var/backups`, or listed in `Environment=NEXUS_BACKUP_ROOTS=/your/folder` (`:`-separated).
A copy of each backup on another machine (Settings › Backups › Off-site copy) takes an rclone remote
(`name:folder`, set up with `rclone config` as the service user) or an SSH target (`user@host:/folder`, with a key
that needs no password, also as the service user). The alerts to admins (a check red twice in a row) cover server
errors, failed reports and the off-site copy too; each admin can switch their bell and push off (*Account ›
Notifications › Server problems*).

**Coming from valcoach (4.4 or older)?** Nexus was called valcoach before 4.5. Once, after `git pull`:

```bash
source .venv/bin/activate
pip uninstall -y valcoach && pip install -e .     # the command is now `nexus`
sudo systemctl disable --now valcoach
sudo deploy/install-services.sh nexus           # then add any extra ReadWritePaths= from valcoach.service
sudo systemctl enable --now nexus
```

`data/valcoach.db` becomes `data/nexus.db` by itself at the first start, old backups still count, and
`VALCOACH_BACKUP_ROOTS` / `VALCOACH_MODEL` keep working (the new names are `NEXUS_…`). Logins stay valid.

**Option B: Docker Compose**

```bash
UID=$(id -u) GID=$(id -g) docker compose up -d --build
docker compose logs -f
```

- Uses host networking, so Ollama on the same host is reached at `127.0.0.1:11434`
  as before and the app stays on port 10070.
- `./data` is mounted at `/data`. Existing reports and uploads keep working:
  Nexus finds them in the new location automatically.
- Recordings folders: mount them at the **same path** as on the host
  (see the commented line in `docker-compose.yml`).
- Update: `git pull`, then the same `up -d --build`.

Use one or the other, not both (both want port 10070).
