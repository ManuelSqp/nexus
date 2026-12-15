[← README](../README.md)

# Recordings, replay files and 3D maps

## Recording settings (needed for the video part)

| Setting | Value |
|---|---|
| Recorder | OBS / Outplayed / Medal, **MP4 + H.264**, ≥1080p, ≥30 fps, full match in one file |
| Ultrawide monitor | fine: the black bars left/right of the 16:9 game are detected and left out |
| Minimap → Rotate | **Fixed** (orientation *Always the same* or *Based on side*, both work) |
| Minimap → Keep player centered | **Off** |
| Minimap size / zoom | anything, but **keep it the same** across recordings |
| Colour-blind mode / enemy highlight | default (otherwise adjust `COLOR_RANGES` in `nexus/video/minimap.py`) |
| HUD | default kill-feed position (top right) |

The first time, check the minimap/kill-feed areas with the [command line](cli.md). If
sync fails for a match, *Advanced options* on the coach page take a manual
anchor (the VOD time of one kill).


## Where do the recordings come from?

The VOD is recorded on the gaming PC, but the app runs wherever. Either:

- **Upload** in the browser on PC (coach page → *Upload a file*). It
  shows a progress bar; a 3–5 GB VOD takes about a minute over gigabit LAN. The file
  goes up in 16 MB pieces (no request may be bigger than 17 MB), so a proxy in front of
  the app must allow at least that. Or:
- **Share the recordings folder** (SMB) from the PC or a NAS, mount it on the Server,
  and set it as the user's recordings folder under *Users*. The coach page then lists the
  files and pre-selects the one saved right after the match.

Record as **MP4 with H.264**, because browsers can't play every MKV.

## Replay files

Since patch 11.06 VALORANT can download a replay of an **Unrated, Competitive, Swiftplay, Premier or Custom** match (not
Deathmatch or Team Deathmatch) (*Career › Match history* ›
the match › download the replay). It is saved as a `.vrf` file in `%LOCALAPPDATA%\VALORANT\Saved\Demos` and holds
the server's own data: **every player's position all round long**, plus the round starts and every death. Nexus
reads it with [vrfkit](https://github.com/yakisoba0728/vrfkit) (Apache-2.0), keeps a compact copy (10 positions per
second per player) and lines it up with the HenrikDev match data by the kills. The round coaching then gets the
real positions of both teams per 10 s (setups, stacks, rotations, timings), and the report's replay draws all ten
players' paths instead of estimating them between kills. No recording is needed for that; a VOD is still used for
the jump buttons.

- **Getting the file to Nexus**: upload it on the match's coach page (*Replay file* card), or let the Nexus app
  for Windows send every replay file in the Demos folder by itself, whatever the mode (*This PC › Replay files*;
  since 4.44 also the ones that were there before the app, and a file that failed is tried again after 3 days).
  One file serves every player of that
  match: it is stored per match, in `data/replays/<match id>.vrf` and `.json.gz`.
- **The switch**: *Settings › Replay files › Positions*. **Replay file when there is one** (default) uses it and
  falls back to the VOD minimap when a match has none or the file doesn't fit the match data. **VOD minimap only**
  ignores replay files completely, so reports are made exactly as before 4.9. The report header says which one was
  used (*positions from the replay file* / *from the VOD minimap*).
- **vrfkit on the server**: the Docker image builds it (pinned commit, `VRFKIT_REF` in the `Dockerfile`). Without
  Docker, install it once with Rust (1.86 or newer). Rust needs a C compiler and linker (`build-essential`):

  ```bash
  sudo apt install -y build-essential pkg-config                     # Debian/Ubuntu: C compiler and linker
  curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh     # if you don't have Rust yet
  source ~/.cargo/env
  cargo install --git https://github.com/yakisoba0728/vrfkit --rev b9ba3f70735c7219fef41ba61a80626a4bb88757 --locked vrfkit
  ```

  That puts it in `~/.cargo/bin/vrfkit`, where Nexus finds it by itself (or set the path in *Settings › Replay
  files*, or `NEXUS_VRFKIT`). *Test* there checks it. After a VALORANT patch, replays of the new build may need a
  newer vrfkit: run the same command with a newer commit (and `--force`), or let it update itself (next point).
- **vrfkit updates itself** (4.43, without Docker): a systemd timer runs `nexus vrfkit-update` every 3 hours. When
  vrfkit has a new commit on GitHub it builds it into a separate folder, tests it (it has to start and read the
  newest kept replay of each of the newest 3 patches on the server) and only then replaces the old one, which stays
  as `vrfkit.prev`. A failed
  build or test changes nothing. The result shows on the *Server* page and the *Replay files* page.

  ```bash
  sudo deploy/install-services.sh nexus-vrfkit-update   # puts in your user and folder, with the timer
  sudo systemctl enable --now nexus-vrfkit-update.timer
  sudo systemctl start nexus-vrfkit-update            # once now; then: journalctl -u nexus-vrfkit-update -n 20
  ```

  Back to the previous one: `.venv/bin/nexus vrfkit-update --rollback --data data`. Only check:
  `.venv/bin/nexus vrfkit-update --dry-run --data data`.
- **Replays of a brand-new patch** (4.43): when vrfkit can't read a replay's patch yet, the upload is kept on the
  server (*Replay files › Waiting for vrfkit*) instead of being refused, and read by itself within 5 minutes of
  vrfkit being updated. No need to keep the files on your PC until then.
- **The backup reader** (5.107): [ValorantReplayParser](https://github.com/michel-giehl/ValorantReplayParser)
  (MIT, C#) often supports a new patch before vrfkit. When it's installed and vrfkit can't read a file, Nexus reads
  it with ValorantReplayParser instead: players, round starts, every death with its killer, the spike and all
  positions (on a full 13.09 match the same as vrfkit's to 0.1 units), but **no ability casts or effects** (smokes,
  walls). Once vrfkit reads that patch, those files are read again with vrfkit within 5 minutes and get them.
  It needs the .NET 10 SDK and is built from source into `~/.local/share/nexus/vrp`:

  ```bash
  sudo apt install -y dotnet-sdk-10.0
  .venv/bin/nexus vrp-install          # in the Nexus folder, as the user Nexus runs as; --force builds again
  ```

  The vrfkit update service updates it too (when it's installed). A full match exports to about 5 GB of text for a
  moment, so the work folder (`data/cache/vrf_work`) needs 8 GB free; reading one takes about a minute. The
  *Server* page shows whether it's installed.
- **How many are there**: the *Server* page (admins) lists the stored replay files: count, size, uploads in the
  last 7 / 30 days, the last upload, how many were lined up with the match data and have ability casts, per map,
  and whether vrfkit works.
- **Replay scouting** (*Match day › Replay scouting*, 4.18): pick a team you played (from the replays of matches two
  or more of you played; the same roster met again or a scrim partner is grouped) or your own team, a map and a
  moment (10, 20, 30 or 45 s into the round). Per side: the usual setup (how many in which zone, e.g. "A 2 · Mid 1 ·
  B 2"), the spots taken most, the utility thrown most (type, place, usual time), where they plant, all on the map
  (`stats/replayprep.py`, worked out once per match as `<match id>.prep.json`). Each setup shows how many of those
  rounds were won, and *Who stands where* each player's usual spots with the rounds won on each, against the rounds
  he stood elsewhere.
  **Write counter-plans** (4.19, for a team you played) gives the coach those habits with your numbers, comp and
  roles: 3 game plans for that map built to punish them (e.g. hit the site they leave light, take the space before
  their usual smoke), each saying which habit it uses. They replace the map's plans under *Game plans*, marked
  *Counter-plans against …*, and go to Discord with the match prep like any plan.
  On match day (4.21) a scouted Premier team you have replays of (3+ of the same players) shows its habits right in
  the opponent card of the *Match screen* and on its scouting page, with the counter-plan button; the *Match-day
  brief* and its Discord post list every team of the division you have replays of.
- **Team economy** (*Strategy › Economy*, 4.21): how the team's buys go in the matches you played together, next to
  the teams in the same lobbies: win rate per buy (pistol, eco, force, full) and per matchup (anti-eco, force into
  rifles, ...), forces that were lost and left you broke the next round, split buys (half the team on rifles, half
  saving), the round after a won pistol, who buys or saves against the team's call, and the rounds per match lost
  to buys (`stats/teamecon.py`). The weekly focus coach gets it too.

**Aim and movement from replay files.** Every replay also measures, for each player, the fights they were in (every
kill and death between two players): how often they stood still (under 1.5 m/s in the quarter second before the
fight ended), how far their view was from the opponent half a second before the end (the pre-aim angle, left and
right only) and how often that was under 20°. The numbers are kept next to the replay (`<match id>.duels.json`) and
grade the *Aim* and *Movement* skills in the report and on Home against players of your rank in your other replays.
The file has no up and down view, no shots and no moment an enemy came into view, so there is no reaction time
or head-level aim: OP.GG's *Reflexes* has no counterpart.

## 3D maps from the game's files

Nexus doesn't ship any of the game's files. You export them yourself on a PC with VALORANT installed, with
[FModel](https://fmodel.app) (VALORANT closed):

1. *Settings › Models*: mesh format **USD**, only **LOD0**, materials and textures **off**.
2. Export (right-click › *Export Folder's Packages Models*) these folders of `ShooterGame/Content`: `Environment`,
   `Blueprints/Utilities`, `SuperGrid/Source/Meshes`, `Characters`, `VFX/Barrier`, and `Engine/Content/BasicShapes`,
   plus the map layouts from `Maps` exported as USD levels (per map `<codename>.usda` with its sublevels such as
   `Ascent_Art_A.usda`). Keep FModel's folder structure.
3. Copy everything to the server into `data/game/` (any folders below it; Nexus finds `ShooterGame/Content` and the
   layouts itself). It stays in the data folder, which is never in git.
4. Build once from the command line (a minute or less per map), then restart:
   ```
   nexus build-game --data data                 # in the Nexus folder, with the venv active
   sudo systemctl restart nexus
   ```
   Without the command the web app builds them in the background on its own (`data/maps3d/*.game.*`,
   `data/agents3d/`). A map is built again when its files change; 4.53: from the game's files alone, replays don't
   change it. `--map Ascent` builds one map, `--force` rebuilds.

Maps are matched by codename (Bind = Duality, Haven = Triad, Split = Bonsai, Icebox = Port, Breeze = Foxtrot,
Fracture = Canyon, Pearl = Pitt, Lotus = Jam, Sunset = Juliett, Abyss = Infinity, Corrode = Rook, Summit = Plummet),
agents by valorant-api.com's developer names (Jett = Wushu, …). Maps without files stay rebuilt from the replays.

**Animations and guns (4.50).** The replay viewer animates the agents with the game's own third-person animations
(standing, walking and running in eight directions, crouching, in the air, deaths: the bodies stay where they fell)
and puts each player's gun in his hands (what he bought that round, then what he killed with). For that, export
two more folders the same way and copy them anywhere into `data/game/` too:

- the animations of the core skeleton: `Characters/_Core` (with its `3P/Anims` and `Death/3P/Anims`; an export of
  all of `Characters` with animations, like `Characters_with_animation/`, works as it is),
- the guns: `Equippables/Guns` (only the default skins `…/<gun>/S0/1P/Models/GN_<gun>_S0_Skelmesh` are used).
- optional, the game's pistol pose: `TP_Core_BasePistol_S0_IdlePose` (in `Characters/Cashew/S0/Ability_E/3P/Anims`);
  without it the pistol pose is made from the rifle pose.

`nexus build-game` then writes `data/agents3d/anims.bin.gz` (about 200 KB, shared by every agent) and
`data/agents3d/guns/`. Without them the agents stand in their default pose as before. Which animation plays is
read from the replay (speed, direction compared to where the player looks, up or down, crouching from the height
when the replay shows it); the legs follow the distance walked, so the feet don't slide.

**First-person view (5.23).** The drills hold your gun with the game's own first-person arms and idle: export
the agents' first-person arms (`Characters/<agent>/S0/1P/Models/FP_<agent>_S0_Skelmesh`, in an export of all of
`Characters` already) and the first-person idles (`FP_Rifle_Idle` for the rifles and the other long guns; a gun's own
`FP_<gun>_Idle` is used first when there is one) and copy them anywhere into `data/game/`. `nexus build-game` then
writes `data/agents3d/fp/` (the arms of every agent and the idles, camera-relative). Sidearms keep the hand-placed gun
until their idle is there.

Every agent (5.29): the arms are found under any `…/ShooterGame/Content/Characters/<agent>/S0/1P/Models/` (also
`FP_Breach_New_S0_Skelmesh`; for agents with several, the plain `FP_<agent>_S0_Skelmesh`), the idles anywhere in
`data/game/` (e.g. `Characters_with_animation/_Core/1P/Anims/Rifle/FP_Rifle_Idle`). The game's `FP_Core_<kind>_Idle`
names count too, and an idle alone in a kind's folder stands for that kind, so a pistol idle for the sidearms can be
`FP_Pistol_Idle`, `FP_Core_Pistol_Idle` or the one idle in `…/Anims/Pistol/`; poses and additive layers
(`…_Idle_Pose`, `…_Idle_Additive`, `…_IdlePose`) are skipped. Arms whose skin hangs mostly on joints the idle doesn't
move (another skeleton) are left out, and the drill shows Jett's arms for that agent instead. At the end
`nexus build-game` prints whose arms it built, which guns use which idle and which guns still have none.

**Movement abilities (4.55).** Teleports (Omen, Chamber, Yoru, Waylay's Refract) jump in the replay instead of
sliding through the walls, with a puff where they left and where they came out; dashes (Jett, Waylay) take one long
stride with a trail; Updraft and Blast Pack leave a puff on the floor; anyone faster than running (Neon, Reyna's
Dismiss) sprints with the game's sprint (`TP_Core_Sprint*_LB`, next to the other core animations: run
`nexus build-game` once to add them). Which ability it was comes from the replay's casts; without them a jump nobody
can run is still drawn as a teleport.

The coach (Ask the coach, the team coach) sees this practice too (4.66): what you drilled, this week against last,
what got better and what slipped (`drills.coach_facts`).

**Drill goals (4.70)**: a drill, a target and a day, suggested from your week; reached by the first session whose
median makes it (`stats/drillgoals.py`). Team › Practice gives every starter one drill for the week (his goal,
else what slipped, else a warm-up) that ticks itself after 3 sessions.

**Your week from the coach (4.69)**, on top of Ask the coach: a short weekly letter that ties your games and your
drills together, with 2-3 things for the coming week and the drill to play first; on demand or every Monday
morning with a notification (`assist/letter.py`).

**Match warm-up (4.68)**: the same, all on your team's Premier week map; against the scouted opponent picked on
the comps page it drills the site they attack most and the site whose retakes they lose (`drills.match_warmup`).
The strat book shows, against that opponent, which of your strats fit the counter style per map and what's
missing (`stats/stratstyle.py`).

**Daily warm-up (4.67)**: up to 6 drills in a row, about 10 minutes (what slipped this week, what your newest
match points to, a tracking drill, what you got better at; `drills.warmup`). Team › Practice can post the team's
drill week to Discord every Sunday at 20:00 (`drills.team_week`).

**Your week (4.65)** at the top of Training › Aim on maps: your drill sessions for the last 8 weeks (Monday to
Sunday), this week against last week per kind of drill (the median of your reps: seconds faster, or percentage
points for tracking and clearing), and the drills that got better or slipped this week against the weeks before,
each a link to play it again (`drills.weekly`). In the general drills your team's utility from the same round plays
too (4.65): their flashes and stuns hit the enemies, their recon shows them, their smokes block both sides.

**Aim on maps (4.51).** With the maps built from the game's files, Training › Aim on maps turns your deaths into aim
drills: you stand where you died and your killer comes out the way he did (his path from the replay, his agent and
gun, the round's smokes and walls). The drills of a match are worked out in the background the first time the page
needs them (`data/drills/<match id>.json`); your runs are kept in `data/profiles/<pid>/stats/drills.json` and your
keys in `data/aim/keys-<user id>.json`.

**General drills (4.52).** The same page has four general drills on each map's real spots, worked out from the fights
in all its replays (kept with the death drills in `data/drills/<match id>.json`): **hold an angle** (enemies wide
swing, jiggle, crouch peek, jump peek or come two at once), **attacking** (you move with your keys and take the spot;
shots while moving go wide), **tracking** (an ADAD-strafing enemy, % on his head) and **clear a site** (walk the
attackers' route; crosshair placement on each hiding place as it opens).

**Entry, retake, post-plant (4.54).** Three more on the same page: **entry** (first onto a site on the attackers' route;
defenders on the places they hid, one of them swings you), **retake** (the spike is down: come back in on the
defenders' real way, kill the attackers on their post-plant places and defuse, holding your defuse key, 4 by
default) and **post-plant** (you play the spike, the retakers come in on their real routes at their real speed and go
for it). The retake spots come from the fights after a plant in the map's replays: where the spike usually is, where
attackers played it, the defenders' ways back in. Since 4.72 the attackers play it like in the game: two of them
in a crossfire on the spike (the widest angle there is between the places they played it from), one of them shifts
to another place after a few seconds, and a defuse is heard: whoever can't see you peeks the spike, so a tapped
defuse baits them out.

**Practice range (5.26).** *Aim on maps › Practice range* lets you walk a real map for 1 to 5 minutes while enemies
keep coming in front of you, 1 to 5 at a time (holding, peeking, strafing or rushing, shooting back if you like). Your
gun is on 1 and your sidearm on 2. You get kills, time to kill, accuracy, headshots and deaths; the runs are kept per
map like the other drills. Since 5.35 the enemies can also jiggle, crouch or jump peek and swing late; *Strict
stopping* makes a hit while you still move do nothing (counter-strafe first); the minimap marks your kills (green) and
deaths (red), and the results say where (by callout) and how far your crosshair was off each enemy when he showed up.
Since 5.47 the results replay the session from above (your path, the enemies, your kills and deaths; play or scrub),
and *Today's range challenge* gives everyone the same map, settings and enemies for the day, with a table of your
players' and teammates' best session today. Since 5.50 the challenge has a gun of the day (Sheriff on Monday … Guardian
on Sunday), your streak, the last days' winners, a link to watch each teammate's run from above, a push when someone
beats your score (*Range challenge* under notifications) and a post of the day's best on the team's Discord at 21:30;
it's on the team's aim board and in the monthly report too. Every range session is kept to watch again (the last 30),
*Where you die on this map* puts all their deaths on one picture, and *Challenge a friend* makes a 6-letter code for
exactly the session you played (same map, settings and enemies) with a table of everyone who entered it.
**Clutches** (*Aim on maps › Clutches*): the rounds you were the last one alive against one or more enemies, from your
replays; *Play it* turns one into one of your own spots (you where you stood, each enemy where he was, rushing,
peeking or holding by what he did next). **Your own spots (5.20)** can be shared with a code since 5.25 (*Creator › Share*), and your aim routines since 5.36
(*Training › Aim*: *Share* on one of yours in the library; a friend types the code under *A routine from a friend* and
gets a copy; *Stop sharing* ends it).

**Sessions as a chart (4.73).** A drill's card (and its result screen) draws your sessions: the median of each
as a dot on a line (hover one for its day, the median and the reps won), your best session marked, and your goal on
that drill as a dashed line with its day (✓ once reached).

**Every Premier day and your own events (4.88).** *Premier › Availability* has a column for every Premier day of
the next two weeks: the match days (Thursday, Saturday, Sunday), the practice queue (Wednesday, Friday) and the
playoffs. These only show inside the stage when the schedule is known. Riot's week can be changed under *Premier
days*, and the days you tick as *your match days* drive the brief and the ping. Scrims, training matches and
tournaments are added under *Scrims and training matches*: each gets its own column, and shows in the week ahead
and the calendar. The calendar link is on the Availability page too. Between two stages there are no Premier
days (4.89): the page says when the stage ends and when the next one starts, if the schedule has it. The playoff
days only show while the team can still reach the 600 points they need.

**Target colours (4.87).** In the trainer's *Crosshair* panel, *Target colours*: the targets (spheres), the
enemies (the bodies of agent targets and the enemies in the 3D map drills) and the don't-shoot targets, each from
presets (VALORANT's enemy highlight colours red, yellow and purple first) or any colour. They're saved with your
trainer settings and used on every drill page.

**Team calendar (4.86).** *Team › Practice › In your calendar*: a private calendar link (iCalendar, the open standard)
with the team's practice days (as set under the practice settings) and match days (as set for the brief, with the
Premier week's map). Subscribe once in Apple Calendar, Google Calendar, Outlook or any other calendar app, and
changes come in by themselves. The link works without a login (calendar apps can't log in): it holds a secret, and
the owner can replace it with *New link* (`stats/teamcal.py`).

**Match-day ping (4.85).** *Premier › Brief before each match › Match-day ping*: on the match days, from the time
you set (12:00 by default) until the match, once a day to Discord: the time and map, who's playing (who can't, the
sub), the ones who haven't answered pinged (with their Discord ID set), the boards against opponents on the map
and when the brief comes. *Send the match-day ping now* posts the next one by hand.

**Availability views (4.91).** *Premier › Availability* has three views, and each person's choice is remembered
together with the filters:
- **Week** (the default): Monday to Sunday, every day; a day with nothing on is a thin column. ‹ › go back and
  forward a week.
- **Season**: the whole stage week by week (map, dates), the current week outlined, then the break with your own
  events. Each day shows what's on, how many are sure and your answer. Click a week to open it.
- **Calendar**: a 24-hour week where each block sits at its real time and length: a Premier match day 90 min, the
  practice queue 60, team practice as set, an event as entered (*Length*). Blocks at the same time sit side by side.
  Clicking a block opens who's playing and your Yes / Maybe / No; clicking an empty hour fills in the
  scrim/training form for it. On a phone it scrolls sideways.

The filters (*Matches*, *Premier practice*, *Scrims & training*, *Team practice*) apply to all three. Team practice
days (Team › Practice › Settings) are columns too, so everyone can say whether they're there.

**Role quiz, badges, player cards, team letter (4.99).** *Which role?* puts eight questions about how you play
together with your games and your team's open roles, with agents for the top role and *Ask the coach about it*.
*Badges* come from what you do (streaks, practice, drills, maps walked, lineups, goals). The team gets *Player cards*
and a weekly *Team letter*, also to Discord on Mondays.

**Discord app, buttons, commands (4.98).** With a Discord app of your own (Settings › *Discord app*, steps on the
page) and each team's server, channel and role (⚙ Settings › *Discord bot*), reminders and the match-day ping come with
**Yes / Maybe / No** buttons that save the answer of whoever pressed them, and `/next`, `/availability`, `/strat`,
`/prep` work in the server. Reminders to everyone ping the team's role. Since 5.7 players link their Discord account
to their player themselves: `/me`, or a "Which player are you?" menu the first time they press a button (only those
with the team's role, when one is set). *Strat book › Prepared against*: boards drafted
ahead of time against every scouted team, sent to Discord with one click.

**Rounds (5.64).** *Team › Rounds* (on the team page): retakes per site and by who was alive at the plant, where you
stood after your plants in won and lost rounds, how fast you trade, overtime, and the leads you threw (what changed
after the lead). 5.65 adds who gets caught looking away (and where) and what your utility led to (from replay files);
a scouted team's page shows how they play ahead, even and behind; saying "tag" in voice chat marks the moment in the
comms review.

**Points and season review (4.97).** *Premier › This week › Points this stage* draws the points over your reviewed
matches with Riot's rule (win 100, loss 25, two counted a week) towards the 600 for the playoffs, next to Riot's own
number (kept once a day). *Season review* has the stage's record, points, place, maps, the strats that worked, what kept
coming back in the review evenings and every match, and posts it to Discord. Since 5.59 the stage wrap-up goes out by
itself within a few days after the stage's end (with each player's stage: ACS, K/D, main agent), once per stage
(*Settings › Discord › Post the stage wrap-up*).

**Strat book tools (4.96).** Each strat has a kind (execute, default, fake, post-plant, setup, retake, stack, anti-eco)
and a job per agent (editor › *Kind and jobs*). From them: the **strat quiz** ("A Split, Sova: what's your job?", four
choices, with who knows the strats), **call cards** (every strat of a map with the call per step and the jobs, to print),
**retake boards** per site to fill in, and the **strat of the week** on the strat book and the practice plan. Since
5.59 everyone in the team votes for it on the strat book (one vote each, changeable); the most votes wins unless one is
set by hand.

**Practice streak and monthly report (4.95).** Every day you practised counts on its own (aim trainer, drills on the
maps, sound, callouts, or ticked under Training): *Today* and the home page show the days in a row. *Training › Monthly
report* puts a month next to the one before: days practised (with a calendar), the matches' numbers, the aim trainer's
scenarios and the drills that got better or worse.

**Map prep on the real map (4.94).** *Training › Aim on maps › Map prep* (also from Today and the match screen): about
10 minutes in the 3D map. First **walk the map**: a callout is named and you walk there with your keys (after 20 s it
shows on the minimap, after a minute you're put there; each rep starts where the last ended). Then hold its angles,
enter its site, a retake and a post-plant from your replays, and your lineups there. The old trainer map prep and the
*Map angles* scenario are gone.

**Match analysis (4.93).** Under the rounds of a review evening: a **round timeline** (one lane per player with first
contact, kills, death, plant and defuse), **first deaths** (who, how often, where, against which agent, rounds lost
after it), **trades** (traded within 3 s or not; for each untraded death the nearest teammate and the distance, red
over 15 m), **ultimates** (used in which rounds; probably ready but unused, from kills, deaths, plants and defuses since
the last one, orbs not counted, 9 points being enough for any agent), **clutches** (every 1vX with the outcome) and
**compared** (this evening against the last three, with what keeps coming back). A player who dies first a lot, or a
team that hardly trades, gets an item in the practice plan.

**Reminders, usual days and the bell (4.92).** *Premier › Availability › Reminders*: as many reminders as the team
wants. Each one is for some kinds of days (matches, Premier practice, team practice, scrims & training), goes out at a
time you pick ("2 days before", "1 hour before", "the day before at 18:00"), to those who haven't answered, to everyone
or to those who are playing, and to Discord and/or everyone's Nexus. Every message has the link to the availability
page (the right week). Three quick-start presets, *Send now*, *Pause*. Anyone in the team can add one; the owner or
whoever added it can change it. *My usual days* (same page): what you are on each weekday unless you mark the day
yourself, shown faded; reminders to "those who haven't answered" skip them. Since 5.6 a reminder to those who haven't
answered can *ask again* every 6, 12 or 24 hours (up to three times) until everyone has, and *Remind the ones who
haven't answered* goes through the Discord bot with Yes / Maybe / No buttons when the bot is set up.

The **bell** (*Notifications*, at the bottom of the menu and in the phone bar) keeps everything Nexus sent you:
reminders, match day, practice, warm-up, reports, with a count of the unread ones; new ones also pop up as a small
message on an open page. What is sent at all: *Account › Notifications*. The **Nexus app for Windows** can't use the
browser's push notifications (it's a WebView2 window, that's why it said they're blocked), so it asks the bell every
minute and shows new ones as **Windows notifications** (switch: *This PC › Notifications*).

**Scrims from VALORANT's log (4.90).** The Nexus app finds the match IDs in VALORANT's log file on your PC, custom
games too, and sends only those; the server loads the matches from HenrikDev. In Availability, the team's custom games
(two or more of you on one side) show under the scrim or training match of their day, or as *Custom games without
an event*, each with *Review it* (a review evening). The app reads VALORANT's files only, never the Riot Client or
the game (`desktop/nexus_desktop/gamelog.py`, `nexus/web/gamelog.py`).

**Did the prep work (4.84).** The boards drafted against a scouted team (4.79) are checked against the rounds you
tag with them in review evenings. In the evening of a match against that team they come first in the strat pick
(★), and the summary (and its Discord post) says which ones you ran, in which rounds, and how many you won, or
that one wasn't tagged. The strat book's cards and the team's scouting page show each board's record against them
(`stats/prepresult.py`).

**Lineups for your strats (4.83).** Each strat lists, step by step, every ability your side has on the board
with the lineup from the team's library that fits it (same agent and ability, the site it lands on, the side, the
callout in its name) and its clip. If the library has none, it names one your team throws in its replay files or
asks you to add one. On the match screen each strat shows your lineups first, with a link to practise or record
them in the 3D trainer, and posting a strat step to Discord adds its lineups as links (`stats/stratlineups.py`).

**Lineups (4.81).** *Aim on maps › Lineups*: record a lineup in the 3D map (pick the map, agent, ability and a
name, walk where you throw it from, aim, press your shoot key: where you stand and look is saved), then practise
them: each rep starts a few metres away, the spot is a ring on the ground, you walk onto it, aim and throw. What
counts is how many degrees your aim was off (more than 0.6 m off the spot: missed); after each throw the right aim
shows. The abilities your team's strat book draws that you have no lineup for yet are listed to record
(`stats/lineups.py`).

**Crosshair placement (4.77).** A drill on the sites: you're walked along the attackers' route (only your mouse to
think about), and every hiding place defenders used shows a head the moment it comes into view. What counts is where
your crosshair was right then, before you could react: degrees off the head (a rep is the median), whether you
were too low or too high on average, and how many you had within 2°. Lower is better; the charts and goals count
in degrees.

**His view (4.72).** Lose a duel in any drill and you see the last three seconds again from your killer's eyes (a
bit slowed down): you as an agent, where he was, how long he had you and why you lost it (you were moving, on the
spike, reloading, he saw you first, you never saw him). Your *next* key skips it; *Options & keys* switches it off.

**Their utility (4.56).** In hold, attack, entry, retake and post-plant the enemies use their utility: what their side
really threw around these fights in your replays, one round's worth a rep, at its real time (from the fight, or from
the plant). Smokes and walls block sight both ways, a flash blinds you if you look at it, mollies burn you (you have
150; the damage a second is close to each agent's), slows slow you, recon and traps reveal you (they pre-aim: quicker,
and they don't need to look your way). It can be switched off per drill (*Their utility* on the spot).

**Your abilities (4.58).** Pick *Your agent* on the spot: their C, Q and E (`nexus/stats/kits.py`) are on your keys
in the drill, quick-cast where you aim: smokes and walls block sight, flashes blind whoever faces them (you too),
mollies burn, concusses and tethers stop them fighting you, recon and traps reveal them, dashes, teleports and
anchors move you. No ultimates.

**What cost you rounds (4.59).** Aim on maps opens with your last match: each spot you died at as the drill on it
(retake, post-plant, hold, entry, take), the most deaths first; a match's report links there with that match. Each
spot shows your sessions on it as a small line, and the first ones against the last.
