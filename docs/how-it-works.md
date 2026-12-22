[← README](../README.md)

# How it works

| Module | Does |
|---|---|
| `henrik.py` | v4 client, `Authorization` header, 429 backoff, completed matches cached forever |
| `parse.py` | v4 JSON → models; attacking side per round (Red-attacks-first rule, verified against plants, OT alternates) |
| `maps.py` | valorant-api.com map transforms + callouts; world ↔ minimap UV; nearest callout |
| `analysis/` | team (economy, first contact, setups, player-count progression, trades, plants/retakes), player (kills, death context, KAST, clutches, utility, path) and view/duels (self-calibrating view directions, facing/side/behind, ranges) |
| `video/sync.py` | kill-feed onset detection → offset histogram vote → per-round refinement |
| `video/minimap.py` | HSV icon detection, ICP calibration against API positions, round tracking, rotations |
| `video/allies.py` | teammate identities from kill snapshots, forward/backward tracking, enemy sightings |
| `coach/` | YAML round facts → Ollama with JSON schema → match review from round digests |
| `coach/tooluse.py`, `assist/coachtools.py`, `assist/teamtools.py`, `assist/drafts.py` | tool calling for *Ask the coach*: the loop (Ollama and Claude alike), what it can look up, and the drafts it makes |
| `pipeline.py` | the full run, shared by CLI and web |
| `web/` | Flask app: SQLite store (settings, users, profiles, jobs), accounts, job queue, templates |
| `coach/replay.py` | round replay data (positions, view angles, path) for the report |
| `report.py` | single-file HTML report incl. the SVG round replay |
| `stats/teamdata.py`, `stats/gameplans.py`, `stats/weekly.py`, `discord.py` | matches played together, teammate tips, map facts, game plans, weekly focus, Discord webhooks |
| `web/strats.py`, `web/static/strat.js` | strat book: storage, assets (map image, ability icons), the drag-and-drop editor |
| `web/ui.py`, `web/static/ui.js`, `web/static/styles/*.css` | styles per user, animation switches, Ctrl+K search |
| `web/lineups.py` | lineups library in the strat book |
| `stats/progress.py`, `stats/training.py`, `web/player_views.py` | Progress and Training tabs: weekly numbers, focus checks, aim, routine, learning paths |
| `stats/sessions.py`, `stats/duos.py` | when you play best (sessions, losing streaks, time of day) and which teammates play well together |
| `stats/peers.py`, `stats/replayprep.py`, `web/prep_views.py` | you vs your rank, replay scouting (setups, utility, plants per team) |
| `stats/scouting.py`, `stats/roundplay.py` | scouting summaries of other teams, how they play their rounds, how to play them, the map veto |
| `web/premierjobs.py`, `web/premier_views.py` | Premier tab: division scouting, match reviews, this week's map, the brief |
| `web/drafts.py`, `web/static/drafts.js` | roster drafts: storage (typed fields only), player numbers per agent, the drag-and-drop editor |
| `web/abilityshapes.py` | every ability's shape and size in meters, and each agent's colour, for the strat board |
| `coach/teamreview.py` | whole-team review of one match (facts per teammate, trades, model write-up) |
| `replayfile.py`, `web/replays.py` | the game's replay files: vrfkit export → compact positions, lining up with the match by the kills, paths and per-10 s summaries for the coach; uploads from the coach page and the app |
| `stats/comprules.py`, `stats/comp_rules.yaml` | map rules for team comps (role mixes, needed / key agents per map, what every comp needs) |
| `stats/` | history import, per map / agent aggregates, findings, team comps with subs, pick helper, tips, playstyle + pro matching (`style.py`, `pros.yaml`), YouTube search, team roles (`teamroles.py`), player overview (`overview.py`) |

Data of the web app lives in `data/`: `nexus.db`, `cache/` (matches, maps,
minimap calibrations), `profiles/<id>/` (playbook, notes), `uploads/`,
`reports/<job>/`, `uploads/<user>/`, `profiles/<id>/stats/` (imported games, tips), `replays/` (replay files per
match). Deleting a report also deletes its uploaded VOD.

## Known limits

- Match data and coaching run on live HenrikDev data. The **video part** (sync,
  minimap) is tested automatically on synthetic recordings (sync within 0.05 s,
  calibration within 1–2 px) and has been fixed on a first real recording (2.16/2.17:
  ultrawide, minimap orientation, ally counts). Other recording setups (resolution,
  HUD scale, minimap settings) may still need the screen areas or `COLOR_RANGES` adjusted once.
- The live API has no per-round utility (ability casts are `null` per round). With a replay file the coach gets
  every ability cast (5.32); without one, round coaching leaves utility out and match totals are still used.
- Without a VOD or a replay file, positions are only known at kills, plants and defuses; the round
  replay estimates everything in between.
- Replay files exist for Unrated, Competitive, Swiftplay and Premier, only if someone downloaded the replay in the
  game, and the game deletes them at the next patch (the copy uploaded to Nexus stays). vrfkit reads the builds listed in its README; a brand-new build may
  need a vrfkit update. The replay-file path is tested on vrfkit's public sample replays (builds 12.08–13.01, short
  custom games) and on synthetic full matches; check the first real match against what you remember.
- The map rules for comps come from the maps' layout and the agents' kits, not from live meta data; edit them
  when a patch or map change shifts things.
- Ally counts from the minimap are approximate, because stacked icons merge.
- Teammate tracking is tuned on synthetic recordings (95 % coverage, ~1.7 m median error there).
  Real minimaps have agent portraits, utility icons and pings, so expect less on real recordings.
- After you die, the minimap shows your spectated teammate's view, so your own path ends at your death.
- Teams are shared (comps, game plans, notes, strats and, since 5.30, the coaching playbook). A player in several
  teams with a playbook is coached against the oldest team's.
