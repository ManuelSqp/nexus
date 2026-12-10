# Nexus: what it is for, and the rules for working on it

Read this before changing anything. It's the spec every change is checked against (people and coding agents alike).

## The job

**After a match, tell the team which decisions cost rounds, and what to practise this week.**

That's the coaching core. Everything else in Nexus exists to feed it (better data about a match), to act on it
(practice, strats, prep), or to get the team to use it (accounts, availability, Discord). A new feature names which of
those three it serves **and** what it replaces or removes, and it isn't on the list under "What Nexus does not build".
Fitting one of the three is not enough on its own: almost anything can be argued to.

### The core (changes here need the quality check, see below)

| Step | Code | What it does |
|---|---|---|
| Import | `henrik.py`, `replayfile.py`, `video/` | match data (HenrikDev), the game's replay file, the recording |
| Timeline | `timeline.py` | one shape for a match: rounds, events, every player's track, each sample with its source and quality |
| Findings | `analysis/findings.py` | code finds what cost rounds ("F3 R7 0:42 B Main: died untraded, nearest teammate 24 m away"); reads only the timeline |
| Coaching | `coach/` | "Findings first" (`findings_coach.py`): the model ranks the findings and writes the text, every issue cites findings, code drops what cites none. "Round by round" (`engine.py`, the default for now) is the older way. `nexus eval --engine both` scores the two on the same labelled matches: when findings first finds as much with fewer unbacked claims, it becomes the default and round by round is deleted |
| Report | `report.py`, `web/templates/report*.html` | what the player and the team read |
| Evidence | `stats/evidence.py` | how much a number counts: recent games, patch, buy state, lobby strength, sample size |

Rules the coaching keeps (they're in `coach/prompts.py`; keep them when you change prompts):
- A missing field means *unknown*, never zero.
- Quote the rounds a claim rests on.
- Say whether something is an early sign or solid.
- Model calls return JSON against a schema, through `coach/llm.py` `chat_json` (Ollama and Claude alike).

### Around the core (modules)

- **Feed it:** replay viewer and 3D maps (`stats/replay*`, `gamefiles.py`, `web/static/map3d.js`), scouting,
  the Nexus app for Windows (`desktop/`, reads VALORANT's own files only).
- **Act on it:** practice (aim trainer, drills on maps, warm-ups, callouts, sound), strat book, comps, roles and quizzes,
  review evenings, scrims.
- **Get it used:** accounts (two-factor, invites, resets, security log), teams, availability, reminders, Discord
  (webhooks and the bot), push, calendar feeds, badges.

Modules may use the core's output. The core never imports from a module. `tests/core/test_core_layers.py` checks this: the core is `timeline.py`,
`analysis/` and `coach/` (plus `stats/evidence.py`); features that ask the model about stats live in `assist/`. Positions come from the timeline
(`timeline.of(match)`): the analysis reads the snapshot at a kill or plant (`TRound.snapshot`), new findings read
the tracks. The replay viewer (`coach/replay.py`) still builds from the replay/VOD path dictionaries directly.

## What Nexus does not build

Requests for these are declined, also when they'd be quick to add. Something already in Nexus that's on this list
stays only while the team uses it weekly (Settings › Usage); otherwise it's removed.

- **Aim, reaction or hardware training:** Aim Lab, KovaaK's and the Range already do this.
- **Game visuals:** first-person views, guns, arms, animations, cosmetic 3D. 3D is for showing positions, not for looks.
- **Personal life tracking:** sleep, mood, birthdays.
- **Gamification:** badges, trophies, Wrapped, streaks, records for their own sake.
- **Opponent scouting** beyond what our own matches against them show.

Adjust the list as a team, in its own pull request, never inside a feature PR.

## Limits

- **Usage:** a page or Discord command nobody used in 30 days (Settings › Usage) is removed: the code, templates,
  tests, strings and docs, not just the menu entry. Hiding a feature behind a setting doesn't count as removing it.
- **Size:** a pull request adds at most ~400 lines. Bigger work is split into steps that each work on their own.
- **Review:** someone other than the author reads the diff before it's merged. The PR template
  (`.github/pull_request_template.md`) asks the questions above.
- **Pace:** one release per week. Fixes for something broken may go out as a patch release any day.
- **Trade:** every new feature replaces or removes something of similar size.
- **Coding agents** work from open issues only, not from free prompts. An idea goes into an issue first.

## Hard rules

- **Coaching quality:** a change to findings, prompts or the model is checked with `nexus eval` (add `--no-llm` for the
  findings alone) against the matches labelled under Coach › Quality. It reports how many labelled issues were found
  and how many claims had no finding behind them. A change that finds fewer, or makes up more, doesn't go in.
- **Ban safety:** Nexus never reads the Riot Client's local API or the game's memory. The app reads VALORANT's files on
  disk only. No exceptions, also not "just to test".
- **The game's exported files** (USD meshes, layouts, animations, anything from FModel) never go into git and are never
  published. They live in `data/game/` on the server.
- **Never commit** `data/` (database with keys and password hashes) or `config.toml`.
- **Version:** the same number in `pyproject.toml`, `nexus/__init__.py`, `desktop/nexus_desktop/__init__.py` and the
  README's `**Version X**` line, changed in the weekly release PR only (not in feature PRs). Never tag by hand (the
  release workflow does).
- **Data changes** go through a new numbered migration in `nexus/web/migrations.py` (never a bare `ALTER TABLE`,
  never an edit to an old migration). Per-player and per-team state documents go through `nexus/docstore.py`
  (`read`/`write`), which keeps them in the database.
- **German:** text people read goes into `nexus/i18n/de.json` (`#` any number, `{x}` any text). Written with "ss",
  never "ß". Keys sorted, `indent=0`, `ensure_ascii=False`, no newline at the end.

## Checks before a change is done

```bash
ruff check nexus tests desktop          # the whole repo, the same as CI
pytest -q -n auto -m "not slow"          # the quick loop while working (a few minutes)
pytest -q -n auto                        # everything, as CI runs it (about 7 minutes on two cores)
```

- Tests live in `tests/<area>/` (`core`, `coach`, `replay`, `training`, `team`, `accounts`, `app`, `ui`), named after
  what they check. Shared fixtures (`app`, `synthetic`) are in `tests/conftest.py`, shared helpers in
  `tests/helpers.py`. A new shared helper goes into `helpers.py`, not into a test file others import from.
- The synthetic match and VOD are built once and cached (`$NEXUS_TEST_CACHE`, default the system temp folder), so a
  full run takes minutes, not an hour.
- A test that takes more than a few seconds (video, 3D map builds, whole coaching jobs) gets `@pytest.mark.slow`.

## Running it

- `nexus web` serves the site. `nexus worker` runs coaching jobs and the scheduled work in its own process
  (`NEXUS_WORKER=external` on the web side), so restarting the site never kills a coaching run.
- Releases: once a week, with whatever is merged and finished (see Limits). One topic per pull request;
  `CHANGELOG.md` gets a line for what people notice, collected into the week's release.
