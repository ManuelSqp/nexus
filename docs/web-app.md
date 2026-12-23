[← README](../README.md)

# The web app

## Start the web app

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
   for everyone under *Roster › Team playbook* (5.30).
4. Open the player → **Recent matches** → **Coach** on a match.
5. Choose what to coach, pick the recording (or *No VOD*, or upload one) →
   **Start coaching**. The job page shows progress; **Open report** when done.
6. **Notes** next to each match: write what went wrong/right per round. This is the
   biggest quality lever: notes for the match go to the coach, and your notes from
   other matches teach it the kind of feedback you want.

## Finding your way

One menu on the left (☰ on a phone), in two halves. **Team** works on the team picked at its top: *Match day*
(This week, Opponents), *Strategy* (Comps, Plans & strats), *Practice* (Plan, Review) and *Roster*. **Me** works on
the player picked at its top: *Matches*, *Stats* (Stats & maps, Agents & roles), *Training* (Daily, Aim, Game sense),
*Ask the coach* and *Player & playbook*. Opening a team or player page picks it for you. Each entry is a topic; its
pages are tabs at the top of the page, and only the group you're in is open. At the bottom: Notifications, *Help*
(what's new, the version, feedback) and, for admins, *Admin* (Server, Users, Settings). **Today** is the player's practice for the day in order: warm-up, map prep for this week's map, a skill to
train, the quiz, and this week's focus. Ctrl+K searches everything. *Home* opens on your profile: rank and its line, the last 20 ranked games as W/L, your score (power per round, the same parts as the report's power graph) with what adds and what costs, your top agents, and your match history with a report or *Coach it* on every game; below it your team's week and today's practice. The look (10 styles,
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

**Habits and practice:** *Training › Habits* tracks six habits that cost rounds game by game (gone, getting better,
still there, getting worse) and checks whether the coach's tips worked. *Team › Practice › Practice plan* makes the team's
week of practice from those habits, the week's map, its strats and lineups, with reminders on Discord and your phone.
*Team › Practice › Review evening* goes through one match round by round together: the host moves, everyone follows on his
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
pick the strat you ran and see its drawn abilities against what each agent used. A scrim in *Team › Practice › Scrims*
whose match is in your games (same day and map) links to it: *Review it round by round*.

**Sunday team report (4.80):** *Team › Practice › Team practice* has *Sunday team report on Discord* (Sundays at 20:00,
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
*Training › Aim* keeps aim routines (Aimlabs share links, KovaaK's codes, steps for the Range), picks the ones that fit
your matches and sets your warm-up, which shows on the match screen, in the practice plan and as a push before the match.
KovaaK's is switched off on the web pages since 4.26 (the code and stored scores stay; `WEB = True` in
`nexus/stats/kovaaks.py` brings it back as its own page, *Aim › KovaaK's*). With it on, the coach writes the playlists itself, download one (dated DD-MM-YYYY in its name), save it in
`FPSAimTrainer/Saved/SaveGames/Playlists` and it shows up under *Local Playlists*. Import your KovaaK's scores (the `.csv` files in `FPSAimTrainer/stats`, or the
folder as a zip) and it moves you to harder scenarios once you're steady at your best. More scenarios: import any
playlist file, add one by hand, or let them come in with your scores. *Playlists from the community* suggests public
KovaaK's playlists by share code (paste it under *Sandbox › Online Playlists › Enter Share Code*), and with web search
the coach finds more online.

**Aim trainer:** *Training › Aim trainer* is an aim trainer in the browser (and in the Nexus app) that plays like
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
*Training › Aim insights* shows what the trainer's rounds say about how you aim (last 30 days): flicks per direction
(left against right, up against down, small against big, flying past or stopping short), where missed shots land,
tracking per direction (on target, behind or ahead, catching up after a direction change), reaction to peeks from each
side and where the crosshair waited. What stands out comes with tips for your hand and grip (set on the page) and
scenarios to play, next to charts (skill profile, a flick wheel, a miss map) and a *Focus training* that also appears
on the trainer page. Only rounds played since 4.8 are measured this way.
*Aim insights › Does training help?* puts each trainer skill next to the match number it should move (one taps → headshots, flicks → first duels, …), week by week, and says how many weeks are still missing before it can tell. *Training › Mouse & monitor* measures the real DPI of your mouse (move it a known distance along a ruler), its polling
rate, your screen's refresh rate and worn buttons that double-click, and works out eDPI and cm per 360°. Its *swipe test* gives a sens to start from: the one where your comfortable
swipe turns you by 180°, with a button that starts the PSA test there. A browser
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

**Replay files:** *Matches › Replay files* uploads replay files (.vrf, from VALORANT › Saved › Demos) of any match, several at once, without a coaching run, and lists which of your recent matches still have none.

**3D maps:** *Training › 3D maps* rebuilds a map from the replay files on the server, not from the game's files: every
spot a player stood on is floor at that height (ramps, Heaven over Market, boxes people stand on), everything else is
a wall. Walk around it like in the game (WASD, Shift walk, Ctrl crouch, Space jump, F to fly), with a radar (R) and
callout names (C) you switch on and off. Colours are per area of the map, not the game's textures. Where no replay
has been yet, the minimap's layout fills in the floor at the height of the nearest known floor (4.45; *Floor* › *Measured ·
guessed* shows which is which), so every map is
complete from the start (flat without any replay); the more replays of a map, the more exact its heights get.

**Callouts:** *Training › Callouts* is a quiz on the minimap of every map (the callouts come from valorant-api.com,
like on the strat board). *Learn* shows them all, *Find it* names a callout and you click where it is, *Name it* lights
up a spot and you pick its name from four nearby ones. A round is 12 questions; the ones you get wrong come up more
often, and the page shows per map how many you know, your best scores and the callouts you miss most.

**Sound:** *Training › Sound* trains hearing where a sound comes from, with headphones. A sound (footsteps, a reload or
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

**Ask the coach:** *Ask the coach* is a chat with the coach about one player. It knows the player's stats,
habits, aim and KovaaK's scores and remembers the conversation (per user, player and chat). 4.57: it picks the games a
question is about from all the stored ones ("my last two Premier games", "my KAY/O games") and looks at those one by
one; under the answer, *Games: …* says which. 5.154.0: it looks up what the question needs while it answers (games,
rounds, deaths, one round, the web), links the rounds its answer rests on, and *Looked up* says what it read. It can only
read. Models without tool support answer the older way.
5.155.0: the answer appears while it's being written. 5.156.0: one chat per topic, in folders if you like (*⋯* on a chat).
5.158.0: it prepares strats as drafts (*Save*, *Change*, *Discard*); nothing is written down before you press *Save*. 5.159.0:
also team rules, open questions, polls, practice items, the focus for the next match and aim sessions.
5.157.0: it also looks up the team (comp, strats, rules, open questions, practice plan, notes), a teammate, buys and training.
5.160.0: on the web it gets 8 results, picks the ones to open (at most 5 per question, empty ones don't count), reads long
pages in parts or around a word, and opens links you paste. It only opens results, your links, links on pages it opened,
playvalorant.com and Liquipedia, and never an address in your own network. 5.160.2: patches have their own look-ups
(assist/patchtools.py): every change to an agent with dates, and one patch, both from Riot's wiki. Four searches at most.

**Nexus for Windows:** [desktop/](../desktop/README.md) is an app that shows Nexus in its own window and adds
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

## What's in a report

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

## Stats, agents and team comps

**Stats › Stats & maps.** *Import match history* loads your Competitive, Premier and Unrated games from HenrikDev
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

**Player overview** (*Roster*, 4.11) shows who plays what, calculated from the stored games: per player the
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

**Quiz** (*Training › Quiz*): decisions from moments of your own games (left alone at the end, a first death far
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

## How reliable the coaching is (4.15)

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

## Older matches

The player page shows 10 matches at a time; **Older →** pages back through the
full match history (each new match costs one HenrikDev request, then it's cached).
**Older history** goes further back using HenrikDev's stored archive (one request
per 20 matches, may have gaps). Very old matches may no longer have round data,
so coaching them can fail.

## Accounts and workspaces

- **The playbook everywhere** (5.33): *Ask the coach* (with the section of the map you ask about), the weekly letter,
  the team review and the game plans get the team's playbook too. Its optional `economy_rules`
  (`min_credits_to_force`, `save_after_lost_pistol`, `force_last_round_of_half`, see *Insert example*) are checked
  against the buys of every report: a round that breaks one is a finding, *against the playbook*.
- **Team playbook** (5.30, *Roster › Team playbook*): one coaching playbook for the whole team. The coach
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
