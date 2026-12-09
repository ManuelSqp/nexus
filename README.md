# Nexus

**Version 5.93.0** · what changed in each version: [CHANGELOG.md](CHANGELOG.md) · the running version is shown
next to the logo in the web app, in *Settings*, at the top of every report, and in `nexus --version`.

Local Valorant coach for **your team (IGL / macro)** and **you individually**,
with a web app so several players can use it.

```mermaid
flowchart TD
  A["HenrikDev v4 match data"] --> B["Analysis: trades, economy, first contact,<br/>plants, clutches, isolation, positions at every kill"]
  RF["Replay file .vrf (optional)"] --> K["vrfkit: every player's position,<br/>lined up by the kills"]
  V["Your VOD (optional)"] --> S["Kill-feed sync"] --> M["Minimap tracking:<br/>rotations, stacks, your path"]
  B --> F["Compact round facts"]
  K --> F
  M --> F
  F --> L{"Ollama or Claude<br/>(JSON schema output)"}
  W["Web search (optional)"] -.-> L
  L --> R["HTML report: round timeline, VOD jump buttons, replay"]
```

**Contents:** [Install](#1-install) · [Start the web app](#2-start-the-web-app) ·
[Recording settings](#3-recording-settings-needed-for-the-video-part) · [Command line](#4-command-line-still-works-same-engine) ·
[How it works](#5-how-it-works) · [Known limits](#6-known-limits) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md)

---

## 1. Install

```bash
git clone https://github.com/ManuelSqp/valcoach.git && cd valcoach
python3 -m venv .venv          # Python 3.11 or newer
source .venv/bin/activate
pip install -e ".[dev]"
pytest -q -n auto             # ~700 tests in tests/<area>/, about 7 minutes on two cores (see AGENTS.md)
ollama pull qwen3.8:27b       # default; alternatives below
```

**Update:** `git pull`, then `pip install -e .` and restart the app (`sudo systemctl restart nexus`,
or `docker compose up -d --build`). Your `data/` folder and `config.toml` aren't in git, so they stay as they are.

### What the server needs

- **The model is the heavy part.** The suggested models are 16–19 GB. The coaching is fast when the whole model
  fits in GPU memory (NVIDIA or Apple Silicon unified memory); if only part of it fits, Ollama runs the rest on the
  CPU and every report takes much longer. The *Server* page shows how much of the model is on the GPU. A smaller model
  or Claude (no GPU needed, see below) are the alternatives.
- **The video part** (sync, minimap, clips) runs on the CPU with OpenCV and ffmpeg; a faster CPU just means
  the VOD step finishes sooner.
- **Disk space:** VODs are several GB each. Uploaded VODs are stored in `data/`, so plan space for them or delete
  old ones.
- **ffmpeg** for clips (`sudo apt install ffmpeg` / `brew install ffmpeg`); without it, everything else still works.

### Which model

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

## 2. Start the web app

```bash
source .venv/bin/activate
nexus web                  # http://<ip>:10070
```

Options: `--port 10070`, `--host 127.0.0.1` (this PC only), `--data data`
(folder for the database, cache, uploads and reports).

On the first start you create the **admin account**. If you used an earlier
version, your existing players and reports move into that account
automatically.

Then in the browser:

1. **Settings** (admin): paste the HenrikDev API key (HenrikDev Discord → `#get-a-key`
   → *VALORANT (Basic Key)*), check that Ollama shows as reachable, choose the model.
2. **Users** (admin): add an account for each teammate, optionally with a
   recordings folder on the server. Or turn on *Allow sign-up* in Settings so
   they can create their own accounts.
3. **+ Player**: Riot name, tag, region (EU), default coaching mode and,
   optionally, a playbook (there's an *Insert example* button). Once you have a team, write the playbook once
   for everyone under *Roster & setup › Team playbook* (5.30).
4. Open the player → **Recent matches** → **Coach** on a match.
5. Choose what to coach, pick the recording (or *No VOD*, or upload one) →
   **Start coaching**. The job page shows progress; **Open report** when done.
6. **Notes** next to each match: write what went wrong/right per round. This is the
   biggest quality lever: notes for the match go to the coach, and your notes from
   other matches teach it the kind of feedback you want.

### Finding your way

One menu on the left (☰ on a phone). At the top you pick the **team** and the **player** it works on; opening a team
or player page picks it for you. Below, each entry is a topic; its pages are tabs at the top of the page:
*Match day* (This week, Opponents), *Strategy* (Comps, Plans & strats), *Performance* (Matches, Stats), *Practice*
(Today, Aim, Game sense, Ask the coach), *Team practice* (Practice, Review) and *Roster & setup* (Team, Player &
playbook). **Today** is the player's practice for the day in order: warm-up, map prep for this week's map, a skill to
train, the quiz, and this week's focus. Ctrl+K searches everything. *Home* shows what's up today. The look (10 styles,
light or dark, menu on the left or at the top, centred or full width) is under Account; the moon button switches
between dark, light and *like your system* (since 5.48: follows the system's light or dark mode).

**Deutsch / English:** every user picks the interface language under Account › Look & feel (the login page
follows the browser, or the switch above the form). Menus, pages, messages, notifications and, per team, the
Discord posts are translated; the coach's own texts stay in each player's coaching language. Translations live
in `nexus/i18n/de.json` (`#` = any number, `{name}` = any text); a missing line simply stays English.

**On your phone or a second screen:** Account › *Install as an app* puts Nexus on your home screen (no app
store) and turns on notifications (report ready, match day). *Match day › Match screen* shows the comp, plans,
strats, lineups and the opponent for the match you're playing, with an Attack / Defense switch, and since 5.60 a
**buy call**: anyone taps *Won* or *Lost* after each round (and *we planted*), everyone's screen follows, and with the
team's lowest credits typed in it says full buy, force or save, from the loss bonus (1900, 2400, 2900), the plant
(300), the half and overtime. A finished report
can be shared as a read-only link (on its page: *Make a share link*). Since 5.61 links pasted into Discord show a
preview: a public player card its main agent, K/D, ACS and record, shared strats their names and maps, a shared
report its title (other pages only say "Nexus": Discord can't log in).

**Habits and practice:** *Practice › Habits* tracks six habits that cost rounds game by game (gone, getting better,
still there, getting worse) and checks whether the coach's tips worked. *Practice › Practice plan* makes the team's
week of practice from those habits, the week's map, its strats and lineups, with reminders on Discord and your phone.
*Practice › Review evening* goes through one match round by round together: the host moves, everyone follows on his
own screen and marks his own rounds (my fault, good, talk about it); the summary goes into the practice plan.
On the minimap (4.18) anyone can leave a **note** at a moment: pause, press *✎ Note*, draw lines on the map and write
a line. Everyone sees it on the time bar and in the *Notes* list, the drawing shows around its time and the playback
stops there (*stop at notes*). *⇢ Strat board* puts the moment (everyone alive where they stand, the utility that's
up, the drawings) on a new board in the strat book. With a replay file the minimap has all ten players' real paths
and the placed utility. *⤓ Picture* saves the moment as a PNG and *📷 Discord* posts it (with the notes around that
time) to the team's review channel (4.20). The playback in your own coaching reports has the same buttons (4.20):
notes there are just for you, the strat board goes to your team's strat book and the picture to its clip channel;
older reports get them too.
**Scrim review (4.74):** the evening also checks the match against your plan: the comp you played against the draft
marked *our comp* for the map (who wasn't played, who instead), where each kill was (the killer's and the victim's
callout), each player's utility in the round (C, Q, E, X, when Riot's data has the casts), and *Strat this round*:
pick the strat you ran and see its drawn abilities against what each agent used. A scrim in *Practice › Scrims*
whose match is in your games (same day and map) links to it: *Review it round by round*.

**Sunday team report (4.80):** *Practice › Team practice* has *Sunday team report on Discord* (Sundays at 20:00,
to the weekly-focus channel, or *Post the team report* any time): the week in one post. The rounds tagged with
strats in review evenings and how they went, your best and your struggling strats so far, the rounds where the buy
didn't fit in the week's matches, everyone's drills, and the week ahead (4.82): every practice and match day of the
next 7 days with its time, the map played, who's confirmed, and the boards against opponents (`stats/teamreport.py`).
The practice page shows the same week as a strip from today.

**Economy review (4.76):** per round your team's money (loadout plus credits left, per player) against what it
bought, and the rounds where the buy didn't fit: half the team bought and half saved, an eco or force with money for
a full buy, a lost force that broke the next round, a lost full buy with no rebuy after it, and one player off the
team's buy (named). In the review evening (*Money* and *Buy* on the round, *Economy* in the summary) and on the
Premier match review (every round as a cell: P/E/F/B, won or lost, ! where the buy didn't fit).

**Strat win rates (4.75):** every round you tag with a strat in a review evening counts for it. The strat book's
cards show how often you ran each strat, the rounds won (a bar), and whether the utility went in as drawn, with the
rounds won both ways; each map names its best strat per side (5 rounds or more). A strat's page lists its rounds
(won/lost, opponent, round; a click opens the evening at that round), and the evening's strat pick shows each
strat's record.
*Practice › Aim* keeps aim routines (Aimlabs share links, KovaaK's codes, steps for the Range), picks the ones that fit
your matches and sets your warm-up, which shows on the match screen, in the practice plan and as a push before the match.
KovaaK's is switched off on the web pages since 4.26 (the code and stored scores stay; `WEB = True` in
`nexus/stats/kovaaks.py` brings it back as its own page, *Aim › KovaaK's*). With it on, the coach writes the playlists itself, download one (dated DD-MM-YYYY in its name), save it in
`FPSAimTrainer/Saved/SaveGames/Playlists` and it shows up under *Local Playlists*. Import your KovaaK's scores (the `.csv` files in `FPSAimTrainer/stats`, or the
folder as a zip) and it moves you to harder scenarios once you're steady at your best. More scenarios: import any
playlist file, add one by hand, or let them come in with your scores. *Playlists from the community* suggests public
KovaaK's playlists by share code (paste it under *Sandbox › Online Playlists › Enter Share Code*), and with web search
the coach finds more online.

**Aim trainer:** *Practice › Aim trainer* is an aim trainer in the browser (and in the Nexus app) that plays like
Valorant (4.55: with your own keys from Aim on maps, the *Keys* button in the trainer): your Valorant sensitivity (0.07° per mouse count × sens), Valorant's field of view and raw mouse input
(Chrome, Edge, the Nexus app; other browsers get a warning). With the Nexus app on your PC (4.71) your sens, crosshair and keys come
straight from VALORANT: the app reads them from VALORANT's files (4.90: files only, never the Riot Client) and sends
them when they change; *Keep in step with the game* (on by default) takes them over into the trainer and the drills,
and the trainer shows what's different (*Use the game's*). A **scenario library** of 100 scenarios (4.24) in eight
groups, each marked easy, medium or hard: *flicks* (head-line, close, mid, far, wide, vertical, tiny, spider, low,
high, behind you), *switching* (grid, six shot, head-line, close, tiny, double and triple tap, wide walls, bursts),
*moving targets* (bouncing, jinking, hopping, strafing, shrinking, a horde walking at you), *reflex* (targets that
vanish, pop-ups, side vision, friend or foe: don't shoot the blue ones), *precision* (micro taps, pinpoint, far
head-line, spiders at range, small grids and bursts), *duels* (peeks near, far and fast; *Hold the angle* with an
enemy model and headshots only, also close, long, jiggles, wide swings and runners), *tracking* (strafes slow to
fast and long to zig-zag, small targets, above and below you, jumping and crouching, lines, arcs, stars, circles,
a target that blinks away, targets circling around you, in the air and up
and down) and *switch tracking* (several moving targets that each go down after a
moment of fire, also fast, evasive, wide, small and floating). These follow the drill types the big aim trainers
are known for, in Nexus's own versions. The library filters by group and level, searches, and shows what you haven't tried yet. Plus a short daily
warm-up and a training picked from what your matches show (from the whole library). Your Valorant crosshair
(paste its code) is set inside the trainer. Scores are
kept per player, finishing a warm-up or training ticks it off on the Aim page, and the coach knows the scores.
The *Sens finder* plays a short mixed test at different sensitivities, blind and in random order (a wide spread around
yours, then close around the best) in 5, 15 or 30 minutes (the longer ones test close and far flicks and close, far
and reactive tracking separately, show which sens each likes, and correct for tiring), measures how you hit (overshooting, stopping short, time, tracking), fits a
curve and recommends a sens with a range that works about as well. Tests of the last 90 days are combined; a big
change is split into weekly steps.
*Practice › Aim insights* shows what the trainer's rounds say about how you aim (last 30 days): flicks per direction
(left against right, up against down, small against big, flying past or stopping short), where missed shots land,
tracking per direction (on target, behind or ahead, catching up after a direction change), reaction to peeks from each
side and where the crosshair waited. What stands out comes with tips for your hand and grip (set on the page) and
scenarios to play, next to charts (skill profile, a flick wheel, a miss map) and a *Focus training* that also appears
on the trainer page. Only rounds played since 4.8 are measured this way.
*Aim insights › Does training help?* puts each trainer skill next to the match number it should move (one taps → headshots, flicks → first duels, …), week by week, and says how many weeks are still missing before it can tell. *Practice › Mouse & monitor* measures the real DPI of your mouse (move it a known distance along a ruler), its polling
rate, your screen's refresh rate and worn buttons that double-click, and works out eDPI and cm per 360°. A browser
can't fully measure 2000–8000 Hz mice, and the page says so.

**Train one skill:** on the trainer page, pick a skill (tracking, snappy flicks, one taps, micro-adjusting, target
switching, reaction, peeks and angles) and 10, 20 or 30 minutes. Each skill has a ladder of scenarios from easy to
hard; a session starts at the first one you aren't steady at yet, plays two 40 s rounds each and adapts every round
(targets smaller and faster when it goes well, bigger and slower when it doesn't). A rating per skill (0–100, from
your last 12 runs of it, with a chart by day) compares you with yourself. *One taps* are new scenarios where only
the first shot counts: a miss and the target is gone.

**Sandbox:** at the bottom of the trainer page, make your own scenarios from the same building blocks as the library
(flicks, targets that vanish, several on a wall, spider, bursts, moving targets, pop-ups, one taps, strafe and path
tracking, around you, switch tracking, peeks, hold the angle). Pick a type, set its numbers with sliders and switches,
try it, save it for yourself or one of your teams. Tagged with a skill, it joins that skill's sessions. Share one as a
code (`NX1-…`): pasting it adds the same scenario. Only numbers are saved, never code, and the server checks every
value.

**Warm-up and map prep:** the daily warm-up (three 30 s rounds) starts with grid flicks and then plays the two easiest
scenarios of your weakest skill, once two skills have a rating. *Map prep* (trainer page, and a button on the match
screen with the week's map) is about 10 minutes for one map: one taps, every spot of the map from *Map angles*, a round
of your weakest skill, and at the end the callouts quiz of that map.

**Your aim week and the team's aim board:** the Aim page shows *This week in the aim trainer*: runs, minutes and days,
every skill rating with its change since last week, new bests, and the skill to train next (one that went down, else
the weakest) with a button for a 20-minute session. *Team › Practice › Aim board* puts everyone's skill ratings side
by side with this week's training, and runs a weekly challenge: one scenario (picked by the owner, a team sandbox one
too, or rotating by itself) with a leaderboard of everyone's best round. It goes to Discord with the weekly focus, or
by hand.

**Map angles:** above the trainer's library, pick a map and where you stand (holding a site and facing its main, or
coming out of main facing the site). Enemy models peek from the callouts in front of you, at their real direction and
distance on that map, and the callout's name shows when one appears. The positions come from valorant-api.com's
callouts, which have no walls or heights: each spot gets a piece of cover and everyone is at your height.

**Replay in 3D:** *Watch in 3D* on a match (or on *Replay files*) plays the match's replay inside the 3D map, round
by round, controlled like the game's own replays (4.49): **Player** view (through a player's eyes; `1`–`0` or a click
on his portrait picks him, a click on the view the next one, a right click the previous one) and **Free camera**
(`W` `A` `S` `D`, `E`/`Q` up and down, `Shift` faster, drag to look, the wheel flies forward), switched with `V`.
`Space` plays, `←` `→` jump 5 s, `,` `.` change the round, `[` `]` the speed (0.1× to 8×), `T` hides the controls,
`N` opens the **Combat Report**: the round's kills (with callouts and who saw whom first), *Your deaths* (with the
sightline between you and your killer), the **utility check** (per player casts per key C/Q/E/X, rounds with utility,
deaths without having used any, when the first ability comes) and *Team review*, comments at a moment of a round that
everyone who can open the match sees. The timeline shows the rounds (won, lost, the side swap) and the round's
kills, deaths, ultimates and the spike; a click on one jumps 3 s before it. *Watch together* (5.60) makes a link: whoever opens it follows you (round, time, play / pause, speed and your
camera); untick *Follow the host* to look around alone, and anyone takes over with *Host from here* when the host is
gone. *● Clip* records the view as a video
(WebM, from 8 s before the moment you're at to 4 s after) to save and share. *Share with the team* (5.62) keeps it with the match
(listed under the replay for everyone who can open it) and, if ticked, posts it to the team's #clips channel.

**3D maps from the game's files (4.48):** with VALORANT's own map and agent files on the server (see *3D maps from the
game's files* below) the 3D maps and the replay viewer use the real maps: every wall, floor, ramp and box at its real
size, in one colour (*Floor* › *Height* or *Map areas*: the game's callout zones), roofs cut away for the view from
above (*Roofs* shows them). Agents are their real models in the team's colour; walls hide them and their names
(*Outlines* shows them again). Where you can walk (4.53) is the game's navigation mesh plus the floors of the
geometry you can get onto (box tops, bridges, ledges), so boxes and bridges are solid; glass is see-through but
solid too, and a glass box (a crate, every side 40 cm to 4 m) is opaque like any box (4.70.2). Kills name the game's callout where they happened, and with line of sight from
the walls the replay page says who saw whom first, how many enemies had a line to the victim, and whether he ever had
his killer in view; *Your deaths* sums it up per match.

**Replay files:** *Performance › Matches › Replay files* uploads replay files (.vrf, from VALORANT › Saved › Demos) of any match, several at once, without a coaching run, and lists which of your recent matches still have none.

**3D maps:** *Practice › 3D maps* rebuilds a map from the replay files on the server, not from the game's files: every
spot a player stood on is floor at that height (ramps, Heaven over Market, boxes people stand on), everything else is
a wall. Walk around it like in the game (WASD, Shift walk, Ctrl crouch, Space jump, F to fly), with a radar (R) and
callout names (C) you switch on and off. Colours are per area of the map, not the game's textures. Where no replay
has been yet, the minimap's layout fills in the floor at the height of the nearest known floor (4.45; *Floor* › *Measured ·
guessed* shows which is which), so every map is
complete from the start (flat without any replay); the more replays of a map, the more exact its heights get.

**Callouts:** *Practice › Callouts* is a quiz on the minimap of every map (the callouts come from valorant-api.com,
like on the strat board). *Learn* shows them all, *Find it* names a callout and you click where it is, *Name it* lights
up a spot and you pick its name from four nearby ones. A round is 12 questions; the ones you get wrong come up more
often, and the page shows per map how many you know, your best scores and the callouts you miss most.

**Sound:** *Practice › Sound* trains hearing where a sound comes from, with headphones. A sound (footsteps, a reload or
a beep, made in the browser with its 3D HRTF panner, not taken from Valorant) plays once from somewhere around you and
you click the direction on a radar. *Distance* also asks near or far, *Height* above, same floor or below. The page
shows how far off you are on average, how often you mix up in front and behind, and in which direction you hear
worst.

**Scrims:** *Team › Practice › Scrims* is the team's scrim log. Per scrim: date, opponent, map, score, the side you
started on and the first half if you have them, what went well and what didn't (in words and as topics like retakes,
trades or pistols). Over all scrims: the record, rounds won per map and per opponent, the last ten results, rounds won
per side, and the topics that keep coming up as problems or keep working. Everyone in the team adds scrims; whoever
wrote one and the team owner can change or remove it.

**VOD review:** a match recording a coaching report was made with (uploaded, or cut from Medal by the Nexus app) can
be watched together: *Review the recording together* on the report's page, or *Team › Practice › Recordings* for all
of the team's. Pause, draw on the frame (pen, arrow, circle, five colours) and comment at that moment; the drawing
shows at its time in the video, the timeline marks the rounds (won or lost) and the comments, and new comments from
teammates come in while you watch. Everyone in a team with that player can watch and comment; whoever wrote a comment
and the report's owner can remove it.

**Ask the coach:** *Practice › Ask the coach* is a chat with the coach about one player. It knows the player's stats,
habits, aim and KovaaK's scores and remembers the conversation (per user and player). 4.57: it picks the games a
question is about from all the stored ones ("my last two Premier games", "my KAY/O games") and looks at those one by
one; under the answer, *Games: …* says which.

**Nexus for Windows:** [desktop/](desktop/README.md) is an app that shows Nexus in its own window and adds
*This PC* to the menu. It puts the coach's KovaaK's playlists into KovaaK's, sends new KovaaK's scores, and cuts
the matches out of Medal session recordings (by the start time in Medal's file name and Riot's match start) and
uploads them, so the recording is picked already on the match's coach page. You log in in the window like on the
website; the app then gets its own key for that PC (*Account › Nexus app for Windows* lists and removes them).
Install it with `nexus-setup.exe` from the releases; it has the same version as Nexus and updates itself.
Uploaded clips no report used are deleted after 14 days (`companion_keep_days`).
Since 5.56 the app can show your team 🎮 while VALORANT runs (from when VALORANT's log file was last written, nothing
else), open your warm-up when the game starts (off by default), and *Aim insights* shows your games before and after
each sens or crosshair change.

**Access tokens (5.48):** *Account › Access tokens* makes read-only keys for your own scripts (Home Assistant, a stream
overlay, …). A script sends `Authorization: Bearer nx_…` and gets JSON from `GET /api/v1/me` (your players and teams),
`/api/v1/teams/<id>/next-match` (map, time, who's in), `/api/v1/players/<id>/report` (the newest report) and
`/api/v1/players/<id>/aim` (your drills this week). A token can't change anything, is shown once, and stops working
when you change your password. Since 5.53 a token can be for one player or one team only, there are
`/api/v1/teams/<id>/online` (who's online, a review planned today), `/api/v1/teams/<id>/today` (today's match,
practice and events with who's in) and `/api/v1/daily` (today's range challenge and your teams' table), and a token
gets at most 60 requests a minute.

<details><summary>Home Assistant example (5.53)</summary>

In `configuration.yaml` (the token in `secrets.yaml` as `nexus_token: "Bearer nx_…"`; team 1 and player 3 are
examples, `/api/v1/me` lists yours):

```yaml
rest:
  - resource: https://nexus.example.com/api/v1/teams/1/next-match
    headers:
      Authorization: !secret nexus_token
    scan_interval: 900
    sensor:
      - name: Nexus next match
        value_template: "{{ value_json.next.day if value_json.next else 'none' }}"
        json_attributes_path: "$.next"
        json_attributes: [time, map, confirmed, maybe, out, no_answer]
  - resource: https://nexus.example.com/api/v1/players/3/report
    headers:
      Authorization: !secret nexus_token
    scan_interval: 1800
    sensor:
      - name: Nexus newest report
        value_template: "{{ value_json.report.map ~ ' ' ~ value_json.report.score if value_json.report else 'none' }}"
        json_attributes_path: "$.report"
        json_attributes: [url, finished]

automation:
  - alias: Match day light
    trigger:
      - platform: template
        value_template: "{{ states('sensor.nexus_next_match') == now().date() | string }}"
    action:
      - service: light.turn_on
        target: {entity_id: light.desk}
        data: {color_name: red}
```
</details> **Team history (5.48):** *Team › History* lists who changed the strat book, the
playbook, the roster and roles, or the team's settings, and when (roster changes by the nightly Premier sync too);
since 5.51 strat and playbook lines link to their earlier versions, and the team playbook keeps its last 30 versions
to look at or restore. A strat of this week's map that changes sends the team a push (*Strat changes*); the review
evening page shows *Who came* over the last 8 weeks; next to who's online you can plan *Review at 21:00?* (answers
yes or no, a reminder 10 minutes before); the weekly Discord report adds the week's changes, the daily challenge's
winners and role fits that moved.

### What's in a report

- **Rounds**: the list on the left has one button per round showing what happened at a glance
  (buy, first kill/death, plant, when you died, clutch, lead thrown, comeback, ★ = round with a lesson).
  Click a round to expand the coaching (key moment, team and personal feedback, VOD jumps); the panel
  on the right switches to that round's replay. It stays in view while you scroll. The **Video** tab
  shows the VOD; 🎬 buttons jump there.
- **Round replay**: plays the whole round on the minimap, with play/pause,
  0.5–4× speed and a timeline with a tick for every kill and the plant.
  - Every player is shown as their agent portrait in a ring of the team colour, greyed with ✕ once dead.
  - Trails show the last few seconds of movement, and view cones appear around each kill snapshot.
  - **Click a player** (on the map or in the list) to draw their whole route for the round with
    timestamps, e.g. to see how long a flank took.
  - The kill feed on the right jumps to each event. Zoom with the + / − buttons or Ctrl + mouse wheel (the plain wheel scrolls the page),
    drag to pan, and use ⛶ for fullscreen. Keys: space = play/pause, ← → = 1 s.
  - 🎬 jumps the VOD to the same moment (if the report has one).
  - **What's measured vs. estimated:** the API gives everyone's position only at kills, plants and
    defuses. Everyone starts in their spawn. In between, movement is estimated as the shortest
    walkable route at running speed: from spawn they move first and then wait; later they hold
    their last known spot and move just in time to reach the next one. Solid icons are known
    positions; faded icons with a dashed ring are estimates.
  - **With a VOD** your own path and your **teammates' paths** are measured from your minimap
    (they're on it all round, also while you spectate). Who is who is taken from the exact API
    positions at every kill and carried between kills; where two icons cross or merge and the
    identity is unclear, that stretch is estimated instead. Teammates measured like this show
    "tracked on video" in the player list, and the log says per round how much was covered.
  - **Enemies** are only on your minimap while someone sees them; those sightings are drawn as red
    rings (no name: the minimap doesn't tell which enemy it is).
  - The coach's **better spot** (dashed circle + arrow) shows up around its time.
- **Duels**: did you die while looking at your killer (lost aim duel), or was they
  at your side / behind you (positioning)? Damage you did to your killer, kills and
  deaths by range, headshot / leg-shot share per main weapon.
- View directions come from the API. Nexus checks them per match (killers must
  face their victims); if the data doesn't fit, duel analysis falls back to
  positions and damage and the log says so.

### Stats, agents and team comps

**Performance › Stats & maps.** *Import match history* loads your Competitive, Premier and Unrated games from HenrikDev
in the background: the last ~60 per queue with full round data (10 per request) and up to 300 older ones per
queue from the stored archive (summaries only, 20 per request). *Update* later only fetches what's new.

- **Maps and agents**: games, win rate, ACS, K/D per map and per agent, filterable by queue (All ranked,
  Competitive, Premier, Unrated, or Everything).
- **Agents & roles** (its own page): every agent you played with all numbers (sortable, per map on click), the
  agent class you pick most, the team role your habits fit (0–100 per role, from first fights, trades, fights far
  from the team, holding a site, assists, Operator), whether the two match, and three agents to try. *Details* on
  an agent: progress over time, utility per ability and you against everyone else on that agent in your matches;
  plus an agent × map grid.
- **Rounds & economy**: pistol / eco / force / full-buy win rates, uneven buys, bonus rounds, post-plants and retakes.
- **Teammates**: who you win with (games, win rate, your ACS with them, premade or random).
- **One map in detail**: your agents there, team win rate per side, where you take opening duels and how often
  you win them, where you die and how often that gets traded, and what's played at your level (all 10 players
  of your matches). Short findings are listed only when there's enough data behind them.
- **Coach tips**: *Write tips* has your model turn those numbers into an agent pool verdict (main / backup /
  drop) and tips per side, each with its evidence. Runs in the background, uses the same Ollama settings.
- **Pick helper** (solo queue): choose the map and what your teammates locked; it ranks your agents by your
  numbers on that map and what the team still needs (Controller first). If you don't play the missing role,
  it says so and names what's played at your level.

**From your Premier team.** On *Teams*, enter your Premier team as `Name#TAG` and its region. The app loads the
roster from HenrikDev, adds every player (players you already have are reused), makes the 5 who played the most
recent Premier matches the starters and the rest subs, and imports everyone's stats in the background.
*Sync Premier roster* on the team page picks up roster changes later and keeps the roles you set.
Every team also syncs by itself each night at 02:00 server time (Premier roster, then everyone's stats); change
the hour or turn it off under *Members, maps & Discord* → *Automatic sync*.

**Roles tab.** Every player gets a 0–100 fit for IGL, Entry, Second entry, Lurker, Anchor, Support, Operator and
Flex, from their games with round data (first into fights, trades, how far from the team they fight on attack,
which site they hold on defense and how long they survive there, Operator rounds, how many agent roles they play).
IGL can't be seen in data (no comms): its number is a guess from traits that make calling easier. Tick the roles a
player actually has: the **suggested lineup** keeps them and fills the rest with the best fits, a role that doesn't
show in someone's data gets a gentle "worth talking about", and each player gets an **agent to learn** (an agent
role that suits their team role and that the team is thin on, picked from what's played at your level).
**Day by day (5.49):** per day, what everyone played, which role their games looked like that day, their numbers
against their own usual and what they did clearly differently (plus the check-ins' comms and mood); over the days,
how each player does on the days he plays each role ("Lurker may fit better than Entry"), role switches between two
players that fit better, and each role's fit now against 30 days ago.
A grid of the last 12 weeks shows the role each player played like each week (5.66).

**Role swap week (5.66):** two players take each other's role for 7 days. Their week is put next to the 30 days
before (numbers, fit for the new role, the team's results) and Nexus says whether to keep the swap or go back.

**Practice together (5.67):** `/today` in Discord gives the team its 10 minutes for the day (warm-up, the week's map,
the strat of the week). The coach makes drill playlists (each player's worst deaths from his last 5 matches, a map's
walk or lineups) that show on the players' Today page. The practice plan shows everyone's practice streak, and the
comms drill lets you call a real round out loud and checks your calls against where the enemies were.

**The team together (5.68):** a welcome path for new players (a tour of where everything is first, then the
callouts and strats to learn), a goal pool where everyone writes goals privately and the team sees them together
without names, shared notes with replies on each opponent's page, team badges, and a part per team in the captain's
Monday email.

**Server and access (5.69):** `/vote` in Discord for map bans, the match screen and call cards offline on match
day, spectators (read only), a diff for each strat version, a wait estimate for HenrikDev, one-click update with
roll back (Settings › Update), colour-blind colours and bigger labels in the 3D views, and a two-way Google Calendar
sync (Settings › Google Calendar for the OAuth client, then per team).

**Match day (5.70):** "I'm here" and who calls this half, the pistol plan per side, their comp with an ult tracker,
a half-time recap at round 13, the worst habit in the check-in after the match (with a push), and a reminder at
start time for those who aren't there yet.

**More to look at and practise (5.71):** where you die this month against last, the spike on the team's attack
rounds, a scrim finder between the teams on your server, a counter-strafe drill, a lineup quiz from your own clips,
and an opt-in sleep log next to the time-of-day numbers.

**Teams on one server (5.72):** "check my lineup" requests, a substitute pool, the mood by week with a gentle note
when it falls, moving a team to another Nexus server with one file, and a demo team with sample data.

**Match day, part 2 (5.73):** round notes by voice or text, a timeout card, who warmed up, the last match in three
numbers against your average, and the veto check against teams you played before.

**Review, part 2 (5.74):** check-in habits measured in the habit tracker, clip of the week with a vote, and what a
scouted team did differently against you.

**Practice, part 2 (5.75):** today's aim targets from your form, strat rehearsal against the clock, a team callout
speed table, and a utility timing drill in the 3D strat.

**Team life (5.76):** the month in one grid, weekly rotating duties, win and loss runs and milestones in Discord,
and birthdays.

**For the admin (5.77):** search finds every newer page and the notes on opponents, the Monday email has the
server's week, and Settings › Usage shows which pages your team really opens.

**Whole-team match review.** *Review the whole team* on the coach page (on by default) adds a **Your team** section to
the report: every player of your team gets what went well, what to fix (with round links) and **how the team can
help them**, judged against their roles. The *Together* tab shows trades, deaths not traded, deaths alone and
deaths while outnumbered for everyone, and who traded whom. CLI: `nexus coach <match> --team`.

**Sharing a team.** Teammates get their own login (admin: *Users*, or turn on sign-up) with their in-game name.
Under *Members, maps & Discord → Teammates with access* you add them; they then see the team and their teammates'
stats (view only) and can write notes. Tabs on a team: **Comps**, **Game plans** (3 detailed plays per map with a
step per player), **Weekly focus** (one focus per player), **Player overview**, **Roles**, **Notes** (yours + tips
from your matches together) and, for the owner, **Members, maps & Discord**.

**Player overview** (*Roster & setup*, 4.11) shows who plays what, calculated from the stored games: per player the
role (assigned on *Roles*, else the suggestion, marked "?") with IGL / Operator, the most played agents with games and
win rate, the split over the agent roles, the playstyle and the best maps. Playstyle (4.12): up to three labels
such as *Aggressive*, *Patient*, *Clutch player*, *Trader*, *Lone wolf*, *Survivor*, *Fragger*, *Playmaker*,
*Brawler*, *Long-range duelist* or *Operator player*, each with the numbers it rests on (hover or tap it), plus four bars
(opening duels, kills, assists, survival compared with your lobbies) and the closest pro. **Thrives in / struggles
in** compares a player's results in opening duels, clutches, retakes, post-plants, close / mid / long-range duels,
attack and defense, fights away from and next to the team, and trades with typical ranked values; small samples are
pulled towards typical and need a minimum count before they show (`stats/archetypes.py`). Few trades are never
listed as a weakness: they mostly come with the role. On top, which agent roles each starter plays regularly,
roles nobody covers and mains that collide. Two views: **Top 5 agents** (a card per player) and **All agents** (every
agent and map as a table, players side by side, plus roles and playstyle in one table).

**Who plays well together** (4.17, at the bottom of *Player overview*): every pair of teammates from the matches at
least three of you played together, with games, win rate, how often they traded each other (one died, the other
killed that enemy within 5 s) and how often both died alone in the same round. On top the best and weakest pair,
the pair that trades each other most and the one that splits up most. Pairs with fewer than 12 games together are
faded (`stats/duos.py`). The coach sees the pairs too.

**Comp sheet** (*Strategy › Comp sheet*, 4.13) is the team's agent pool and ideal comps on one page. **Agent pool:**
your own pool first, as big tiles from best to worst (green to red), starting from the stats (most played, then
win rate), with every other agent under *Can play* and a *Won't play* row. Drag agents between them and within your
pool (or use the keyboard: ← →, Enter, Delete); it saves as you go (4.60). A role filter narrows *Can play* and
*Won't play*; *All maps* under an agent in your pool picks the maps you play it on, and comps that follow the pools
only give it to you there (4.64). Each player edits only his own pool
(linked by the in-game name); the team owner keeps the pools of players nobody is linked to (*Edit for them*). The
switch *The team's pools* shows everyone else's, read-only, as a column each. Agents played later are added at the
end; *Back to the stats* drops the changes. **Ideal composition:** per map the comp the web sources name most (the team
owner clicks *Search the web*, needs web search under *Settings*), or 5 agents set by hand: *Edit* opens a drag & drop
editor under the map (5 slots, every agent below with how many players have it in their pool, a role filter; drag or
click agents in, drag slots to swap or out to clear; it saves once all 5 are set, 4.63). Under every agent: who on
the team has it in his pool and how high (`stats/compsheet.py`). **Who should learn what** (4.22): the agents your
maps need (in a map's ideal comp, or picked by a third of the teams in your lobbies there) that nobody has in their
pool, and per player the one or two of them that fit best: how much he plays that role and how his ACS on it
compares with players of his rank on the same agents; someone who is the only player for another role is kept
there. *＋ Add to pool* puts the agent in his pool (`stats/agentpool.py`).

**Follow our agent pools** (4.14, a switch next to *Make comps with* on the comps page, on the comp sheet and in the
team settings; off by default): the comps then use these pools in every mode, also for drafts and the Discord
prep. Agents a player won't play are left out, agents he ranked high get a bonus (in *Most comfortable* his own
order replaces the games-played count), and agents he added by hand can be picked even without games. The reason
shows with every pick, e.g. "#1 in Sam's agent pool". The team owner switches it.

**Look & feel.** Every user picks a style (ten, from Classic to Retro arcade) and switches the animations on or
off under *Account › Look & feel*. **Ctrl+K** (or `/`) opens a quick search for players, team tabs, maps, drafts
and strat boards. The strat book has a **Lineups** library with clip links per map, agent and ability. With replay files it suggests
the lineups your team already uses (4.20): utility a player threw from about the same spot to about the same spot
three times or more, with a small map of the throw, ready to add with one click.

**You vs your rank** (*Stats & maps*, 4.18) compares your ACS, kills, deaths, assists and damage per round,
headshot share, KAST and opening duels with the other players of your rank in your own matches (within one division,
by the rank shown in each match), and with the players a rank higher where there are enough of them. Clear
differences are green / red; the coach gets the same comparison (`stats/peers.py`). A number that's behind has a
**＋ Goal** button (4.19): it sets a goal on the Habits page to reach your rank's value (or, where you're already
there, the value a rank higher) in the next 10 games, which then checks itself against your games.

**Quiz** (*Practice › Quiz*): decisions from moments of your own games (left alone at the end, a first death far
from the team, a lead that slipped), written as questions with 3-4 calls by the model. Since 4.22 the question
shows the round on the minimap up to that moment (nothing later: no later kills, no round length); after you answer
it plays on, and if a coaching report of that match commented on the round, the coach's words are shown with a link.

**Progress and Training** (player tabs). *Progress* shows your numbers week by week with trends, whether each
weekly focus moved its number, and clutches / retakes / post-plants. **When you play best** (4.17) groups your games by their place in a session
(games less than 75 minutes apart), by the losses right before, by time of day and by weekday, and says plainly
when a difference is clear, e.g. that the win rate drops from the 4th game on or after two losses in a row
(`stats/sessions.py`). The coach uses it too. *Training* has your aim fundamentals (headshots,
fights by range), what to work on, a 20-minute warm-up with a streak, teammates to learn from, and up to five agents
to learn with a learning path that ticks itself from your games.

**Premier.** On a team linked to Premier, *Match day › This week* has this week's map, *Match-day brief* (also posted
to Discord before your matches: set days, time and minutes before), reviews of your Premier matches (every night,
posted to #match-prep), and *Opponents*: every team in your division scouted in advance from its recent
Premier matches, with a page per team (how to play them, players, comps per map) and a map veto for playoffs.
The first division scout takes a few minutes (HenrikDev rate limit); after that it's quick and runs nightly. A team
that was scouted before and has a new player, or lost one of its regulars, shows it under *Roster changes* and the
team gets a push (5.61, *Opponent rosters*). When the map pool changes (a new act; read from the Premier stage), the team's maps follow,
the strat book shows what's on maps that left, and a new map gets a prep checklist (5.63). Before the playoffs,
everyone votes on bans and a pick on a scouted team's page; the owner or a manager sets it (5.63).
Since 4.78 each map on a team's page also has *How they play their rounds*, per buy (pistol, eco, force, full
buy): on attack which site they plant, how fast (plant and first fight), and how they're set up at the first fight
(stacked in one zone or spread out); on defense how they stand (players per zone) and how often they look for early
picks. What stands out goes into the "how to play them" lines and the match-day brief (`stats/roundplay.py`).
*Draft a plan in the strat book* (4.79, on each map there) turns it into two boards in your strat book: *their
setup* for your attack (their defenders where they stand at the first fight, the site with the fewest of them
marked, retake and early-pick notes) and *their hit* for your defense (their five where they go on full buys, their
main site marked, how fast). Each has a call and their scouting as notes; edit them like any strat, and the
match-day brief lists them under *Against your opponents* (`stats/stratprep.py`).

**Drafts.** On a team, *Drafts* → pick a map → *+ New draft* (your starters in the slots) or *Use* one of the
suggested comps. Drag agents from the list onto a player (the small box under it is a backup pick), drag between
slots to swap, drag out to remove; or click a slot and then an agent. Each slot shows that player's games and win
rate on the agent (on this map and overall) and their best agents here. *Check* shows the role mix and warnings
(same agent twice, no controller, a player who has never played their agent). Status *Idea / Trying / Our comp*,
notes for what you discussed, *Duplicate*, *Post to Discord*. Everyone in the team can edit; it saves by itself.

**Strat book.** On a team, *Strat book* → *New strat* (or *Draw it* on a game plan). Drag agents and their
abilities onto the minimap (or click an ability to drop it at that agent), add arrows, walls and text, split the
play into steps, and write the calls in the notes. Abilities are drawn at their in-game size and in the agent's
colour: smokes as clouds (Omen purple, Brimstone tan, Viper green, Astra violet, Clove pink, Harbor blue...),
mollies and zones as circles, and lines like Fault Line, Rolling Thunder, Armageddon or Toxic Screen start where
they're cast; drag the yellow handle to aim and stretch them (within the ability's real range). Sizes are in
`web/abilityshapes.py`; the ones marked approx are estimates and every size can be changed on the board. Everyone in the team can edit; it saves by itself. *PNG* downloads the current step, *Post to Discord* sends
it to #match-prep. Shortcuts: `V` select, `A` arrow, `P` path, `W` wall, `T` text, `Del`, `Ctrl+D` copy,
`Ctrl+Z` undo, `←`/`→` steps, `Ctrl`+wheel zoom. *3D* plays the steps on the 3D map: the agents run from one step
to the next at running speed (so you see how long an execute takes), smokes, mollies and walls stand where you drew
them; free camera or behind one agent. *Walk it* (5.61) lets you walk one agent's route yourself while the others run
theirs: the route is drawn on the floor, and at the end you see your time against the route at rifle speed and how
far off the route you were. Since 5.62 the best walks are kept: the page shows the team's best per agent.

**Discord.** Paste a webhook URL per channel (channel settings → Integrations → Webhooks → New Webhook):
#match-prep gets the top 3 comps per map and the game plans (*Post to Discord* on the Game plans tab),
#weekly-focus gets the weekly focus, automatically on the day and hour you choose (server time).

**Player → Pro & videos** compares your playstyle with pros and gives you videos to watch:

- **Your playstyle** in four numbers: how often you take the first duel, kills, assists and survival, each as a
  percentile among the players in your own matches (from the round data of all 10 players per match).
- **Pros with a similar style**: half style, a quarter role, a quarter shared agents, with what you have in common
  and the biggest difference. The pro list is a starting point written from public play styles as of mid-2026;
  admins edit it under *Settings → Pro players* (rosters change).
- **Pick a pro**: click a card (the closest is selected at first). The summary and *What to watch* follow it.
- **What to watch**: up to six YouTube searches built around the selected pro and your numbers: that pro on your
  agent and map, how they do what they're better at than you, their other agent, your weakest map, and your weak
  spots (e.g. the area where you lose opening duels). *Write what to watch for* has your model add, per search,
  what to look for, plus what to copy from that pro and habits to practice; *All 3 pros* writes it for each.
- **Inline videos (optional)**: add a YouTube Data API key under *Settings → Pro players & videos* (Google Cloud
  console → enable *YouTube Data API v3* → Credentials → API key). The page then shows the videos themselves
  (recent uploads, cached for a day; the free quota is about 100 searches a day). Without a key it shows search links.

**Teams** (*All teams* in the team picker at the top of the menu) is for Premier: add your teammates as players,
make a team, and under **Members & maps** choose 5 starters, any substitutes and the map pool. Then press
*Update everyone's stats*. **Strategy › Comps** shows all maps at a glance (one row per player, one column per
map); click a map for the details:

- a comp: one agent per starter, from their win rate and ACS with that agent on that map (pulled towards
  their overall numbers when there are few games), how much they play it, and how often it's played at your
  level. Every comp needs a Controller, an Initiator and a Sentinel. Dashed cards have little data behind them.
- **Other options** (4.61): the 3 next-best comps (each at least 2 agents different), as small cards. The agents
  that change from the best comp stand out ("was Omen"), with why each swap could make sense (the player's games
  and win rate on it, his agent pool, the map rules), how far it's behind the best (*close to the best*, *a bit
  weaker*, *a fallback*) and when you'd pick it (an agent of the best comp doesn't work out, more smokes or more
  entry power, who needs practice first). *Use this comp* saves it as a draft marked *our comp* for the map
  (the old one goes back to *trying*); the Discord prep and the availability use it (`stats/compalts.py`).
- **Style** (4.62): *Balanced*, *Aggressive*, *Defensive* or *Utility execute*. Agents that fit the style get up to 20
  points on top of the player's own numbers, and the style's role mix (a second duelist / sentinel / controller) a
  small bonus; a role mix from the map meta comes first. Every comp on the page follows it (`stats/compstyle.py`).
- **Against** (4.66): a team you scouted (Premier › Division). Every map gets the style that counters them there,
  from their games (how fast they hit, which site, their retakes, their entry player, their comp, their sides), with
  the reasons and their usual comp (`stats/counter.py`). The scouted team's page shows it per map.
- **If someone is missing**: which sub comes in on which agent, and who should switch.
- **Map meta** (optional, per team): `prefer` / `avoid` agents and a fixed role mix per map, e.g.
  `Lotus: {roles: 1D 1I 2C 1S}`. A role mix you set is followed whenever the players' pools allow it.
- **Comp suggestions** (on the comps page: *Make comps with* … *Make comps*, or team settings; four modes since 4.10). **Map rules + your stats** (default) adds what the numbers can't know:
  per map the role mixes that work there and the agents the map needs or rewards (a Viper wall on Breeze and
  Icebox, recon on Ascent, …), and for every comp a controller, at most two duelists, someone to flash corners and
  someone for information. Each rule that changed a comp is listed under it (*Map rules: no Viper: …*), and the
  picks say why (*needed on Breeze: …*). The rules only tip the balance: a player who is much better on another
  agent still gets it. **Your stats only** makes comps exactly as before 4.9. The rules are a YAML file
  (`nexus/stats/comp_rules.yaml`) that admins edit under *Settings › Map rules for team comps* when the meta moves;
  a team's own map meta still wins over them.
  **Most comfortable** puts every player on the agents he plays most: games on that map count most, then games
  overall; win rates and ACS don't count (the basic roles still do). **From the web** uses comps that web sources
  name for each map: on the comps page, *Search comps for <map>* (or *All maps*) searches with the search set up
  under *Settings › Web search*, reads the best pages, and the model lists the full 5-agent comps they name, with
  the sources (comps of 5 real, different agents only). Each one is handed to your players, every agent to the
  player who does best on it, and the comp that fits your players best comes first; an agent a player has never
  played is marked *new agent*. A map nobody has searched yet uses the map rules + your stats. The found comps stay
  until they are searched again.

The current patch meta isn't available from any API, so "played at your level" comes from your own matches,
and the meta box is where you put what you know. Suggestions are only as good as the sample: check the game
counts shown next to each pick.

### How reliable the coaching is (4.15)

Nexus doesn't count every number the same any more:

- **Recent games and the current patch count more.** A game counts half as much every 45 days, a game from an
  older patch 60 %, and a game against a stronger lobby a bit more (a weaker one a bit less). The comp maker and
  the coach use these weighted numbers; *Stats & maps › How much the numbers tell* shows them next to the plain
  ones. Games keep their real count ("7 games on Jett").
- **Buy state and lobby strength.** Rounds are split into full buys on both sides, rounds against a saving enemy
  (anti-eco) and your own eco / force rounds, each with round win rate and K/D. If a K/D mostly comes from anti-ecos,
  it says so. Games are also split into stronger / similar / weaker lobbies. The *Thrives in / Struggles in* lists
  include the buy states.
- **How sure.** Every playstyle label and every "thrives / struggles" line says *solid* or *early sign* (few
  rounds so far, marked *). The coach gets the same marks and is told to quote the number behind each point and to
  call an early sign an early sign.
- **Replay files** (when uploaded): *Habits › From your replay files* shows *untradeable deaths* (no teammate within
  15 m when you died or in the next 3 s), how often and how fast you get to the spike on retakes, and where you
  stand 20 s into the round per map and side, with the win rate of each spot. Worked out once per match (stored
  as `<match id>.metrics.json` next to the replay). Since 4.16 also **utility timing** from the ability casts
  in the replay: how often you used an ability before your first fight of a round, how often you died without
  using one, and when your first ability comes (median, attack and defense); the coaching run sees each round's
  casts too, and the round playback in the report shows them (4.16.2): a ⚡ pulse where a player used an ability,
  ticks under the time bar, an ability count per player, and your own casts in *Round events* (new coaching runs;
  run the coaching again for older reports). Since 4.16.3 also the **placed utility** itself: smokes as grey
  areas, slows and mollies as coloured areas, walls, traps, recon (with a pulsing ring), orbs and flashes as their
  ability icon, each where it was placed and for as long as it lasted, in the colour of the player's team. Replays stored before 4.16 are read again once for this (needs the kept `.vrf` and vrfkit on the
  server). *Dying with utility unused* on the habits list still comes from the match data (works without replays).
- **Goals** (*Habits › Goals*): one number, a target and the next 5–20 games. The weekly focus sets one for each
  player from its "number to watch", *Make it a goal* on a habit sets one, or you set one by hand. Nexus checks it
  after every game: *reached* as soon as the number over the games since meets the target, *missed* when the games
  are over. The coach sees open goals and the results of the last 60 days, so it builds on what worked and changes
  approach where a goal was missed.
- **Check-in** (*Match day › Check-in*): after a match the team played together (3+ players), each player answers
  in about 20 seconds: who made most of the calls, comms 1–5, mood 1–5, one optional line. The team owner can
  answer for players without an account. From 3 votes for the same player, the IGL suggestion uses the check-ins
  instead of a guess from the stats. Premier reviews, the weekly focus and *Ask the coach* get the answers.
  When Nexus posts a Premier review to Discord, the post starts with a link to that match's check-in (4.16; the
  link uses the address Nexus was last opened at, so open it once in a browser after an update).

The new numbers come from the match data Nexus already has: the next stats update (or the nightly sync) rebuilds
the rows from the cached matches, without extra API requests.

### Older matches

The player page shows 10 matches at a time; **Older →** pages back through the
full match history (each new match costs one HenrikDev request, then it's cached).
**Older history** goes further back using HenrikDev's stored archive (one request
per 20 matches, may have gaps). Very old matches may no longer have round data,
so coaching them can fail.

### Accounts and workspaces

- **The playbook everywhere** (5.33): *Ask the coach* (with the section of the map you ask about), the weekly letter,
  the team review and the game plans get the team's playbook too. Its optional `economy_rules`
  (`min_credits_to_force`, `save_after_lost_pistol`, `force_last_round_of_half`, see *Insert example*) are checked
  against the buys of every report: a round that breaks one is a finding, *against the playbook*.
- **Team playbook** (5.30, *Roster & setup › Team playbook*): one coaching playbook for the whole team. The coach
  judges every round of every player in the team against it, with the player's own playbook (*Player & playbook*)
  on top; an own playbook that's just a copy of the team's is sent once. Teammates with their own account who linked
  themselves to a player of the team get it for their own player with that Riot ID too. The owner and managers change
  it (or start from a player's own: *Use his as the team's*); everyone in the team reads it; *Clear his own* empties a
  player's old copy (for whoever owns that player). The job's log says which playbooks the coach got. Stored in
  `data/teams/<id>/playbook.yaml`.
- Every user has a **private workspace**: their players, playbooks, notes, reports
  and uploaded VODs. Other users, admins included, can't see or open them (they get 404).
- **Admins** additionally manage users (create, reset password, disable, delete
  with their whole workspace) and the server settings (API key, Ollama, video
  analysis). There must always be at least one active admin.
- Each user's **recordings folder** is set by an admin, because it's a path on
  the server. Users without one upload their VODs. To allow only some folders, set
  `Environment=NEXUS_VOD_ROOTS=/mnt/recordings` (`:`-separated) in the service.
- Drag the **⋮⋮** handle on a player card to set the order of your players (Home and the player picker in the menu).
  It's saved per account. On a phone drag the handle; with the keyboard, focus it and use the arrow keys.
- All coaching jobs share **one queue** (*Settings → Coaching jobs at the same
  time*, 1 is right for one Mac). Each user can have at most 3 reports queued or
  running (*Max reports per user at once*), and an uploaded VOD may be at most
  20 GB (*Max VOD upload size*); both are admin settings.
- Only round-based modes can be coached (Competitive, Premier, Unrated, Swiftplay,
  Custom). Deathmatch, Team Deathmatch and Gauntlet show as *not coachable*.
- Passwords have at least 8 characters. Changing a password logs out the other
  devices. 5 wrong logins lock that username from that address for 10 minutes.
- **Two-factor login** (5.6, *Account › Two-factor login*): an authenticator app's
  6-digit code after the password, plus ten one-time backup codes. A password reset
  link never gets past it. Ten wrong codes for one account lock its code step for
  15 minutes. Lost phone and backup codes: an admin turns it off on the user's page,
  or run `python -c "from nexus.web.store import Store; s=Store('data'); s.set_two_factor(s.user_by_name('user').id, '')"`.
- **Security log** (5.8, *Users › Security log*): logins, failures, lockouts and account
  changes with time and address, kept for half a year. *Admins need two-factor login*
  on the same page makes every admin set it up before doing anything else. (To switch
  that off from the shell: `python -c "from nexus.web.store import Store; Store('data').set('require_2fa_admins', '')"`.)
- **Login alerts** (5.9): a login from a network the account was never used from emails
  its owner (needs Settings › Email and an email under Account; untick it there to stop).
- **Your week by email** (5.59, *Account › Email me my week*): Mondays from 8:00, per player of yours the last 7 days
  against the 4 weeks before, the days you practised and your streak, and the start of the coach's letter; in your
  account's language. Needs Settings › Email.
- **Delete my account** (5.24, *Account › Delete my account*): anyone can delete their own account after typing
  their username, their password and (with two-factor login) a code. Their players, reports, uploads, the Nexus app's
  clips, aim and practice files, coach conversations, passkeys, devices and notifications go; the replay files stay
  (shared by everyone in the match), and so do their notes, strats and lineups in other people's teams (without a name)
  and the security log's lines. Teams they own that others use can be given to one of those people (players included).
  Not for the last admin, and not while one of their reports is being made. An admin deleting a user (Users) removes
  the same.
- Forms are only accepted from the app's own pages (checked via the browser's
  `Origin` header). Behind a reverse proxy, keep the original `Host` header or
  set `X-Forwarded-Host`.
- Forgotten admin password: run
  `python -c "from nexus.web.store import Store; s=Store('data'); s.set_password(s.user_by_name('user').id, 'new-password')"`
  in the project folder.

- **Who's online** (5.42): the menu shows *● 3 online* for everyone; a click lists who, with the teams you share.
  Online means Nexus is open and in front in the last 5 minutes. *Account › Show others when I'm online* (on by
  default) hides you from the list; you still see the others.
- **Online in the team** (5.46): every team page shows the team's people (and who they play as) with a green dot when
  they're online. With someone else online, *Review now?* sends them a notification and posts on the team's Discord
  (the weekly-focus webhook), at most every 5 minutes.
- **Storage by account and team** (5.38, *Overview › Disk*, admins): who uses the space, the biggest first. *Download
  my data* (Account) also has your aim routines, keys and sandbox and what you shared by code since 5.38.

- **Security headers** (5.39): every page only runs Nexus's own scripts, can't be framed by another site, loads no
  plugins and sends `nosniff`, a referrer policy and a permissions policy (no camera, microphone or location). If a
  reverse proxy or an add-on of yours needs something else, `Environment=NEXUS_CSP=off` turns the content policy off
  (the other headers stay). The dependency minimums are past the known fixed issues of requests, urllib3, Jinja2,
  Flask and Werkzeug: `pip install -e .` upgrades them.

Only open the app on your LAN or behind your reverse proxy (with HTTPS). It
holds your API key(s) and serves the uploaded VODs.

### Where do the recordings come from?

The VOD is recorded on the gaming PC, but the app runs wherever. Either:

- **Upload** in the browser on PC (coach page → *Upload a file*). It
  shows a progress bar; a 3–5 GB VOD takes about a minute over gigabit LAN. The file
  goes up in 16 MB pieces (no request may be bigger than 17 MB), so a proxy in front of
  the app must allow at least that. Or:
- **Share the recordings folder** (SMB) from the PC or a NAS, mount it on the Server,
  and set it as the user's recordings folder under *Users*. The coach page then lists the
  files and pre-selects the one saved right after the match.

Record as **MP4 with H.264**, because browsers can't play every MKV.

### Replay files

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
  sudo cp deploy/nexus-vrfkit-update.service deploy/nexus-vrfkit-update.timer /etc/systemd/system/
  sudo systemctl daemon-reload
  sudo systemctl enable --now nexus-vrfkit-update.timer
  sudo systemctl start nexus-vrfkit-update            # once now; then: journalctl -u nexus-vrfkit-update -n 20
  ```

  Back to the previous one: `.venv/bin/nexus vrfkit-update --rollback --data data`. Only check:
  `.venv/bin/nexus vrfkit-update --dry-run --data data`.
- **Replays of a brand-new patch** (4.43): when vrfkit can't read a replay's patch yet, the upload is kept on the
  server (*Replay files › Waiting for vrfkit*) instead of being refused, and read by itself within 5 minutes of
  vrfkit being updated. No need to keep the files on your PC until then.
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

### 3D maps from the game's files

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
   nexus build-game --data /home/sysadmin/valcoach-v2/data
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
morning with a notification (`coach/letter.py`).

**Match warm-up (4.68)**: the same, all on your team's Premier week map; against the scouted opponent picked on
the comps page it drills the site they attack most and the site whose retakes they lose (`drills.match_warmup`).
The strat book shows, against that opponent, which of your strats fit the counter style per map and what's
missing (`stats/stratstyle.py`).

**Daily warm-up (4.67)**: up to 6 drills in a row, about 10 minutes (what slipped this week, what your newest
match points to, a tracking drill, what you got better at; `drills.warmup`). Team › Practice can post the team's
drill week to Discord every Sunday at 20:00 (`drills.team_week`).

**Your week (4.65)** at the top of Practice › Aim on maps: your drill sessions for the last 8 weeks (Monday to
Sunday), this week against last week per kind of drill (the median of your reps: seconds faster, or percentage
points for tracking and clearing), and the drills that got better or slipped this week against the weeks before,
each a link to play it again (`drills.weekly`). In the general drills your team's utility from the same round plays
too (4.65): their flashes and stuns hit the enemies, their recon shows them, their smokes block both sides.

**Aim on maps (4.51).** With the maps built from the game's files, Practice › Aim on maps turns your deaths into aim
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
(*Practice › Aim*: *Share* on one of yours in the library; a friend types the code under *A routine from a friend* and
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

**Team calendar (4.86).** *Practice › In your calendar*: a private calendar link (iCalendar, the open standard)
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
days (Practice › Settings) are columns too, so everyone can say whether they're there.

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
maps, sound, callouts, or ticked under Training): *Today* and the home page show the days in a row. *Practice › Monthly
report* puts a month next to the one before: days practised (with a calendar), the matches' numbers, the aim trainer's
scenarios and the drills that got better or worse.

**Map prep on the real map (4.94).** *Practice › Aim on maps › Map prep* (also from Today and the match screen): about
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

### Comms review (5.15, optional)

Team › *Comms review* transcribes a voice-chat recording of a match on your server and lines it up with the rounds
(quiet rounds, calls before the first kill). It needs `pip install -e ".[comms]"` (faster-whisper) and, every time,
everyone's consent to the recording. The audio is deleted after transcribing unless you keep it.
Since 5.28 the match list has everyone's matches in the team, and a recording with a time in its file name (Medal,
OBS) or a known length finds the matches in it and says where the picked one starts: full-session recordings work.
**A track per speaker (5.59):** a zip with one audio file per person (Craig's multi-track download, named after each
person) is transcribed track by track, so every line says who said it: talk share, words per round, first calls (the
first line of a round before its first kill) and who goes quiet when it's tight (close score, 9 or more for someone).

**Callouts and 3D (5.52):** the comms page lists per map the map's callout names you say, names from other maps and
callouts nobody said; every transcript line and search hit links to that moment in the 3D replay.

**Search (5.45):** *Search the comms* on the comms page finds every line in all the team's transcripts with all your
words ("in quotes" keeps words together; case and accents don't matter), each with its map, round, time in the round
and a link to it.

**Since 5.37:** pick the recording and a match in it, and *Round 1 starts at* is filled with a first guess. After
transcribing, the review checks it against the talk: people speak right after kills, so if the lines fit the match's
kills clearly better somewhere else, the review says so (*The talk lines up better with round 1 at 2:09*) and *Use it*
lines it up again; *Round 1 starts somewhere else* does the same with a time you type. With two or more reviews, *Your
comms over time* shows words per round, quiet rounds and calls before the first kill per review, and the last 3
against the ones before (for the whole team: the transcript doesn't tell who speaks). Whoever uploaded it gets a
notification when it's done; so does whoever started a model comparison (*Coach › Quality*).

### Findings and the quality check (5.11)

Every report starts with **what the data shows**: moments code found in the match data that likely cost rounds
(first deaths, untraded and lone deaths, leads thrown, plants and retakes lost, full buys lost to an eco), numbered
F1, F2… *Practice › Habits* (5.43) lists what keeps coming up in your findings (same kind, same place, same map),
whether it's happening more or less often lately and a drill for it; the Sunday team report says how the week's
matches kept the team playbook's economy rules, against the week before. With a replay file the report also has a *Utility* part (5.44): each player's abilities per round, the rounds with
none, the share before the first fight and the deaths with none used, plus a round-by-round grid; and there are utility
findings too (5.32): someone died in a lost round without having used
any ability, or we took the first fight on attack before anyone used one. A finding that also happened (same kind, same
place) in at least 2 of your last 10 matches on the map says so: *[also in 3 of your last 8 matches on Ascent]*, so
the coach sees a habit, not a one-off. With **Settings › Model › How the coach works › Findings first**, one model call turns them into 2–5 issues,
and each issue must cite the findings it rests on; anything that doesn't is dropped.

To know whether a change helps, label your own matches: on a report's job page, *Label this match*, one line per thing
that really cost rounds (`7, 12: untraded: our entry died alone on B`). **Coach › Quality** then shows how many of
them the coach finds and how much it made up. From the server: `nexus eval --data data` (`--no-llm` for the findings
alone, `--model NAME` to compare models). 15–20 labelled matches with replay files give a number you can trust.

**Your ratings (5.27).** The 👍 / 👎 next to each line of a report count too: a 👎 asks why (it didn't happen, wrong
round or player, not useful, too vague, bad advice; the coach is told), and *Coach › Quality* shows how many of the
lines you rated helped, week by week, and where the coach is weak for you: by kind of line, reason, model and map.

**Compare models (5.31).** *Coach › Quality › Compare models* (admins): tick up to three models (the ones installed in
Ollama and, with the key, Claude's) and *Compare*. In the background, each one coaches every labelled match the same
way (one model after the other, a few minutes each; reports being made meanwhile are slower). The table keeps each
model's latest result, best first: how many labelled issues it found, how much it made up, seconds per match and your
👍 share for its reports, the best of each column in green, and *Match by match* shows where they differ. *Make
default* switches the coaching to a compared local model; *Stop* ends a comparison after the match it's on. From the
shell: `nexus eval --data data --model qwen3.8:27b,gemma4:26b`. Two switches (5.34) run each model more ways:
*with reasoning off and on* and *with and without the playbook* (at most 6 runs at once); *Make default* on a
reasoning variant sets *Settings › Reasoning* too. The check scores the *Findings first* coaching (its issues cite
findings); the round-by-round coaching can't be scored this way. A new model (a new Qwen or Gemma, say) has to be
pulled in Ollama first (`ollama pull NAME`), then it shows in the list.

### Run it permanently

**Option A: systemd** (simplest, uses your existing `.venv`)

```bash
sudo cp deploy/nexus.service /etc/systemd/system/
sudo nano /etc/systemd/system/nexus.service    # check User= and paths
sudo systemctl daemon-reload
sudo systemctl enable --now nexus
journalctl -u nexus -f                         # logs
```

After an update: `git pull`, `pip install -e .` in the venv, then `sudo systemctl restart nexus`.

**Updating by itself** (optional): `deploy/nexus-self-update.service` and `.timer` check once a night for a new
release (a `vX.Y.Z` tag, never plain main commits). A newer one is installed like by hand, with a backup first, a
start check after `pip install -e .`, and a restart only if that worked; if anything fails it goes back to the
version before. It waits while a coaching job runs and doesn't touch a repo with local changes. Install as described
at the top of the service file; the result shows on *Admin › Server*. Check by hand: `nexus self-update --dry-run`.

**Coaching jobs in their own process (optional, 5.10).** Normally the web app also runs the coaching jobs and the
scheduled work, so restarting it stops a coaching run in the middle. With a second service, `nexus worker` runs them
instead and a restart of the site doesn't touch them:

```bash
sudo cp deploy/nexus-worker.service /etc/systemd/system/
sudo nano /etc/systemd/system/nexus-worker.service    # User= and paths, like nexus.service
sudo systemctl edit nexus                             # add: [Service] and Environment=NEXUS_WORKER=external
sudo systemctl daemon-reload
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
sudo cp deploy/nexus.service /etc/systemd/system/  # take over User=, paths and ReadWritePaths= from valcoach.service
sudo systemctl daemon-reload && sudo systemctl enable --now nexus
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

## 3. Recording settings (needed for the video part)

| Setting | Value |
|---|---|
| Recorder | OBS / Outplayed / Medal, **MP4 + H.264**, ≥1080p, ≥30 fps, full match in one file |
| Ultrawide monitor | fine: the black bars left/right of the 16:9 game are detected and left out |
| Minimap → Rotate | **Fixed** (orientation *Always the same* or *Based on side*, both work) |
| Minimap → Keep player centered | **Off** |
| Minimap size / zoom | anything, but **keep it the same** across recordings |
| Colour-blind mode / enemy highlight | default (otherwise adjust `COLOR_RANGES` in `nexus/video/minimap.py`) |
| HUD | default kill-feed position (top right) |

The first time, check the minimap/kill-feed areas with the CLI (below). If
sync fails for a match, *Advanced options* on the coach page take a manual
anchor (the VOD time of one kill).

## 4. Command line (still works, same engine)

`config.toml` (copy from `config.example.toml`) is only used by the CLI, and
on the first start of the web app to pre-fill Settings and create your profile.

```bash
nexus history                                   # last 10 matches
nexus coach latest --vod match.mp4              # full run, writes output/*.html
nexus coach <match_id> --no-llm                 # facts only
nexus calibrate-minimap <match_id> match.mp4    # debug images in output/calibration/
nexus notes-template <match_id>
```

`calibrate-minimap` draws the minimap area (orange), the kill-feed area
(magenta), the detected icons (circles) and the API positions (crosses). The
crosses must sit on the icons; if the boxes are off, change the areas in
Settings (web) or `[video]` (CLI).

## 5. How it works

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

## 6. Known limits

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
