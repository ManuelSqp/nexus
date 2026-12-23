# Changelog

The running version is shown under *Help* in the web app, in *Settings*, at the top of
every report, and with `nexus --version` (`valcoach --version` up to 4.4). Update: `git pull`, `pip install -e .`,
`sudo systemctl restart nexus` (or `docker compose up -d --build`). `data/` and `config.toml` aren't touched.

## Unreleased

Collected here until the week's release.

## 5.164.0

- **Swipe test: a sens to start from** (Practice › Mouse & monitor). Swipe a few times as if you turn around in a match, and Nexus works out the sens where that swipe is a half turn, with cm per 360° and eDPI. One button starts the PSA test from it, another puts it into your Valorant numbers. It's meant for a new mouse, a new mousepad or anyone without a sens yet: if you already hit well with yours, the sens finder is the better guide.

## 5.163.1

- **Aim insights: two sens changes close together are no longer mixed.** *Your sens and crosshair changes* compared your 15 games before and after each change even when you changed your sens again in between, so games on different sens values landed in one number. Each side now stops at the next sens change. A sens you only tried out without playing a game no longer gets its own row.

## 5.163.0

- **Rounds, Clutches & post-plants and Rank & progress look like Today too**: the same big numbers, rows with agent pictures and a coloured edge, and *What stands out* with a sign for good and bad. Rounds shows what stands out right under the numbers, Rank & progress shows your weekly numbers right under your rank, and Clutches has arrows for your last 20 of each.
- **"Hurm" is called Team Deathmatch now**, everywhere a mode is shown: Today, Matches & reports, replay files, reports and the coach. The other modes with an internal name too (Escalation, Replication, Spike Rush).

## 5.162.0

- **A second sens finder, by feel: the PSA method** (Aim trainer › Sens finder). Seven times you play one sens below and one above and pick the one that feels better, each step closer together.
  - **In the trainer** (about 7 minutes) you don't see which one you're playing. Nexus counts in the background whether you also aimed better with the one you picked.
  - **In VALORANT itself** (about 20 minutes): Nexus gives you the two values, you type them into the game, play in the Range and pick. It works on your phone next to the PC, and you can stop and go on later that day. Values you only try out don't count as a sens change in *Aim insights*.
  - The result stands next to what the sens finder measured and says whether both agree. It never changes the measured one.

## 5.161.0

- **The other pages look like Today.** Every player and team page starts with your player card or the team's letter next to the title now.
- **Stats & maps and Deaths** use the same boxes as Today: big numbers with an arrow for your last games against the ones before (green is good, red isn't), and rows with map and agent pictures and a coloured edge. Deaths shows the eight costliest first, the rest is behind *Show more*.

## 5.160.2

- **The coach always finishes its answer.** When its look-ups were used up, it could end with "I'll open the patch notes…" and nothing after it. It's told now that it has to answer, and an announcement is never shown as the answer.
- **Patches in one step:** "When was Astra last changed?" and "What's in the newest patch?" no longer need a dozen searches. The coach gets every change to an agent from Riot's wiki, with the date of each patch, and can open any patch.
- At most four web searches per question, so there's room left to read the pages.

## 5.160.1

- **Security: the limit on wrong passwords works now.** Guesses sent at the same moment were all checked and the lockout never came. They count before the check now: 5 per address and name, 40 per address and 30 per name in 10 minutes. Two-factor codes, deleting an account and typing your own password again work the same way. The visitor's own address counts, not the reverse proxy's, so a stranger's wrong guesses don't lock you out right away.
- **Security: links in emails** (password reset, "someone logged in") always go to the address an admin opens Nexus at. Someone could ask for a reset email in your name whose link led to his own site. Only an admin's visit sets that address now. One account gets at most 3 reset emails an hour.
- **Security:** the login cookie is only sent over https when you logged in over https, other accounts on the server can't read the data folder, and browser notifications are only sent to addresses on the internet.
- **Links Nexus makes start with https behind a reverse proxy.** The web server dropped what the proxy said about it.

## 5.160.0

- **The coach reads web pages properly.** *Ask the coach* used to get the start of the top two search results. Now it sees 8 results, picks the ones that fit and opens up to 5 per question. It can go on reading a long page, look for a word on it and follow its links. Empty or broken pages don't count.
- **Give the coach a link**: paste one into your question and it reads that page.
- **"When was Astra last changed?"**: the coach knows where Riot's wiki lists every change by patch, and says whether it was a balance change or a bug fix. Riot's pages and Liquipedia come first in every search.
- Up to twelve look-ups per question instead of six, so there's room for pages next to your games and rounds. Pages in your own network stay blocked, and a page's text can't make the coach open an address of its own.

## 5.159.1

- **Aim trainer: no more risky drawing mode.** The trainer used a low-latency mode that sends its picture to the screen past Windows' own compositor. On some AMD drivers that can end in a freeze and a black screen while the sound goes on, so it's gone. It saved about one frame, 2 ms at 500 Hz. The trainer also draws less while a menu is open, and if the graphics driver restarts anyway, it leaves fullscreen, tells you what happened and lets you start the round again.

## 5.159.0

- **More things the coach prepares for you** (*Ask the coach*), each as a draft with *Save*, *Change* and *Discard*: a team rule, an open question about a map or strat, a poll, an item on a day of this week's practice plan, your focus for the next match, and an aim session you can start right from the chat. Saving does exactly what the page itself would do: a rule from a member is a suggestion, one from the owner or a manager counts at once, and a poll tells your teammates. The coach can't delete anything, can't change settings, and posts nothing to Discord.

## 5.158.0

- **The coach makes strats** (*Ask the coach*): ask for one, for example "Make us a B execute on Ascent", and it looks at your comp, your strats and your rules, then draws it on the map: the steps with their calls, where everyone stands, the utility and a job for each of you. You get it as a draft in the chat with *Save*, *Change* and *Discard*. Only *Save* puts it into the strat book. It can also change a strat you have: you see now and new next to each other, the version before stays under *History*, and if someone edited the strat in the meantime, nothing is overwritten. Everyone stands at the middle of a callout, so you'll want to move a few icons afterwards. Spectators don't get drafts.

## 5.157.0

- **The coach knows your team** (*Ask the coach*): it can now also look up your comp for a map, your strat book (which strats there are, their steps, jobs and how they went), team rules, open questions, the practice plan and team notes, how you and a teammate play together, your buys against what usually wins at your rank, and what you train. So "What should we run on Lotus?" gets an answer that fits your comp and the strats you already have. It uses the team you've picked in the menu, and only if you and the player are both on it.

## 5.156.0

- **Several chats with the coach**: every topic gets its own chat, listed next to the conversation and named after your first question. The coach only knows what was said in the same chat, so your question about sens no longer mixes with the one about Ascent. *⋯* on a chat renames it, puts it into a folder (type a name, for example "Aim" or "Maps") or deletes it. You can search them, and your conversation so far is still there as a chat of its own. On a phone the list is behind *Chats*.

## 5.155.0

- **The coach's answer appears while it's being written** (*Ask the coach*), word by word like in other chats, instead of all at once at the end. With the local model you now read the first sentence after a few seconds. Works with your local model and with Claude. Scroll up and the page stays where you are. If your device is set to reduce motion, whole pieces appear without the typing effect.

## 5.154.0

- **The coach looks things up before it answers** (*Ask the coach*): instead of the same summary for every question, it now reads what your question is about, step by step: your games by map, agent or mode, your rounds, your deaths, and single rounds with the positions from the replay when there is one. It can also search the web more than once. You see what it's reading while you wait, the answer links to the rounds it rests on, and under it stands what it looked up. It can only read, sees only what you're allowed to see, and stops after six look-ups. Works with your local model and with Claude; a model that can't use tools answers like before. Admins can switch it off under *Settings › Coach model*.

## 5.153.1

- **Pinning a page keeps you on that page**: the pin was saved, but the browser then showed "Method Not Allowed". The address of a button, opened as a page, now shows a normal Nexus page with a way back. And if you press a button after your login ran out, you come back to Nexus after logging in instead of that same error.

## 5.153.0

- **Pin your favourite pages**: a *Pin* button at the top right of every page in the menu puts it at the very top of the menu, up to eight of them. They open for the team and the player you've picked. Saved with your account, so it's the same on your phone.

## 5.152.0

- **Download your numbers as CSV** (*Stats & maps › CSV*): your matches (29 columns), your rank and RR, or your aim trainer runs. For the last 30 or 90 days, a year, your full history, or from any day to any other. One queue or all, just you or everyone in the team in one file. With semicolons if your Excel is German.

## 5.151.0

- **Practice from your last losses** (*Team › Practice › Practice plan*): Nexus goes through your last five lost matches with three or more of you (ranked counts like a scrim) and says what the rounds were lost on: leads thrown, post-plants, retakes, full buys lost against cheap ones, first fights nobody traded, deaths on your own. With the rounds behind each to look at. The two most common ones go into every new week's plan with a drill for them, or into this week's with one click.

## 5.150.0

- **Team rules** (*Team › Roster › Team rules*): the team's rulebook, one line per rule. Anyone suggests one, the owner takes it in, and everybody ticks "I agree". When a rule changes, everyone agrees again. Home says when there are rules you haven't agreed to. There are examples to start with.
- **The coach checks your rules**: rules about the round or money can be marked for the coach. It then says in reports when a round clearly breaks one, next to the team playbook. (Comms aren't in the match data, so it can't check those.)

## 5.149.0

- **Open questions about your strats** (*Team › Plans & strats › Open questions*), so they're answered before match day:
  - what your strat book doesn't say yet, found by Nexus per map: a strat without a call, agents without a job, a board that stops at the plant, an agent your comp doesn't play, no default or retake;
  - what you ask each other ("who smokes mid when Omen is dead?"), with the answer next to it. Home shows how many are open for this week's map, and the match-day brief lists them.
- **Short polls** (*Team › Roster › Polls*): a question, two to six answers, open for a few days. Everyone gets a notification and votes with one click on Home. It closes when everyone has voted. Secret if you like, and in Discord too.

## 5.148.0

- **A page for every teammate** (click a name on *Team › Roster › Player overview*):
  - what he's good at and what he struggles with, his agents and best maps;
  - **how to play with him**: "He goes in first in 38% of the attack rounds: be right behind him", each line with what it's based on. And in his own words: every player can write what he needs from the others;
  - what he should practise next: his focus for the next match, his worst habit, and what you two should train together;
  - **you two**: matches won together, how often you traded each other when you were close enough, the agent pairs and maps that worked, and the rounds where the trade didn't come. You can look at any other pair too.

## 5.147.0

- **Listen to a report**: a button at the top of every report (old ones too) reads it to you in about two minutes: how it ended, what cost you the most and what to do instead, what went well, what to practise, and your focus for the next match. With pause and speed. A voice on your own device reads it, in the language of the report, so nothing is sent anywhere.

## 5.146.0

- **The coach asks before it gives its opinion**: on the page of any round of yours there's now a question about what happened ("It was 4 against 2 for you when you died at B Main. What were you going for?"). You say what your plan was, then the coach answers: what was right about it, what the round's facts show, and one thing for next time. What you heard or what was called isn't in the match data, so it takes your word for it.
  - After a match, Home asks you about one round: your costliest death in a lost round.
  - Your answer is also kept as your note for that round, so the next report knows what you wanted to do. What an earlier report said about the round stays folded until you've answered.

## 5.145.0

- **Quiz: questions you got wrong come back**, after 2 days, then 5, then 14. Right every time: learned. Wrong again: it starts over. The answers are in a new order each time. Home says when some are back.

## 5.144.0

- **One focus for your next match** (Home, *Today*, and *Improve › Focus & experiments*): Nexus works out which habit costs you the most rounds (dying alone, dying untraded, dying first, dying while your team is ahead) and gives you exactly one, with what to do and a number to stay under.
  - **It checks itself**: after every ranked or Premier match it says *kept* or *not kept*, with the rounds where it happened. There's a notification for it too (*Account › Notifications*, "Your focus").
  - Kept twice in a row: the next focus. Missed four times in a row: another one. You can also pick one yourself.
- **Every focus so far**: the record of the old ones. How often you kept each, the number before and during it, whether it helped, and every match with the way to the round.

## 5.143.0

- **Every tip says what it rests on**: "Based on 34 rounds", with *early sign* while there aren't many yet. On *Rounds*, *Deaths*, *Clutches & post-plants*, *Habits*, the map tips, the team's rounds and in reports.
- **From a tip straight to the round**: next to a tip are up to five rounds behind it (R7, R12 …). Each opens a new page with just that round: played back on the minimap from a few seconds before your death, its kills in order (click one to jump there), what the coach said about it, and the way to the 3D replay and the report. It works for every match with round data, also without a report. In reports, round numbers in the coach's text open that round too.

## 5.142.0

- **Rotations** (*Team › Rounds*, and your own on *Round review › Rounds*, from the replay files): in the defense rounds they planted in, how long each of you takes to be on the way once the hit is clear, how long until you're there, how often before the plant, and how often you had just left the site that got hit.
- **Who goes in first** (*Team › Rounds*): on attack, the order in which your players reach the site, how often each is first, next to their role. Someone who plays Entry but is rarely first is pointed out.

## 5.141.0

- **Two of your own rounds side by side**: on *Improve › Ghost run* you can now pick another round of yours on the same map and side instead of the ghost, for example the one you won next to the one you lost. Both paths play at once, with where you went different ways.
- **How your rounds start**: the same page shows your usual openings per map and side: where you are after 10 and 20 seconds, how often you play it, how many of those rounds you won, and how often you were dead by 30 seconds. A route that does clearly better or worse than your others there is marked.

## 5.140.0

- **How your matches turn** (*Round review › Rounds*, and *Team › Rounds* for your matches together):
  - **The score at which matches tip**: how many matches you won after being 3, 5 or 7 rounds ahead, and how many you turned from behind.
  - **When a timeout would have helped**: the lost matches where a run of lost rounds went on after the third one, with the score at that moment, and how often you lose the next round after three lost ones.
  - **Rounds you threw**, now for you too (the team had it already): rounds lost with 2 or more players up, who died next, how often that was you, and how it slipped away.

## 5.139.0

- **Your ultimate and the orbs, exactly**: replay files hold every player's ultimate points and every orb, and Nexus now reads them. *Round review › Rounds* shows how often your ultimate was ready at the start of a round and how often you used it, how many rounds it waits, how many were never used before the half or the match was over, the rounds you lost with it ready, the orbs you take and how often you died next to one. *Team › Rounds* shows who takes the orbs. The coach gets the same facts.
- Replays already on the server are read again once in the background after the update (the kept .vrf files), so the numbers cover them too. Replays without a kept .vrf stay as they are.

## 5.138.0

- **A warm-up from your last matches**: Nexus goes through every gun duel of the last day you played and picks what cost you most: close duels, long duels, the first duel of a round, the next enemy right after a kill, or headshots under your usual rate. The 10-minute warm-up trains up to three of them at your level, and it says why (*You lost 6 of 8 duels under 10 m.*). In the aim trainer and on *Today*.
- **Does your training show in matches?** One chart in the aim trainer: your aim in the trainer and in your matches week by week, on the same scale (100 is your own average), with the rounds you trained. It says yes, not yet or not so far once there are 3 weeks with training and 2 without.

## 5.137.0

- **Sens finder: it says how sure it is**: *Which sens each part likes* now shows a range per part instead of one exact-looking number, *not clear yet* where your rounds varied too much, and *or higher* / *or lower* when the best was at the end of what was tested. Nexus gets the range by working the result out 40 times from randomly redrawn tests and rounds and keeping what most answers agree on.
- **Unclear tests count half**: a test whose rounds couldn't tell the sens values apart says so right after it, with what it can say on its own, and counts half. Your result can move a little because of that.
- **Test only the unclear parts again**: a button under the parts runs a test of about 10 minutes with up to three of them, so each gets about twice the time per round. It adds to your other tests and doesn't use up one of your *latest* ones.

## 5.136.0

- **Aim trainer: one Start button**: pick the length and press *Start*; Nexus builds the session. A short warm-up, about 60% on the skill that needs it most, 25% on the next one and 15% keeping up your best one, mixed so the same scenario never comes twice in a row where that's possible.
  - **It remembers your level**: before, every session began at normal size and speed again. Now each scenario starts where you left off, and every round aims for hitting 3 of 4 (or 17 of 20, or 3 of 5: *How hard*).
  - **It learns how long is right for you**: it starts at 20 minutes. When your last four rounds drop clearly it suggests stopping, and the next session is about as long as you kept your level.
  - **It checks itself**: a skill you trained for weeks without its match number moving gets other scenarios.
- **Aim trainer: high score mode**: all out, normal size and speed, three tries each against your best, with how far you're ahead or behind at the top. Nexus picks the three scenarios where a new best is closest; *Beat 1484* on any scenario in the library does the same for that one.
- The other ways to train (warm-ups, focus training, your own routine, one skill) are under *More ways to train*.

## 5.135.0

- **Sens finder: choose how many latest tests count**: under *Count my normal scenarios too* there's now *Latest sens tests that count: All · 10 · 5 · 3 · 1*, saved per player. With a limit, only those tests count, and only the scenario runs since the oldest of them, so older data doesn't come back in through the scenarios. It applies to the result, the chart, *Which sens each part likes*, *Unchanged since* and the result shown right after a test. The line above the result then says e.g. "Your sens by your latest 3 of 10 tests".

## 5.134.1

- **Sens finder: no step plan when your sens already fits**: with your 0.35 inside "0.203–0.438 works about as well", the page still said "That's −16% from your 0.35. Change it in steps". Now it says your sens is within what works about as well and there's no need to change it (and, if the middle is a bit away, that you can try it anyway). The steps only show when your sens is outside that range.

## 5.134.0

- **Sens finder: since when the result is what it is**: under the result it now says *Unchanged since 07.12.2026 (14 days) · before 0.310 · last sens test 20.12.2026*, or *Changed today*. Nexus works this out from the tests and scenario runs it already has, by recalculating the result as it stood after each test and each day of runs. So it's right for the past weeks too, not only from now on. This is also what kept the result at 0.307 for weeks: with no top on the old curve, it took the single best dot, your scenarios at your own sens. 5.133.1 fixed that.

## 5.133.1

- **Sens finder: the result fits the parts**: a 15-minute test said 0.198 while every part said between 0.222 and 0.458. The result was a separate curve through the whole round's score (all points × the whole round's accuracy). That curve could point elsewhere than every part, it stuck at the edge of what was tested, and without a top it took the single best round. Now the result is the top of the average of the parts' curves, so it lies between the lowest and the highest part, and the "works about as well" range is a real range again instead of e.g. 0.307–0.307. 5-minute tests (no parts) and normal scenarios count as one more curve each. The chart's dots are each round's average over its parts, so they sit on the same curve. Round 2 of a test is now centered on round 1's best by its parts too. Your saved tests are recalculated the new way.

## 5.133.0

- **Change your login name**: *Account › Login name* changes the name you log in with (not the in-game name), with your current password. The same rules as for a new account apply (3 to 32 characters: letters, digits, - _ and .), and a name that's taken is taken in upper or lower case too. You stay logged in, and the security log records the change. Passkeys and the authenticator app keep working.
- **The online lists show the account name**: the *online* list in the menu and the people on team pages show the account (login) name instead of the in-game name. Team pages still add who someone plays as in brackets.

## 5.132.0

- **When the others were last online**: the *online* list in the menu now has *Last online* under the ones online now: everyone who was there in the last 30 days, newest first, with when ("23 min ago", "3 h ago", "yesterday 21:14", "4 days ago", or the date) and the teams you share. Team pages show it next to the people who are offline, most recently online first. Unticking *Account › Show others when I'm online* hides your last online time too.
- **Code scanning alert fixed**: the test for the https:// links (5.130.3) checked addresses as plain text, which CodeQL reports as "incomplete URL substring sanitization". It now reads each address and compares its scheme and host exactly. Only the test changed.

## 5.131.1

- **No more waiting when valorant-api.com is down**: as long as Nexus had no map or agent list saved yet (a new install, a server without internet, valorant-api.com down), every page asked for it again, once per map. Callouts asked 13 times and took 3.7 s; while valorant-api.com doesn't answer at all, each request can wait up to 30 s. A failed download is now remembered for 5 minutes, so these pages answer at once (Callouts: 3.7 s → under 0.01 s). Measured over every page with 300 matches for each of five players: with the lists saved, as on a running server, no page took longer than about 70 ms.

## 5.131.0

- **What's new in pages**: the page showed all 350 versions at once (about 380 KB). It now shows 25 per page, newest first, with *Newer* / *Older* and a row of version ranges to jump to. *Show all on one page* still puts everything on one page, to search with Ctrl+F. The file is also read only once until it changes, instead of on every visit.

## 5.130.4

- **Housekeeping (from an outside review)**: GitHub now also tests Python 3.13, the version the Docker image runs (before, only 3.11 and 3.12 were tested). A new test checks that the version number is the same in all four places (pyproject.toml, nexus, the desktop app, the README) and matches the newest CHANGELOG entry. Two misplaced or outdated comments in pyproject.toml fixed. Nothing in Nexus itself changed.

## 5.130.3

- **https:// links behind the reverse proxy**: behind Nginx Proxy Manager, Nexus showed and sent `http://` addresses: the address to type into the Windows app (*This PC*), the passkey address, the healthz URL for Uptime Kuma, the Discord redirect hint, Discord link previews, share links and links in reminders. Nexus now takes over the scheme and host the proxy reports (only from a proxy on this machine or the local network, as before), so every address is the `https://` one your browser shows.

## 5.130.2

- **Checks catch the 5.130.1 test error earlier**: the linter (`ruff check`) now refuses `from tests.… import` in the tests. That kind of import only works with `python -m pytest`, so it passed locally and broke the whole test run on GitHub. It now fails within seconds, in the quick lint step. Nothing in Nexus itself changed.

## 5.130.1

- **Tests on GitHub fixed**: since 5.125.0 the Ghost run tests imported their fixtures in a way that only worked when the tests were started with `python -m pytest`. GitHub starts them with plain `pytest`, so the whole test run failed with "No module named 'tests'". Nothing in Nexus itself changed.

## 5.130.0

- **What your utility is worth** (*Agents & roles*, click an agent: "What it led to", from your replay files): for every ability cast during a round (not the buy phase), did your team get a kill within 4 s, and did you die in that time without one? Per key (C, Q, E, X), next to everyone else on your server who played that agent. Red marks a clear gap, once both sides have enough casts. The coach gets the same line. The keys come from the replay's cast slots (3 = C, 4 = Q, 5 = E, 9 = X), checked on a real match: signature abilities like Jett's dash, Clove's smokes and Fade's Haunt all land on E. A kill after a cast counts even if it would have happened anyway, so read it as a hint rather than proof. Replays read by the backup reader have no casts. Every replay's numbers are worked out once more, the first time a page needs them.

## 5.129.0

- **Better on the phone**: tab rows (Round review, Stats, the queue tabs) scroll sideways instead of putting one tab alone on a second line. On Home, the last games keep their words whole ("Jett · Competitive" no longer breaks inside a word), the Coach button is smaller and your name takes less room. On Deaths, the big percentage stays on one line, and the open angles table fits: the side sits under the map instead of in its own column.

## 5.128.0

- **Faster pages**: measured with 300 matches of 24 rounds. Deaths and Clutches & post-plants used to read and parse 80 to 120 match files on every visit (0.5 to 0.8 s). Their per-match results are now kept in memory until a match file changes, so opening them again takes about 0.02 s. The Ghost run took 2.5 s per visit. Its index is now kept in memory (only changed files are read again), the start of each round is compared directly, and the background job loads it before anyone opens the page: 0.08 s. When HenrikDev fails, the match list shows the error for 30 s instead of asking again on every click; *Refresh* still asks right away.

## 5.127.0

- **Team › Comps, tidied**: how the comps are made (mode, style, opponent) is one line now: "Comps made with … · style … · Change". It opens on click, or by itself when you pick a style or an opponent. The other options show what changes in their title ("Omen for Clove, Breach for Skye") and can be folded. The Nexus app status of every player moved to *Members & maps*.
- **Reports, new order** (new reports): the coach's top issues first, then the **Match review** (your issues, the team's, the practice plan), then what went well, the numbers and the rounds. The round filter (All, Lessons, Your deaths, Lost) now sits on the round list it filters. The power graph stays on top as "How the match went".

## 5.126.0

- **Buy decisions with real numbers** (*Round review › Buys*, and a box at the end of every report): from all the matches on your server, at your rank ± 1, what saving, forcing and full buying win for each side and each amount of money (what everyone could spend). It counts **this round and the next**, so a force that leaves you broke for the next round shows up as what it is. Your team's buys in your last 20 games are marked **good**, **risky** or **bad** against the best buy in the same spot, worst first, with what the risky and bad ones cost in rounds. A spot only counts once it rests on 40 rounds. Learned once a day with the win chances.

## 5.125.0

- **Ghost run** (*Improve › Ghost run*): pick one of your rounds and see it on the minimap next to a **ghost**, like in a racing game. The ghost is a player from any replay on your server who **won** that round on the same map and side, in the same role, at your rank or one around it, and who started from about the same spot. Press Play and both dots move. Kills show as rings, deaths as ✕. A table shows where each of you was at 10, 20, 30, 45 and 60 s, so you see where you went different ways. The ghost is shown by rank and agent only, never by name. Every round of every replay goes into a small index in the background (once a day, with the heatmaps). Your own newest replays are indexed as soon as you open the page.

## 5.124.0

- **Caught looking away** (*Round review › Deaths*, from your replay files): replays record the direction every player faces. For each gunfight death (the killer was aiming at you, so not an ability or a wallbang), Nexus checks whether the killer was on your screen. If he was more than 60° off where you were looking, it counts as caught looking away. The card shows how often that happens, and the **angles you keep leaving open**: per map and side, where you stood, where the killer came from and what you were watching instead. The coach gets the same line. Checked on a real replay: killers' directions point at their victims within 10° in 99 % of 159 kills, for all ten players. Every replay's numbers are worked out once more, the first time a page needs them.

## 5.123.0

- **Settings in pages**: instead of one 6300 px page, Settings has a menu on the left with one topic per page. **Match data** has HenrikDev, comp rules and pros & videos. **Coach model** has the local model, Claude and web search. **Video and replays** has replay files and video. **Server** has jobs, upload size, sign-up, the status page and backups with their buttons. **Connections** has the Discord app and email. Update, Google Calendar, Usage and Demo are in the same menu. Each page saves only its own settings, so saving one page never changes another. Old links like `/settings#backup` still open the right page. On a phone the menu is a row of tabs.

## 5.122.0

- **Stats, tidied**: the ten tabs are now three topics in the menu, with at most four tabs each. **Stats & maps** has Stats & maps, Rank & progress, Teammates and Badges. **Round review** has Rounds, Deaths, Clutches & post-plants and Week reel. **Improve** has Experiments and Where winners stand. On Stats & maps the weighted win rate and ACS are now a small line on their tiles ("weighted 52 % · solid", with "some data" or "little data" when it rests on fewer games) instead of a second card with the same numbers. The card below is called **By buy and by lobby** and only shows when it has buy rounds or lobby numbers. The "No HenrikDev API key" banner shows only on Home, Matches and Stats & maps, where games are loaded.

## 5.121.0

- **Home, rearranged** (about half as long): what you'd do today comes first. **Getting started** is one line ("Setup 3 of 10 · Next: …") that opens into the full list. Next, **Now** (warm-up, quiz and your **last report**) and **This week**. Then a wide **Rating** card with the rank graph, with Last session, Your score and Top agents next to it. **How you play** has five big numbers (win %, K/D, damage per round, KAST, opening duels), with the other rates behind *More numbers*; the raw totals (kills, deaths, assists, wins) are gone. It also shows **the role your habits fit and two agents to try**, from Agents & roles. Below that: your **last 5 games**, with *All games* for the rest; the score column only shows when a game has a score. Also fixed: on the player cards the drag handle no longer covers the name.

## 5.120.1

- **Review room, security fixes** (GitHub code scanning #146, #147): the comment list is now built from plain text nodes, so a comment can never be read as HTML. When the playbook can't take a note, the answer says so without the YAML parser's details. A team playbook that isn't valid YAML no longer makes "To the playbook" fail with a server error.

## 5.120.0

- **Update now for more than admins**: *Admin › Users › (a user)* has a new switch, **Can press Update now**. That user then sees the Update now button on the Server overview and can use Settings › Update, without being admin (the rest of Settings stays admin-only). It also gives the server overview. Granting it goes into the security log, and the update request still records who pressed it.

## 5.119.0

- **Review room** (*Team › Practice › Review room*): watch one recording together, each on his own screen. Anyone plays, pauses or skips and everyone who follows the room jumps along. Pause, **draw** on the frame (arrows and lines in five colours) and save it as a comment at that moment, or just write one; click a comment and the whole room jumps there and sees the drawing. The team owner or a manager sends a comment **to the playbook** with one click: it lands under `review_notes:`, which the coach reads with the rest of the playbook (the playbook's own text and comments stay as they are). The recordings are your reports' recordings, as long as they're kept.

## 5.118.0

- **Where winners stand** (*Stats › Where winners stand*): heatmaps from every replay on your server. For a map, a side and a moment (10, 20, 30, 45 or 60 s into the round), they show where the players stood in the rounds their team **won** and in the rounds it **lost**, at your rank ± 1 (or any rank), and next to them where **you** usually are then. Replays are counted once a day in the background; replays that don't line up with the match data are skipped. Only positions are counted, nothing from the game's files.

## 5.117.0

- **A coach that proves itself** (*Stats › Experiments*): each focus becomes an experiment. Nexus counts the thing it's about (deaths alone, untraded deaths, opening deaths, post-plants or retakes won) in your 15 games before and your next 15 games after, in every game with round data, not only the coached ones. Then a statistical test says whether it **worked** (unlikely to be chance), was **a little better but could be chance**, or **didn't change** (then try another way: a drill or a different focus). Reports start one by themselves for their first measurable focus; you can start or stop one yourself too.

## 5.116.0

- **Week reel** (*Stats › Week reel*): your week in its **5 costliest deaths and 3 best plays**, picked by win chance. Each moment has one sentence why it mattered (e.g. "You died alone at 4v4: your team's chance fell by 18 %"), a minimap with everyone's position at that moment, and the clip from your video when the match has a report with video (cut when you first play it). **Post to Discord** sends a clip to your team. Older weeks one click back.

## 5.115.0

- **Deaths** (*Stats › Deaths*): why you died, across all your games. For every death: what it cost your team (win chance lost), how far the nearest living teammate stood, whether you were **alone** (nobody within 15 m to trade you) and whether you got traded, and the callout. On top: your share of deaths alone, what a death alone costs against one near a teammate, and the callouts where you die most (and how often alone there), so "die less" becomes "on Bind B you peek alone". Works for every game with round data; replays aren't needed.

## 5.114.0

- **Win chance per moment, and Impact**: Nexus now knows how likely a team is to win a round in each moment: by side, players alive on both sides and the spike, learned from every round on your server (once a day, in the background) and steadied by a simple formula where it has seen a moment only a few times. So every kill, plant and death has a value: an opening kill in a 5v5 is worth more than the third kill on a 5v2. The scoreboard's new **Impact** column adds it up per player: the win chance their kills and plants added minus what their deaths cost, in rounds (+1.5 = worth one and a half rounds to the team).

## 5.113.0

- **Compare two players**: a new *Compare* page puts two players side by side: both power graphs on one radar (each graded against players of their own rank) with the skills in a table, the score and rank, the numbers of the last 20 ranked games with who's ahead, top agents, and the maps you both played. Open it with **Compare** next to a teammate in the *online* list or on a team page, with the *Compare* button on Home, or pick any two of your and your teams' players.

## 5.112.0

- **Clutches & post-plants** (*Stats › Clutches & post-plants*): every late round of yours, one by one: clutches (you last alive, 1v1 to 1v5, with your kills and whether you survived), post-plants and retakes (players alive on each side at the plant). On top: how often you win each, by 1vX and by being ahead, even or behind at the plant, plus what stands out (e.g. post-plants lost while ahead). Each round links to its report, or to coaching it.
- **Utility in the scoreboard**: a new **UT** column with the abilities each player used per round; hover it for C, Q, E and ultimate. From the match data, or from the replay file when the match data has none.

## 5.111.0

- **The Discord result card has the scoreboard**: after each team match, the card in your team channel now names the **MVP** (best of all 10) or **Team MVP**, and shows your team's scoreboard: K/D/A, ACS, the 0–1000 score and each player's place in the lobby (only your own team's names, as before).
- **Rank forecast**: Home's *Rating* card shows your RR per game over the last 20 ranked games and, at that pace, in how many games you reach the next rank (or drop to the one below). With RR history it also shows what a win and a loss are worth, and the share of wins you need to climb.
- **Last session**: a new card on Home for up to 3 days after you played: the night's W–L, RR, your average score, the best and the worst game, and what stood out: whether you played worse after losses, whether it ended on a losing run, and whether the second half was weaker than the first (maybe a shorter session suits you).

## 5.110.0

- **The app's match videos shrink after the report**: the Nexus app uploads each match as the full recording (often 5–6 GB). Once its report is done, the highlights are cut as clips first, then a 720p copy (about 5 % of the size) replaces the full recording. The clips stay and every ▶ Watch button in the report keeps working. Recordings already on the server are shrunk too, one at a time in the background. Switch: *Admin › Storage › Automatic*.
- **Agents by map**: *Agents & roles* has a new card showing, per map, which agent works best for you (by your 0–1000 match score against the lobby, with games and win rate), which one you play most, and when to switch ("Play Raze more"). For maps you've barely played it suggests your strongest agents that teams at your level pick there.

## 5.109.0

- **Backups in seconds instead of minutes**: backups leave out the game's exported files (`data/game`, often many GB) and the 3D maps built from them (`data/maps3d`): both can be exported or built again, and the game's files should never end up in an off-site copy anyway. They also compress lightly now, since most of what's packed is compressed already. The database, players, teams, reports, notes and replay data stay in, as before.

## 5.108.1

- **Fix: replays of a new patch waited for vrfkit even when the backup reader could read them**: files kept because no reader knew the new patch yet were only tried again after a vrfkit update. They're now also tried again within 5 minutes of a ValorantReplayParser update, which is often first after a patch.

## 5.108.0

- **Fewer backups before updates**: *Settings › Backups › Before an update* decides whether an update backs up your data first. The new default only does it when the last backup is older than a day, so several updates in one day make one backup instead of one each (a backup can take minutes). Or: before every update, or never (the nightly backup is enough).

## 5.107.0

- **A backup reader for replay files**: when vrfkit can't read a replay yet (a new patch), Nexus now reads it with [ValorantReplayParser](https://github.com/michel-giehl/ValorantReplayParser), which is often faster with new patches. You get the players, round starts, deaths, the spike and all positions right away, so the round coaching, the report replay and Aim/Movement work; only ability casts and effects (smokes, walls) are missing until vrfkit reads that patch, then the file is read again by itself. Tested on a full 13.09 ranked match: the same positions, rounds and all 161 deaths as vrfkit. Install once on the server: `sudo apt install -y dotnet-sdk-10.0`, then `.venv/bin/nexus vrp-install` in the Nexus folder (details in docs/recordings-and-replays.md). The *Server* page shows it under *Backup reader*.

- **More numbers in the scoreboard**: like tracker.gg, each player now has **DDΔ** (damage dealt minus damage taken, per round; green above 0, red below), **KAST** (rounds with a kill, an assist, survived or traded) and **MK** (multi-kills: rounds with 3 or more kills). Hover a column's name for what it means. For every game with full match data, no new import needed.

## 5.106.3

- No changes: a release to check that **Update now** installs a new version and restarts Nexus by itself.

## 5.106.2

- **Fix: "Nexus: up to date" while the website still showed the old version**: when the code on the server was already new (updated by hand, or an update whose restart didn't happen), the update service said "up to date" and never restarted Nexus, so the website kept running the version from before. The web app now notes which version it runs when it starts; the update service compares that with the code and restarts Nexus when they differ.

## 5.106.1

- **Fix: Update now reloaded before the update was done**: the page reloaded as soon as the update service started, while it was still loading and installing the release (a minute or two, longer if it waits for a coaching job), so it looked like nothing happened. *Settings › Update* and *Admin › Server* now show **Updating…** until the service has finished and Nexus has restarted.

## 5.106.0

- **Home for teammates without a player of their own**: an account that has no player but is linked to one in a team ("plays as") now gets the full Home: This week, the Today box (warm-up, quiz), their match history and scoreboards. They can also use their quiz, practice, warm-up and **Update** for that player; Coach it and reports stay with whoever added the player.
- **When HenrikDev is down, Nexus keeps working**: an Update no longer fails. It keeps everything it has (older games are still rebuilt from the cache), leaves "Last updated" as it was, and tries again by itself every 30 minutes. Home says "HenrikDev isn't answering (since …): new games load when it's back". A real problem (a wrong Riot ID) still shows as an error.

## 5.105.0

- **The Nexus app updates itself in the background**: it looks for a new version every 6 hours (was once a day), downloads it by itself and installs it the next time the app starts (after a PC restart, or when you close and open it). The download is checked against the release's SHA-256 when it comes in and again right before it runs. *This PC* shows "downloaded: installed the next time the app starts", with **Install now** if you don't want to wait, and a switch to turn it off. Needs this app version once (update it by hand one last time).
- **Party marks without labels**: the scoreboard keeps only the coloured bar for players who queued together (hover the name cell for who with), and the match row no longer says "Duo vs 3+1+1". The team header still shows the party sizes.
- **Update now on the server tells you when it's stuck**: *Settings › Update* and *Admin › Server* wait for the update and reload by themselves (also while Nexus restarts, without landing on an error page). A request the update service didn't pick up within 2 minutes is shown in red with the commands to check it, and you can request it again.

## 5.104.0

- **Match score from 0 to 1000, against your lobby**: the score on every game, in the scoreboard and in *Your score* is now measured against the other players of that match, like tracker.gg's and op.gg's scores: 500 is the lobby's average, 700 and up a game well ahead of it. Each game also shows your place in the lobby (e.g. "2nd of 10"). Before, 100 meant two kills and surviving in every round, so even good games looked low (a 33/10 game was 78). Assists now count too (+0.25 each, like a trade is +0.3). *Your score* drops the per-part list. Older games get assists on the next update.
- **Power graph lines up**: each skill's numbers (Pre-aim angle, ACS, KAST …) sit on the same columns as the skill itself, with "better than …" under the name instead of a column that moved from row to row. Round swing's number is called *Points per round*.

## 5.103.0

- **Who queued with whom**: the scoreboard of a game (open a row in your match history) marks players who queued together with the same coloured bar and a small Duo / Trio / 4-stack / 5-stack label (hover for who with), on both teams, like tracker.gg and op.gg. Each team's header also shows its party sizes (e.g. 2+2+1). Works for every game with full match data, no new import needed.

## 5.102.1

- **Fix: Update now failed with "Read-only file system"**: the web app runs in a sandbox (its code is read-only and sudo is blocked), so it can't update itself. Update now now leaves a request, and the new `deploy/nexus-self-update.path` starts the update service at once, which installs the release and restarts Nexus, the same as the weekly run. Once on the server: `sudo deploy/install-services.sh nexus-self-update && sudo systemctl enable --now nexus-self-update.path nexus-self-update.timer`. The sudoers line and Roll back are gone (a failed update goes back by itself).

## 5.102.0

- **Solo, duo or 5-stack**: each game in your match history shows the party you queued in and the other team's parties ("Duo vs 5-stack"; hover for both teams, e.g. 2+2+1). *Stats & maps* has a new card with your win rate, ACS and K/D by party size, and how you do against a 5-stack. From HenrikDev's match data; older games get it on the next update.

## 5.101.0

- **Update now, and once a week by itself**: *Admin › Server* has an **Update now** button (as does *Settings › Update*) and shows when the weekly automatic update runs next (Monday 04:00, `deploy/nexus-self-update.timer`). Both install only releases (before, the button on Settings › Update installed the newest `main` commit, also unreleased work), with a backup, the start check and going back if anything fails, then restart Nexus. If you installed the hourly timer earlier, install the weekly one over it: `sudo deploy/install-services.sh nexus-self-update && sudo systemctl restart nexus-self-update.timer`.
- **Replay files from the Nexus app go up sooner and don't get stuck**: the app notices a newly downloaded replay within 30 seconds instead of at its next sync (up to 5 minutes), sends replays before recordings (a recording can take long to cut and send), sends the newest replay first, and a replay that fails on the way (the server busy, a proxy timeout) no longer stops the others: it's tried again in 15 minutes. The server answers each upload right after reading it and loads the match details in the background. Needs the new app version (it updates itself) and this server version.
- **`nexus self-update` on the command line says when a restart is needed**: it can't restart the server itself, so the web app kept running the old version. It now prints the restart command.

## 5.100.0

- **What cost our rounds** on the team overview: the kinds of mistakes from every member's coached matches of the last 30 days, per 24 rounds, for the team and per player, with the highest in each row marked. A starting point for the team meeting.
- **Your week in coached matches** on *Training › Today*: from two coached matches in the last 7 days, what cost rounds per 24 rounds against the week before (better, same, worse), and a focus for next week: the kind of mistake that came up in the most of this week's matches.
- **Label while you read the report**: every lost round in a report now has "What cost this round?" with a list and a Mark button. Each click is a label for the quality check, the same as writing it on the label page, so `nexus eval` gets the labels it needs without extra work. Remove takes it back.

## 5.99.0

- **Today: practise from your last report**: the "Practise:" lines of your newest coached report (up to 10 days old) show on *Training › Today*, each with a Done button to tick it off.
- **"Watch" on every issue**: in a report with a synced recording, each issue under "What cost rounds" jumps to 5 seconds before the first moment it rests on, and each line under "The data behind it" has its own ▶.
- **"What went well" in every report**: trades made, opening kills, clutches won, post-plants and retakes won, and rounds won on a cheap buy, each with its rounds. Found by code in the match data like the findings, so nothing in it is made up; the coaching that ranks what cost rounds doesn't see them.
- **"Since your last report"**: each report remembers what it put first (the kinds of mistakes its issues rest on) and the next report counts them again: "Died untraded: 6.0 → 2.5 per 24 rounds, better". Starts with the next two coached matches.
- **Weapon stats** on *Stats & maps*: for each weapon you bought, the rounds you had it, how often your team won them, your kills per round and your headshot share. Older games get them on the next update.
- **Lobby rank on your match history**: each game shows the average rank of everyone in it, so a rough game in a strong lobby is easy to tell apart.
- **Tags on your match history**, like tracker.gg and OP.GG: MVP (best combat score of the match) or Team MVP, Ace, a won 1vX clutch (1v2 and up) and flawless rounds (won without anyone on your team dying). Older games get them on the next update.

## 5.98.0

- **Badges on your profile**, like OP.GG's: under your name on Home, from your last 20 ranked games compared with the players in the same matches. Legendary Agent (first on the scoreboard), your main role, Executioner (kills), Destroyer (damage), Collaborator (assists), Survivor, and Fall Guy (many deaths, marked as something to work on), most with levels I to III. Hover or tap one for the number behind it.
- **Coach page: Complete only once**: the coaching choice had a "Complete (setting)" entry next to "Complete: everything". Now there are two options, with your setting picked already.

## 5.97.0

- **Aim and Movement from your replay files, like OP.GG**: the skill radar has eight axes now. *Aim* is your pre-aim angle (how far your view was from the enemy half a second before a fight ended, left and right) and how often you were facing them; *Movement* is how often you stood still in your fights; *Precision* is your headshot share (it was called Aim). Aim and Movement come from the replay files you upload and are graded against players of your rank in your other replays; matches without a replay leave them out. Reflexes isn't measurable from a replay file.
- **Your banner is the one you play with**: Home's profile picture and banner now come from your newest game (the player card you had in it), so a new card shows after your next match is imported, without waiting for HenrikDev's account lookup. Your account level comes from there too. Older games pick it up from cached data on the next Update.

## 5.96.1

- **Home's power graph is now a skill radar, like OP.GG's**: six skills over your last 20 ranked games (Aim, Impact, Entry, Game sense, Teamplay, Round swing), each a percentile and grade from S to D against players of your rank in your other lobbies, across the full width with the numbers behind each skill. The round-by-round line stays in the match report. The report's skills use the same six names.

## 5.96.0

- **Skills in the report, graded against your rank**: a radar of six skills (impact, opening duels, survival, precision, teamplay, rounds swung) and the numbers behind each, every one with a percentile and a grade from S to D against players of your rank (one division either way) from the lobbies of your other matches. Too few such players: the number shows without a grade. Imported games gain everyone's 0-100 score after the next Update (rebuilt from cached data, no new API calls).
- **Home: open a game for its scoreboard**: click a game in your match history and both teams open underneath, with everyone's score (0 to 100), K/D/A, ACS, ADR, headshots and first kills and deaths, you highlighted. It comes from the match data Nexus already has, so opening it costs no API request.
- **Home: the power graph and an overview across the page**: under your profile, the power graph of your newest match (pick any of your last ten; a coached one shows its findings and opens the report), then an overview of your last 20 ranked games: score, rating, wins and losses, damage, K/D, headshots, win rate, KAST, ACS, KAD, kills per round, opening duels and the totals, each with its change against the 20 games before.
- **The score is now 0 to 100, and your player card is on Home**: 100 is a round with two kills where you survive and win, 0 a round where you die first, untraded, and lose; every round starts at 36 and each part (kills, deaths, trades, …) adds or takes its share. Match scores, your score on Home and the report's power graph all use it. Home's header shows the player card you picked in game and your account level (after the next Update).

## 5.95.0

- **Home, tidied up**: your team's week (who can play, the map, the brief) and today's practice now sit under *This week*, below your profile. The *Recent reports* table and the rank and last-report lines are gone: the match history above has every report.
- **Your score and top agents on Home**: your power per round over your last 20 ranked games, its change against the 20 before, and the parts it's made of (kills, deaths, untraded deaths, first deaths, …), so you see what adds and what costs. Next to it your three most played agents with games, win rate, K/D, ACS and their best map. It's your own number from your own games, never a comparison with other players.
- **Home opens on your profile**: your rank with its line over time, the last 20 ranked games as W/L, an Update button, and your match history by day with map, score, K/D/A, ACS, the match score (your power per round, from the same formula as the report's power graph) and a Report or *Coach it* button on every game. Several players: pick one at the top. Games imported before this show their score after the next Update.
- **Power graph on the match report**: a line across the rounds shows how much each round went your way (and, if you switch it on, your team's average), with the half and overtime marked, won/lost and how each round ended, and a ◆ on the rounds behind "What cost rounds" that jumps to that issue. Hover or tab to a round to see every part of its number; code computes it from the match data (kills, deaths, first kill/death, trades, plant/defuse, survival, the win, weighted by both teams' buys), a round without data shows as a gap. It replaces the row of round squares.
- **Self-update only installs real releases**: a version tag counts only when its commit is on `main` (the release workflow tags merged main commits). A tag pushed on any other branch is skipped and named on *Admin › Server*, never installed. `NEXUS_UPDATE_BRANCH` picks another branch.

- **The core stays the core**: a test now fails when `timeline.py`, `analysis/` or `coach/` import from a module (stats, web, Discord). Ask the coach and the weekly letter did, so they moved from `coach/` to `assist/`; nothing changes in the app.
- **License: AGPL-3.0-or-later.** Nexus now has a license (`LICENSE`): anyone may use, change and host it, and whoever runs a changed version for others has to offer them its source. *Help › Source code* links to the code of the running version (a fork sets `NEXUS_SOURCE_URL`).
- **Files can't be left half-written anymore**: the files Nexus keeps in `data/` outside the database (your 👍/👎 votes, round notes, sync offsets, reports, records, caches and about 30 more) are now written in one step: the new version goes into a temporary file first and only a finished file replaces the old one. A crash, a full disk or two writes at once used to be able to leave such a file empty or cut off; now the old version stays until the new one is complete. Nothing changes in how Nexus looks or works.
- **A new standard look, "Pitch"**: near-black with one lime accent for the thing to do, Geist for text and Geist Mono for numbers, underlined tabs instead of pills, and a menu where every group stays open, with *Me* above *Team* and *Home* called *Today*. Home greets you with "…, here's your day." Everyone who never picked a style gets it; the old look is *Nexus classic* under Account › Look & feel, and the other styles are all still there. Fonts ship with Nexus (OFL, `static/fonts/OFL-geist.txt`).

- **Install on any server**: the systemd files in `deploy/` no longer carry one server's user and folders; they use `User=nexus` and `/opt/nexus` as placeholders, and `sudo deploy/install-services.sh nexus` (or `nexus-worker`, `nexus-self-update`, `nexus-vrfkit-update`) installs them with your user and your Nexus folder filled in, timers included. The sudoers line on *Settings › Update* shows the user your server runs as. Links to the desktop app point to the repo's current name.
- **"What cost rounds" uses more of what it gets**: on matches with a replay file the coach may now talk about the utility findings it is given (it was told to ignore utility, even when there was a utility finding); your 👍/👎 on earlier report lines now shape these issues too, not only the round texts; and an issue the model wrote without a valid finding behind it gets one more try with the list of valid ids instead of being dropped straight away (the report still drops it if it can't be backed). `nexus eval` is unchanged: it scores without your votes.

## 5.94.1

- **Desktop app: the new logo** in the window, the taskbar and the tray (was still the old green diamond).

## 5.94.0

- **Two coaching options: "Complete" and "Quick"** (Settings › Ollama, the coaching form, Run again). Complete (before: round by round) now also starts with "What cost rounds", the 2 to 5 checked issues with a fix and a drill each, on top of the round texts, the match review and the practice plan; one extra call. Quick (before: findings first) is only those issues, in one call. Existing settings and reports keep working.
- **README**: a short front page with screenshots and a quick start; the details moved to `docs/` (install, the web app, recordings and replay files, coaching, command line, how it works). Messages that pointed to a README section point to the doc now.
- **One spacing scale** (4, 8, 12, 16, 24, 32 px) for every page: the pages' own styles moved from the templates into `static/pages/`, and fixed inline styles became shared classes, so spacing is the same everywhere and each skin styles everything.
- **Calmer pages**: one amber button per card (lists use plain buttons), the team header folds Month, Rounds and Records into *Team pages*, the home card shows one main and one second button, and Wrapped, 3D strat, scouted Premier team and Premier review use the same page header as every other page.
- **A clearer menu**: two halves, *Team* (Match day, Strategy, Practice, Roster) under the team picker and *Me* (Matches, Stats, Training, Ask the coach, Player & playbook) under the player picker. Only the group you're in is open; a group with one page is a plain link. Every page has its own name: *Rounds* (was Rounds & economy), *Team buys* (was Economy), Stats has *Stats & maps* and *Agents & roles* (with the role and agent quizzes), the daily practice topic is *Daily*. *Help* holds what's new, the version and feedback; *Admin* holds Server, Users and Settings. An update shows as one badge on Help instead of a banner on every page.
- **Nexus can update itself** (optional): `nexus self-update` and `deploy/nexus-self-update.service` / `.timer` check once a night for a new release (a vX.Y.Z tag, never plain main commits) and install it like by hand: a backup first, `pip install -e .`, a start check, and a restart only if that worked; otherwise it goes back to the version before. It waits while a coaching job runs and doesn't touch a repo with local changes. The result shows on Admin › Server.

## 5.93.0

- **Pick how the coach works per report**: next to the model on the coaching form, "Findings first" (a few checked patterns, fast) or "Round by round" (every round, slower); the default is still the setting. A finished report has "Run again round by round" / "Run again findings first" to compare the two on the same match.

## 5.92.0

- **`nexus eval --engine both`**: both coaching engines (round by round and findings first) coach every labelled match with the same model and are scored on the same yardstick: how many labelled issues a claim names a round of, and how many claims have no finding in their rounds. `--engine rounds` scores the older engine alone.
- **Settings › Usage › Nobody opened these**: every page nobody opened in 7 or 30 days, not just the named ones, with a warning while the 30 days aren't counted yet. **Where the coaching's positions came from**: how many of the last reports used the replay file, the VOD minimap or match data only.
- **Fix: the vrfkit update can't go backwards any more.** A new build is now tested on the newest kept replay of each of the newest 3 patches, not just the newest upload: a build that can't read 13.11 is no longer taken because the newest upload happened to be a 13.10 match. A short commit in `data/vrfkit_update.json` (7+ characters) now counts as the full one.
- A test now catches `x.update` / `x.items` / `x.keys`… in templates (on a dict these give the built-in method, not the value: the cause of the overview bug below).
- **Fix: the feedback button** in the top bar opened inside the bar and stretched it; it now opens as a small box over the page (closes with a click outside or Escape) and has its own icon instead of the coach's ✦. In the side menu it opens in place as before.
- **Fix:** Admin › Overview › vrfkit update always said "not set up", even when the updater ran (the page read the wrong value). It now shows the last result, when it ran and the commit.

## 5.91.0

- **Wrapped** (Stats › Wrapped): your year in big cards: games and hours, your agent, kills, your best game, most played and best map, longest win streak, headshots, most kills in one game, practice days and trainer rounds. Every year with 5+ games.
- **Trophy shelf** (Team › More › Trophies): tournaments, cups, promotions, with a place, a date and a line; the team's milestones below.
- **Season report** (Team › More › Season report): the season on one page: games together and won, season goals with the last look, trophies, everyone's numbers and what happened. "Print or save as PDF".
- Badges and achievements were already there: Stats › Badges for players, Team › Records for the team.

## 5.90.0

- **Bring back one player or one team** (Settings › Backups): from a backup, put back just one player's practice data (trainer runs, aim, callouts…) or one team's files and settings, without touching anything else. Nexus makes a fresh backup first, so it can be undone. Two backups in the same minute no longer overwrite each other.
- **Status page to share** (Settings › Server): /status shows whether the website, background work, match data, backups, the database and coaching reports work. Only that: no names, no numbers. Off by default; admins always see it.
- **Nexus app**: the tray menu and its tooltip show whether Nexus sees VALORANT running.
- Already there: your data as a zip (Account › Export), log in with Discord (Account), the lockout after 5 wrong passwords, and two-factor login.

## 5.89.0

- **Personal bests in Discord**: a new best in the aim trainer posts one line in the team's channel ("new best on Grid flicks: 82, before: 75"), three a day per player at most.
- **Who can play this week?** Every Sunday from 18:00 the team's channel gets the coming week's days nobody answered yet, with Yes / Maybe / No buttons when the bot is set up.
- Both can be switched off under Team settings › Discord.
- Already there: /strat and /availability in Discord, and the match-day brief before the match (Premier › Brief: how many minutes before, who plays, the plan).

## 5.88.0

- **👍 / 👎 and a word** on every strat (Strats) and on the comp of each map (Comps): the team says what it thinks; the same thumb again takes it back.
- **Calls** (Team › More › Calls): the team's call library. Short calls with what they mean, per map or for every map, and ▶ reads each one out so everyone says it the same way. Starts with twelve common calls you can remove or add to.
- **Season goals** (Team › Goals): up to five, set by the owner. Every 5 games together Nexus asks everyone: on track or not yet? Every look is kept.
- The printable call sheet per map was already there: Strats › Call cards.

## 5.87.0

- **Short on time?** The aim trainer has warm-ups of 5, 10 and 15 minutes; they tick off like the normal warm-up.
- **Before ranked · 7 min**: the warm-up, then your weakest skill. Also on Today.
- **5-minute drill** on your weakest skill (from your trainer ratings).
- Already there: the team's aim race (Team › Aim board, weekly challenge), crosshair placement on the real maps (Aim › Map prep) and the sens check against the game (the trainer shows "Different here" with "Use the game's").

## 5.86.0

- **Rounds you threw** (Team › Rounds): rounds you lost after being 2+ players up (5v3, 4v2), by side, with who died next: where to look in the replay.
- **Dying with your utility**: per player, how often he died in a round without having used a single ability, and how many of those in the first 30 seconds.
- **Weapons and buys**: round win rate on pistol, eco, force and full buy rounds, by your main gun, and your kills by weapon.
- Duos (who plays well with whom) were already there: the team overview.

## 5.85.0

- **German**: the pages from 5.79–5.84 are now fully translated (agent pool, Stats › Deeper, peek drill, overtime plan, crosshair codes, practice and check-in labels, pistol rounds).
- **Phones**: wide tables (agent pool, Deeper, check-in, team practice) scroll sideways instead of stretching the page, and the practice cards fit narrow screens.

## 5.84.0

- **Practice offline**: the aim trainer, strafe and peek drills and the callouts quiz open without a connection once you've opened them before. Results wait on your device and go out by themselves when you're back online, counted on the day you played.
- **Feedback** on every page (sidebar): something broken or an idea goes straight to the admins' notifications, with the page it came from.
- **Database check every month**: at night Nexus checks the database (integrity check) and tidies it up (VACUUM: the file is rewritten without the space deleted rows left behind; nothing changes in your data). Server health shows the result; a problem goes to the admins.
- **Server setup steps** in Getting started for admins, in order: API key, backups, Discord, Google Calendar.

## 5.83.0

- **/stats** in Discord: your last 10 games in one message (wins and losses, ACS, K/D, agents). Link yourself with /me first.
- **/lineup** in Discord: the team's lineups for a map (and an agent), with their clips.
- **Result card** after each team game that isn't a Premier review (those have their own): the score, your MVP and the three numbers against your average. Only about your team: nothing about the other team's players.
- **Weekly digest** on Mondays: last week's games together, everyone's practice days, this week's duties, what's next.
- Both can be switched off under Team settings › Discord. The first run only remembers your old games, it doesn't post them.

## 5.82.0

- **Player of the match** in the check-in (not yourself); shown per match and as a table on the check-in page.
- **Kudos** (Team › Month): thank a teammate for a play; he gets a notification and sees it on his Today page.
- **Feedback** (Team › More): once a month one anonymous tip for each teammate; you only see the tips for you, nobody sees who wrote them.
- **Away** (Team › Month): days a player can't play (holidays, exams), shown in the month grid.
- **Timeline** (Team › More): the team's story: when it came to Nexus, roster changes, milestones, clips of the week.

## 5.81.0

- **Build your routine** (Aim trainer): pick skills and minutes; one session with each skill's scenarios, adapting as you go.
- **Crosshairs** (Team › Practice plan): everyone's crosshair code with a copy button.
- **Peek timing drill** (Aim trainer › Peek timing): wide swing to win the duel before the defender reacts, or jiggle and get back in time.
- **Agent pool** (Team › More): who played which agent in the last 90 days, mains and agents they play.
- **Map of the month** (Team › Practice plan): the owner picks it; callouts, walking it in 3D, lineups and the lineup quiz, its strats to rehearse. /today uses it when there's no Premier map that week.
- Already there: the weekly aim challenge with a leaderboard (Team › Aim board), and the learning path for a new agent (Training).

## 5.80.0

- **Stats › Deeper**: abilities used per round by agent, where you defend now against a month ago, your agents' win rate and ACS per patch, and how you do in stronger and weaker lobbies.
- **What wins your rounds** (Team › Rounds): your win rate in rounds with the first kill, the first death (traded or not), a plant, a fast plant, two kills up or down early.
- Already there: the clutches you lost as drills (Aim on maps › Clutches, from your replays).

## 5.79.0

- **Practice ticks itself**: the warm-up (Training, Aim, Today, the streak) counts as done when Nexus sees practice that day: the Nexus trainer, drills, the callouts or sound quiz, KovaaK's scores the app sent, or a deathmatch in your match list. Only the Range, which Nexus can't see, still needs "Did it in the Range".
- **Last time on this map** (match screen): your last 3 games together on today's map with the three numbers.
- **Their star** (match screen, with an opponent picked): their best player from the scouting, his agent and how to play him.
- **Overtime card**: shows at 12–12 with the overtime basics and the team's own plan per map.

## 5.78.0

- **A shorter team menu**: Month, Rounds and Records stay; the rest (comms review, clips, season recap, history, goals, welcome tour, tryouts, find a scrim, find a sub) is under More.
- **The team's Discord posts in one place** (Team settings › Discord): the clip of the week and runs, milestones and birthdays can be switched off there, next to the weekly focus and the stage wrap-up.
- **Match screen on a phone**: tap a card's title to fold it; it stays folded on that device.
- **Faster**: the team badges are kept until a game or the roster changes; the runs and birthday check runs every 30 minutes, not every 5.

## 5.77.0

- **Search (Ctrl+K) finds the newer pages** (rounds, month, goals, clips, welcome tour, comms drill, records, lineup quiz, counter-strafe, find a scrim, find a sub) and the notes on opponents.
- **The server's week for admins**: the Monday email of an admin has a part on the health checks (what's red or yellow), accounts, teams, players and the pages used most.
- **Usage** (Settings › Usage, admins): which pages get opened, how often and by how many accounts, and which weren't opened at all. Only counts: nothing about who or what.
- **Phones**: the last images that loaded right away now load lazily.
- Already there: search with Ctrl+K and the keyboard shortcuts (press ?), gzip and long caching of the app's files.

## 5.76.0

- **Month** (Team › Month): the whole month in one grid: matches, Premier practice, team practice, scrims and events, birthdays.
- **Duties**: the owner lists them (book scrims, scout, run the review); each one moves to the next starter every Monday.
- **Runs in Discord**: a message when a run of 3+ wins or losses grows or ends (calm for losses).
- **Milestones**: 50, 100, 250… games together and the first Premier win, in Discord.
- **Birthdays**: day and month per player; on the day, the team's Discord says happy birthday. Runs, milestones and birthdays can be switched off on the Month page.
- Already there: the stage summary (Premier › Season review, posted to Discord after each stage).

## 5.75.0

- **Today's aim targets** (Practice › Today): for your three most played trainer scenarios, a score to beat today that follows your form.
- **Strat rehearsal** (a strat › Rehearse): pick your agent; each step counts down while you say your move out loud, then shows the call and what you do. "I knew it" counts in the strat quiz table.
- **Callout speed** (Team › Practice plan): each map of the pool with everyone's best callout-quiz score and fastest answers.
- **Utility timing drill** (a strat in 3D › Timing drill): the strat plays; press U when your agent's utility should go out; early or late per throw.
- Already there: the review evening's items go into the practice plan.

## 5.74.0

- **The same mistake again?** The worst habits named in check-ins now go into each player's habit tracker (Habits), which measures them in the matches after: better since, no change, or worse.
- **Review rounds**: failed retakes and untraded deaths weigh more when Nexus picks the rounds worth watching on the review evening.
- **Clip of the week** (Team › Clips): this week's shared replay clips, one vote each; on Monday the winner goes to the #clips channel.
- **What they did differently against you** (an opponent's page): their comp, the sites they planted and how fast in your matches against them, next to what they usually do.
- Already there: duo stats (Team › Players: who wins and trades together).

## 5.73.0

- **Round notes** on the match screen: type it or say it (🎙, "note: …"); saved to the round and listed on the review evening page.
- **Timeout card**: one tap shows the last 3 rounds and one thing to say.
- **Warmed up today**: which starters already practised today, on the match screen.
- **Last match in three numbers**: rounds you died first, deaths traded within 5 s, rounds won after planting, against your average, with a line where it was clearly worse.
- **Veto check**: on an opponent's page, each match you played them shows whether the map was the veto's pick, a map it says to ban, or where it ranks.

## 5.72.0

- **Check my lineup** (Lineups): ask a teammate to try a lineup in a custom game; he answers "it works" or "it doesn't" with a line, and you both get a notification.
- **Find a sub** (Teams, linked from Find a scrim): players on this server put themselves in the pool (days, a line); team owners see the roles they fit and their agents, and ask them.
- **Mood by week** (Check-in): the team's mood and comms per week; when the mood falls two weeks in a row, the owner gets a gentle note.
- **Move a team to another Nexus**: Team settings › Export makes one file (players by Riot ID, strats, lineups, scrims, check-ins, notes per opponent); Teams › Import on the other server. Discord and Google are left out.
- **Demo mode** (Settings › Demo): a made-up team with sample data to show Nexus, and Remove the demo.
- Already there and left as it was: the match cache is shared by every team on the server (each match is downloaded once).

## 5.71.0

- **Where you die, this month against last** (Stats › a map): both maps next to each other and the callouts where you die more or less often per game.
- **The spike** (Team › Rounds): who plants and how often those rounds are won, the sites, how fast you plant, and the attack rounds lost without a plant (all dead, or time left). The match data doesn't say who carries the spike.
- **Find a scrim** (Team › Scrims): teams on this server post when they want a scrim, others ask, the poster accepts, and it goes into both teams' events.
- **Counter-strafe drill** (Aim trainer): run with A or D, stop and click; on time, still moving, or slow, and how often you counter-strafed.
- **Lineup quiz** (Lineups): a frame of one of your lineup clips, and you pick which lineup it is.
- **Sleep** (Practice › Today, opt-in, only you see it): log how long you slept; Progress shows your games by the sleep before them.

## 5.70.0

- **Move practice to your own player** (Trainer): runs, sens finder rounds and KovaaK's scores that the Windows app saved to another of your players before 5.69 move back with one button.
- **Match screen: here & calling**: an "I'm here" tap for each player, and who calls this half (shown big).
- **Pistol plan** per map and side: the buy and the plan, big on the phone; the opponent's pistol record from the scouting under it.
- **Their comp & ults**: their five agents at agent select (compared with the scouting: played before, who plays what) and a tap when an ult is used; Nexus guesses who probably has it again.
- **Half-time recap** at round 13: the rounds lost and what kind (pistol, after the pistol, buy rounds), the longest losing run, what to change, and what the scouting says about the side they play next.
- **Worst habit** in the check-in after a match, a push on each phone for the check-in, and the habits named on the review evening page.
- **"Not here yet" reminder**: at start time, a Discord ping to the players who said yes but didn't tap "I'm here".

## 5.69.0

- **The app and the website show the same player.** With more than one player on an account, the Windows app used the account's first player, the website the one named like your in-game name. So the app's trainer, sens finder, aim insights and KovaaK's scores could go to another player and look empty. The app now uses the website's player (a player picked by hand under This PC stays).
- **/vote in Discord**: a ban button per map of the pool against a scouted opponent; each press is that player's veto vote (the same as on the opponent's page). **/strat** links the strat in 3D.
- **Match day offline**: the match screen and the call cards are kept on the device when opened, and shown from there when there's no connection. Logging out empties them.
- **Spectators** (Team settings › who can see the team): a coach from outside sees everything and changes nothing.
- **What changed in a strat**: History › Changes on each version (steps, calls, things added, removed or moved, jobs, notes).
- **HenrikDev wait estimate** (Overview): how long a stats import would wait right now with the rate limit.
- **One-click update** (Settings › Update): pulls, installs and restarts, with Roll back. The restart needs one sudoers line, shown on the page.
- **3D views easier to see**: colours for colour-blind players or with more contrast, and bigger labels (the 🎨 and Aa buttons, kept per device).
- **Google Calendar, both ways** (Team settings): the team's days go into a Google calendar and events added there come in as team events. The admin adds a Google OAuth client once (Settings › Google Calendar).

## 5.68.0

- **Welcome to the team** (Team › Welcome): a path for new players. First a tour of where everything is (each stop says what the page is for and opens it), then what to learn: the callouts of each map in the pool, the team's strats and the strat quiz. Each player ticks his own steps; the owner sees how far everyone is.
- **Goal pool** (Team › Goals): everyone writes his goals and ambitions on his own, for the team or personal (like "better aim"). Only he sees his list; the pool shows everyone's together without names, the same goal merged with how many wrote it.
- **Notes per opponent** (Premier › an opponent's page): shared notes about that team, with replies under each one.
- **Team badges** (Team › Records): games and wins together, a win streak together, strats in the book, days everyone practised and review evenings, in bronze, silver and gold.
- **The captain's weekly email**: the Monday email of a team owner now has a part per team: games together, who practised how often (and who didn't), and the goals in the pool.

## 5.67.0

- **/today in Discord**: the team's 10 minutes for the day: a 3-minute aim warm-up, 3 minutes on the week's map (callouts quiz, lineups or walking the map, turning by weekday) and 4 minutes on the strat of the week with its calls. A linked player gets a link to his own Today page.
- **Drill playlists** (Team › Practice plan): the coach makes playlists for everyone or one player: each player's worst deaths from his own last 5 matches, walking a map, a map's lineups. They show on the player's Today page with a Start button that runs them as one queue.
- **Comms drill** (Team › Comms review › Comms drill): pick a round of a team match, watch it (3D link when there's a replay) and call it out loud; the browser writes it down (or type it). Nexus checks the calls against where the enemies were at each kill: called, missed, and callouts said where nobody was.
- **Practice streaks** (Team › Practice plan): everyone's streak, best run and last 14 days. Any practice counts, even one or two scenarios in the trainer.

## 5.66.0

- **Role swap week** (Team › Roles): pick two players and they take each other's role for 7 days; comps, drills for the role and strat jobs follow the swapped roles. Each one's week is shown next to his 30 days before (games, win rate, ACS, KAST, fit for the new role), with the team's results, and Nexus says whether the swap looks worth keeping. Keep makes it permanent, Back puts the old roles back.
- **Roles over the season** (Roles › Day by day): a grid of the last 12 weeks with the role each player played like that week, marking weeks off his assigned role.

## 5.65.0
- **Caught looking away** (*Team › Rounds*): per player, how often he wasn't looking at his killer when he died
  (more than 30° off, from the match data's view angles), and the callouts where it happens most. (Crosshair height
  from the aim trainer was there already; this is from your real matches.)
- **What your utility led to** (*Team › Rounds*, from replay files): per player and ability type, how many smokes,
  flashes, mollies… were followed by a kill of yours within 5 s near them.
- **Ahead, even, behind** on a scouted team's page: their round win rate, how often they plant and how often they
  save or force, by the score going into the round.
- **Voice tags.** Say "tag" (or "mark", "clip that") in voice chat: the comms review lists those moments, each with a
  link into the 3D replay. (Rounds that look alike were there already: the setups in Replay scouting, with rounds
  won.)

## 5.64.0
- **Team › Rounds.** From your matches together: **retakes** per site and by who was alive at the plant (2v3, 3v3…);
  **after your plants**, the callouts your players stood on in won and lost rounds; **how fast you trade** (the
  seconds until a teammate killed your killer, or never); **overtime** (record, rounds, attack and defense); and
  **leads you threw** (led by 3 or more and lost): the score at the lead, and before against after (rounds won, who
  died first, plants, ecos and forces), plus your comebacks. (Ecos and how attack rounds start were there already:
  Team economy, Replay scouting.)

## 5.63.0
- **Map pool changes.** Nexus reads the pool from the Premier stage and notices when maps leave or join it (a new
  act): the team's maps follow, everyone gets a push (*Map pool*), and the strat book shows what's on the maps that
  left (kept for when they come back).
- **New map prep.** A new map gets a checklist on the strat book and the practice page for four weeks: everyone walks
  its callouts (ticked by hand), 3 lineups, an attack and a defense strat, 3 games each on it, and its 3D map. The
  rest ticks itself.
- **Vote on playoff bans.** On a scouted team's page everyone votes on two bans and a pick next to Nexus's
  suggestion; the owner or a manager sets it.

## 5.62.0
- **When the weekly focus can't be written.** The team owner gets a push with the reason the first time (the model
  isn't reachable, say), and after 3 tries an hour apart the week's focus is written from the numbers alone (each
  player's weakest number with a goal), marked so on the focus page. A player the model fails on gets one from the
  numbers instead of an empty card.
- **Share replay clips with the team.** After *● Clip*, *Share with the team* keeps the clip with the match: everyone
  who can open the match sees it under the replay (*Go there* jumps to its moment), and *and Discord* posts it to the
  team's #clips channel. Clips are smaller now (about 4 MB for 12 s), under Discord's 10 MB.
- **Walk it: the team's best.** Each walk of a strat's route is saved: the strat's 3D page shows everyone's best walk
  per agent (time, and how far off the route, which counts double).

## 5.61.0
- **Link previews.** Nexus links pasted into Discord (or WhatsApp, Teams) show a title, a line and the Nexus icon: a
  public player card with the main agent, K/D, ACS and record, shared strats with their names and maps, a shared
  report with its title.
- **Opponent roster changes.** When a team you scouted is scouted again and has a new player in its newest match, or
  one of its regulars wasn't in any of its newest 3 matches, its page lists it under *Roster changes* and the team
  gets a push (*Account › Notifications › Opponent rosters*).
- **Walk a strat's route.** *Walk it* on a strat's 3D page: you walk one agent's route yourself (WASD, the mouse looks)
  while the others run theirs; each step's spot is a ring on the floor. At the end: your time against the route at
  rifle speed and how far off the route you were.
- **Fix: the aim board posted every hour.** When the weekly focus can't be written it's tried again every hour on that
  day, and the aim board went out with every try. It now goes out once a week, shows the week that just ended (not the
  new one where nobody has trained yet), and doesn't go out when nobody trained.

## 5.60.0
- **Watch a replay together.** *Watch together* in the 3D replay makes a link for your team: whoever opens it follows
  you (round, time, play and pause, speed, your camera). *Follow the host* off lets you look around alone; when the
  host is gone, *Host from here* takes over.
- **Buy call on the match screen.** Tap *Won* or *Lost* after each round (anyone of you; everyone's screen follows).
  It keeps the score, the side and the loss streak, shows what a win and a loss pay next round, and with the team's
  lowest credits it says full buy, force or save (and whether you can buy again after losing a full buy).

## 5.59.2
- **A guard for database updates.** A new test starts from the database 5.12 made and opens it with today's code: a
  table, column or index that a new database has and an updated one doesn't fails the tests, so a change like the one
  behind 5.59.1 can't reach a server again.

## 5.59.1
- **Fix: Account on databases from before 5.48.** The access tokens and the team history tables were only made for new
  databases, so *Account* failed ("no such table: api_tokens") and the team history wasn't kept. Migration 5 adds
  them when Nexus starts.

## 5.59.0
- **Comms per speaker.** *Comms review* takes a zip with one track per person (Craig's multi-track download): every
  line says who said it, and *Who said what* shows each one's talk share, words per round, first calls (the first line
  of a round before its first kill) and who goes quiet when it's tight. The search shows the speaker too.
- **Stage wrap-up.** A few days after a Premier stage ends, its review goes to the team's Discord by itself (record,
  points, place, maps, the strats that worked, what kept coming back, and each player's stage: ACS, K/D, main agent),
  once per stage. *Settings › Discord › Post the stage wrap-up* switches it off.
- **Vote for the strat of the week.** Everyone in the team votes on the strat book; the most votes wins (unless one
  is set by hand) and the practice plan drills it.
- **Your week by email.** *Account › Email me my week*: on Mondays, per player of yours, the last 7 days against the
  4 weeks before, your practice days and streak, and the start of the coach's letter, in your language.
- **Code scanning.** Two tests read pages with an HTML parser instead of regular expressions (CodeQL's "Bad HTML
  filtering regexp").

## 5.58.0
- **Strats in 3D.** *3D* on a strat: the board's steps on the 3D map. The agents run from one step to the next in a
  straight line at running speed, so you see how long the execute takes; smokes, mollies, walls, paths and texts are
  placed on the floor. Free camera or behind one agent.
- **Clutch drills.** *Aim on maps › Clutches*: every round you were the last one alive against one or more enemies, from
  your replays (won or lost, 1vX). *Play it* makes it one of your own spots: you where you stood, each enemy where he
  was, rushing, peeking or holding by what he did next; they can shoot back.
- **Defaults from replays.** *Replay scouting* shows how many rounds each setup won, and *Your defaults* (or *Who
  stands where* for another team): each player's usual spots with the rounds won on each, against the rounds he stood
  elsewhere; a clear difference becomes a hint.
- **Round clips.** *● Clip* in the 3D replay records the view as a video (8 s before the moment to 4 s after) to save
  and share.

## 5.57.0
- **Take a break?** When tonight's games end on 2 losses or more in a row, a push says so, with your win rate after 2
  losses in a row against your usual one (*Account › Notifications › Take a break?*). With the Nexus app, your games
  load as soon as a match ends, so it comes in time.
- **Off-site backup copy.** *Settings › Backups › Off-site copy*: after each backup, a copy goes to another machine
  with rclone (`name:folder`) or scp (`user@host:/folder`). Settings and the health page show the last copy.
- **More health checks.** Server errors (5 or more in an hour is red), failed reports (3 in 6 hours) and the off-site
  copy are on the health page, so the alerts to admins cover them too. Each admin can switch the alerts' bell and
  push off for himself (*Account › Notifications › Server problems*).
- **Faster team pages.** *Day by day*, *Records* and *Roles* keep their numbers until a member's games, the roster
  or the day change.

## 5.56.0
- **Playing now.** With the Nexus app for Windows (*This PC › Show my team when I'm playing VALORANT*), the team's
  online list shows 🎮 while VALORANT runs on your PC, and since when your current match runs. The app only looks at
  when VALORANT's own log file was last written and the newest match ID in it: no game memory, no Riot Client.
- **Warm-up when VALORANT starts.** *This PC › Open my warm-up when VALORANT starts* (off by default): the app opens
  your warm-up the moment the game starts.
- **Sens and crosshair changes.** Nexus keeps each change of your VALORANT sens or crosshair (the app sends them when
  they change) and *Aim insights* shows your 15 games before and after each: ACS, K/D, KAST and headshots.

## 5.55.0
- **Reaction.** *Practice › Game sense › Reaction*: click the moment the box turns green, five tries, the median
  counts; your best, your last 10 against the 10 before, and your sessions.
- **High contrast.** *Account › Look & feel › Contrast*: brighter text, stronger lines, no faint grey; or *like your
  system* (when it asks for more contrast).
- **Win chance in review evenings.** Every kill of a round shows your chance to win the round after it (from the
  players alive and the spike), and the round's biggest swing is marked.
- **Head-to-head.** On *Premier › Division* and an opponent's page: your earlier results against them.
- **Stand-ins by role.** When a starter can't play, the suggested stand-ins also weigh how well they fit his team role
  (Entry, Lurker, …), shown next to each one.
- **Mood and comms against results.** The check-in page shows how often you won when comms and mood were rated 4–5
  and when not, for the team and for each player's own mood.
- **Drills for your role.** *Aim on maps* links the drills that fit your team role (set on Roles, or what your games
  fit best).
- **Tonight's agenda.** The review evening page lists what the week says is worth a few minutes: each starter's
  mistake that keeps coming back, roles that may fit better, and the strat book and playbook changes.

## 5.54.0
- **Rank goal.** *Progress › Rank over time*: pick a rank (and a day if you like); it shows the points to go and how
  many ranked games that is at your pace (your last 20), and per day until the day.
- **Points target.** *Premier › This week › Points this stage*: a target for the stage, as a line on the chart, with
  the points a week so far, the weeks left, what a week it takes, and whether you're on pace.
- **Record book.** *Progress* has your records (most kills, best ACS, K/D and ADR, longest win streak, best daily
  range challenge and range session); *Team › Records* the team's (longest win streak together, biggest win, most
  kills by one of you) and everyone's.
- **Agent to learn, tracked.** On *Roles*, under the agent to learn: your games on it and its KAST, wins and ACS
  against your mains, and when it's ready to play.
- **Day by day for one player** on his *Progress*.

## 5.53.0
- **Answer from the notification.** Availability reminders on your phone or PC have *Yes*, *Maybe* and *No*
  buttons: the answer is saved without opening Nexus.
- **Quiet hours.** *Account › Notifications*: from when until when nothing goes to your devices (it still lands in
  the bell).
- **Log out everywhere.** *Account*: every other session, the Nexus app's keys and your access tokens stop; you stay
  logged in.
- **Access tokens:** for one player or one team only, at most 60 requests a minute each, and more to read:
  `/api/v1/teams/<id>/online`, `/api/v1/teams/<id>/today` and `/api/v1/daily`. The README has a Home Assistant
  example.
- **Export:** your teams' history, your access tokens' names and your players' range challenges are in it too.
- **HenrikDev key check.** The health page shows whether HenrikDev took the key lately (a rejected key is red), and
  *Test the key* asks HenrikDev once.

## 5.52.0
- **Utility over the weeks.** *Progress* shows abilities per round and deaths with no ability used week by week
  (also as a *Progress* card), and from the reports with a replay file how much utility went out before the round's
  first fight. *Ask the coach* knows these numbers and their trend.
- **Callouts in your comms.** The comms page lists, per map, the map's callout names you say (and how often), names
  that only exist on other maps, and the map's callouts nobody said.
- **Comms line → 3D.** Every line of a comms review and every search hit links to that moment of the round in the 3D
  replay (`?round=…&t=…`).
- **Ctrl+K finds more:** your newest reports, the teams' scrims, lineups and comms reviews, and the comms search.

## 5.51.0
- **What changed.** Strat and playbook lines in *Team › History* link to the earlier versions (the strat opens with
  its versions shown).
- **Playbook versions.** Each save keeps the team playbook as it was before (the last 30), with who saved over it;
  look at any of them and restore one (*Team playbook › Earlier versions*).
- **Strat change notices.** When a teammate changes a strat for this week's map, the team gets a push (*Strat
  changes*), at most every 30 minutes per strat.
- **Who came.** The review evening page shows who opened each evening of the last 8 weeks.
- **Review at 21:00?** Next to who's online: plan a review for later today; the team gets a push, answers yes or
  no, and the yes get a reminder 10 minutes before (*Review plans*).
- **Weekly team report.** The Discord report gets the week's changes from the history, the daily range challenge's
  winners and role fits that moved by 15 or more.

## 5.50.0
- **Daily challenge, more of it.** A gun of the day (Sheriff, Phantom, Vandal, Spectre, Operator, Vandal, Guardian
  from Monday), your streak of days in a row, the last days' winners, and a link to watch each teammate's best run
  from above. A push (*Range challenge*) when a teammate beats your score today (once a day), and at 21:30 the day's
  best of the team on its Discord. The challenge is on the team's aim board and counts in the monthly report.
- **Watch your range sessions again.** The last 30 range sessions are kept from above; before you start, pick one of
  your last sessions on the map, or *Where you die on this map* for all their deaths at once.
- **Challenge a friend.** After a range session, *Make a code*: whoever enters the 6-letter code (Aim on maps) plays
  exactly that session, the same map, settings and enemies, and everyone who did sees the table.

## 5.49.0
- **Roles day by day.** *Team › Roles › Day by day*: for every day the team played, per player the agents, the role
  their games looked like that day (the same fit as on Roles, from that day's games), ACS, K/D, KAST, first kills and
  deaths and wins against their own usual, and the one or two things they did clearly differently (first in more,
  far from the team, more trades, …); the day's comms, mood and caller from the check-ins.
- **Which role suits whom.** Per player: the days they played like each role and how those went (KAST, wins, ACS),
  and "may fit better" when they're clearly better in another role than their own (3+ days in each).
- **Role switches** between two players whose roles fit better the other way round, with the numbers behind it,
  and each player's role fit now against 30 days ago.

## 5.48.0
- **Like your system.** The moon button now switches between dark, light and *like your system*, which follows your
  computer's or phone's light or dark mode (also when it changes in the evening). Each device keeps its own choice.
- **Access tokens.** *Account › Access tokens* makes read-only keys for your own scripts (Home Assistant, a stream
  overlay, …): your players and teams, a team's next match (map, time, who's in), a player's newest report and their
  drills this week, as JSON under `/api/v1/`. A token is shown once, can't change anything, and stops when you change
  your password.
- **Team history.** *Team › History* lists who changed the strat book (new, edited, renamed, deleted strats, the
  strats of the week, …), the playbook, the roster (joined, left, starter or sub: also by the nightly Premier sync)
  and roles, and the team's settings and access, with the time. Filter by kind.

## 5.47.0
- **Today's range challenge.** *Aim on maps* has a daily challenge: one minute on the day's map with the Vandal, three
  enemies at once who shoot back. Everyone gets the same map and the same enemies (the n-th enemy of the day comes from
  the same random numbers for everyone), and the table shows the best session today of your players and your teammates
  (kills, then deaths, then time to kill).
- **The range session from above.** After a practice-range session, the results replay it from above: where you went
  and looked, the enemies, your kills and deaths, played 4× as fast or scrubbed with the slider.
- Fix: *Strict stopping* on the practice range (5.35) now really reaches the range (the setting was dropped on the way).

## 5.46.0
- **Who of the team is online.** Every team page now shows the team's people under the title (with the player they play
  as), green when they're online. Someone who hides being online (Account) shows as offline.
- **Review now?** With a teammate online, the button next to them sends everyone online a notification ("Adv wants to
  review together") that opens the review evening, and posts the same on the team's Discord (the weekly-focus webhook).
  At most once every 5 minutes per team.

## 5.45.0
- **Search the comms.** The comms page has a search over every transcript of the team: e.g. `b main` finds each line with
  both words, `"one down"` keeps words together; case and accents don't matter (`uber` finds *über*). Each hit shows the
  map, the round (won or lost), the time in the round and the line, and links to that round's review.

## 5.44.0
- **Utility in the report.** Reports of matches with a replay file have a new *Utility* part: for each player of your
  team, the abilities used per round, the rounds with none, how much came before the round's first fight and the
  deaths with nothing used. Below it a grid, round by round (won rounds green, lost red), with the deaths without any
  ability used marked red. Click a round number to open the round.

## 5.43.0
- **Habits from the coach's findings.** *Practice › Habits* now starts with *What keeps happening in your reports*: the
  same kind of mistake at the same place on the same map (e.g. *Died untraded · Ascent · B Main, 6 of 10 matches*),
  whether it's happening more or less often in your last 5 matches there than before, and a drill for it.
- **Playbook score in the Sunday team report.** With `economy_rules` in the team playbook, the report has a *📘 Playbook*
  part: in how many of the week's rounds the team kept them, against last week, and the rounds that broke one.

## 5.42.0
- **Who's online, for everyone.** The menu now shows *● 3 online* under the logo; a click lists who's online, with the
  teams you share with each. Online means Nexus is open and in front (a page or the app) in the last 5 minutes; a tab in
  the background doesn't count. Before, only admins saw a number on the overview.
- *Account › Show others when I'm online* (on by default): untick it and you're left off the others' list; you still
  see them.

## 5.41.1
- **Tests: no more failing date.** One test (the Sunday team report's week ahead) relied on the built-in Premier stage
  V26A6, whose playoffs ended on 6 December 2026, so it failed on every run from that day. It now sets up a stage around
  today like the other date-dependent tests. Nothing changes in the app: once the stage is over, the week ahead and the
  match days follow the Premier API's next season when HenrikDev lists it.

## 5.41.0
- **A faster test suite.** Tests that ended up asking the real HenrikDev (with the tests' fake key) waited out its
  retry pauses: 50 s and more each without network. The pauses don't sleep in tests any more (the messages still go
  out), and the page-script tests end as soon as they have their answer. Nothing changes in the app.

## 5.40.0
- **German, everywhere.** Every page was checked in German with sample data: about 100 texts that were still English
  are translated (badges, settings, team settings, roles, availability, the monthly report, the quizzes, passkeys,
  comms, …), and German texts with numbers that never showed (their number marker was glued to a word) are fixed.
- **Accessibility.** Every form field now has a name screen readers read out (its label is tied to it), and the faint
  grey text (the version, "Team" and "Player" above the pickers, hints in lists) has enough contrast in the dark and
  the light look. An automatic check (axe-core, WCAG A and AA) finds nothing left on the main pages.

## 5.39.0
- **Security headers.** Every page now carries a content policy: only Nexus's own scripts and styles run, pictures and
  media can come from anywhere (agent icons, thumbnails), no plugins, and no other site can put a Nexus page in a frame.
  Every answer also sends `nosniff`, a referrer policy, a permissions policy (no camera, microphone or location) and
  keeps other windows out. `NEXUS_CSP=off` turns the content policy off if your setup needs that.
- **Dependencies.** The minimum versions of requests, urllib3, Jinja2, Flask and Werkzeug are now past their known fixed
  security issues; `pip install -e .` upgrades an older install. A dependency audit (pip-audit) found nothing open in
  Nexus's own dependencies.

## 5.38.0
- **Who uses the space.** *Overview › Disk* (admins) now lists the space per account (its players' files and reports,
  its uploads, the Nexus app's clips) and per team, the biggest first.
- **Download my data, complete.** The zip (*Account › Download my data*) now also has your aim routines, keys and
  sandbox, and the routines and spots you shared by code; team folders include the team playbook.

## 5.37.0
- **Comms review finds round 1 itself.** Picking the recording and a match in it now fills *Round 1 starts at* with a
  first guess. After transcribing, the review checks the start against the talk (people speak right after kills); when
  the lines fit the kills clearly better elsewhere it says so, and *Use it* lines the review up again, without
  transcribing again. *Round 1 starts somewhere else* does the same with a time you type.
- **Your comms over time.** With two or more reviews, the comms page shows each one's words per round, quiet rounds and
  calls before the first kill, and the last 3 against the ones before. For the whole team: the transcript doesn't tell
  who speaks.
- **Notifications** when a comms review is done (to whoever uploaded it) and when a model comparison is done (to whoever
  started it), in the bell and as a push like a finished report.

## 5.36.0
- **Share an aim routine with a code.** *Practice › Aim › Library*: *Share* on one of your routines gives it a code like
  `ABCD-EFGH` (with *Copy code*). A friend types it under *A routine from a friend* and gets a copy in their own
  routines: its steps, link or KovaaK's code, minutes and what it trains. *Share* again brings the code's copy up to
  date; *Stop sharing* ends it (copies already made stay).

## 5.35.0
- **Practice range: more kinds of enemies.** Besides holding, peeking, strafing and rushing they can now jiggle peek,
  crouch peek, jump peek and swing late (after a wait). Tick them on the range's form.
- **Strict stopping.** With it on, a hit while you're still moving does nothing: stop (counter-strafe) before you shoot.
  The results count the hits you lost that way.
- **Where it happened.** The minimap marks your kills (green) and where you died (red) during the session; the
  results list the callouts where you got the most kills and died most.
- **Crosshair placement in the range.** The results say how far your crosshair was off each enemy when he showed up,
  like the other drills.

## 5.34.0
- **Compare models, more ways.** Two switches under *Compare models*: *each with reasoning off and on* and *each with
  and without the playbook* (at most 6 runs at once). The table shows every variant on its own row, with your 👍
  share for the model next to each. *Make default* on a reasoning variant also sets *Settings › Reasoning*.
- The comparison now gives the coach your playbooks, like a real report does (5.33).

## 5.33.0
- **The team playbook everywhere.** *Ask the coach* (with the section of the map your question names), the weekly
  letter, the team review after a match and the game plans now work from your team's playbook too: advice within
  your defaults and executes, and they say when the facts show the plan wasn't followed.
- **Economy rules checked.** A playbook can have `economy_rules` (in *Insert example*): force only from a number of
  team credits, save after a lost pistol, force the last round of the half. Every report checks your buys against
  them: a round that breaks one shows up as a finding, *against the playbook*, with the credits.

## 5.32.0
- **Utility in the coaching.** With a replay file, the coach now knows every ability cast of the round, not only
  yours. Two new findings: someone *died without having used any ability* in a lost round, and *we took the first
  fight on attack before any of us used an ability* (a dry take). Label them as `utility` in the quality check.
- **Rounds like this one.** A finding that also happened (same kind, same place) in at least 2 of your last 10
  matches on the map says so, e.g. *[also in 3 of your last 8 matches on Ascent]*: the coach then treats it as a
  habit. Kept per player (the last 30 matches).

## 5.31.0
- **Compare models on your own matches.** *Coach › Quality › Compare models* (admins): tick up to three models (the
  ones in Ollama and, with the key, Claude's) and *Compare*. In the background each one coaches every labelled match
  the same way, one after the other, while the rest of Nexus keeps working.
- The table keeps each model's latest result, best first: how many of the labelled issues it found, how much it made
  up, seconds per match and your 👍 share for its reports (5.27), with the best of each column in green and a *Match by
  match* view of where they differ. Compare a new one later and the others' results stay.
- *Make default* switches the coaching to a compared local model; *Stop* ends a comparison after the match it's on.
- From the shell: `nexus eval --model qwen3.8:27b,gemma4:26b` compares them the same way and prints the table.

## 5.30.0
- **One playbook for the team.** *Roster & setup › Team playbook*: write your defaults, executes, setups and economy
  rules once for the whole team instead of pasting them into every player. The coach judges every round of every
  player in the team against it, with the player's own playbook on top (an own playbook that's only a copy of the
  team's is sent once). The job's log says which it got.
- Teammates with their own account who linked themselves to a player of the team get the team's playbook for their
  own player with that Riot ID too.
- The owner and managers change it, everyone in the team reads it. *Use his as the team's* starts from a player's
  own; *Clear his own* empties a player's old copy. *Player & playbook* says when a team's playbook is used and links
  to it; the players' own playbooks stay.

## 5.29.0
- **First person for every agent.** The drills already use the arms of the agent you play; this makes sure every
  agent in a full export gets them: the arms are found wherever the export puts `ShooterGame/Content`, Breach's
  `FP_Breach_New` and the plain one of Pine's three variants included.
- **Idles under the game's own names.** `FP_Core_<kind>_Idle` counts as that kind's idle (Grenade, Rope, …), and an idle
  alone in a kind's folder (`…/Anims/Pistol/`) stands for that kind, so a pistol idle for the sidearms is picked up
  however it's named. Poses and additive layers are skipped.
- **No broken arms.** Arms on another skeleton (most of their skin on joints the idle doesn't move) are left out and
  the drill shows Jett's arms for that agent; they aren't read again until their file changes.
- `nexus build-game` ends with what it built for first person: whose arms, which guns use which idle, and which guns
  still keep the hand-placed gun because the export has no idle for them. Run it once after updating (the arms are
  built again once).

## 5.28.1
- **Security (CodeQL):** the comms page reads the picked recording's length in the browser; the address it loads is
  now checked first and only the file's own local `blob:` address is ever loaded (CodeQL: *DOM text reinterpreted
  as HTML*). Nothing changes for you.

## 5.28.0
- **Comms review: the right match, faster.** The match list now has everyone's matches in the team, not only the
  first player's: each match once, grouped by day, newest first, with who of you played it and *team* when two or
  more of you did (Premier included).
- **Pick the recording first: it finds its matches.** From the time in its file name (Medal's
  "Valorant 2026-12-04 19-00.mp4", OBS and most recorders), or from its length and when it was saved, the page
  marks the matches inside it (✓), picks the first, and says where the picked one starts: "This match started about
  62:10 into the recording". A whole-session recording works: you only look for round 1 near there.

## 5.27.0
- **Where the coach is weak, for you.** A 👎 on a report's line now asks why: *It didn't happen*, *Wrong round or
  player*, *True, but not useful*, *Too vague* or *Bad advice*. The coach is told the reason with the lines to avoid,
  and each vote keeps the report's model, engine and map.
- **Coach › Quality › Your ratings of the coach** (your own players): how many of the lines you rated helped, week by
  week for 8 weeks, why lines didn't help, and the share by kind of line (about you, about the team, key moments), by
  model and by map, with the weakest of them and your latest 👎 (each linked to its report).
- The labels page and the Riot ID check showed their green in the wrong colour: fixed.

## 5.26.0
- **Practice range.** *Aim on maps › Practice range*: walk a real map as long as the session runs (1 to 5 minutes)
  while enemies keep coming in front of you, 1 to 5 at a time, 6 to 30 m away where you can see them. Pick what they
  do (hold still, a wide peek, ADAD at the corner, rush you) and whether they shoot back (Iron to Radiant). Killed:
  the next one comes; too old or too far away: he goes and another comes.
- **Your gun and your sidearm**: 1 and 2, the game's keys (change them under *Options & keys*). Each keeps its
  magazine; switching stops a reload and takes a moment to draw.
- When they shoot back and get you, you're back up at once (a moment's grace) and it counts as a death.
- At the end: your kills, the time to each kill (from when you could see him), accuracy, headshots of your hits and
  deaths, with the usual first-shot, spray and miss facts. Saved per map like the other drills, in your week too.

## 5.25.0
- **Share your spots with a code.** In *Aim on maps › Creator*, *Share* on one of your spots gives it a code like
  `ABCD-EFGH` (with a Copy button). Send it to a friend: under *A spot from a friend* they type it in and get a copy
  of your spot (its map, cover, enemies and where you stand) in their own spots, to play or change. When you change
  your spot, the code gives the new version; *Stop sharing* makes the code stop working (copies already made stay).
- Codes work for anyone on this server. They go with the spot, the player or the account. Wrong codes are limited
  (20 in 10 minutes), so codes can't be guessed.

## 5.24.1
- **The Riot ID is checked when you add a player.** While you type, the form asks HenrikDev and says "Found:
  Name#TAG, plays in EU", "Riot doesn't know this Riot ID" (check the name and the tag) or "this account hasn't
  played a match for a while" (play one, a Deathmatch is enough). A typo can't be saved any more ("Save anyway" for a
  brand-new account HenrikDev doesn't know yet), the name and tag are saved the way Riot writes them, and the region
  is set to the one the account plays in. Changing a player's Riot ID checks the new one. No API key, or HenrikDev
  busy or down: no check, saving works as before.
- **Deleting your account waits for your stats.** While a stats sync, tips or a Premier update of yours is running,
  the page says so, so nothing is written after the deletion.
- **More of the game's first-person idles are found:** FP_Pistol_Idle (or the gun's own, like FP_Sheriff_Idle) for the
  sidearms, FP_SMG_Idle, FP_Shotgun_Idle, FP_Sniper_Idle and FP_LMG_Idle. Sidearms get the game's hold as soon as
  their idle is in `data/game/` and `nexus build-game` has run.

## 5.24.0
- **Delete your own account.** *Account › Delete my account* shows what goes and what stays, then asks for your
  username typed out, your password and, with two-factor login, a code. Deleted: the account, your players with their
  stats, reports, notes and clips, uploaded videos, the Nexus app's clips, aim trainer, keys and sandbox, coach
  conversations, passkeys, devices, notifications and push. The **replay files stay**: one per match, shared by everyone
  who played it. Your notes, strats and lineups in other people's teams stay too (without your name).
- **Teams you own that others use** can be given to one of them on that page: the team keeps its players (they move to
  the new owner's account; one they already have is used instead), plans and history. Or delete it with your account.
- Not possible for the last admin (make someone else admin first) or while one of your reports is being made.
- Deleting a user as admin (Users) and deleting a team now also remove what was left behind: the Nexus app's clips,
  aim and sandbox files, coach conversations, passkeys, reset links, and a deleted team's own files and share links.

## 5.23.3
- **HenrikDev's errors in plain words.** Instead of "HTTP 404 for /valorant/v4/matches/…: [{'code': 23, …}]" a player
  page now says what happened and what to do, e.g. "This account hasn't played a match for a while (or ever), so it
  can't be found in any region yet. Play one match with it (a Deathmatch is enough) and try again a few minutes later."
  Also for a Riot ID that doesn't exist (check the name and tag), a wrong region, a missing or refused API key,
  HenrikDev being busy, down or not answering. The server log keeps HenrikDev's exact answer.

## 5.23.2
- **The arms in your view look less like clay.** Until the game's textures are on the server, the first-person arms
  were one pale colour. They now come in two tones from the game's own mask in the arms' file: dark gloves, skin
  (Jett's fingertips and forearms) lighter. The gun and the arms are lit from over your left shoulder, and the gun
  gets a soft highlight.
- Run `nexus build-game` once after updating: it builds the arms again with that mask.

## 5.23.1
- **No "Gun field of view" any more.** VALORANT doesn't let you change it, so neither does the trainer: the gun is
  drawn with the game's own view (103° across, 4:3 stretched included). A value saved by 5.23.0 or older is ignored.

## 5.23.0
- **The gun held exactly like the game.** In the drills on maps the gun no longer sits at an angle Nexus guessed: the
  game's own first-person arms of your agent hold it, posed by the game's own idle (`FP_Rifle_Idle`), seen from the
  idle's camera. So the place, the angle (straight ahead, not turned in) and the slow breathing sway are the game's,
  and you see Jett's (or your agent's) hands on it. Aiming down sights brings the sights onto the crosshair, each shot
  still kicks it back and up, and it bobs while you run.
- Whose arms: the agent you played in that round (your deaths), the one you picked (your abilities), else the one you
  play most; *Options › Arms* picks another. The gun's field of view now starts at the game's (103° across).
- Rifles and the other long guns use the rifle idle (a gun's own idle first, if the export has one); sidearms keep the
  gun of 5.22 until their idle is there. Without the first-person files nothing changes.
- On the server: export the agents' first-person arms (`Characters/<agent>/S0/1P/Models/FP_<agent>_S0_Skelmesh`) and the
  first-person idles (`FP_Rifle_Idle`, …) into `data/game/` like the other files, then run `nexus build-game` once (it
  also builds the guns again: they now keep their sights and muzzle points).

## 5.22.1
- **The gun in your hand, fixed.** 5.22.0 showed the game's gun far too close, from behind, and melted: models were
  simplified by merging everything within 2 cm, which is fine for a map and junk for a gun. A gun now keeps every
  triangle (the Phantom has about 7,600), gets its magazine on (its own file, on the gun's magazine joint), and sits
  low on the right, turned so you see its side, like the game; aiming down sights brings its sights to the crosshair.
- **Finer agents.** The agents keep up to 20,000 triangles each (from 5,000) and are merged only within 2 mm, so faces,
  hands and hair keep their shape; their light now falls from above as it should (it came from below).
- After updating, run `nexus build-game` once: it builds the guns and agents again.

## 5.22.0
- **The game's own gun in your hand.** In the drills on maps your gun is now the game's first-person model (the same
  file the enemies already hold, from the game's files on the server), not Nexus's box gun. The box gun stays only for
  a server without the game's files, or while the model loads.
- **Enemies look like in the game.** Instead of one solid red, an enemy is a neutral body glowing in your enemy
  highlight colour along his outline (red, or yellow or purple if you play with that). Options: "Enemies in one solid
  colour" for the old look.
- **Fix: "They shoot back" on a server with the game's files.** The enemies read their gun's numbers from the list of
  gun models there, so after their first shot they stopped shooting and did no damage. They fire properly now.
- The models have no textures yet (the export has the shapes, not the skins' pictures), so guns and agents are still
  in one colour each.

## 5.21.1
- **The Nexus app sends your VALORANT settings every hour.** It already read them every 5 minutes and sent them the
  moment they changed; unchanged ones went again only once a week. Now that's every hour, so after an update of
  Nexus (like 5.21's "all your crosshairs") they're there within the hour without touching anything in VALORANT. It
  stays the same two files, read whether VALORANT is open or not: nothing of Riot's is asked.

## 5.21.0
- **All your VALORANT crosshairs in Nexus.** The Nexus app already reads your crosshair from VALORANT's files; now it
  brings every profile you have there, not only the one in use. In the aim trainer's Crosshair panel, "Your VALORANT
  crosshairs" shows them all with a preview: click one to use it (the one in use in VALORANT is marked).
- **Your crosshair in the drills on maps.** The drills draw the crosshair you use in the aim trainer (so the one from
  VALORANT), pixel for pixel like the game, instead of their own small one. It still rides the spray, and with
  "Crosshair shows the firing error" its lines open up. Options in a drill: turn it off for the simple one.

## 5.20.0
- **Aim on maps: the Creator.** Build your own spot on a real map (Aim on maps › Creator): walk the map, aim, and click
  to put a box, a tall box, a wall, or an enemy who holds, peeks, strafes or rushes where you aim; right click takes
  away what you aim at; mark where you stand. Esc to name and save it (up to 8 enemies and 40 boxes and walls a spot).
- **Play your spots as drills.** Each spot plays like the other drills: the boxes block sight, shots and walking,
  peekers hide behind the cover you built and come out one after another, and the enemies shoot back at the rank you
  pick (Gold unless you change it, or "No" for the classic drill). Your times are kept and charted like every drill's.
- The error graph counts only enemies you can see when you shoot (a shot at nobody isn't "your aim").

## 5.19.0
- **Aim on maps: they shoot back.** Pick their rank, Iron to Radiant ("They shoot back" on a drill's card; hold,
  attacking, clearing, entry, retake and post-plant): after their reaction and aim time they fire their gun at you, a
  spray up close and taps further out. How often they hit depends on their rank, the distance, and how fast you and
  they move (running makes you harder to hit, and their own running shots go wide); a rifle headshot still kills. You
  have 150, the screen flashes red when you're hit, and the results show the health you had left when you won.
  "No" keeps the classic drill (they get you after their reaction time).
- **Two more peeks:** strafe (he comes out and ADADs at the corner, stopping to shoot) and rush (he runs straight at
  you).

## 5.18.0
- **Aim on maps: a live error graph.** Bottom left in every drill with shooting: your last shots, each a bar of the
  gun's error (orange: from moving, violet: the spray and the cone) with a blue mark for how far your crosshair was
  off his head, and a green or red dot for hit or miss. On top it counts your misses by why: your aim (the crosshair
  wasn't on him), moving, or the spray. The results show the same split with a tip for the biggest one.
- **FPS meter.** Options in a drill: show frames per second and the 1 % lows (the slowest frames), top right; the
  results add the frame rate.
- **Video settings in the drills.** Render scale (100, 75 or 50 %, for slower PCs), 4:3 stretched (103° across like
  the game: a taller view, stretched wider), and the field of view of the gun in your hand.
- **Your sensitivity from another game.** Aim trainer: "Your sensitivity from another game" turns a CS2, Apex,
  Overwatch 2, Call of Duty, Destiny 2, Fortnite, Rainbow Six Siege, Marvel Rivals, The Finals or KovaaK's sensitivity
  into VALORANT's (the same cm per 360°) and sets it with one click.

## 5.17.0
- **Aim on maps: the guns feel like guns.** Every gun now has recoil and a spray: a rifle's first bullet goes where you
  aim, the next ones climb, then the spray swings left and right while it opens up; stop shooting for a moment and the
  gun settles back to an accurate first bullet. The crosshair rides the spray like in the game. Moving makes your shots
  go wide depending on the gun (SMGs forgive more than rifles, snipers less), crouching helps a little, and pressing the
  opposite key (a counter-strafe) stops you faster than letting go. Aiming down sights tightens rifles and SMGs; a
  sniper is only exact scoped.
- **Your gun in your hand.** A Nexus gun model for every kind of gun (no files from the game): it kicks with each shot,
  bobs as you run, comes up when you aim down sights and dips while you reload. Options in a drill: show it or not,
  left-handed, and a crosshair that opens up with the firing error.
- **What your shots did.** The results show how often your first bullet hit, bullets 2–4, and bullet 5 on (and the
  headshots), and how many of the shots you stopped for came from a counter-strafe. Kept with each run.
- The spray patterns are Nexus's own, made from what's publicly known about the game's guns: close, not identical.
  They're all in one table (`gunfeel.js`) to tune.

## 5.16.5
- **Passkeys, second fix.** Adding one still said "made for a different address" when the reverse proxy didn't pass
  on that the browser uses https. Nexus now always accepts the https address of the host the passkey belongs to
  (safe: only a page really on that host can make the browser sign for it).

## 5.16.4
- Security (CodeQL): a passkey that doesn't check out gets a fixed sentence (another address, too slow, the
  fingerprint/PIN step skipped) instead of the error's own text; the details are in the server log. The comms review's
  "Round 1 starts at" is read with plain string checks instead of a regular expression that could be slow on odd input.
  A test compares the passkey address exactly instead of with `in`.

## 5.16.3
- **Passkeys behind the reverse proxy.** Adding a passkey failed with "The browser's answer didn't check out": Nginx
  Proxy Manager talks plain http to Nexus, so Nexus expected the passkey for `http://…` while the browser made it for
  `https://…`. Nexus now uses the address the browser shows (X-Forwarded-Proto from the proxy). The same fix goes for
  the Discord login's return address and the saved site address used in Discord posts. A failed passkey now says why.

## 5.16.2
- **The Nexus app gets built again.** Since 5.10 moved the tests into folders, the release build of the Windows app
  still looked for `tests/test_desktop.py` and stopped, so 5.10.0 to 5.16.1 have no app download. It runs
  `tests/app/test_desktop.py` now; this version's release has the app (with 5.16.1's "reports open in the app").

## 5.16.1
- **The Nexus app: reports open in the app.** "Open report" (and every other Nexus link that opens a new tab, like
  shared pages) used to open in your browser, because the app sent every new-tab link there. Now Nexus's own links
  open in a second app window; links to other websites still go to the browser. Needs the new app version (it
  offers the update by itself).

## 5.16.0
Internal: the analysis reads its positions from the match timeline. Reports don't change.
- Every match gets one timeline, built once (`timeline.of(match)`). The analysis behind the reports (who was
  isolated at a death, where each team stood at first contact, each player's path through the round, the duel
  angles) now reads its positions from the timeline's snapshot at that moment instead of the raw match data.
  The kill snapshots keep their view angles in the timeline for that.
- Checked: the analysis of synthetic matches (6, 8 and 13 rounds, every player, with callouts) is byte-identical
  before and after.
- Still separate: the replay viewer builds from the replay file's and the recording's paths directly.

## 5.15.1
- Security (CodeQL): the quality-check labels (*Label this match*) are read by splitting at the colons instead of a
  regular expression that could take very long on odd input; lines are cut at 500 characters. A share link that
  can't be made sends you back to the team's settings, never to the address the browser named (open redirect).

## 5.15.0
- **Comms review** (team › *Comms review*): upload a recording of the team's voice chat for a match and the round
  where it starts. The server transcribes it with Whisper (faster-whisper, locally: nothing leaves the server) and
  puts every line into its round: what was called and when, the quiet rounds (fewer than 3 words, and which of them
  were lost), words per round, and in how many rounds a call came before the first kill.
  - Every upload needs the box "Everyone on this recording agreed to be recorded and reviewed" ticked: recording a
    conversation without everyone's consent is a crime in Switzerland (Art. 179bis StGB).
  - The audio is deleted once it's transcribed (unless *Keep the audio* is ticked); the owner or a manager can
    delete the transcript any time.
  - Optional: `pip install -e ".[comms]"` on the server installs faster-whisper (a few hundred MB; the "small" model
    is downloaded on first use). Without it the page says so.

## 5.14.0
- **Passkeys** (Account › *Passkeys and Discord*): log in with Windows Hello, a fingerprint, Face ID, a phone or a
  security key: no username, no password, no code (the passkey is the second factor itself, and it can't be
  phished). *Log in with a passkey* on the login page. New dependency: `webauthn` (installed by `pip install -e .`).
  The passkey belongs to the site's address (Settings › Discord app › site address, else the address you opened).
- **Log in with Discord**: Settings › Discord app › *Client secret* (and the redirect shown there, under OAuth2 ›
  Redirects in the Developer Portal). Each person links Discord once under Account; after that *Log in with Discord*
  works (two-factor still asks for its code). Nobody gets an account by Discord alone. Linking also fills in the
  Discord ID for the team's buttons if it was empty.
- **Public player card** (Account › Public player card, per player): roles, agents, maps, recent form and K/D at a
  secret address, to link in LFT posts. Off until the player turns it on; *New address* or *Turn it off* any time.
- **Tryouts** (team › *Tryouts*): candidates with Riot ID and role, notes from each trial scrim, and every member's
  vote (yes / maybe / no). *Add as a player* makes a player profile, so his games load like everyone's and his
  numbers show on the board. The owner accepts, declines or removes.
- **Season recap** (team › *Season recap*): a card per player (games, wins, K/D, ACS, most played agent, best map,
  how much his ACS rose, first kills) and the team's lines (most games, best K/D, most improved), for this stage or
  the last 4/8/12 weeks. Made to screenshot; *Post to Discord* sends the summary to the team's channel.

## 5.13.0
- **Alerts when something breaks** (Server › Health, on by default): a health check that's red twice in a row (disk
  almost full, backups failing, background work or the worker stopped, no match data key…) sends every admin a
  notification and, with the mail server set up, an email. One more when it's fixed; never more than one per problem.
- **The Discord bot in German** (team ⚙ Settings › Discord bot › *The bot's language*): its posts, answers and buttons
  (Ja / Vielleicht / Nein…). Names and maps stay as they are.
- **Check-in from Discord** (same card, *Check-in after a match*): 2 hours after each match day's start the bot asks
  for comms and mood, 1 to 5, a button each. Each player answers for himself (linked with /me); the answers go into
  the team's check-in and show on the match there once it's imported.
- **Status for a dashboard** (team ⚙ Settings): a secret link that returns the next match or practice as JSON (day,
  time, map, how many said yes, who hasn't answered), for Home Assistant, a tablet on the wall or a stream overlay.
  A new link replaces the old one; *Stop* turns it off.
- **Share links** (team ⚙ Settings › *Share links*): a read-only page with the call cards (each step's call, every
  agent's job, the notes) of one strat, all the strats on a map, or the boards prepared against an opponent. For a
  stand-in or a coach without an account; the list shows how often each was opened, and *Stop* ends it.

## 5.12.0
Data: one database, changed by numbered migrations. Nothing changes in what you see.
- **Numbered migrations** (`nexus/web/migrations.py`): the database records which migration it's at; each new one runs
  once, in order, in a transaction (a failed one changes nothing). Migration 1 is everything up to 5.11 (the checks
  that used to run on every start), so any older database comes up to date.
- **Practice files in the database** (`nexus/docstore.py`): the aim trainer, sound, callouts, badges, role and agent
  quiz files of every player, the team aim routines, aim board and sandbox, and your own routines and scenarios used
  to be loose JSON files guarded by locks in each module. They're now rows in the database (one statement per save:
  no half-written files, no lock collisions between the site and the worker). Each file moves over by itself the
  first time it's read and stays next to it as `<name>.moved`. Exports still contain them; deleting a player removes
  them. The match cache, reports, scouting and review-evening folders stay files (they're listed folder by folder).

## 5.11.0
The coaching core, rebuilt around checked facts. Nothing is removed: the round-by-round coaching stays the default.
- **One match timeline** (`nexus/timeline.py`): rounds, kills, plants and defuses, and every player's positions, each
  sample marked with where it came from and how much to trust it (the replay file and HenrikDev's kill snapshots
  1.0, the minimap in the recording 0.6). Adapters fill it from the match data and from the replay file or the VOD.
- **Findings**: code checks every round for what likely cost it: our first death of the round, deaths nobody traded
  within 5 seconds, deaths with no teammate within 18 m, a lead thrown (a player up or more and lost), plants lost,
  retakes not made with the players for it, and full buys lost to an eco or force. One finding per moment, numbered
  F1, F2…, each with the round, the time, the place and the numbers. Every report lists them: in a new section on
  top, and in each round under *What the data shows*.
- **Findings first** (Settings › Model › *How the coach works*): instead of a model call per round (about 25), one
  call ranks the findings, links them into 2–5 issues and writes what to do and practise. Every issue has to cite its
  findings; code throws away any that cites none, takes the rounds from the findings (not the model), and only allows
  "solid" with 3+ findings in 2+ rounds. The report says how many claims were dropped.
- **Quality check** (Coach › Quality): label your own matches (*Label this match* on a report's job page: one line per
  thing that cost rounds, e.g. `7, 12: untraded: our entry died alone on B`). Nexus then counts how many of them the
  findings and the coaching find, and how many claims were made up. *Run the check now* does the findings in seconds;
  `nexus eval --data data` (or `--model NAME`) runs the model too, so models and prompt changes can be compared with
  numbers.

## 5.10.0
Groundwork: faster tests, a written spec, and coaching jobs that survive a restart of the site. Nothing changes in
how Nexus looks or what it does.
- **AGENTS.md**: what Nexus is for (after a match, tell the team which decisions cost rounds and what to practise),
  what belongs to the coaching core and what's built around it, the hard rules (ban safety, the game's files, versions,
  German), and the checks before a change is done. CONTRIBUTING points to it.
- **Tests by area**: the 122 test files moved from `tests/test_448.py`-style names into `tests/<area>/` (`core`,
  `coach`, `replay`, `training`, `team`, `accounts`, `app`, `ui`) with names that say what they check. Shared
  fixtures are in `tests/conftest.py`, shared helpers in `tests/helpers.py` (they used to be imported from
  `test_web.py`).
- **The suite runs in about 7 minutes instead of 30+**: the synthetic match and VOD (about 30 s to build) used to be
  built again for every test file; now once, cached by the contents of `synth.py`, and copied per file. The slowest
  tests are marked `slow` (`pytest -m "not slow"` for a quick loop). CI's timeout is down from 45 to 30 minutes.
- **`nexus worker`** (optional): with `NEXUS_WORKER=external` on the web app, a second service runs the coaching jobs
  and the scheduled work (letters, syncs, reminders, backups, Discord). Restarting the site then never stops a coaching
  run, and stopping the worker lets a running job finish first. `deploy/nexus-worker.service` and the README
  (Run it permanently) have the setup; the health page shows whether the worker checks in. Without the variable
  everything runs in one process as before.
- Tests: the match-day ping test sent the ping "by hand" for the next real Premier match day, so it failed in a week
  without one (the playoffs, a break). It accepts both now.

## 5.9.1
- Tests: the team report test expected a regular Premier match in the coming week; in a playoffs week (like now) the
  day is called *Playoffs*, so it failed on GitHub. Both count now. Nothing changes in Nexus itself.

## 5.9.0
- **Email on a login from a new address**: when an account logs in (website or Nexus app) from a network it has never
  logged in from before, its email gets a short note with the time, the address, the browser and how ("Not you? Change
  your password", with the link). The same IPv4 /24 or IPv6 /64 counts as the same network, so a home line's changing
  address doesn't trigger it. The mail is sent in the background, so the login doesn't wait for the mail server.
  - Needs the mail server (Settings › Email) and an email under Account. Each user can untick it under Account ›
    *In-game name and email*; it's on by default.
  - It compares with the security log (5.8), so the first login after the update never sends one.

## 5.8.0
- **Security log** (Users › *🛡 Security log*, admins): every login (with a password, a two-factor code, a backup code
  or the Nexus app), wrong passwords and codes, lockouts, two-factor turned on or off, new backup codes, password
  changes and resets, reset and invite links made and used, new accounts, the Nexus app connected, admin rights given
  or taken, accounts disabled. Each with the time, the account and the address it came from (behind the reverse proxy:
  the real one it passes on).
  - The newest 500, filtered by *Failed and locked*, *Logins*, *Account changes* or *Links and new accounts*, and by
    person (click a name).
  - On top: logins and failures in the last 24 hours, and the addresses most failures came from.
  - Kept for half a year.
- **Admins need two-factor login** (same page): an admin without it can only set it up or log out until he has, and
  the Nexus app's login refuses him. While it's on, admins can't turn their own off; another admin can, for a lost
  phone. You can only switch it on once you have two-factor yourself.

## 5.7.0
- **Players link their Discord account themselves**: no more Developer Mode and copying user IDs.
  - Someone Nexus doesn't know yet who presses Yes / Maybe / No gets a private "Which player are you?" menu with the
    team's players nobody has linked. Picking himself links him, saves the answer he pressed, and updates the counts
    in the message.
  - `/me` in Discord does the same at any time, or shows who you're linked to, with *That's not me* to undo it.
  - With a team role set (team ⚙ Settings › Discord bot), only people who have the role can link themselves. A player
    somebody is already linked to isn't offered; the owner can still change every ID on Premier › Availability ›
    Discord IDs.
- **New bot commands register on their own**: when an update brings a new command (like `/me`), Nexus adds it to each
  linked server within a few minutes. No need to press *Save and set up the commands* again.

## 5.6.0
- **Two-factor login** (Account › *Two-factor login*):
  - Turn it on by scanning a QR code with an authenticator app (Google or Microsoft Authenticator, Aegis, 1Password,
    Bitwarden…) and typing one code. You get ten backup codes, each usable once, shown only then.
  - Logging in then needs the 6-digit code after the password (or a backup code). A code never works twice, and one
    30-second step of clock drift is fine.
  - Five wrong codes end the login attempt; ten wrong codes for one account within 15 minutes lock its code step for
    15 minutes, wherever they come from.
  - A password reset link (email or the admin's) sets the new password but doesn't log in: the code is still needed.
    The Nexus app's login API asks for the code too.
  - New backup codes need a code; turning it off needs the password and a code. Turning it on or off logs out the
    other devices.
  - The admin can turn it off for someone who lost his phone and his backup codes (Users › the user), and the users
    list shows who has it on.
  - New dependency: `segno` (pure Python) for the QR code, installed by `pip install -e .`.
- **Reminders ask again**: a reminder to those who haven't answered can repeat every 6, 12 or 24 hours (up to three
  times) until everyone has answered or the day starts. If Nexus was off, a missed repeat goes out once, not several
  times. The quick-start preset "2 days before, to those who haven't answered" now asks again every 12 hours.
- **Remind the ones who haven't answered** (Premier › Availability) works with the Discord bot alone, without a
  webhook, and then comes with Yes / Maybe / No buttons for each day that's missing answers.

## 5.5.0
- **Setup wizard** (`/welcome`). It opens after a new account is made, and from Home's *Getting started* or
  Account › Help. The steps, each one skippable and ticked when done:
  - your account: in-game name and email;
  - your player;
  - your team (create it right there);
  - invite your teammates (team owners);
  - the role and agent quiz;
  - the Nexus app;
  - notifications.
- **Invite links**:
  - In the team's ⚙ Settings › *Invite links* (or in the wizard), make a link for each player without an account and
    send it however you like.
  - Opening it, he picks a username and password (and an email if he wants). His account is then linked to his
    player and the team. Signups don't need to be open for that.
  - Someone already logged in links his existing account instead.
  - A link works once, for two weeks. A new one stops the old one.
- **Forgot your password?** on the login page:
  - With an email server set (Settings › *Email*: any SMTP server, with *send me a test email*), Nexus mails a reset
    link to the email in the person's Account. The link works once, for an hour.
  - The page answers the same whether the account exists or not, and asks are limited per address.
  - Without email, the admin makes a reset link on the user's page (Users) and sends it himself.
  - Setting a new password logs out every other device.
- **Email in Account**, used for nothing but the reset link.

## 5.4.0
- **Better role quiz questions.** Concrete situations instead of general ones, for example:
  - the team goes A on Ascent, where are you at the first shot;
  - round one on Bind, where do you stand;
  - your entry dies, where was your crosshair;
  - their Operator holds a long angle;
  - 30 seconds and nothing on your site;
  - you hear steps behind the team.

  There are 37 situations. A run still asks 20: six broad ones first, then the ones that best tell apart the roles
  your answers lead to. Answers from older runs still show their result.
- **Why each pick, in the comps at a glance** (team page): under every agent a word says where it comes from:
  main role, starter agent, your pool, map rule or comfort. Hovering it shows the full reasons, as in the map's
  details.

## 5.3.3
- **The tests on GitHub finish again.** The suite grew to about an hour on one core, so the pytest checks were
  cancelled at their 30-minute limit on every pull request. They now run on all the runner's cores (pytest-xdist,
  `-n auto`, each test file on one worker) and may take up to 45 minutes.
  - Locally: `pip install -e ".[dev]"` brings pytest-xdist, then `pytest -n auto`.

## 5.3.2
- **Only the player himself takes his role quiz and agent quiz.** Before, the team's owner could take them for
  every player (all players belong to his account), which made no sense.
  - Now a quiz can only be started by the account linked to that player: in the team, or by the in-game name in
    Account matching his Riot ID.
  - Everyone else sees his result read-only, or "hasn't taken it yet".
- **Better agent quiz questions.** Concrete situations instead of general ones: the round start, a 1v1, a 1v2
  clutch, a retake, the post-plant, an eco round, healing, the Operator.
  - Each agent role also has its own: duelists get asked how they go in, what they do after the opening kill and
    their ideal ultimate. Initiators get asked what they do before the hit, after their recon finds two, and what
    utility means to them. Controllers get asked how they smoke an execute, what they do after, and their defense
    smokes. Sentinels get asked about their setup, a five-man rush, and their job on attack.
  - 16 questions, about 4 minutes, only from the roles you play. After four broad ones, each question is the one
    that best tells apart the agents your answers lead to.
  - A new trait for slowing, stalling and stunning (Viper, Killjoy, Deadlock, Vyse, Veto, Astra, Tejo, Miks…).
  - Tested by simulating answers: for every agent, someone answering like it gets that agent in his top 3, and in 18
    of 29 cases on top. Close look-alikes, like Killjoy, Deadlock, Vyse and Veto, end up near each other.

## 5.3.1
- **Miks in the agent quiz.** His profile comes from the guides at his release (March 2026):
  - smokes placed from a map targeter (Waveform);
  - M-Pulse, which concusses enemies or heals teammates;
  - Harmonize, a combat stim for him and a teammate;
  - Bassquake, an ultimate that knocks back, deafens and slows.

  So he fits answers about smoking from far, utility for the team and healing.
- Miks is also a Controller in the offline agent list, used when valorant-api.com can't be reached.
- The comp styles know him too: a strong fit for utility executes, medium for aggressive, low for defensive.

## 5.3.0
- **Which agent suits you?** (Performance › *Which agent?*, or *Next: which agent?* under the role quiz's result):
  14 questions, one at a time in a shuffled order, about 3 minutes.
  - The questions ask what you want your agent to do: go in first, move fast, use utility for yourself or the team,
    get info, hold a site, smoke from far or with walls, lineups, flashes, healing, the Operator, lurking, post-plant,
    how complicated it may be, how you win duels.
  - You can tick several answers, which share the question's points like in the role quiz.
  - Every agent has a profile of what it's good at, and the agents that match your answers best come first.
  - The suggestions only cover your agent roles: the team's Main / Also from the Roles page, else your team role,
    else the role quiz's result, else all.
  - Each agent shows why it fits and your games on it. The score is 80 % answers and up to 20 for games.
  - New agents Nexus has no profile for yet are listed without a score.
  - *Ask the coach about it* asks which one to learn first and how to start.

## 5.2.0
- **Restore test for backups**: after every nightly backup, Nexus reads the whole archive back and lets SQLite check
  its database. It counts the accounts, players and teams in it, so a backup that couldn't be restored shows up the
  next morning.
  - Settings › Backups shows the result and has *Test the newest backup*. Each backup in the list can be downloaded.
- **Health** (Overview › *Health*): everything that has to work, in one list, each with what to do:
  - background work running, the HenrikDev key, disk space;
  - last backup, backups on the same disk as Nexus, the restore test;
  - failed jobs, ffmpeg, push notifications, the local model.
  - **`/healthz`** for Uptime Kuma or any monitor: `200` while nothing is broken, `503` when something is. It shows
    no details without logging in.
- **Export**:
  - **Download my data** (Account › Help): one zip with your players and their files, your reports' data, the
    teams you own (without their Discord keys) and your notifications.
  - **Export everything** (Settings › Backups, admins): a fresh backup, downloaded.
- **Team managers**: in a team's ⚙ Settings › *Teammates with access*, each person can be *Can view* or *Can
  manage*. A manager changes members, maps, strats and settings like the owner. Deleting the team and choosing
  who has access stay with the owner.
- **Clean up the match cache** too (Overview › Storage). It's not ticked by default: deleted matches are loaded
  again from HenrikDev when needed.
- Already there before this version: several teams per account (the team picker at the top of the menu), nightly
  backups to a NAS folder (4.5), and cleaning up old videos and clips (5.0).
## 5.1.1
- **Role quiz: several answers per question.** Tick one, or several when more than one fits you, then *Next*. The
  ticked answers share the question's points, so ticking more doesn't count more.
- Fixed: on the team's practice plan, *Drills this week* squeezed each player's name and drill into a column a few
  letters wide. The cards use their full width again.
- Fixed a CodeQL alert from 5.1.0 (*DOM text reinterpreted as HTML*). The keyboard shortcuts took their addresses
  from the page. They're now built in the script from fixed paths and the team's and player's numeric IDs.

## 5.1.0
- **Getting started** on Home: the seven things to set up once, each ticked by itself when Nexus sees it done.
  - Your player, the HenrikDev key (admins), a team, the Nexus app, notifications, a first report and a first
    practice session.
  - The next step is marked. *Hide* puts it away; Account › *Help* brings it back.
- **Keyboard shortcuts**: `g` then a letter opens a page of the team and player you're looking at.
  - `h` Home, `t` Today, `m` matches, `s` stats, `a` aim trainer,
    `c` coach, `w` this week, `v` availability, `b` strat book, `e`
    review evening, `i` notifications, `r` recording check.
  - `?` shows the list. Pages with their own keys keep them (strat editor, drills, aim trainer, 3D maps,
    replays, match screen, quizzes).
- **Printing any page** gives a clean sheet: no menu, no buttons, dark colours turned light, and cards aren't cut in
  half between pages. Useful for the brief, strats, the team letter and player cards.
- **Phones**: every page was checked at phone width. Today's 28-day streak strip ran off the screen; it wraps now.
- Already there before this version: the search (Ctrl K or /), the notification bell (4.92) and the phone layout
  with its menu drawer.

## 5.0.0
- **Highlights cut by themselves**: when a report with video is done, its aces, 3k and 4k rounds, won clutches and
  opening kills that won the round become clips. They're at the top of the report, with ▶ to watch the moment and
  *⬇ clip* to download it.
  - Reports from 5.0.0 on (older ones don't have your own kill times on the video).
  - It can be switched off in Overview › Storage.
- **Recording check** (This PC › *Recording check*): is everything set for the next match?
  - It covers the app running and up to date, uploading on, Medal's folder found, a full session recording lately,
    recordings that couldn't be used and why, the last uploaded match, and Medal's folder getting big.
  - Each point that isn't fine says what to do. The Nexus app sends its status for it every few minutes (versions,
    folders found, the last recording and upload; nothing else of the PC).
- **The app on the team page**: one line per player. It shows whether the app is running, its version, and
  whether recording is fine or what isn't.
- **Storage** (Overview › Disk › *Clean up old videos and clips*, admins):
  - What takes space, and deleting uploaded match videos, cut clips, unused videos from the app and unfinished
    uploads older than 3 to 90 days. Reports, stats, strats and replay files are never deleted there.
  - It can also run by itself once a day.
- **The app deletes old Medal recordings** if you want (This PC › Medal): session recordings a few days after their
  matches were uploaded. It's off unless you pick a number of days. Recordings it skipped and Medal's own clips are
  never touched.
- Already there before this version: notes at a moment of the video (the report's playback, since 4.20).
- Not built: the app for Mac and Linux. VALORANT and Medal only run on Windows, so there would be nothing for it to
  read.
## 4.99.1
- **The role quiz takes about 5 minutes now**: 20 questions, one at a time, from a bank of 39 instead of the same 8
  for everyone.
  - The first six are broad ones, picked at random.
  - After that, each question is the one that best tells apart the roles your answers lean to so far, plus roles
    it hasn't asked enough about. So when you answer like an entry and a teammate like a support, you get different
    follow-ups. Taking it again gives a partly different set, and the answers come in a shuffled order.
  - The new questions cover peeking, trading, holding a site alone, ecos, the Operator, late-round calls, retakes,
    post-plants, comms, reviews, practice, risk, timing and rotating.
  - The score for a role is measured against what the asked questions could give it. So a role isn't ahead only
    because it came up more often.
  - The result says when your top roles are close. *Previous question* goes back one, *Stop* drops the run.
  - Answers from 4.99 still show their result.

## 4.99.0
- **Which role suits you?** (Performance › *Which role?*): eight questions about how you like to play (where you are
  when the round starts, comms, clutches, utility, defense…).
  - The answers are put together with what your games show (the team-role scores) and what your team is missing.
  - The result ranks Entry, Second entry, Lurker, Anchor, Support, IGL and Operator, and names the agents that fit
    the top role and the numbers to watch in it.
  - *Ask the coach about it* opens the coach with the question already written.
- **Badges** (Performance › *Badges*): bronze, silver and gold, worked out from what you do. Nothing to tick.
  - They cover days in a row, practice days, aim trainer rounds, drill sessions on the maps, maps walked with every
    callout, lineups, goals reached, games and review evenings.
  - Each shows how far it is to the next level. A new level lands in the bell.
- **Player cards** (team › *Player cards*): each player at a glance. It shows ACS, K/D, headshots, best agents and
  maps, the team roles their games fit best and least, what to watch and their badges.
- **Team letter** (team › *Team letter*): like each player's Monday letter, for the team.
  - It covers last week's Premier matches, the review evenings and what came up, each player's practice days and
    streak, the strat of the week, and the next days with who hasn't answered.
  - *Post to Discord*, or every Monday at 10:00.
- Already there before this version: personal goals (Habits) and where you stand against your rank (Rank & progress).

## 4.98.0
- **Nexus as a Discord app (a bot)**, for what webhooks can't do. Set it up once in Settings › *Discord app* (the steps
  are on the page). Then, per team, ⚙ Settings › *Discord bot* (server, channel, the team's role) and *Save and set up
  the commands*.
  - **Yes / Maybe / No buttons** come under the reminders, the match-day ping and *Ask in Discord* (Premier ›
    Availability). Pressing one saves it for whoever pressed it, using the Discord ID on the team page, and the
    message updates with the new counts.
  - **Slash commands:**
    - `/next`: the next match or event, with the buttons.
    - `/availability`: the next five days, with buttons for each.
    - `/strat <name>`: a strat's calls and jobs, with the link.
    - `/prep <opponent>`: the boards prepared against a team.
  - Without the app, everything keeps going through the webhooks as before.
- **Role pings:** with the team's role set, reminders "to everyone" ping the role (also through the webhook).
- **Boards ready against every opponent:** Nexus drafts the boards against every scouted team ahead of time, once a
  day.
  - *Strat book › Prepared against*: pick the opponent before the match, open the boards, *Send to Discord* (the list
    with links).
  - *Draft again* makes the untouched ones new; the ones you edited stay.
  - *Prepare now* does it right away. It can be switched off.
  - These boards stay out of the map lists, so the strat book doesn't fill up.
  - Drafting against one team by hand works as before.
- Already there before this version: the Premier match review posted after each match, the weekly drill leaderboard,
  and strat pictures per step from the editor.

## 4.97.2
- **A main agent role now wins in every comp mode.** With *Most comfortable*, the head start for the main role was
  far smaller than the points a mode gives for many games on an agent. So a player with Duelist as Main and lots
  of Clove games still got Clove, and the team ended up without a duelist.
  - The agent roles are now applied last, after the mode has scored the agent. So no mode (and no agent pool on the
    comp sheet) can undo them.
  - Main now decides: an *Also* role is only used when all his main role's agents are taken. *Won't play* on the
    comp sheet still wins over Main.
- Two tests failed since 4.97.1: the kept Premier schedule didn't notice when the built-in stage changed, which
  the tests do. The built-in stage is part of what's kept now. On a running server nothing changes (that stage
  only changes with an update, which restarts Nexus).
- *Ask the coach* under a round: a finished answer could rarely look done but not show until the page was reloaded.

## 4.97.1
- **Faster pages:** Home went from ~145 ms to a few ms of server time on a slow disk; every other page is faster too.
  - The database connection stays open per thread instead of being opened and closed for every query (each close
    waited for the disk).
  - With WAL, a commit no longer waits for the disk (`synchronous=NORMAL`). After a power cut the last few seconds of
    changes can be missing; the database is never damaged.
  - Home saves your visit time at most every 5 minutes instead of on every load, and counts jobs without loading them.
  - The Premier schedule (sidebar and Home) is read and built once per day and season file instead of on every page.

## 4.97.0
- **Points this stage** (Premier › This week): the Premier points as a line over your reviewed matches, using Riot's
  rule.
  - A win is 100 and a loss 25. Two matches a week count; a third shows faded as not counted.
  - The dashed line is the 600 points for the playoffs. Hovering over a point shows the match.
  - Next to the line is Riot's own number. Nexus keeps it once a day from the Premier sync, so the stage has its real
    history too.
- **Season review** (Premier › This week › *Season review*): the stage at a glance.
  - The record, points, place in the division and the best map.
  - Every map won and lost, and the strats that worked and didn't (from the rounds tagged in review evenings, 3 or
    more each).
  - What kept coming back in the stage's review evenings, and every match.
  - *Post to Discord* sends it as one message.
## 4.96.2
- **Agent roles as Main or Also** (team › Roles › *Agent roles each player plays*). Each role is now *–*, *Main* or
  *Also* instead of a tick.
  - In 4.96.1 every ticked role counted the same, so someone with Duelist and Controller ticked still got the
    Controller he has the most good games on.
  - Now the comps give a player his **main** role first, even when his games say he's better on another one. *Also*
    roles are allowed, without that head start.
  - Roles ticked in 4.96.1 count as Main: set the backup ones to *Also*.
  - From the team role: the first agent role is Main, the second Also (Entry = Duelist, also Initiator).
- The Roles page says what the fit numbers are: how someone plays *now*. They're low for a new role while the team
  reshuffles; the comps follow what you pick, not the numbers.

## 4.96.1
- **The comps follow the agent roles each player plays.**
  - Before, the team roles (Entry, Anchor…) didn't reach the comp maker at all. It picked purely by stats, so an
    Entry with many Clove games still got Clove.
  - Now team › Roles › **Agent roles each player plays** has a Duelist / Initiator / Controller / Sentinel tick for
    every player. Comps, drafts and the comp sheet only give a player agents of his ticked roles.
  - Nothing ticked: it follows his team role. Entry = Duelist or Initiator, Second entry = Initiator or Duelist,
    Anchor = Sentinel or Controller, Support = Initiator or Controller, Lurker and Operator = Sentinel or Duelist.
    IGL (when it's his only role) = Controller or Initiator. Flex or no role = any agent.
  - Someone with fewer than two played agents in his roles gets the easy agents of those roles suggested, marked as
    such.

## 4.96.0
- **Kinds of strats:** each strat is an execute, a default, a fake, a post-plant (attack), a setup, a retake or a stack
  (defense), or anti-eco. It's guessed from the name and side; set it on the strat's card or in the editor.
  - The strat book filters by kind.
  - Each map shows how many defaults, executes, retakes and post-plants it has.
- **Jobs per agent** (editor › *Kind and jobs*): one line for each agent on the board, for example "Sova: recon A main
  at 1:30, then trade". The board's own saves never touch them.
- **Strat quiz: know your job** (strat book). It asks "A Split, Sova: what does Sova do?" with four of the jobs to
  choose from, per map or all maps. *Who knows the strats* shows each person's score.
- **Call cards:** every strat of a map on one page, with the call per step and the jobs. It has a *Print* button and
  works on a phone.
- **Retake boards:** *Make retake boards* makes a board per site of a map. Each has the steps info, utility, entry and
  defuse, with the site marked and the calls to fill in.
- **Strat of the week:** one strat to drill this week, on the strat book and the practice plan ("run it 5 times in a
  custom"). Pick it yourselves, or let Nexus suggest one: on this week's map, the one you ran least in review evenings.

## 4.95.0
- **Practice streak, counted by itself:** every day you practised counts, whatever it was: aim trainer rounds, drills on
  the 3D maps, the sound trainer, the callouts quiz, or a day ticked under Training. *Today* shows the days in a row,
  the best run and the last 28 days, and so does the home page.
- **Sens finder: a fresh mix every time.** It used to play the same parts every session (flicks and tracking, or
  close/far flicks and close/far/reactive tracking).
  - It now draws them from 17 parts, adding wide flicks, up and down, mid flicks, spider, head switches, reflex,
    moving targets, micro corrections, and smooth, small-target, jumping and orbit tracking.
  - It always takes a close and a far flick part, then tracking. The quick finder has 3 parts per round, the 15- and
    30-minute ones 6.
  - The mix stays the same in every round of one session, so the sensitivities still compare. The start screen says
    what this session's mix is.
  - Each part's own best sens is kept and shown as before.
- **Monthly report** (Practice › Today › *Monthly report*): one month next to the one before, with ‹ › to go back.
  - **Practice:** the days practised, a calendar of the month (darker means more kinds of practice that day), and
    what you did on how many days.
  - **Matches:** win rate, ACS, K/D, headshot %, ADR and first kills minus first deaths, each marked better, worse or
    the same.
  - **Aim trainer:** the scenarios whose median score went up or down the most (3 rounds or more in both months).
  - **Drills on the maps:** the median per kind of drill (hold, entry, retake, walk the map…).
  - **Got better / Didn't** at the top, as a short list.

## 4.94.0
- **Map prep on the real map** (Practice › Aim on maps › *Map prep*, also from Today and the match screen). About 10
  minutes in the 3D map, one drill after the other:
  1. **Walk the map:** each rep names one of the map's callouts ("Go to B Main") and you walk there with your keys. It
     counts the moment you're in it. The name stays on the screen, so there's nothing to read against the clock.
     - After 20 s it shows on the minimap. After a minute you're put there and the rep counts as missed.
     - Each rep starts where the last one ended, so it's a walk through the whole map.
     - At the end you see the time to each callout.
  2. **Hold** its two most played angles, **enter** its most played site, a **retake** and a **post-plant**, all from
     your replays on that map.
  3. **Your lineups** there, if you saved any.
  Maps without replays get the walk only. *Only walk the map* starts just that.
- **The old map prep is gone:** the trainer's "Map prep" (one taps and boxes in front of you with a callout to react
  to) and the *Map angles* scenario. Old runs still count; the trainer now points to the map prep on the map, and its
  old link goes there.

## 4.93.0
- **Match analysis in the review evening**, under the rounds, worked out from the match data (kills with everyone's
  position at that moment, plant, defuse, utility per round). Round numbers jump to the round.
  - **Round timeline** (next to the kills): one lane per player, theirs too. It shows first contact, kills, the
    death and how long they were alive, with the plant and defuse marked.
  - **First deaths:** who of you died first how often (and in what % of rounds), where (the callout), against which
    agent, and how many of those rounds were lost. The opening duels won and lost.
  - **Trades:** for every death of yours, whether it was traded within 3 seconds, per player and for the team. For
    each untraded death, the nearest teammate alive and how many metres away, in red when over 15 m ("nobody there
    to trade").
  - **Ultimates:** the rounds each player used the ultimate, and the rounds it was probably ready but not used.
    - Points count kills, deaths, plants and defuses since the last ultimate. The orbs aren't in Riot's match data,
      so it was often ready even earlier.
    - "Probably ready" means 9 points or more: no ultimate costs more than 9.
  - **Clutches:** every 1vX, yours and theirs, with who, against how many, from when, and the outcome.
  - **Compared:** this evening against the team's last three, covering opening duels, untraded deaths per round and
    every round tag, each marked better, worse or the same. *Keeps coming back* lists what showed up in three of the
    evenings or more.
- **Into the practice plan:** a player who dies first in 20 % of the rounds or more (4+ rounds) gets a *first-death
  check* item, and a team that trades under 40 % of its deaths gets a *trade drill*. Both come with the numbers, after
  the items from the marks.
## 4.92.1
- **Playoff days stay in availability when the playoffs are out of reach.** 4.89 took them out once 600 points
  couldn't be reached any more. Now they stay as columns marked **Playoffs (not qualified)**, so everyone can still say
  whether they'd play that day, in every view (week, season, calendar). The stage's banner says why.

## 4.92.0
- **Reminders, as many as you want** (*Premier › Availability › Reminders*). Each one has:
  - **For:** matches, Premier practice, team practice and/or scrims & training.
  - **When:** an amount of minutes, hours or days before ("2 days before", "30 minutes before"), or a time some days
    before ("the day before at 18:00", "on the day at 12:00").
  - **To:** those who haven't answered, everyone, or those who are playing.
  - **Where:** Discord (pinging those with a Discord ID) and/or Nexus (the bell, push, Windows notifications).
  - **Your own line**, if you want one ("warm up in DM 30 min before").
  - Every message has the **link to the availability page**, opened at the right week.
  - Three quick-start presets, *Send now* (for the next day it's for), *Pause* and remove. It fires once per day, in
    the 5-minute check after its time, until the thing starts; adding one never fires it for times that have already
    passed.
- **My usual days:** each player sets what they are on each weekday ("I can always on Thursdays"). It counts wherever
  they haven't answered themselves, shown faded with a dashed border; their own answer always wins. Reminders to
  "those who haven't answered" skip them.
- **The bell (Notifications):** everything Nexus sends you is kept here (the newest 200), with or without push on a
  device. It has a count of the unread ones in the menu and the phone bar, and a small pop-up when something new
  comes while a page is open. Account › Notifications has *Team reminders* as a new switch; the switches now decide
  the bell too.
- **Notifications in the Nexus app for Windows:** the app's window is WebView2, which can't do the browser's push,
  hence "blocked". The app now asks the bell every minute and shows new ones as **Windows notifications** (on by
  default; *This PC › Notifications*). The first time it only remembers where the bell is, so nothing old pops up.
  Account › Notifications explains this inside the app instead of the browser message.
  - Install the new app version (4.92) for this.

## 4.91.0
- **Availability in three views**, switched at the top. Each person's choice is remembered together with the
  filters:
  - **Week** (the default): always Monday to Sunday. A day with nothing on is a thin "nothing" column, so the week
    stays complete. ‹ › and *This week* move between weeks.
  - **Season**: the whole stage week by week, one row per week (map and dates) and one column per weekday.
    - Each day shows what's on with how many are sure and your answer (from today on). Past weeks are faded and
      the current one is outlined.
    - After the stage come the weeks of the break that have something on. A week's title opens it in Week view.
  - **Calendar**: a normal week calendar from 00:00 to 24:00.
    - Every block sits at its time and length: a Premier match day 90 min, the practice queue 60, team practice as
      set under Practice, a scrim or training match as entered. Blocks at the same time sit side by side.
    - Each block shows how many are sure and your answer. Clicking it opens a panel with who's playing and Yes /
      Maybe / No.
    - Clicking an empty hour fills in the scrim/training form with that day and hour.
    - It opens at the afternoon, scrolls inside its box, and on a phone scrolls sideways.
- **Filters** for all three views: *Matches*, *Premier practice*, *Scrims & training*, *Team practice*.
- **Team practice in availability:** once the practice days are set (Practice › Settings), they're columns like
  the Premier days, so everyone can say whether they're there. The week ahead, the Sunday report and the calendar
  link show them as before, not twice.
- **Length for scrims and training matches** (1 h to 4 h, 2 h by default), used by the calendar view and the
  calendar link.

## 4.90.0
- **Files only:** the Nexus app no longer talks to the Riot Client. Up to 4.89 it asked the client's local interface
  for your settings while it ran. That interface is Riot's own: tolerated, but never approved for other programs.
  Now it reads only VALORANT's files on your PC, like any editor would. It never touches the game or its memory.
- **Enemy highlight colour and minimap** from VALORANT's settings file:
  - When VALORANT's value names the colour (yellow, purple, red), it becomes the trainer's target and enemy colour
    (4.87), as long as *Keep in step with the game* is on. Red is the default, so the default shade stays.
  - The trainer's *From VALORANT* bar shows the colour. If VALORANT stores a number instead, it shows the raw value
    and nothing is guessed.
  - The minimap settings show there too (*Minimap settings from VALORANT*), ready for the minimap and game-sense
    drills once it's clear what's in them.
- **Scrims from VALORANT's log:** the app reads the match IDs in `ShooterGame.log` and its backups, custom games
  too, and sends only the IDs and times (*This PC › Find my matches in VALORANT's log*, on by default).
  - The server loads those matches from HenrikDev, a few every 5 minutes, like the replay files' Custom games.
  - Availability lists the team's custom games of the last 30 days (two or more of you on one side). Each one shows
    under the scrim or training match of its day, or under *Custom games without an event*, with the map, score and
    time and **Review it** (straight into a review evening).

## 4.89.0
- **The Premier break:** between two stages, Availability, the week ahead, the calendar, the brief and the
  match-day ping have no Premier days any more, not even the match days you ticked. Before, ticked Saturdays and
  Sundays showed as "Match" after the stage was over. Your scrims and training matches still show.
  - The Availability page says when the stage ends, then that it's a Premier break until the next stage, with its
    first day and map once the schedule has it, or that Riot hasn't announced it yet.
- **The stage's real end:** the built-in V26A6 schedule now has the weekly matches until Friday 4 December and the
  playoffs on 5 and 6 December (Contender and Invite play both days, the divisions below one of them). Before,
  Saturday 5 December was a normal match day and only Sunday was playoffs.
- **The playoffs only while you can make them:** they need 600 Premier points. At most 2 matches a week count,
  100 points a win, so with the weeks left Nexus works out the most you can still get.
  - If that's under 600, the playoff days aren't listed and the page says so (e.g. 150 points, 350 at most).
  - With 600 or more it says you're in. Teams without points from Premier (not linked) keep the playoff days.
- Tests: the availability and home-page tests no longer depend on today's date being inside a Premier stage.

## 4.88.1
- The calendar card's *Make a calendar link* / *New link* now sends back only which page it's on (Practice or
  Availability), not the page's address, and the server builds the address itself. This fixes CodeQL's "URL
  redirection from remote source" warning. The old check only accepted the two pages, so nothing could redirect
  elsewhere, but CodeQL couldn't see that.
- Tests: two tests that broke on today's date (Monday 30.11.2026) no longer depend on it: the Monday letter's tick
  now uses a later Monday, and the week-ahead test accepts the practice plan's items once that week's plan exists.

## 4.88.0
- **Every Premier day in Availability:** besides your match days, the page now has a column for each Premier day
  of the next two weeks:
  - match days: Thursday, Saturday and Sunday (playoffs on their day);
  - Premier practice: the practice queue on Wednesday and Friday, on the week's map.
  - These follow the stage: between two stages there are none. The days you ticked before 4.88 still show as
    before.
  - *Premier › Brief before each match*: **Premier days** sets the week (match / practice / – per weekday, Riot's
    week by default), and **Practice queue at** sets the practice time. **Your match days** are the ones you play,
    for the brief, the ping and the calendar; with none ticked it's every Premier match day (Thursday is now one
    of them).
- **Scrims, training matches, tournaments:** add them on the Availability page with the day, time, who against or
  a note, and the map. Each gets its own column for everyone to mark, and shows in the week ahead (Sunday report,
  practice page) and the calendar. Anyone in the team can add one; the owner or whoever added it can remove it.
- **Calendar:** now with Premier practice and your events, and the *📅 In your calendar* link is on the
  Availability page too (not only on Practice).

## 4.87.0
- **Your target colours:** the trainer's *Crosshair* panel has a new *Target colours* section.
  - **Targets:** the spheres you shoot. When your crosshair is on one, it shows in a lighter shade.
  - **Enemies:** the bodies of the agent targets in the trainer, and the enemies in the 3D map drills (aim on
    maps, retakes, death replays, lineups). The heads in crosshair placement take the target colour.
  - **Don't shoot:** the targets that cost points (blue by default).
  - Each one has presets (red, yellow and purple first, VALORANT's enemy highlight colours, then cyan, green,
    orange, pink, white) or any colour from the picker. *Default colours* resets them.
  - A warning shows when the targets and the don't-shoot targets look too alike. The colours are saved with your
    trainer settings (sens, crosshair) and used on every page.

## 4.86.0
- **Team calendar:** *Practice › 📅 In your calendar* makes a calendar link for the team. Subscribe once and every
  practice and match day shows up in your own calendar, and changes come in by themselves (calendar apps check
  every few hours).
  - It's the standard iCalendar format, so it works in Apple Calendar (iPhone, iPad, Mac), Google Calendar (and
    Android), Outlook, Proton, Thunderbird and the like. The page has the steps for each, plus *Copy link* and
    *Open in my calendar app* (webcal).
  - Events: practices at their time and length (once the practice days are set), and matches (once the match days
    are set for the brief) with the Premier week's map or *playoffs*. Times are sent in UTC, so every app shows
    them in its own time zone. It covers the last 2 weeks and the next 12.
  - The link works without logging in, because calendar apps can't log in. It contains a secret and shows only the
    team name and the times. The team owner can replace it with *New link*, after which the old one stops working.

## 4.85.0
- **Match-day ping on Discord** (Premier › *Brief before each match* › *Match-day ping*, with the time to send it,
  12:00 by default): on the match days, once a day between that time and the match, it posts:
  - the time and the map (or *Playoffs today*);
  - who's playing: confirmed out of 5, maybe, who can't play and the sub for them;
  - the players who haven't answered yet, pinged (the ones with a Discord ID set under Availability);
  - the boards against opponents on the map, and when the brief comes (if it's on).
  - *Send the match-day ping now* posts the next match day's ping by hand, with the link to the availability page.
- The brief 60 minutes before the match stays as it was: the ping is the heads-up earlier in the day.

## 4.84.0
- **Did the prep work?** The boards you draft against a scouted team (*Draft a plan in the strat book*, 4.79) are
  checked against the rounds you tag with them in review evenings.
  - **Review evening** of a match against that team: the boards come first in the round's strat pick, marked ★. The
    summary gets *Your prep against them*: each board, the rounds you ran it in and how many you won, or that it
    wasn't tagged in any round. The summary's Discord post includes it too.
  - **Strat book:** a board's card shows *Prep against Rivals · won 3 of 4 rounds* (plus its rounds against others).
  - **Their scouting page:** under each map, your boards against them with their record.
  - New evenings store the opponent's Premier id, so the boards are found even if the team renames itself; older
    evenings use the match's review or the name and tag.

## 4.83.0
- **Lineups for your strats:** the coach goes through every ability your side has on a strat board, step by step,
  and puts the matching lineup from the team's lineups library next to it, with the clip. It matches the agent and
  ability, the site it lands on, the side, and the callout in the lineup's name.
  - **Strat page:** a *Lineups for this strat* card under the board, e.g. *Execute A: Sova (Manuel) · Recon Bolt →
    A Main ▶ Dart A Main*. If the library has nothing for an ability, it names a lineup your team throws in its
    replay files (*add it*), or asks you to add one.
  - **Match screen:** under each strat, your own lineups first (your comp agent or your name on the agent token),
    each with *practise in 3D* or *record in 3D* (the lineup trainer, 4.81); the rest are folded below.
  - **Discord:** posting a strat step adds that step's lineups, each clip as a link.

## 4.82.0
- **The week ahead:** every practice and match day of the next 7 days in one place.
  - **Sunday team report:** the *Next* field (only the next match) is now *The week ahead*, one line per day from
    Monday to Sunday. Practice days show their time to end (from *Practice › Settings*) and what the plan has on
    them once the week's plan is made. Match days show the time, the map played that day (playoffs too), and who's
    confirmed from availability, including who can't play and the sub. Below that come the boards drafted against
    opponents for each map played.
  - **Practice page:** a strip with today and the next 6 days, each with its practice and match (time, map,
    confirmed out of 5).
  - Match days come from the match-day brief; until they're set, Saturday and Sunday are used, as on the
    availability page.

## 4.81.0
- **Lineup trainer** (Practice › Aim on maps › *Lineups*):
  - **Record:** pick the map, agent, ability (C, Q, E, X) and a name; you start on the 3D map, walk where you throw
    it from, aim (crouch if the lineup is crouched) and press your shoot key: where you stand and look is saved.
    Press it again to save it over.
  - **Practise:** all lineups of a map, or one. Each rep starts a few metres from a lineup, its spot a ring on the
    ground; walk onto it, aim and throw (your shoot key). A rep is how many degrees your aim was off; more than
    0.6 m off the spot is a miss. After each throw the right aim shows as a marker. The result lists each lineup;
    sessions go into the charts, goals and your week in degrees like the other drills.
  - **From your strat book:** the abilities your team's strats draw that you have no lineup for yet, with the
    callout they land at, each with *record it*.
- Your week on Aim on maps now shows degree drills (crosshair placement, lineups) in degrees (it showed seconds).

## 4.80.0
- **Sunday team report on Discord.** A new switch under *Practice › Team practice*: Sundays at 20:00 (or *Post the
  team report* any time) the week goes to the weekly-focus channel in one post:
  - **📒 Strats:** the rounds tagged with strats in this week's review evenings and how many you won, your best
    strat so far (5 rounds or more) and the ones struggling (35 % or less, with how often the utility went in as
    drawn).
  - **💰 Economy:** the rounds where the buy didn't fit in the week's matches (Premier reviews and reviewed
    matches), counted and with their rounds ("2× a lost force that broke the next round (1 lost): Ascent vs RV R4; …").
  - **🎯 Drills:** sessions per player, the biggest step, goals reached and who didn't drill (the full drill week
    stays its own post).
  - **🗓️ Next:** the next match day and time, the week's map and the boards drafted against opponents for it.

## 4.79.0
- **Prep against an opponent in the strat book.** On a scouted team's page (Premier › Opponents) each map has
  *Draft a plan in the strat book*. It adds two boards to your strat book for that map:
  - **vs TAG: their setup** (your attack): their defenders drawn as enemies where they stand at the first fight
    (their agents on that map), the site with the fewest of them marked, and a call ("They stand 2 A · 1 B · 1 Mid.
    Hit B (the fewest of them). They lose retakes on A: plant A and play post-plant. …").
  - **vs TAG: their hit** (your defense): their five where they go on full buys (stacked in one zone, or spread
    and hitting their main site), the main site marked with its share, and a call ("They hit B 86 % of plants,
    fast (stacked B). Stack B, rotate from the other site on contact.").
  Their scouting lines go into the notes. Edit them like any strat; pressing it again doesn't double them.
- **The match-day brief** lists the boards drafted for the map under *Against your opponents*.

## 4.78.0
- **Opponent scouting: how they play their rounds.** A scouted team's page (Premier › Opponents) gets *How they
  play their rounds* on each map, split by their buy (pistol, eco, force, full buy):
  - **Attack:** rounds won, which site they plant (shares, and rounds without a plant), the median plant time and
    first fight, and how they stand at the first fight: stacked (4 or more in one zone, which one) or spread out
    (a default).
  - **Defense:** rounds won, how they stand at the first fight (players per zone, "2 A · 1 Mid · 2 B") and how often
    they look for early picks (the first fight before 20 s, out of their sites, and where).
  Positions come from the kill events (everyone's position at the round's first kill). What stands out, with 4 or
  more rounds behind it, goes into the "how to play them" lines on their page, the match-day brief and the match
  screen ("Ascent attack, full buys: B 86 % of their plants, fast hits (4 of 7 planted in 35 s), stacked on B at
  the first fight."). Teams scouted before 4.78: press *Scout again* (their matches are cached, so it's quick).

## 4.77.0
- **New drill: Crosshair placement** (Practice › Aim on maps, on every site). You're walked along the attackers'
  route at walking speed, so only your aim counts. A head shows on each hiding place defenders used in your
  replays the moment it comes into view (then disappears after 1.4 s, or when you shoot it), and where your
  crosshair was right then counts: degrees off the head, above or below. A rep is the median of them; lower is
  better. The result shows your height on average ("1.6° too low"), how many you had within 2° and the worst one;
  the minimap colours each place. Default 5 reps; the warm-ups, the session charts, goals and the weekly view count
  it in degrees ("3.4°", "0.8° closer").

## 4.76.0
- **Economy review, round by round.** For one match: your team's money per player (loadout plus credits left: what
  each had to spend) against what it bought, and the rounds where the buy didn't fit:
  - half the team bought, half saved (2+ on 3000+, 2+ under 1500)
  - an eco or force while 4 or more had the money for a full buy
  - a lost force that broke the next round (no full buy after it)
  - a lost full buy with no rebuy the round after
  - one player off the team's buy: bought while the team saved, or saved while it bought (named)
  Pistol rounds aren't judged, and a lost buy just before the half's switch doesn't count against the next round.
- **Review evening:** each round shows *Money* (per player, and what was bought) and, where it didn't fit, *Buy* in
  amber; the summary gets an *Economy* list ("1× a lost force that broke the next round (round 4; 1 lost)").
  Evenings from before get it too (worked out from the match).
- **Premier match review:** an *Economy* card with every round as a cell (P pistol, E eco, F force, B full buy; won
  or lost; ! where the buy didn't fit, the reason on hover) and the same list.

## 4.75.0
- **Strat win rates.** Every round you tag with a strat in a review evening (*Strat this round*, 4.74) now counts
  for that strat:
  - **Strat book:** each card shows how often you ran it and the rounds won ("Ran 9 rounds · won 5 (56 %)", with a
    bar), and whether the utility went in as drawn ("Utility as drawn in 5 of 8 · won 4 of those, 1 of the other 3").
    Under 5 rounds it says "few rounds yet". Each map names its best strat per side among those run 5 times or more.
  - **A strat's page:** the same numbers, and its rounds (won/lost, opponent, round number); a click opens the
    review evening at that round.
  - **The evening's strat pick** shows each strat's record next to its name.

## 4.74.1
- The *open it* link next to *Strat this round* (review evening) no longer takes its address from the page: it's the
  strat's page next to the evening, with the strat's number checked (a CodeQL alert from 4.74.0).

## 4.74.0
- **Scrim review.** The review evening (*Practice › Review evening*) now checks a match against your plan:
  - **Your comp against the plan**: the agents you played against the draft marked *our comp* for that map, with who
    wasn't played and who was played instead (or "played as planned").
  - **Where each kill was**: the killer's and the victim's callout next to every kill.
  - **Utility per round**: each player's C, Q, E and X casts in *Our players this round* (when Riot's data has them).
  - **Strat this round**: pick the strat you ran (your strat book's strats for the map and that side; everyone sees
    the pick). It lists the abilities the strat draws, per agent, against what that agent used in the round
    (✓ / ✗, or "not played").
- **Scrims link to their match.** A scrim in *Practice › Scrims* whose match is in your games (the same day and map,
  two or more of you in it; the score decides between two) gets *Review it round by round*, which opens the review
  evening on that match.
- Needs a new evening: ones started before 4.74 have no comp check, no callouts and no utility per round (the strat
  pick works in them too).

## 4.73.0
- **Every drill's sessions as a chart.** On Practice › Aim on maps, a spot's card now draws your sessions of that
  drill (the last 20): the median of each session as a dot on a line, the best one marked, the day of the first and
  the last below, and which way is better. Your goal on that drill is a dashed line with its day ("goal 3.50 s by
  29.11.", "✓" once reached). Hover a dot for its day, its median and how many reps you won. The same chart is on
  the drill's result screen, with the session you just played in it.

## 4.72.0
- **Retakes like in the game.** The attackers no longer stand still on their places. Two of them hold a crossfire
  on the spike (the widest angle between the places attackers played the spike from in your replays, preferring
  places that can see it), one of them shifts to another place after 3 to 8 seconds, and a defuse is heard: whoever
  can't see you peeks the spike a moment later. So a tapped defuse baits them out, a full defuse into an unchecked
  angle gets you killed ("Killed on the spike"). Half a defuse still stays.
- **His view after a lost duel (every drill).** When an enemy gets you, the last three seconds play again from his
  eyes, a bit slowed down: you as an agent, where you were and what he saw, how long he had you, and why you lost
  it (you were moving, on the spike, reloading, he saw you first, you never saw him). Your *next* key skips it;
  *Options & keys › After a lost duel: his view* switches it off. In death drills too (your killer from the replay).

## 4.71.0
- **Trainer settings from the game.** The Nexus app now reads your VALORANT settings on your PC and sends the ones
  the trainer uses: your sensitivity, your crosshair (the profile you use, colour, outlines, dot, inner and outer
  lines) and your keys (shoot, aim, reload, moving, walk, crouch, the spike and your C, Q, E abilities, both key
  slots, mouse buttons and the wheel). They come from the Riot Client while it runs (the ones Riot keeps online, so
  always the current ones), else from VALORANT's files of the account you used last. Sent when they change, nothing
  else of your account. Switch: *This PC › VALORANT settings*.
- **Practice › Aim trainer** shows them (*From VALORANT: sens, crosshair, keys, when read*). *Keep in step with the
  game* is on by default: a change in the game is taken over into the trainer and the drills (Aim on maps). Changed
  something in the trainer by hand? It stays until the game's settings change again, and the bar shows what's
  different, with *Use the game's*. Not taken over: keys with Shift/Ctrl/Alt and keys set for one agent only.
  The trainer's own keys (restart, next, watch, full screen) move to a free key if the game uses theirs.

## 4.70.2
- **Glass boxes are solid.** In maps built from the game's files, every face with a glass material was see-through:
  enemies in the drills saw you and shot you through glass crates (Abyss's B site boxes), and you could see them.
  A piece of glass shaped like a box (every side at least 40 cm and at most 4 m) is now solid like any box: drawn
  opaque, and it blocks sight, shots and the way. Thin glass (windows, panes, doors, railings, glass floors) stays
  see-through. Needs the maps built again: `nexus build-game` (the map format is now version 9; the log says
  "N glass boxes made solid").

## 4.70.1
- **Drills: hits that didn't count.** Whether a wall is between you and the enemy you shoot was decided on a coarse
  see-through grid (0.5 m cells, every cell that touches a wall or a box counted as solid), so walls and boxes
  were up to half a metre thicker than drawn. A head or shoulder just past a box edge or a corner (where enemies
  hide in retakes, post-plants and entries) often showed MISS with the crosshair on it. Now, when the grid says
  "blocked", the drawn map decides: Nexus draws it along your shot into one pixel off screen and reads how far the
  first wall is; the shot counts if he's in front of it. (On the real Ascent map about 1 in 10 clear lines near
  walls was wrongly blocked.)
- **Drills: the yellow ball.** Your team's flashes, stuns, recon darts and traps (4.65) were drawn as a ball where
  they popped, often right where you stand. They aren't drawn any more (they still work); their smokes, walls and
  mollies are.

## 4.70.0
- **Drill goals.** *Your goals* on Practice › Aim on maps: a drill, a target and a day ("Retake · Ascent · Retake
  B: under 3.50 s by Sunday"). Ideas come from your week (back to where a slipped drill was, or a step further on
  one that got better); change the target or the day before you add one. A goal is reached by the first session
  whose median makes it, and stays reached. Each goal shows where you started, your best since, a progress bar and
  *Play it*; at most 6 open goals. The coach (Ask the coach, the weekly letter) sees them, and the Sunday Discord
  post lists the goals reached that week.
- **Drills in the team's practice plan.** Team › Practice has *Drills this week*: one drill per starter (his open
  goal, else the drill that slipped most, else the match warm-up on the week's map, else the daily warm-up), with
  *Play it* for your own. It ticks itself after 3 sessions of it this week.

## 4.69.1
- **Map prep: every map.** Map prep listed only the maps that have map angles; now every map is there. A map
  without map angles gets the warm-up, your weakest skill and its callouts quiz.
- **Map angles: more maps.** A site is also found when the map data names it otherwise (a lower-case site letter,
  a site callout not in the region "Site", "A Site" / "Site A" / "A Plant"), and on big or open maps the spots in
  front of you are looked for wider and further before a map is left out. The maps still missing are named under
  Map angles, with why ("no sites in its callouts", "too few callouts around its sites", …).
- **Perfect sens: count my normal scenarios too** (a switch in the Sens finder, off by default). Runs now remember
  the sens they were played at. With the switch on, every scenario you played at 2 or more different sens values
  in the last 90 days adds points to the sens curve (your scores there scaled to your best), at half the weight of
  a sens-test round. Runs made harder or easier by a skill session and map angles don't count.

## 4.69.0
- **Your week from the coach.** On top of Ask the coach: once a week, a short letter about your games and your drills
  together ("your B retakes got faster, and you won 3 of 4 games on Ascent"): this week's games against last
  week's, the maps and agents you played, what you drilled and what got better or slipped. Under it 2-3 things for
  the coming week and the drill to play first, with a link to Aim on maps. *Write this week's letter* writes it now;
  *Every Monday by itself* writes it Monday mornings (the automatic-jobs model, Settings › Models) and sends a
  notification to your devices. The last 8 letters are kept.

## 4.68.0
- **Match-day warm-up.** Next to *Start the warm-up*, Aim on maps shows *Match warm-up: <map>* for each of your
  teams with a Premier week map. Its drills are all on that map. If you picked the opponent under *Against* on
  the comps page: holding the angles of the site they attack most, retaking it, then the entry and post-plant
  on the site whose retakes they mostly lose, and a tracking drill. Without an opponent: the map's most fought
  spots.
- **Strats for the counter style.** The strat book has *Against* too (the same pick as on the comps page): per map
  the counter style, your strats that fit it ("Defensive defense: B stack") and what's missing, with *Draw one*
  to start it. Every strat has a style: set it on its card or when you create it; without one, Nexus guesses it
  from the name and notes ("rush", "stack", "execute", …) or from how much utility it draws ("looks defensive").

## 4.67.1
- **The drag & drop editors on a phone** (agent pool, ideal compositions). Checked at phone size with touch:
  - 4 agent tiles a row instead of 2, so you don't scroll through a long list.
  - A swipe over the tiles scrolls the page again; hold an agent a moment (0.3 s) to drag it. With a mouse it's
    as before.
  - Dragging near the top or bottom of the screen scrolls the page, so you can drag an agent from the end of the
    list up into your pool.
  - Tap an agent in *Can play* or *Won't play* to put it at the end of your pool.
  - Opening the ideal composition editor no longer hides its first line under the top bar.

## 4.67.0
- **Daily warm-up.** *Start the warm-up* on Practice › Aim on maps plays up to 6 drills in a row, about 10
  minutes: the drills that slipped this week, the ones your newest match points to ("practice what cost you
  rounds"), the tracking drill you played least, then drills you got better at, to keep them. Shorter than usual
  (e.g. 10 reps for holding an angle, 3 retakes); the drill page says "Warm-up 2/5" and *Next drill* goes on. Any
  drill can now have general drills and your deaths in one queue.
- **The team's drill week on Discord.** Team › Practice: *Weekly drills summary on Discord* posts every Sunday at
  20:00 (to the weekly-focus channel) who drilled how much (sessions, reps, days), each player's biggest step,
  the team's biggest step, who didn't drill yet, and how many sessions were on this week's map and which kinds
  of drill nobody played there. *Post this week's drills* posts it right away.

## 4.66.0
- **The coach knows your practice.** Ask the coach (and the team coach) now gets your drills from Aim on maps:
  when you last drilled, sessions this week and last week, how many of the last 8 weeks you drilled, each kind
  of drill this week against last week ("Retake: 3.40 s, 1.60 s faster"), and what got better or slipped. It ties
  that to your games: praises what got faster, points to what slipped or what you never drill when your games
  show the problem, and names the drill to play.
- **Counter comps from scouting.** On the comps page, *Against* lists the teams you scouted (Premier › Division).
  Pick one and every map gets the comp style that counters them there, from their own games: they hit fast or
  stack one site (*Defensive*), they lose retakes or hold sites slowly (*Utility execute*), they have no
  initiator (*Aggressive*), their entry player wins his duels, two duelists, which side they're better on. A box
  shows why and their usual comp on the map. Picking a style yourself still wins. The scouted team's page shows
  the counter per map, with a link to the comps against them.

## 4.65.0
- **Drills: your week.** At the top of Practice › Aim on maps: how many drill sessions you played each of the last
  8 weeks (Monday to Sunday), this week's sessions, reps and days, and per kind of drill (hold, retake, tracking, …)
  this week against last week: the median of your reps, "0.06 s faster" or "+5 points". Under it the drills that
  got better and the ones that slipped this week against the weeks before, each a link to play it again. Runs now
  keep the map and the spot's name so the list can say "Retake · Ascent · Retake B" (older runs show the kind).
- **Drills: your team's utility.** In the general drills with utility on (hold, attack, entry, retake, post-plant)
  your own team's utility from the same round of your replays plays too, not only the enemies': their flashes and
  stuns hit the enemies, their recon shows them, their smokes and walls block both sides, their mollies burn the
  enemies (and you, if you stand in them). The start screen says how many rounds bring your team's utility.

## 4.64.0
- **Agent pool: a role filter.** *All / Duelist / Initiator / Controller / Sentinel* above *Can play* and *Won't
  play*, so you find the agent you want to drag without scrolling through all of them.
- **Agent pool: agents on some maps only** ("Viper only on Breeze and Icebox"). Every agent in your pool has an
  *All maps* button: pick the maps you play it on. With *Follow our agent pools* on, the comps page (every mode,
  drafts, Discord prep) only gives you that agent on those maps; the cards say "plays it on other maps only". The
  team's pools show "2 maps" next to such an agent (hover for which).

## 4.63.0
- **Comp sheet: ideal compositions with drag & drop.** *Edit* (or *Set by hand*) on a map opens an editor right
  under it, instead of five dropdowns: 5 slots, and every agent below as a tile with how many of your players have
  it in their pool (hover for who; "nobody" in red), filtered by role if you like. Drag an agent into a slot, or click
  it to fill the selected slot; drag slots onto each other to swap them, or out of the row to clear them (or ✕).
  Keyboard: Enter picks, ← → move a slot, Delete clears. The role mix (e.g. 1D 2I 1C 1S) shows as you go, and it
  saves by itself once all 5 slots are set. *Done* refreshes the map with who plays what.

## 4.62.0
- **Comp styles.** The comps page has a *Style* switch: *Balanced* (as before), *Aggressive* (fast hits and early
  fights: entry duelists, flashes, stuns; a second duelist is fine), *Defensive* (holding sites and retakes: set-ups,
  recon, flank watch; a second sentinel is fine) and *Utility execute* (set-piece site takes: smokes, walls, flashes,
  damage; a second controller is fine). Each agent gets points for how well it fits the style, on top of the
  player's own numbers, so players are still put on agents they play well; the cards say "fits an aggressive
  style". The comps at a glance, the other options, the fill-ins and *Use this comp* all follow the style. A role
  mix you set in the team's map meta still comes first, and *Most comfortable* doesn't use styles.
- The style is kept per team for your login; drafts made from a suggested comp use it too.

## 4.61.1
- **Code scanning** (three high alerts on main):
  - *Uncontrolled data used in path expression* (`web/replays.py`, `stats/drills.py`): the match cache and the
    drills cache only take a match id (letters, digits, `-`) as the file name, and the path is checked to stay in
    its folder (`safepath.safe_join`, like the other caches). Anything else isn't read or written.
  - *DOM text reinterpreted as HTML* (`aim_maps.js`, the spot card): the number of reps comes from your saved
    settings in the browser; it's now always a number, and every value on the card is put in escaped.

## 4.61.0
- **Comps: the other options as cards, with the why.** Under the best comp of a map, 3 other options (was 2), each
  as five small cards like the big ones: the agents that change from the best comp stand out ("was Omen"), the
  same ones step back. Under them, why each swap could make sense (the player's games and win rate on it on the map
  and overall, his agent pool rank, the map rules), how far the option is behind the best (*close to the best*,
  *a bit weaker*, *a fallback*) and when you'd pick it: an agent of the best comp doesn't work out, you want more
  smokes / more entry power, who needs practice first, the web source's note.
- **Use this comp**: saves the option as a draft marked *our comp* for the map (an older *our comp* goes back to
  *trying*), so the Discord prep and the match-day availability use it. The comps page shows which comp is yours.
- Drafts: *Start from a suggested comp* lists the same 4 comps as the comps page.

## 4.60.0
- **Comp sheet: a new agent pool editor.** You see your own pool first, big: every agent is a tile (icon, name,
  games), your pool in order (best first, green to red), then *Can play* with every other agent (no more adding them
  one by one) and *Won't play*. Drag tiles between them and within your pool, with the mouse or on a touch screen,
  or with the keyboard (← → move, Enter in / out of the pool, Delete: won't play). It saves as you go ("saved").
- **You edit only your own pool.** Before, the team owner could edit everyone's. Now each player edits his own
  (linked by the in-game name under *Account*, or by the owner in *Team settings*); the owner keeps only the pools
  of players nobody is linked to (*Edit for them*), since they can't do it themselves.
- **The team's pools behind a switch** (*The team's pools*, remembered): the others read-only, a column each, top 8
  and *Show all agents*. On by default when you aren't linked to a player.

## 4.59.1
- **Code scanning** (the high alert "DOM text reinterpreted as HTML" in aim_maps.js from 4.58.0): the spot card
  (your agent's abilities, the options) and the *Practice what cost you rounds* box put everything into the page
  escaped. (The 4.59.0 pull request didn't show it again because code scanning only lists new alerts there; it was
  still open on main.)

## 4.59.0
- **Practice what cost you rounds.** Aim on maps opens with your last match: every spot you died at, as the drill on
  that spot (died retaking B → *Retake B*; died after planting → *Post-plant*; died holding an angle → *Hold* on it;
  died going onto a site → *Entry*, elsewhere as an attacker → *Take* the spot), the most deaths first, with the
  rounds. Click one: it opens that tab, map and spot, ready to play. A match's report has a button for it too
  (*Practice what cost you rounds*), with that match.
- **Your progress on each spot.** Every spot in the list shows a small line of your sessions (the median of each,
  green when it's getting better), and the spot shows the first sessions against the last ones ("6 sessions: 2.41 s →
  1.87 s better") next to your best.
- The drills of every match are worked out once more in the background (they now keep whose death each fight was).

## 4.58.0
- **Your own abilities in Aim on maps** (hold, attack, entry, retake, post-plant). Pick **Your agent** on the spot
  card; in the drill their C, Q and E are on your keys (*Options & keys*: Ability C on Z by default, since C is
  crouch here; Q and E on Q and E), quick-cast where you aim, with the agent's charges for the rep. Ultimates aren't
  in the drills. What they do:
  - **Smokes** (Omen, Brimstone, Astra, Clove, Jett, Viper, Harbor, Cypher's cage) block their sight and yours.
  - **Flashes** (KAY/O, Phoenix, Skye, Reyna, Yoru, Gekko, Vyse, Omen's Paranoia; Breach's Flashpoint through
    walls) pop where you aim after the agent's delay: anyone facing it is blind for about 2 s and can't fight you.
    Look away from your own: it blinds you too.
  - **Mollies** (Brimstone, Viper, KAY/O, Killjoy, Phoenix, Raze, Gekko, Sova's Shock Bolt, Breach's Aftershock…)
    burn whoever stands in them, at close to the game's damage: molly the spike in post-plant. Yours burns you too.
  - **Concuss, nearsight, tethers** (Breach, Skye, Neon, Fade, Astra, Deadlock, Tejo): they can't fight you for a
    few seconds.
  - **Recon** (Sova's dart and drone, Fade's Haunt, KAY/O's knife, Cypher's camera, Killjoy's turret, Tejo's drone)
    and **traps** (Cypher, Killjoy, Chamber, Deadlock): revealed enemies show on the minimap; a trap also catches the
    first one who walks into it.
  - **Walls** (Sage, Viper, Phoenix, Neon, Harbor, Deadlock, Iso, Vyse) block sight across where you aim.
  - **Movement**: Jett's Tailwind, Raze's Blast Pack and Waylay's Lightspeed dash; Omen's Shrouded Step teleports
    where you aim; Chamber's Rendezvous, Yoru's Gatecrash and Waylay's Refract leave a marker and take you back on the
    second press; Neon's High Gear makes you faster.
  - Abilities that don't change a fight in a drill (heals, decoys, slows) aren't in it. Your abilities and their
    charges show next to the ammo.

## 4.57.0
- **Ask the coach picks the games your question is about.** Before answering, the coach sees all your stored games
  (how many per mode, agent and map, from when to when, the newest ones one by one) and picks the ones the question
  needs: "my last two Premier games", "KAY/O or Clove lately?", "Summit this month". Those games go into its data one
  by one (mode, map, agent, result, K/D/A, ACS, ADR, KAST, first kills and deaths, headshots) plus what they add up
  to, by agent when there's more than one. A question that isn't about particular games keeps the usual picture.
  It always sees your newest 8 games too. Under the answer: *Games: …* says which ones it used.
- **A player who changes their Riot ID keeps their profile.** Each import checks who the account is now (by its
  account id from your games); if the name changed, the profile takes the new name and keeps its games, drills and
  notes. If you had already added them again under the new name and that player has no games yet, it's folded in
  (its team place goes to the renamed player). If both have games, the import says so and leaves them alone.
- German texts.

## 4.56.3
- **No more seeing enemies through walls in Aim on maps.** The replay viewer's *Outlines* (players behind walls drawn
  faintly) is saved in your browser and the drills used the same setting: once it was on in a replay, enemies showed
  through walls in the drills too. A drill never draws them now; the replay viewer keeps your setting.

## 4.56.2
- **Summit (and every map that comes out later) shows up.** The list of maps from valorant-api.com (callouts,
  minimaps, where things are on them) was downloaded once and never again, so a map released after that was missing:
  no Map angles or Map prep for Summit, and no callouts or minimap for Summit matches. Now the list is fetched again
  when it's older than a week (offline: the old one stays, and it tries again at most once an hour; a broken download
  never replaces it).
- **Map angles on maps that name their callouts differently**: a site without a callout called *Main*, *Lobby* or
  *Link* uses the site's callout furthest from it (within reach) as the way in.

## 4.56.1
- **Smokes are solid in the drills**, as in the game: you could see the enemy through a smoke (it blocked sight for
  the drill already, but it was drawn see-through and the enemy model was drawn anyway). Now smokes and walls are
  opaque in Aim on maps (and in the death drills), and anyone whose head and chest are both behind a smoke isn't
  drawn. The replay viewer keeps them see-through.

## 4.56.0
- **The enemies use their utility in Aim on maps** (hold, attack, entry, retake, post-plant). Each rep takes one real
  round's worth of what their side threw around these fights in your replays (now and then a round without), at its
  real time and place:
  - **Retake / post-plant**: from the plant, on the spike's clock. The post-plant mollies on the spike, the smokes on
    the way in, the retakers' flashes and smokes.
  - **Hold**: from the peek. A flash thrown just before the swing pops before it (the peek waits for it).
  - **Attack / entry**: when you get there, as far ahead as it was thrown before the fight.
  - What it does: **smokes and walls** block sight both ways (you can't walk through a wall either), a **flash**
    blinds you if it pops in front of you while you look (look away), **mollies** burn you (you have 150; 24 to 60 a
    second depending on the agent, close to the game: defusing in one is how retakes are lost), **slows** halve your
    speed, **recon** (a dart, a Haunt) and **traps** reveal you: the enemies pre-aim, react quicker and don't need to
    be looking your way.
  - Your health, *revealed* and *slowed* show next to your ammo.
- On the spot: **Their utility** on / off, with how many rounds it comes from and what they throw (smokes, flashes,
  mollies, …).
- The drills of every match are worked out once more in the background (they now keep the utility around each fight).
- German texts.

## 4.55.0
- **Your keys in the aim trainer.** The trainer now uses the same keys as Aim on maps (saved with your account): shoot
  (any mouse button, key or the wheel), start / go on / next scenario (Space by default, Enter still works when
  paused), play it again (Backspace) and full screen (F). A **Keys** button next to *Crosshair* opens them inside the
  trainer; the start screen shows the keys you have.
- **Movement abilities in the replay viewer.**
  - **Teleports** (Omen's Shrouded Step and ult, Chamber's Rendezvous, Yoru's Gatecrash, Waylay's Refract) jump
    instead of sliding through walls, with a puff in the agent's colour where they left and where they came out. The
    model stands still around the jump instead of running on the spot.
  - **Dashes** (Jett's Tailwind, Waylay's Lightspeed) take one long stride with a short trail; **Updraft** and
    **Blast Pack** leave a puff on the floor where they took off.
  - **Sprinting**: anyone faster than running (Neon's High Gear, Reyna's Dismiss) plays the game's sprint animation.
  - Which ability it was comes from the replay's casts. Without them (or for an agent not on the list), a jump of more
    than 6 m in a moment nobody can run is still drawn as a teleport.
- **Server:** `nexus build-game` once (without `--force`) adds the sprint animations (`TP_Core_Sprint*_LB` in
  `Characters/_Core/3P/Anims`, already in a full `_Core` export). Without them a sprint plays the run animation.
- German texts.

## 4.54.0
- **Practice › Aim on maps: entry, retake and post-plant.** Three new tabs next to *Clear a site*, on the same real
  spots from your replays:
  - **Entry**: you're first onto the site on the attackers' most used route. 1 to 3 defenders (you pick) wait on the
    places defenders hid in your replays, only ones you can see from somewhere on the way in; one of them swings you
    when you get close, and whoever's still hiding comes out when you reach the site. Your time: from the start until
    the last one is down (out of time after a minute).
  - **Retake**: the spike is down where it usually is on that site, with the time it had left when defenders set off
    in your replays. You come back in on one of their real ways (up to three, rep by rep, drawn on the minimap), 1 to
    3 attackers play it from the places attackers used after planting. Kill them and **defuse**: hold your defuse key
    on the spike (4 by default, like the game; 7 s, half of it stays, you can't move or shoot meanwhile). The spike
    goes off at 0. The result shows what was left on it.
  - **Post-plant**: you play the spike from the places attackers used (the three most used, rep by rep), looking
    where retakers first show up. 1 to 3 retakers come in on their real routes at their real speed (a few seconds
    apart), then go for the spike and defuse. Kill each before he has you for his reaction time (the difficulty),
    and before anyone finishes a defuse. Your time: how fast you got each of them once he could be seen.
  - The spike is drawn in the map (blinking faster under 10 s) and on the minimap.
- **The route on the minimap is easier to see** (clear a site, entry, retake): thicker, with a dark edge on any map,
  an arrow at its end, and the part you've already walked faded.
- **Your keys**: *Defuse (hold)*, 4 by default.
- The drills of every match are worked out once more in the background (they now keep where the spike was and the
  defenders' ways back in after a plant).
- German texts.

## 4.53.3
- The last two code scanning alerts: the review evening puts each player's mark into the page escaped, and the roster
  drafts' picture that follows the pointer while dragging an agent is a copy of the picture you picked up (no
  address built from the page).

## 4.53.2
- **3D maps from the game's files: no frame round the spike sites.** The low "fence" round where the spike can be
  planted is the game's site marker (`BombsiteMarker_0_BombsiteA` and its glow: a glowing line on the floor in the
  game). It's left out now, and so are the spawn barriers (they're gone once the round starts).
- **While a map is built again** (a new version, like this one), the pages keep showing the map from the game's
  files built before, instead of the rough one from the replays; a map from the game's files that isn't built yet
  shows "being built" and loads by itself when it's ready. The one from the replays is only used where the game's
  files don't have the map (or it can't be built).
- The maps are built again once (`nexus build-game --force` to do it now).

## 4.53.1
- **3D maps from the game's files: missing floors.** Objects were left out as clutter when a word for clutter was
  anywhere in their name: Haven's Bird House (the floors and walls of "Floor_8_BirdHouse…" read as a bird), planters,
  Corrode's castle wall (…Wall**CUp**per read as a cup), Split's and Ascent's scaffolding. Now the name's words count,
  a floor, wall, roof or stairs is never clutter, and things like pipes, plants or debris are only left out when
  they're small (under 6 m). On Haven 1,530 cells of walkable floor had nothing below them; now 55.
- **The fence round the spike sites** (the glowing site border, an effect) is left out.
- **No floor behind thin walls**: the floors of the geometry are only joined to where you can walk without going
  through anything (the ground behind a map's outer walls isn't part of it).
- **Replays: living again in a round.** Clove's ult (she comes back after dying) and Sage's resurrection: the
  replay showed the player dead from the first death on, so you lost Clove, her kills looked like the other player
  just falling over, and you couldn't watch through her eyes. Each player now has his lives in a round: he's back
  when the replay has him again after dying (after a pause, or moving away from where he fell, or casting his ult),
  and dead again at his next death (the match's kills, or the replay's own when the ult runs out). The 3D replay
  draws him, follows him, puts him on the minimap and in the top bar again; his body and the X only stay while
  he's dead. The Combat Report's "who saw whom" counts him as alive again too.
- The maps are built again once by themselves (`nexus build-game` to do it now).

## 4.53.0
- **3D maps from the game's files: solid boxes and bridges.** Where a map is built from the game's files, where you
  can walk now comes from the files alone, no replays:
  - The game's navigation mesh, without the parts that run under boxes and walls: you no longer walk or fall
    through them.
  - The floors of the geometry itself that you can get onto from there, one step at a time (at most 1.3 m up, a
    jump): box tops, bridges and walkways, ledges, the strip along the walls. Not roofs or the tops of walls, and
    nothing a player can't stand on (railings).
  - Glass stays see-through but is solid to walk on and into (Abyss's glass crates on B, glass floors); doors that
    are open in the game stay walk-through.
  - Replays no longer change a built map: the axes are checked with the callouts only, and where replays put the
    feet is measured when a replay is shown.
- The maps are built again once by themselves (a few seconds to a minute each; `nexus build-game` to do it now).
- The drills (aim on maps) walk on the same floors.

## 4.52.1
Security fixes from GitHub's code scanning (CodeQL). Nothing changes in how Nexus is used.
- **Paths from outside data**: one helper (`nexus/safepath.py`) joins a folder and a name and refuses anything that
  would end up outside the folder (`..`, absolute names, links pointing out).
  - The web app loads matches by **match ID only**. Before, a "match" ending in `.json` that existed as a file was
    read before the ID was checked (the web routes checked IDs first, but the loader itself didn't). Loading a saved
    match file is now the command line's own path (`load_match_from_file`, `CoachRequest.match_file`).
  - The HenrikDev client checks a match ID before it becomes a cache file name; a player's folder is always a number.
  - Translations are looked up by language code, never by building a file name from the request.
  - **Recordings folder** (admin, Users): the error no longer shows the path back, and with `NEXUS_VOD_ROOTS` set
    (folders separated by `:`) only folders inside those can be chosen.
- **Pages built from data**: the review evening, the roster drafts and the strat board escape every value they put
  into HTML (numbers from the server too), and only load icons and scripts from this site (never `javascript:` or
  another host). The strat board's element helper sets text by default; HTML only where the page builds it itself,
  and it drops `on…` attributes and `javascript:` links. Every copy of the escaping helper also escapes `'`.
- **Lineup links**: only youtube.com, www./m./music.youtube.com count as YouTube (`evilyoutube.com` doesn't).
- **Redirects**: "back to" targets from forms go through one check (pages of this site only); after saving, a page
  sends you back to itself built from its route instead of the request's URL.
- The review evening loads the playback script from its own known address, not from the page's data.
- **Error messages**: clips, Discord posts, the settings tests and the player order give fixed messages; the
  details go to the server log instead of the page.
- Roster drafts: no script error on a team without players yet.

## 4.52.0
- **Practice › Aim on maps: general drills on the real spots.** Four new tabs next to "Your deaths". The spots come
  from the fights in all replays of a map (up to the last 60): where defenders and attackers were, where attackers
  came from and the way they walked in. Pick a map, then a spot on the plan or in the list (the most fought-over
  first, with how often defenders won and your best), set the options and play.
  - **Hold an angle**: you stand where defenders hold, looking where the attackers come from. Enemies (random agents,
    animated, with rifles) peek from the real corner: **wide swing, jiggle peek, crouch peek, jump peek, two at
    once** (pick any). Kill each before he has you for his reaction time: Easy 0.9 s, Medium 0.6, Hard 0.42, Pro
    0.3. The result shows your time per kind of peek.
  - **Attacking: you peek**: you move, with Valorant's speeds (run 6.75 m/s, walk, crouch) and stopping, through the
    real map (walls, stairs). Up to three defenders on the places they held, each seeing ahead of him. Shots while
    moving go wide; a meter shows when you're still enough to be accurate, and the result how many of your shots
    were stopped and how fast you stopped (counter-strafing).
  - **Tracking**: an enemy strafes left and right (ADAD) where the fights happen, as far as the floor and your view
    go; how fast and how often he turns by difficulty. Stay on his head for 30 s: % on his head, % on him at all,
    second by second.
  - **Clear a site**: walk the attackers' most used route onto a site (drawn on the minimap). Each hiding place
    defenders used is checked the moment it opens: was your crosshair on it at head height (within 7°)? Two of them
    have an enemy. Score: crosshair placement in %. Hiding places you can see from the start don't count; you start
    where the route still hides the site.
  - Where you stand is checked against the map's walls: holding, you stand where the corner can be seen (a step out
    from behind a box if need be); attacking, you start on the attackers' route out of the defenders' sight.
  - Your gun, difficulty and reps per drill; your runs and best are kept per spot like the death drills.
- **Your keys**: moving (W A S D), walk (Shift) and crouch (C, not Ctrl: outside full screen Ctrl+W would close the
  tab) for the moving drills.
- The drills of each match are worked out once more in the background (they now keep the match's fights too).
- The 3D map's options (radar, callouts) aren't changed by the drills any more.
- German texts.

## 4.51.0
- **Practice › Aim on maps: your deaths as drills.** Every death in a match with a replay file, on a map built from
  the game's files, can be played again as an aim drill. You stand where you died, looking where you looked; your
  killer comes out of the same spot on his real path from the replay, as his agent (animated) with his gun, and the
  round's smokes and walls are where they were (smokes hide him, flashes that popped in your view blind you).
  - Kill him before **his time**: how long he had you in view before he killed you (the Combat Report's "who saw
    whom first"). Your time counts from the moment he could be seen. 10 reps by default (5 or 20), then the result:
    how often you beat him, your best and median time, every rep, where your first shots went (head, body, legs),
    how far off him your crosshair was when he appeared (and in the match), and your sessions on this spot.
  - Like Valorant: your sens and DPI from the aim trainer (0.07° per count × sens, 103° wide view, raw mouse input),
    the gun you had in that round with its real magazine, fire rate, reload and damage, zoom when aiming down
    sights. Hits count on the agent's skeleton (head, body and arms, legs), so a running or crouching enemy is hit
    where he's drawn; walls stop shots. "Count only headshots" (on by default) or real damage (150 HP).
  - **Watch how he did it** (P): his peek, slowed down. Options: the enemy's speed (0.75× to 1.25×), reps.
  - The list: one card per spot (the same angle killing you again shows as ×2, ×3) with his time, who saw whom
    first, your best; filters for the map, the last 10/30 matches or all replays, "only where he saw me first",
    and **Play them in a row**. The drills of new matches are worked out in the background (a few seconds each).
- **Your own keys**: shoot, reload, aim down sights, restart the drill, next rep, watch, full screen: any key, mouse
  button (4, 5) or the wheel, two per action, saved with your account (the same on every PC and in the Nexus app).
  A key on two actions is marked. Esc always stops. Defaults: Mouse 1, R, Mouse 2, Backspace, Space, P, F.
- The replay viewer and the drills share how players move (`static/motion.js`).
- German texts.

## 4.50.2
- **3D maps from the game's files: doors that are open in the game don't look closed any more.** The layouts have
  every door in its closed place, but most are open when a round starts (Ascent's two mechanical doors, Sunset's,
  Breeze's and Fracture's, Bind's teleporter doors, Abyss's breakable ones), so players walked through solid doors.
  A door standing in a walkable passage (the game's navigation mesh runs through it and on both sides) is now drawn
  like glass, faint, so you still see where it is, and it doesn't block the line of sight. The maps are built again
  after the update.

## 4.50.1
- **Pistols are held like in the game**: out in front with both hands. Every gun used the rifle pose, so a Classic
  or a Sheriff sat in the right hand at the chest while the left hand held nothing. The game's own pistol pose is
  used when it's in the export (`TP_Core_BasePistol_S0_IdlePose`, in an agent's folder); without it the pose is made
  from the rifle pose (the right arm stretched out to the left hand). The animations are built again after the
  update (`nexus build-game --data …`).

## 4.50.0
- **The agents move like in the game.** The replay viewer plays the game's own third-person animations on every
  agent: standing, walking and running in eight directions (blended, following where the player looks), crouching,
  in the air, and a death animation, away from the killer. **The bodies stay where they fell** until the round is
  over (the X on the floor gives way to the body; the radar keeps it).
- **Guns in their hands**: each player holds the gun he bought that round, and the one he killed with when he picked
  up another. The default skin of every gun, from the game's files.
- **The agents' portraits on top**, like in the game: your team left, the enemy right, a coloured bar per team, the
  dead greyed out and struck through. The same portrait in the player card.
- **P** plays and pauses in both camera modes. In the free camera **Space** flies up and **Ctrl** down (E/Q still
  work); in the player view Space still plays. In full screen the page keeps Ctrl+W & co. for itself (Chrome, Edge);
  outside full screen the browser closes the tab on Ctrl+W, so use Q there or switch to full screen.
- To get them: export `Characters/_Core` with its animations and `Equippables/Guns` too and copy them into
  `data/game/` (README › 3D maps from the game's files), then `nexus build-game --data …` and restart.
- German texts.

## 4.49.0
- **The replay viewer works like the game's own replays.** The view fills the page; the teams' agents (dead ones
  grey), the score and the round clock on top; the timeline and the controls below.
  - Two camera modes, switched with **V**: **Player** (through a player's eyes: `1`–`0` or his portrait picks him,
    a click on the view the next one, a right click or the mouse's back button the previous one) and **Free
    camera** (`WASD`, `E`/`Q` up and down, `Shift` faster, drag to look, the wheel flies forward).
  - **Space** plays and pauses (it used to make the camera jump), `←` `→` 5 s, `,` `.` rounds, `[` `]` speed from
    0.1× to 8×, **T** hides the controls, **N** opens the Combat Report.
  - The timeline: the rounds (won, lost, the side swap), and for the round kills ◆, deaths ▮, ultimates ★ and the
    spike; a click jumps 3 s before it.
  - No more "click to fly": the replay doesn't take over the mouse or the keyboard's walking keys any more.
- **Combat Report** (N), a drawer on the right: the round's kills with callouts and who saw whom first, *Your
  deaths* (the match's summary and this round's deaths, each with **Show the sightline**: the replay stops where
  your killer first had you, and the line between you two is drawn, red when it's clear), the utility check, and
  the team's comments.
- *See through walls* is now **Outlines**, as in the game.
- **3D maps from the game's files: walls with a window are walls.** A mesh counted as glass when any of its
  materials was glass, so whole buildings and boxes with a pane (Sunset's Elbow, among others) were drawn
  see-through and didn't block line of sight. Now only the glass faces are glass. The maps are built again after the
  update (or `nexus build-game --data …`).
- German texts.

## 4.48.2
- 3D maps from the game's files: **no more spiky shards**. Detailed objects were simplified too hard (some to 2 % of
  their triangles), which turned them into big slanted triangles; now every object keeps at least a third of its
  triangles and small ones aren't touched. The maps are a bit heavier (about 5–6 MB to download, the browser keeps
  them).
- The dark lids over closed-off blocks are only drawn from above: from below or the side they used to float in the
  air as dark plates.
- The maps are built again by themselves after the update (or `nexus build-game --data …`).

## 4.48.1
- 3D maps from the game's files: **no more holes in the floors** and no more slanted walls. The map used to be
  simplified as a whole, which tore gaps where separate pieces meet; now each object is simplified on its own, and
  big pieces (floors, walls, buildings) not at all.
- With the roofs cut away, the closed-off blocks (buildings, the space behind walls) used to be open to the sky;
  they now get a dark lid at the cut, like the blocks on the minimap.
- The maps are built again by themselves after the update (a minute or two in the background, or
  `nexus build-game --data …`).

## 4.48.0
- **3D maps from the game's files**: with VALORANT's map files exported with FModel (USD) on the server
  (`data/game/`, README › 3D maps from the game's files), the 3D maps are the real ones: every wall, floor, ramp and box
  at its real size, merged and simplified, in one colour. Plants, cables, lamps, decals, the vista around the map and
  invisible volumes are left out. *Floor* › *Height* colours by height, *Map areas* by the game's callout zones; roofs
  are cut away so the view from above shows the floors (*Roofs* shows them). Walking uses the game's navigation mesh.
  Maps without files stay rebuilt from the replays.
- Built in the background (`data/maps3d/*.game.*`) or with `nexus build-game --data …`; built again when the files
  change and once when a map's first replays arrive: they check which way round the export's axes are (FModel mirrors
  the world) and measure how high above the floor the replays put players.
- **Agents in the replay viewer**: every player is his agent's real model, in the team's colour, turned the way he
  looks. Walls hide players and their names; *See through walls* shows them again (hidden parts faint). The skeleton
  and skin weights are kept, so animations can come later without converting again.
- **Callouts**: kills name the game's own callout zone where the victim died (and the killer stood).
- **Line of sight and the death review**: from the map's walls, per kill: who saw whom first (in the field of view
  with a clear line to head or body) and by how much, how many enemies had a line to the victim just before he died,
  whether he ever had his killer in view. Shown under each kill in the round's list; *Your deaths* on the replay page
  sums it up for the match with the callouts you died at most.
- New dependency: fast-simplification (simplifies the maps; without it a coarser method is used).
- German texts.

## 4.47.1
- Fixed a test that still expected the old replay text without Custom games (the tests on GitHub failed for 4.47.0;
  Nexus itself was fine).

## 4.47.0
- **Custom games**: replays of Custom games work like any other replay: upload them (or let the Nexus app send them),
  watch them in 3D with the utility check and the team review, and coach them. The match details (names, teams,
  rounds, kills) are loaded from HenrikDev by match id, right after the upload, when the replay is opened, and every
  few minutes for older files; a match HenrikDev doesn't know yet is tried again after 6 hours.
- *Replay files* has a new list, **Custom games and other replays**: replays of matches that aren't in your match
  list (Customs, teammates' matches) with map, mode, date and score, *Watch in 3D*, and *Coach this match* when you
  played in it. Customs still don't count in your stats.
- After an upload the result says which match it was (e.g. *Custom Game: Ascent*) and links straight to the 3D view.
- German texts.

## 4.46.0
- **Smokes are 3D**: real balls of smoke in the 3D scene, cloudy, lit from above, with a soft edge, in the agent's
  colour (Miks green, Clove pink-white, Omen purple, Viper green, Astra violet, Harbor blue, Brimstone orange …).
  Walls hide them like everything else in the map, and inside one you see fog. Mollies and slows are discs on the
  floor, walls stand as columns, recon and traps are small balls, all hidden by walls too.
- **The map in one colour**, with a switch under the map (*Floor*): one colour, **measured · guessed** (floors the
  replays measured vs. filled in from the minimap) or the map areas (sites, mid, attacker and defender side) as before.
  Both on Practice › 3D maps and in the replay viewer; the choice is remembered.
- German texts.

## 4.45.0
- **3D maps are complete**: where no replay has been, the minimap's layout fills in the floor (walkable = the light
  parts of the minimap, worked out per image; boxes and walls stay solid) at the height of the nearest floor a replay
  knows. Every map can be opened now, flat until a replay of it is on the server; replays make the heights exact.
  Shared by Practice › 3D maps and the replay viewer.
- **Utility in the replay viewer**: smokes are balls of smoke (the same from every side), mollies and slows lie on the
  ground in perspective, walls stand as columns, recon and traps are markers. Effects that exist for less than about a
  second (an ability's targeting, like the violet circle when placing Miks' smokes) aren't shown.
- German texts.

## 4.44.0
- **Replay in 3D** (*Watch in 3D* on a match's page and on *Replay files*): the match's replay inside the rebuilt 3D
  map, round by round. Every player with agent, name and view direction; kills, the spike, smokes, walls, mollies and
  recon while they're up. From above (zoomable), through one player's eyes (click him), or flying freely (click the
  map). Play, pause, 0.5× to 4×, ±5 s and round keys, kill feed you can click to jump.
- **Team review**: comments at a moment of a round, kept per match for everyone in the team who can open it; rounds
  with comments are marked. You can delete your own.
- **Utility check** (same page): per player casts per key (C, Q, E, X), rounds with utility, deaths without having
  used any ability that round, and when the first ability of a round comes (attack and defense). The replay numbers
  its ability slots without saying which key is which; Nexus works that out from the match data's totals and, when
  they don't fit, shows the match data's numbers instead of guessing.
- **Nexus app sends every replay**: all files in the Demos folder (also the ones from before the app was set up),
  any mode. A replay of a patch vrfkit can't read yet counts as sent (the server keeps it); one that failed is tried
  again after 3 days. (*Opponents › Replay scouting* already covers opponent prep from replays.)
- The match page no longer says that only Competitive and Premier have replays.
- German texts.

## 4.43.2
- vrfkit looks for a new version every 3 hours instead of once a day (`deploy/nexus-vrfkit-update.timer`), so a
  new patch's replays are readable sooner. A check that finds nothing new is one quick look at GitHub.

## 4.43.1
- `nexus vrfkit-update` (the daily vrfkit update) stopped at once with "No module named 'nexus.store'": wrong
  import. Fixed, with a test that runs the command itself.

## 4.43.0
- **vrfkit updates itself**: `nexus vrfkit-update`, run once a day by a systemd timer
  (`deploy/nexus-vrfkit-update.timer`, install in the README). When vrfkit has a new version it's built in a separate
  folder and tested on the newest replay kept on the server; only if that works does it replace the old one (kept as
  `vrfkit.prev`, `--rollback` goes back). The result shows on the Server page and the Replay files page.
- **Replays of a brand-new patch are kept**: when vrfkit can't read a replay's patch yet ("unsupported replay
  branch"), the upload stays on the server (*Replay files › Waiting for vrfkit*) and is read by itself within
  5 minutes of vrfkit being updated, instead of being refused. Tried once per vrfkit version.
- Replay stats of a match are worked out again when its replay was read again (4.42.1's re-read now reaches the
  stats pages and the utility numbers).
- German texts.

## 4.42.1
- **Replay upload "Error 500" fixed**: some replays have an ability effect (a smoke, a wall …) still active when the
  recording ends; it has no end time, and sorting the effects crashed the import. Those replays now import.
- **Ability casts read again**: newer vrfkit versions store some text columns in a compressed form the cast filter
  couldn't handle ("ability casts not read" in the log), so every replay came in without ability casts (utility
  timing). Fixed; the replay files already on the server are read again once, in the background, after the update.
- An unexpected problem while reading a replay now says so in a sentence on the upload page instead of "Error 500";
  the details are in the server log.

## 4.42.0
- Player overview: every playstyle label is shown again (no "+1"); they wrap onto a second line when needed, and the
  labels have their own row shared by all cards, so the playstyle bars below still start on the same line in every
  card.

## 4.41.0
- **Player overview easier to compare**: the lineup cards now line up section by section, every *Agent roles*,
  *Playstyle*, *Thrives in* … starts on the same line in every card of a row, whatever is above it. The agent-role
  legend always shows all four roles in the same places (0 % faded), the playstyle chips fit on one line (two, then
  "+N" with the rest on hover), *Struggles in* and *Best maps* are always there ("nothing stands out yet"), name and
  numbers each on one line, and the playstyle bars all have the same length.
- German texts.

## 4.40.0
- **Replay files page** (*Performance › Matches › Replay files*, or *Upload replays* on the matches page): upload
  replay files of any match without starting a coaching run. Several at once (pick them or drag them in), one after
  another with progress; each says whether it's one of your matches (and which map) or another match (kept for that
  one). Teammates can upload for a shared player too. The page lists your matches that have a replay (with *Coach this
  match*) and your last 15 matches without one, so you see what's still worth uploading before the next patch
  deletes it. It warns when the server can't read replays (vrfkit missing).
- 3D maps without replays link straight to it; Ctrl+K finds it.
- German texts.

## 4.39.0
- **Does training help?** (*Practice › Aim › Aim insights*): each trainer skill next to the match number it should
  move: one taps and micro-adjusting → headshots, flicks, peeks and reaction → first duels won, target switching →
  kills per round, tracking → K/D. Week by week for the last 12 weeks: weeks you trained the skill (3+ rounds) against
  weeks without it, and whether the rating and the match number go up and down together. Until there are enough weeks
  (3 trained and 2 without, both with games; 5 weeks for "together") it says how many are still missing, and it never
  claims more than the numbers show.
- **Faster pages**: pages, data and scripts go out gzipped (the aim trainer page: 240 KB → 31 KB, its script 106 KB →
  33 KB), and scripts and styles of a version are cached by the browser instead of being checked on every page.
- **3D maps on the phone**: left thumb moves, right thumb looks around, a jump button; smaller radar on small screens.
  A map is now rebuilt in the background (every 5 minutes) when its replays change, so the page doesn't wait, and the
  rebuild itself is faster.
- Mobile: the scrims page showed its cards as a dark layer over the page on phones (fixed); tabs wrap onto a second
  line on small screens instead of hiding off the edge.
- German texts.

## 4.38.0
- **Fewer menu entries, grouped by topic.** The sidebar now lists topics, the pages of a topic are tabs at the top of
  the page: *Match day* (This week, Opponents), *Strategy* (Comps, Plans & strats), *Performance* (Matches, Stats),
  *Practice* (Today, Aim, Game sense, Ask the coach), *Team practice* (Practice, Review: review evening, recordings,
  scrims) and *Roster & setup* (Team, Player & playbook). Tabs you can't open (team settings for a non-owner) aren't
  shown. The player picker keeps you on the same page for the other player.
- **Today** (*Practice › Today*): what to practise today, in order: the warm-up (marked done once you played it),
  map prep for this week's Premier map of each of your teams, the skill to train next (20 or 10 minutes), waiting quiz
  questions, your focus of the week, this week's numbers, and links to the other tools.
- Ctrl+K also finds Today, the aim trainer, aim insights, mouse & monitor, callouts, 3D maps, sound, check-in, scrims,
  recordings and the aim board.
- German texts.

## 4.37.0
- **This week in the aim trainer** (Aim page): runs, minutes and days this week, every skill rating with its change
  since last week, new bests, and what to train next (a skill that went down, else your weakest) with a button that
  opens a 20-minute session of it.
- **Aim board** (*Team › Practice › Aim board*): everyone's skill ratings side by side with the change since last week
  and this week's training, and a **weekly challenge**: one scenario for the whole team (the owner picks it, a team
  sandbox scenario too, or it rotates by itself) with a leaderboard of everyone's best normal round this week.
  *Play it* opens it in your trainer.
- The aim board is posted to Discord with the weekly focus (same day and hour), or by hand from the board.
- German texts.

## 4.36.0
- **The warm-up follows your weakest skill**: still three 30 s rounds, grid flicks first, then the two easiest
  scenarios of the skill with your lowest rating (once two skills have a rating; until then grid, head-line and micro
  taps). The warm-up card says which skill.
- **Map prep** (trainer page): about 10 minutes for one map: one taps to warm up, every spot of that map from *Map
  angles* (up to four, 60 s each), a round of your weakest skill, and a button to the callouts quiz of the map at the
  end. The match screen links to it with the week's map, next to the warm-up.
- The match screen's warm-up card now has *Open the trainer* when your warm-up is the Nexus trainer.
- German texts.

## 4.35.0
- **3D maps** (*Practice › 3D maps*), first step: a map rebuilt from the replay files on the server. Every spot a player
  stood on is floor at that height (also a second floor above, like Heaven over Market), the gaps between paths close
  together are filled, everything else is a wall. Rebuilt again when new replays of the map come in.
- Walk around it: WASD, Shift to walk, Ctrl to crouch, Space to jump, F to fly, your Valorant sensitivity for the
  mouse. Steps and ramps are walked up, walls and boxes block you.
- Radar in the corner (R) and callout names in the world (C), both switched on and off and remembered; colours per area
  of the map (sites, mid, attacker and defender side) from a palette per map.
- With one or two replays a map is incomplete: corners nobody walked into are missing, and walls stand where nobody
  went. It gets better with every replay. The rebuild is tuned on test data so far and will be tuned on real replays.
- German texts.

## 4.34.0
- **Plays as** (Team settings › Teammates with access): the owner links a teammate's account to their player, so they
  can edit their own pool on the comp sheet even when their in-game name doesn't match the Riot ID.
- The comp sheet tells a teammate who isn't linked yet how to get linked, instead of just not showing *Edit*.
- Replay files: Nexus now keeps 10 positions per second per player from new uploads (was 4), for the 3D map rebuild
  coming next. Corrected: replays exist for Unrated, Competitive, Swiftplay and Premier, not only Competitive and
  Premier (Nexus never filtered by mode, only the texts were wrong).
- German texts.

## 4.33.0
- **Sandbox** (bottom of the aim trainer page): make your own scenarios from the trainer's 14 building blocks (flicks,
  targets that vanish, several on a wall, spider, bursts, moving targets, pop-ups, one taps, strafe tracking, path
  tracking, around you, switch tracking, peeks, hold the angle). Sliders and switches for every setting, *Try it*
  before saving, save for yourself or a team, change or remove your own (the team owner can remove the team's).
- Share a scenario as a code (`NX1-…`); pasting one adds the same scenario. Only settings are stored, never code, and
  the server checks every value against its range.
- Your scenarios keep scores like the built-in ones, and tagged with a skill they join that skill's sessions (at their
  difficulty) and its rating.
- German texts.

## 4.32.0
- **Train one skill** (aim trainer): pick tracking, snappy flicks, one taps, micro-adjusting, target switching,
  reaction or peeks and angles, and 10, 20 or 30 minutes. A session walks up that skill's ladder of scenarios (easy to
  hard) from the first one you aren't steady at yet, two 40 s rounds each, after a warm-up round.
- **Adaptive rounds**: after every round of a session the next one gets harder (targets 8% smaller, 7% faster) when it
  went well, easier when it didn't; the results screen says which. These rounds don't count for your bests.
- **Skill ratings** (0–100): per skill from your last 12 runs of its scenarios (accuracy, time on target, speed, how
  hard the scenario and the round were), with a chart by day. They compare you with yourself.
- **One taps**: 7 new scenarios where only the first shot counts, a miss and the target is gone: heads at head
  height near, far and close, three at once, quick ones, peeks from cover, and the doorway with an enemy model.
  108 scenarios in all.
- German texts.

## 4.31.0
- **VOD review**: watch a match recording together. *Review the recording together* on a report with a recording,
  or *Team › Practice › Recordings* for all of the team's recordings (with how many comments each has). Pause, draw
  on the frame (pen, arrow, circle, five colours), comment at that moment; each drawing shows at its time in the
  video. The timeline marks the rounds (won or lost, from the report) and the comments; jump to a round, slow down
  to 0.25×, step frame by frame. Teammates' new comments come in while you watch.
- Everyone in a team with that player can watch and comment (the recording too, not the rest of the report);
  whoever wrote a comment and the report's owner can remove it.
- German texts.

## 4.30.0
- **Scrims** (*Team › Practice › Scrims*): the team's scrim log. Per scrim: date, opponent, map, score, the side you
  started on and the first half (optional), what went well and what didn't, in words and as topics (retakes, trades,
  pistol rounds, comms and more). Over all scrims: won–lost, rounds won, the last ten results, per map and per
  opponent, rounds won per side, and *What the scrims show*: the topics that keep coming up as a problem or keep
  working, the best and worst map, the weaker side. Filter by map or opponent.
- Everyone in the team adds scrims; whoever wrote one and the team owner can change or remove it.
- German texts.

## 4.29.0
- **Sound** (*Practice › Sound*): hear where a sound comes from (headphones). Footsteps, a reload or a beep play once
  from somewhere around you, in 3D (the browser's HRTF panner); click the direction on a radar. Modes: *Direction*,
  *Distance* (also near or far) and *Height* (also above, same floor or below). 15 sounds a round, the closer the more
  points. Shows how far off you are on average, front/back mix-ups, and a wheel of how far off you are by direction.
  *Test the sound* checks left and right.
- The sounds are made in the browser, not Valorant's: what's trained is hearing the direction.
- German texts.

## 4.28.0
- **Map angles** in the aim trainer (above the library, and as a scenario in *Duels*): pick a map and where you stand
  (hold a site facing its main, or take it from main facing the site). Enemy models peek from behind cover at the
  callouts in front of you, at their real direction and distance on the map; the callout's name shows when one
  appears. Only headshots kill. The maps you play most come first.
- The map data has callout positions but no walls or heights, so every enemy is at your height and each spot gets a
  piece of cover.
- German texts.

## 4.27.0
- **Callouts** (*Practice › Callouts*): a quiz on the minimap. *Learn* shows every callout of a map, *Find it* names
  one and you click where it is, *Name it* lights up a spot and you pick its name from four nearby ones (keys 1–4).
  12 questions a round, faster answers score more, the callouts you get wrong come up more often. Per map: how many
  you know, best scores per mode, the ones you miss most. The maps you play most come first.
- German texts.

## 4.26.0
- **KovaaK's is gone from the web pages**: no KovaaK's page, no KovaaK's routines in the Aim library or warm-up, no
  KovaaK's share codes in *Add a routine*, no KovaaK's question in *Ask the coach* (and the coach no longer gets your
  KovaaK's scores), no KovaaK's in Settings, Account and This PC. If your warm-up was a KovaaK's one, it falls back
  to the Nexus trainer warm-up (if you've played the trainer, or have no warm-up routine of your own).
- Nothing is deleted: the code, your imported scores and saved share codes stay, and the desktop app's endpoints still
  work. One switch brings it all back: `WEB = True` in `nexus/stats/kovaaks.py`.
- German texts.

## 4.25.0
- **KovaaK's has its own page** (*Aim › KovaaK's*): the coach's playlists, community share codes, your imported scores
  and the scenarios the coach picks from moved off the Aim page. The Aim page is now the warm-up, what your matches
  show, the routines and the library; one card at the bottom opens KovaaK's (with how many runs you imported).
  Everything works as before: downloads, imports, the desktop app, KovaaK's runs as warm-up days.

## 4.24.0
- **57 more aim trainer scenarios, 100 in all**, modelled on the drill types KovaaK's and Aim Lab are known for
  (our own versions, names and texts), in two new groups and the old ones:
  - Moving targets: bouncing targets (normal, fast, close, tiny), a target that jinks, targets that hop up and fall,
    a moving target that respawns (near and far), strafing targets and strafing heads, a horde walking at you
    (normal and fast), shrinking targets.
  - Switch tracking: three moving targets, each goes down after a moment of fire on it; also fast, evasive (they
    dodge while you're on them), wide, small and floating.
  - Flicks: behind you (up to 175°), spider 180, speed and precision versions, low and high flicks.
  - Switching and precision: grid speed / precision, six shot precision, wide walls with three and five targets,
    heads at any range, triple tap, burst flicks (a group of three or four, far from the last group: wide and micro).
  - Reflex: side vision (far to the sides), pop-ups (several at once), friend or foe (don't shoot the blue ones, they
    cost points; also fast), reflex close and at head height.
  - Tracking: line tracing, arcs, stars (also micro), circles (also small), blink tracking (the target jumps away),
    tracking above and below you, long strafes (also close), zig-zag, fast around you.
- Results show the blue targets you hit (friend or foe) and the targets you took down (switch tracking).
- German texts.

## 4.23.0
- **Aim trainer scenario library**: 32 new scenarios, 43 in all, in six groups with a difficulty each:
  - Flicks: mid-range, wide (50–70°), vertical, tiny, spider (out and back to the middle).
  - Switching: six shot, head-line switching, close switching (up to 65° apart), tiny switching, double tap
    (two hits per target).
  - Reflex: targets that vanish after about a second, shorter after every hit (normal, small, wide).
  - Precision: pinpoint, far head-line, far spider, micro spider.
  - Duels: far and fast peeks; the doorway with an enemy model as close angle, long angle, jiggle peeks, wide swings
    and runners (headshots only).
  - Tracking: smooth, fast strafes, small target, jumping strafes, crouch spam, around you (a target circling you),
    air tracking, up and down.
- The scenario list is a library: filter by group and difficulty, search (in English and German), "not tried yet".
- The daily training picks from the whole library by what your matches show.
- German texts.

## 4.22.0
- **Quiz on the playback**: each question shows the round on the minimap up to the moment it asks about, locked
  there (no later kills on the bar or in the list, no round length) until you answer; then it plays on so you see
  what happened. If your coaching report of that match commented on the round, the coach's summary, mistakes and
  better option are shown with a link to the report. Questions from older quizzes work as before, without the map.
- **Who should learn what** (*Strategy › Comp sheet*): the agents your maps need (ideal comp, or picked by a third
  of the teams in your lobbies) that nobody has in their pool, the thin roles, and per player the one or two of
  those agents that fit best (how much they play the role, their ACS on it against players of their rank on the
  same agents; a player who alone covers another role stays there). *＋ Add to pool* adds it to the player's pool.
- The review evening's playback builder is shared with the quiz.
- German texts.

## 4.21.0
- **Team economy** (*Strategy › Economy*): the team's buys in your matches together, next to the teams in the same
  lobbies (same maps, patch and ranks): round win rate per buy and per matchup, forces that were lost and left you
  broke the next round, split buys (2+ on rifles while 2+ save), the round after a won pistol, who bought while the
  team saved (and the other way round) and how many rounds per match are lost to buys. Plain lines on what stands
  out; the weekly focus coach gets the same numbers.
- **The opponent's replays on match day**: when a scouted Premier team is in your replay files (3+ of the same
  players), the opponent card on the *Match screen* and the team's scouting page show its habits on the map with a
  link to *Replay scouting* and *Write counter-plans*. The *Match-day brief* (page and Discord post) lists every team
  of your division you have replays of.
- Fixed: posting the match-day brief to Discord failed when only one side's round win rate was known.
- German texts (also the matchup descriptions on *Rounds & economy*).

## 4.20.0
- **Lineups from your replay files** (*Strategy › Lineups*): utility one of you threw from about the same spot
  (within 4 m) to about the same spot (within 3 m) three times or more shows as a suggestion, with a small map of
  the throw, where it lands, the usual time and who throws it. *＋ Add* puts it in the library (add a clip later).
  The replay extracts are worked out once more to know where each throw came from.
- **Notes in your coaching reports**: the report's playback has *✎ Note* too (only you see them), *⇢ Strat board*
  (into your team's strat book) and the new picture buttons. Older reports get them as well (the current playback
  is loaded into the report).
- **A moment as a picture**: *⤓ Picture* saves the playback as it's shown (zoom, utility, notes) as a PNG; *📷 Discord*
  posts it with the notes around that time, from a report to the team's clip channel and from a review evening to
  its review channel.
- German texts.

## 4.19.0
- **Counter-plans from replay scouting**: on *Replay scouting*, *Write counter-plans for <map>* gives the coach the
  team's habits from the replay files (setup and spots at 20 s, utility with place and time, plants) together with
  your numbers, comp and roles. It writes 3 game plans (2 attack, 1 defense) built to punish those habits, each
  saying which habit it uses. They show under *Game plans* as *Counter-plans against …* (replacing that map's
  plans; *Write plans* makes general ones again) and the Discord match prep names the opponent.
- **Goals from "You vs your rank"**: every number that's behind your rank (or, where you're there already, a rank
  higher) has a *＋ Goal* button. It sets a goal for the next 10 games on the Habits page, which checks itself
  against your games. New goal numbers for that: kills, deaths and assists per round.
- German texts for both.

## 4.18.0
- **You vs your rank** (*Stats & maps*): your ACS, kills / deaths / assists / damage per round, headshot share, KAST
  and opening duels against the other players of your rank in your own matches (within one division, by the rank
  shown in each match), and against the players a rank higher once there are enough of them. Clear differences in
  green / red plus a line on the biggest ones. Game rows are rebuilt once from the cache (row v7) to get everyone's
  numbers; the coach gets the comparison too.
- **Notes on the playback** (*Review evening*): pause, press *✎ Note*, draw on the map and write a line. Everyone
  sees it on the time bar and in the *Notes* list; the drawing shows around its time and the playback stops there
  (*stop at notes*, can be switched off). Your own notes can be deleted, the host can delete all.
- **⇢ Strat board** on the review evening's playback: this moment as a new board in the strat book, with everyone
  alive where they stand (both teams, with names), the utility that's up and the drawings.
- **Replay scouting** (*Match day › Replay scouting*): from the replay files of your matches, how a team you played
  sets up (e.g. "A 2 · Mid 1 · B 2" at 20 s), the spots it takes, the utility it throws (type, place, usual time) and
  where it plants, per map and side, on the map. Works for your own team too ("how readable are we"). A team met
  more than once (three or more of the same players) is put together.
- The review evening's minimap uses the replay file when there is one (all ten players' paths, placed utility).
- German texts for all of it.

## 4.17.0
- **When you play best** (*Progress*): your win rate by game in the session (games less than 75 minutes apart count
  as one session), after 0 / 1 / 2+ losses in a row, by time of day and by weekday, each bar green / red when it is
  5 points above / below your overall win rate, faded when it rests on few games. When a difference is clear the
  page says it in a sentence ("From the 4th game of a session the win rate drops from 56% to 41%: stopping after 3
  games is worth trying"). The coach gets the same numbers.
- **Who plays well together** (team *Player overview*): every pair of teammates with games, win rate, how often they
  traded each other and how often both died alone in the same round, plus the best and weakest pair, the pair that
  trades each other most and the one that splits up most. The weekly focus coach sees each player's pairs.
- German texts for both.

## 4.16.4
- **Rank over time stays current**: besides HenrikDev's stored rank history (long, but only updated when HenrikDev
  looks the account up, so it could lag days behind), every import now also reads the live history of the last
  ranked games. Both are merged, nothing is counted twice. The import log shows both ("recent rank", "rank
  history").
- The rank chart's labels no longer blow up on wide screens (normal font and size).

## 4.16.3
- **Placed utility in the round playback** (reports with a replay file): smokes (grey areas), slows and mollies /
  damage zones (coloured areas), walls, traps, recon bolts and drones (pulsing ring), orbs and flashes (ability
  icon), each at its spot for as long as it lasted, outlined in the owner's team colour; hover for who and which
  ability. From vrfkit's effect actors (class, spawn spot, open / close); a thrown projectile is placed where it
  last moved. Replays stored before are read again once; run the coaching again for older reports.

## 4.16.2
- **Utility in the round playback** (reports with a replay file): a ⚡ pulse where a player used an ability, small
  ticks under the time bar (your casts taller), "⚡ N" abilities so far next to each player, your own casts in
  *Round events*, and a *utility* switch to hide them. Buy-phase casts show at 0:00. Reports made before this
  update get it when the coaching is run again.

## 4.16.1
- **Replay files on the Server page** (*Server*, admins): how many matches have a replay file, their size, how many
  were uploaded in the last 7 and 30 days, the last upload, how many still have the .vrf, how many were lined up
  with the match data and how many have ability casts, replays per map, and whether vrfkit works. Their size is
  also listed under *Disk*.

## 4.16.0
- **Utility timing from replay files**: the ability casts in the replay (vrfkit's *AbilityCastsThisRound*) give
  *Utility before the first fight*, *Died without using utility* and *First ability* (median, attack / defense)
  on *Habits › From your replay files*, and the coaching run sees each round's casts. Replays stored before are
  read again once (needs the kept .vrf and vrfkit).
- **Check-in reminder on Discord**: a Premier review posted to Discord starts with "How did it go?" and a link to
  that match's check-in. Reviewed Premier matches show on the check-in page right away, before the next stats
  update.
- **Releases tag themselves**: merging a PR that raises the version tags exactly that commit and starts the
  Windows app build (`.github/workflows/release-tag.yml`); it refuses when the three version numbers differ. No
  more `git tag` by hand.

## 4.15.0
More accurate coaching: the coach knows how reliable each number is, sees more than the kill moments, and learns
whether its advice worked.
- **Replay-file numbers** (*Habits › From your replay files*): untradeable deaths (no teammate within 15 m then
  or in the next 3 s), retake arrival (got to the spike, after how many seconds), and setups: where each player
  stands 20 s into the round per map and side, with the win rate of each spot. Also given to the coach.
- **Recent games and the current patch count more**: half the weight every 45 days, older patches 60 %, stronger
  lobbies a bit more. Used by the comp maker (all modes) and the coach; shown on *Stats & maps › How much the
  numbers tell*.
- **Buy state and lobby strength**: rounds split into full buys, anti-eco and your own eco / force (round win
  rate, K/D), with a note when the K/D mostly comes from anti-ecos; games against stronger / similar / weaker
  lobbies. The buy states are part of *Thrives in / Struggles in*.
- **"Solid" or "early sign"** on every playstyle label and situation (*), and in the coach's data; the coach must
  quote the number behind each point and call early signs early signs.
- **Goals** (*Habits › Goals*): a number, a target and the next games, checked automatically after every game
  (reached / missed). Set by the weekly focus, by *Make it a goal* on a habit, or by hand. The coach sees the
  results and changes approach where a goal was missed.
- **Post-match check-in** (*Match day › Check-in*): who called, comms and mood (1–5), one line, in about 20
  seconds. From 3 votes, the IGL suggestion follows the team's answers instead of a guess. Used in Premier reviews,
  the weekly focus and *Ask the coach*.
- New habit: **Dying with utility unused** (deaths in rounds without any ability, from the match data).
- Rows are rebuilt from the cached matches at the next stats update (patch, lobby ranks, kills per round).

## 4.14.1
- **Comp sheet uses the space better.**
  - *Ideal composition*: a map with a comp is now one full-width row: the map with its source and buttons on the
    left, then a wide column per agent with the players who have it in their pool (green = high in the pool, red =
    low; long names are shortened, hover for the full name). Maps without a comp are small cards below and no longer
    stretch to the height of the others.
  - *Agent pool*: each column shows the top 8 agents, "+ N more" / *Show all agents* opens every list at once so
    the columns stay comparable. Long player names no longer push the column header out.

## 4.14.0
- **Follow our agent pools**: a new switch next to *Make comps with* (comps page), on the comp sheet and in the
  team settings. When it's on, the comps use each player's agent pool from the comp sheet in every mode (Map
  rules + your stats, Most comfortable, From the web, Your stats only), for drafts and the Discord prep too:
  - agents a player marked *won't play* are left out;
  - agents he ranked high get a bonus; in *Most comfortable* his own order counts instead of games played;
  - agents he added by hand can be picked even without games (no "new agent" penalty in *From the web*).
  Each pick says why, e.g. "#1 in Sam's agent pool". Off by default; the team owner switches it.

## 4.13.0
- **Comp sheet** (*Strategy › Comp sheet*): the team's agent pool and ideal comps on one page.
  - *Agent pool*: a column per player, best agent first and coloured green to red, made from the stats (most played,
    then win rate). Each player can reorder his own list, add agents and mark agents he won't play; the team owner
    can edit every list. *Back to the stats* resets a list.
  - *Ideal composition*: per map the comp web sources name most (searched with one click, also when the comps page
    uses another mode) or 5 agents set by hand. Under every agent: who has it in his pool and at which rank,
    "nobody" if no one does.
- **Fix: "From the web" said web search was off** although it is on (DuckDuckGo by default). The check looked at a
  setting that doesn't exist; it now uses *Settings › Web search*.
- **Explanations that open**: the labels in the player overview (playstyle, thrives / struggles, suggested role,
  IGL / Operator, table cells) show their explanation in a popup on hover, on keyboard focus and on tap (phones).
  Before, only a "?" cursor appeared and nothing came up.

## 4.12.0
- **Playstyle labels** in the player overview, independent of the team role: up to three of *Aggressive*,
  *Patient*, *Clutch player*, *Trader*, *Lone wolf*, *Survivor*, *Fragger*, *Playmaker*, *Brawler*,
  *Long-range duelist*, *Operator player*. Hover a label to see the numbers behind it.
- **Thrives in / struggles in** per player: opening duels, clutches, retakes, post-plants, close / mid / long-range
  duels, attack vs defense, fighting away from vs next to the team, trading teammates; compared with typical ranked
  values, with a minimum number of rounds and small samples pulled towards typical. In the full view too.
- Both come from the round data of the stored games; no model needed.

## 4.11.0
- **Player overview** (*Roster & setup › Player overview*): who plays what, at a glance. Per player the role (yours
  from *Roles*, else the suggestion) and IGL / Operator, the most played agents, the split over Duelist / Initiator /
  Controller / Sentinel, the playstyle (four bars, in words, closest pro) and the best maps. On top: which agent roles
  every starter plays regularly, roles nobody covers, two players with the same main. Two views: **Top 5 agents**
  (cards) and **All agents** (every agent and every map in a table, players side by side). Calculated from the games,
  no model needed.

## 4.10.1
- **Make comps right on the comps page** (Strategy › Comps): pick how the comps are made (Map rules + your stats,
  Most comfortable, From the web, Your stats only) and click *Make comps*; no trip to the team settings. With
  *From the web*, the selected map is searched right away if it hasn't been yet. Teammates see which mode is used;
  the team owner changes it.

## 4.10.0
- **Comp suggestions, four modes** (team settings): *Map rules + your stats* (default, as in 4.9), *Most comfortable*
  (every player on what he plays most, on that map first; win rates don't count), *From the web* (comps that web
  sources name for the map, handed to your players by their numbers, with the sources linked; *Search comps for
  <map>* / *All maps* on the comps page, needs Settings › Web search) and *Your stats only* (as before 4.9).
  Drafts and the Discord prep use the team's mode too.
- **"You are" is gone** from the comps page: you are the team player whose Riot ID is your in-game name (Account),
  linked by itself. Links set before stay.
- **Dropdowns readable in every style**: the open list of a select (e.g. the model picker) was see-through in the
  Neon and HUD styles, especially in the Windows app.
- Security (CodeQL): replay file paths only take a match id and must stay inside the replays folder; the vrfkit
  test no longer shows the system's error text (it goes to the server log).
- README: installing vrfkit without Docker needs a C compiler and linker (`build-essential`).

## 4.9.0
- **Replay files**: VALORANT's own replay of a match (`.vrf`, downloaded in the game's match history, Competitive and
  Premier) has every player's position for the whole round. Upload it on the match's coach page (*Replay file* card)
  or let the Nexus app send new ones by itself (*This PC › Replay files*). Nexus reads it with
  [vrfkit](https://github.com/yakisoba0728/vrfkit) and lines it up with the match data by the kills, so:
  - the round coaching gets where **both teams** really were, per 10 s (setups, stacks, rotations, timings), not only
    what your minimap showed;
  - the report's replay draws **all ten players' real paths** instead of estimating them between kills;
  - no recording is needed for that; a VOD still gives the jump buttons.
- **Switch back**: *Settings › Replay files › Positions* = *VOD minimap only* makes reports exactly as before.
  With *Replay file when there is one* (default), a match without a replay file, or with one that doesn't fit the
  match data, uses the VOD minimap as before. The report header says which positions were used.
- **vrfkit**: the Docker image builds it. Without Docker install it once (README, *Replay files*); *Settings › Replay
  files › Test* checks it. New dependency: `pyarrow` (`pip install -e .` installs it).
- **Team comps with map rules**: *Comp suggestions* in the team settings. *Map rules + your stats* (default) adds what
  the stats can't know: the role mixes that work on each map, the agents a map needs or rewards (a Viper wall on Breeze
  and Icebox, recon on Ascent, …), and for every comp a controller, at most two duelists, someone to flash corners and
  someone for information. Every rule that changed a comp is shown under it, and the picks say why. *Your stats only*
  makes comps exactly as before. Admins edit the rules under *Settings › Map rules for team comps*; a team's own map
  meta still wins.
- Nexus app for Windows 4.9.0: sends replay files from VALORANT's Demos folder (on by default; each file once, one the
  server can't read is not sent again).

## 4.8.0
- **Aim insights** (*Practice › Aim insights*, or *Aim insights* on the trainer page): every round in the aim trainer
  now measures how you aim, and the page shows what stands out over the last 30 days:
  - flicks per direction: slower to the left than to the right (or up than down), small corrections or big turns that
    take long, flying past targets or stopping short;
  - where missed shots land (above, below, left, right of the target);
  - tracking: on target while it moves left against right, behind or ahead of it, how long it takes to be back on it
    after a direction change;
  - duels: reaction to peeks from the left and the right, where your crosshair waited (below or above head height), body
    shots instead of headshots;
  - how much your scores jump around.
- Each finding says what was measured, gives tips for your **hand and grip** (pick right or left hand and palm, claw or
  fingertip on the page: a slow side toward the thumb needs more forearm, flying past with a fingertip grip needs a
  little palm contact, …) and links the scenarios to play (*Play …* opens the scenario in the trainer). What's already
  good is listed too.
- **Charts**: a skill profile (flick speed, accuracy, small fixes, tracking, reaction, crosshair placement,
  consistency), a wheel of flick speed per direction coloured by flying past or stopping short, a map of where missed
  shots land around the target, tracking left and right with a behind/ahead gauge, peeks per side with where your
  crosshair waited, flick time by size, and scores over time per scenario.
- **Focus training**: the scenarios for the top findings, two rounds each, on the insights page and as a third plan on
  the trainer page. Finishing it ticks it off on the Aim page like the warm-up and training.
- The coach (*Ask the coach*) knows the top findings, your strengths and your grip.
- Only rounds played from this version on carry the measurements; older scores stay as they are.

## 4.7.2
- **Availability: everyone sets only their own days**, the team owner too. And nobody has to pick who they are: Nexus
  finds your player by the in-game name you entered when signing up (or under *Account*, `Name#TAG`), or by an
  existing link to your player on the team page. Your row is at the top and marked *You*; the other rows can't be
  clicked. Without an in-game name, the page says where to set it.

## 4.7.1
- Sens finder chart: point at a dot to see that round: the sens, cm per 360° with your DPI, how good it was compared
  with that test's best, and the day and length of the test (tap on a phone). The dot nearest the pointer is picked,
  so dots close together can each be reached.

## 4.7.0
- **No more pauses in the sens test**: a new flick target was placed from where you aimed, and after a few low ones it
  could land in the floor, hidden, so you searched until the round moved on. Targets now always stay between floor and
  ceiling, every part of a round starts at your crosshair, and between rounds a line says which test is next. If the
  browser itself stands still (another program, a busy tab), the result says so, so it isn't taken for the trainer.
- **Crosshair inside the trainer**: *Crosshair* on the start, pause and result screens opens the settings next to the
  game, so you see your real crosshair while changing it (Valorant code in and out as before). Esc or *Done* closes it.
- **Sens finder in 5, 15 and 30 minutes.** 15 and 30 minutes play close flicks, far flicks, close, far and reactive
  tracking in every round and show which sens each part likes (flicks often like a little less than tracking). 30
  minutes: more sensitivities, the close ones three times, your own sens at the start, middle and end to measure tiring,
  and a minute's break halfway. Longer tests count more (15 min twice, 30 min three times). Tiring is now worked out
  from all rounds at your own sens.
- **New scenarios**, grouped into flicks, duels and tracking: *Close flicks* (big targets far to the side, an enemy next
  to you), *Far flicks* (small targets on a long angle), *Close tracking*, *Far tracking*, *Reactive tracking* (short
  ADAD strafes and sudden stops), and **Hold the angle**: you hold a doorway and an enemy model swings wide, jiggles or
  runs through from the left or the right. Only a headshot kills; body shots and enemies that got away are counted.
  Today's training can pick them too.

## 4.6.1
- **Aim trainer: fullscreen** while playing, on by default (a switch next to the sensitivity; F switches it while
  playing). In the Nexus app the whole window goes fullscreen.
- **Crosshair drawn on the screen's real pixels**: with Windows display scaling (e.g. 125%) the browser stretched it
  by a fraction of a pixel, which made the lines look smeared and uneven. It's also exactly the same on all four
  sides now (the right and bottom lines sat one pixel further out), in the game and in the preview.

## 4.6.0
- **Aim trainer** (*Practice › Aim trainer*): Nexus's own aim trainer in the browser and in the Nexus app. It plays
  like Valorant: your Valorant sensitivity, Valorant's field of view (103° at 16:9) and raw mouse input through
  pointer lock (Chrome, Edge and the Nexus app; other browsers say that Windows' acceleration applies). Five
  scenarios: grid flicks, head-line flicks, micro taps, peek reaction (enemies peek from behind cover) and strafe
  tracking. *Today's warm-up* is three short rounds; *today's training* picks the scenarios that fit what your matches
  show, the one furthest below your best first. Scores, best and trend per scenario, kept per player. Finishing a
  warm-up or training ticks it off on the Aim page, where both are new routines (*Open the trainer*).
- **Sens finder** (in the aim trainer), in two modes. *Quick* (about 5 minutes): one warm-up at your sens, then ten
  20-second rounds of a mixed test (flicks, micro corrections, tracking), five sensitivities from 70% to 130% of yours
  and five close around the best of those. *Thorough* (about 11 minutes, counts twice): two warm-ups, then 21 rounds of
  25 seconds, seven from 65% to 150%, six close values played twice each, and your own sens at the start and the end:
  how much worse the last one was shows how much you tired, and the rounds in between are corrected for it. Both
  blind and in random order. It measures how you hit: overshooting the target (too fast),
  stopping short (too slow), time to hit, accuracy and time on the moving target. A curve through the results gives the
  recommended sens and the range that works about as well, with cm per 360° and a chart. Tests of the last 90 days are
  combined (each scaled to its own day), and it says how sure it is (one quick test, or several days that agree). If the best
  was at the end of what was tested, the next test starts there. A change of more than about 10% comes as weekly steps.
- **Crosshair** (in the aim trainer): like Valorant's crosshair, in screen pixels: colour, outlines, centre dot, inner
  and outer lines (length, thickness, gap, opacity), with a preview. Paste your Valorant crosshair code to take it over,
  or copy yours as a code for Valorant. Kept per player.
- **Esc pauses properly**: during a round and during the countdown, with *Continue* (also Enter or Space), a short
  countdown back in, and the round goes on where it stopped. Esc no longer closes the trainer by accident, and when the
  browser needs a moment after Esc before it can lock the mouse again, *Continue* waits for it.
- In the sens finder's test the moving target now appears right at the crosshair and moving, with *Track it* and the
  target lighting up while you're on it (it looked like a pause before). Between rounds: 2 seconds instead of 3.
- **Mouse & monitor** (*Practice › Mouse & monitor*): the real DPI of your mouse (move it a known distance along a
  ruler, several tries averaged, compared with the DPI you set, with a hint when the browser's display scaling is the
  difference), the polling rate, the refresh rate your screen really shows (with a moving test square), and a button
  test that catches worn switches that double-click. Plus eDPI and cm per 360° with the DPI you set and the one
  measured. *Save* keeps the values for the trainer and the coach.
- *Ask the coach* knows the trainer scores and your mouse (sensitivity, measured DPI, cm per 360°, polling and screen
  rate).

## 4.5.0
- **valcoach is now Nexus.** The name in the app, the Python package (`nexus/`), the command (`nexus web`,
  `nexus --version`), the service (`deploy/nexus.service`), the Docker image and the environment variables
  (`NEXUS_BACKUP_ROOTS`, `NEXUS_MODEL`). What carries over by itself: `data/valcoach.db` is renamed to
  `data/nexus.db` at the first start (with its `-wal`/`-shm` files), backups named `valcoach-backup-…` still count
  for the list and how many are kept, the old `VALCOACH_*` variables still work, logins and the language cookie
  stay. Once on the server: `pip uninstall -y valcoach && pip install -e .`, then install `nexus.service` instead
  of `valcoach.service` (README › *Coming from valcoach*). The GitHub repository keeps its name for now.
- **Nexus for Windows instead of the companion app.** One app that shows Nexus in its own window (WebView2) with
  everything the website has, plus **This PC** in the menu, which only exists in the app: the player, a tile each
  for playlists, scores and Medal, the two folders, the switches, the activity, *Sync now*, updates and *Change
  server*. You log in in the window like on the website; the website then gives the app its own key for that PC
  (`POST /account/devices/pair`, with the session and the usual same-site check), so there's no second login. Tray
  icon, *Start with Windows*, the installer and the updates stay. Links to other websites open in the browser, and
  only Nexus's own pages can talk to the app.
- **From the companion app:** it updates to the new app by itself (each release has the installer a second time
  under its old name, `valcoach-companion-setup.exe`). The installer removes the old program file and shortcuts,
  the app takes over the settings, what was uploaded already, the device key and *Start with Windows*.
- *Account*: the section is now *Nexus app for Windows*; the coach page says *From the Nexus app*.

## 4.4.2
- **Companion app without the long scroll:** a sidebar with *Overview*, *KovaaK's*, *Medal* and *Settings*, one page
  at a time, in a wider window. *Overview* has the player, a tile each for playlists, scores and Medal (on, off or
  "check folder", with the last result; a click opens its page) and the activity. Status and *Sync now* stay at the
  bottom of the sidebar. Logged out, the app only shows a login card.

## 4.4.1
- **The installer is built however a release is made:** pushing a tag `vX.Y.Z`, publishing a release on GitHub's
  page (that didn't start the build before, so v4.4.0 had no installer at first), or *Actions › companion › Run
  workflow* with *release* set to a tag, which attaches the installer to that existing release afterwards.
- A test's fake GitHub check looked for `api.github.com` anywhere in the address (CodeQL warned); it checks the start
  of the address now. The app itself always checked the start.
- The test workflow only gets read access to the repository (CodeQL's advice for workflows).

## 4.4.0
- **Companion app: an installer instead of a loose .exe.** `valcoach-companion-setup.exe` installs it for your
  Windows user (no admin rights) into `%LOCALAPPDATA%\Programs\valcoach companion`, with a Start menu entry and an
  uninstaller under *Settings › Apps*; the downloaded installer can be deleted right away. Uninstalling also
  removes *Start with Windows*.
- **The companion app has valcoach's version** (this one is 4.4.0 too, after 1.1.0). Releases are the normal
  valcoach tags `vX.Y.Z`: pushing one builds the installer on Windows and attaches it to that release (the workflow
  refuses a tag that doesn't match the version, and a test checks that both version numbers agree). The
  `companion-v...` tags are gone.
- **Updates go through the installer:** the app downloads it to the temp folder, checks it against the SHA-256
  GitHub lists for the file and runs it silently; the app closes and starts again by itself.

## 4.3.1
- **Companion app 1.1.0:**
  - **Updates itself.** Once a day (and on *Check for updates*) it looks for a newer release on GitHub; *Update now*
    downloads it, checks it against the SHA-256 GitHub lists for the file, swaps it in and restarts. To publish a
    version: raise it in `companion/valcoach_companion/__init__.py`, merge, push the tag `companion-vX.Y.Z` (the
    workflow refuses a tag that doesn't match).
  - **New look:** dark, in valcoach's colours, with cards for account, KovaaK's, Medal, activity and the app,
    switches instead of checkboxes, a status in the header (up to date / working / logged out) and *Sync now* at
    the bottom. The .exe and the window have valcoach's diamond as icon.
  - The window and the background sync could save the settings at the same moment and lose a write; they take
    turns now.

## 4.3.0
- **Companion app for Windows** (new, in `companion/`): a small tray app for each player that every few minutes
  - puts the coach's KovaaK's warm-up and training playlists into KovaaK's Playlists folder (dated, once a day;
    the coach's own files older than a month are removed, nothing else is touched),
  - sends new KovaaK's scores from KovaaK's `stats` folder to the Aim page,
  - cuts your matches out of **Medal** session recordings and uploads them: Medal names a recording after its start
    to the millisecond, Riot's data has each match's start and length, so every match in an evening-long
    recording is found, however long you were in the menu. Cut without re-encoding, 90 s before and 60 s after the
    match; a recording whose length doesn't fit its times (Medal paused) is skipped instead of cut wrong.
  Each part can be switched off. Built as one .exe by GitHub Actions (push a tag `companion-v1.0.0`).
- **The coach page picks the companion app's clip** of a match by itself (*From the companion app*). Like any
  uploaded VOD it's deleted after the report; clips no report used are deleted after 14 days
  (`companion_keep_days`).
- **Account › Companion app**: the devices logged in to your account, each with *Log out*. The app logs in with
  username and password once and gets its own key for that PC (only its hash is stored; it only opens the app's
  `/api/companion/...` calls, and changing your password logs out every device). Logging in from the app counts
  toward the same lockout as the login page.
- The match list gives each match's length to the app (`length_s`).

## 4.2.2
- **Settings › Web search › Test shows each search on its own line** with its own ✓ or ✗ (before: one line with a
  green ✓ as soon as either search worked, even when the main one had failed).
- **DuckDuckGo's refusal is described correctly:** it often refuses searches that don't come from a browser, even the
  very first one, so it isn't about searching too much. The hint now recommends SearXNG as the main search and
  DuckDuckGo as the backup at most. valcoach doesn't try to get around DuckDuckGo's check.

## 4.2.1
From code reviews of 4.2:
- **Search the web for KovaaK's playlists runs in the background.** It reads up to six pages and used to keep one of
  the server's few web workers busy for up to a minute; now the page asks every few seconds until it's done.
- **Web pages are read from exactly the address that was checked.** Before, the check looked the name up and the
  download looked it up again, so a name that changes its answer in between (DNS rebinding) could have reached the
  LAN. HTTPS still checks the certificate for the name.
- Web search: the pages that get read are the best hit of *each* search (before: the first three hits of the first
  search), the search cache keeps at most 500 searches, and a model that writes no search queries is logged.
- Errors when the coach can't answer (*Ask the coach*, questions about a round) show valcoach's own messages
  (Ollama not reachable, no Claude key, budget used up ...); anything else shows a general message and the details
  go to the server log.
- `X-Forwarded-Host` only counts for the form check when the request comes from a reverse proxy on this machine or
  the local network.
- **The database uses SQLite's WAL mode**: pages keep loading while a job writes. Nothing to do: it switches on at
  the next start.
- Faster report parsing: kills are grouped by round once instead of searched for every round, and the deaths of a
  round are worked out once instead of up to four times.
- `knowledge/playbook.example.yaml` uses `teammate1` again, like the copy in the app.
- `werkzeug`, `markupsafe` and `urllib3` are listed as dependencies (valcoach imports them itself).
- New: `CONTRIBUTING.md` (setup, tests, what a pull request needs), `SECURITY.md` (how to report a problem
  privately, what valcoach protects), `.pre-commit-config.yaml` (ruff before every commit: `pre-commit install`).
- README: the overview is a diagram GitHub draws (Mermaid), with a table of contents below it.

## 4.2.0
- **Ask the coach** (*Practice › Ask the coach*): a chat with the coach about one player. It knows the player's recent
  form, agents, maps, habits, what their aim needs and their KovaaK's scores, and remembers the conversation (per user
  and player; *New conversation* starts over). Answers are written in the background, with the model picker like
  everywhere else.
- **Web search for the coach** (*Settings › Web search*): **DuckDuckGo** by default (free, no setup; it has no
  official search API, so valcoach reads its plain results page, and it blocks a server for a while after many
  searches), your own **SearXNG** server (free; it must allow JSON, see the README) or **Claude's web search**
  (Anthropic key, US$ 10 per 1,000 searches, in the Claude budget). A **backup search** takes over when the main
  one fails or finds nothing, e.g. DuckDuckGo with SearXNG as backup. Set it to *Off* to turn web search off. For each question the model decides whether to look something up (patch changes, abilities, pros,
  KovaaK's playlists; at most three searches), reads the best pages and answers with the pages it used as links.
  Also in *Ask the coach about this round* in reports. Pages are only read from public addresses (never the server
  itself, your LAN or cloud metadata, also after redirects), at most 600 KB, text only. A *Test* button checks it.
- **KovaaK's playlists from the community** on the Aim page: 39 public playlists by share code (the Valorant /
  Counter-Strike routines, ones for a single problem such as micro-flicks, peeking or reactivity, and the Voltaic
  fundamentals by level), from the community list at github.com/officialpure/Resources. The four that fit what your
  matches show, at about your level (from your imported scores), are on top; *Add to routines* puts one in your or
  your team's routines. Paste the code in KovaaK's under *Sandbox › Online Playlists › Enter Share Code* and it
  downloads every scenario. With web search, *Search the web* finds more share codes online.
- **Page width** under Account › Look & feel: *Like the style* (as before: only Data terminal uses the whole width),
  *Centred* or *Full width*, for every style.
- **Backups to a read-only folder are explained**: instead of *[Errno 30] Read-only file system* the error says that
  the systemd service may only write to its data folder and which `ReadWritePaths=` line to add. Saving a backup folder
  in Settings now checks that valcoach can actually write there.
- **Security (found by GitHub's CodeQL scan):**
  - Redirects after logging in, switching the language and the Aim page's buttons only go to pages of valcoach.
    Before, a crafted link such as `/login?next=/\evil.example` could send someone to another site after logging in
    (browsers read `/\` and `/<tab>/` like `//`).
  - Web search errors shown in the browser (Settings › Test, Ask the coach, the Aim page) are fixed texts now;
    the details from the search server or the exception only go to the server log.
  - The backup folder must be a full path without `..` inside `/mnt`, `/media`, `/srv`, `/home`, `/backup(s)`,
    `/var/backups` or the data folder. Other places: list them in the environment variable `VALCOACH_BACKUP_ROOTS`
    (separated by `:`), e.g. in the systemd service.
- German for everything new.

## 4.1.2
- **Fix: valcoach didn't start on Python 3.11.** One line in the agent details (utility note) used nested f-string
  quotes, which only Python 3.12+ can read, although 3.11 is supported. 3.12 and 3.13 (Docker) weren't affected.
- **The tests now run on Python 3.11 and 3.12**, and a linter (ruff, settings in `pyproject.toml`) checks every pull
  request, so syntax a supported Python can't read, undefined names and leftover imports are caught before merging.
  Run it locally with `ruff check valcoach tests` (it comes with `pip install -e ".[dev]"`).
- **Ollama retries wait** (2 s, then 4 s, at most 8 s) when the server can't be reached or answers with an error,
  e.g. while it's still loading the model, instead of trying again instantly and failing. A reply that isn't valid JSON
  is still retried right away.
- With Claude and the local model as fallback, Claude now gets the caller's retry setting too.
- An unknown coaching mode (not `both`, `team` or `player`) stops with a clear message instead of a crash halfway.
- Server errors show valcoach's error page (with a hint to check the server log) instead of a bare *Internal Server Error*.
- Dependabot keeps the GitHub Actions in the workflow up to date.
- Tests: the Premier page test no longer expects a fixed map (it failed once the season reached week 3), and the
  *Ask the coach* test waits longer, so it doesn't fail on a busy machine.
- Cleanup: unused imports and variables removed; `.git` is no longer sent to Docker builds.
- README: install and update with git instead of a zip, what the server needs (GPU memory for the model, CPU for the
  video part, disk space for VODs), *Known limits* updated for the fixes from the first real recording.
- `valcoach-fixes.patch` is removed (everything in it has been in the code since 2.17.0) and `CHANGES.md` moved to
  `notes/review-fixes-2.15.md`.

## 4.1.1
- KovaaK's playlists from the coach carry the date (DD-MM-YYYY) in their name and file name, e.g.
  *valcoach warm-up 03-11-2026* in `valcoach_warmup_03-11-2026.json`: older ones can stay in the Playlists folder and
  you can tell them apart. A second download on the same day has the same name and replaces that day's file.
- The training playlist is no longer the warm-up with more runs: it plays **other scenarios** than that day's
  warm-up, at most two runs each (about 10–13 different ones), medium first and then harder ones for what your
  matches need, and ends with something different (a kind you don't train otherwise, often tracking). A scenario
  is only repeated when your scenario list has nothing new left.

## 4.1.0
- **KovaaK's playlists from the coach** (Practice › Aim): a **warm-up** (~10 min) and a **training** playlist (~25 min),
  built from what your matches show and changed every week. *Download for KovaaK's*, save the file in
  `FPSAimTrainer › Saved › SaveGames › Playlists` (it replaces last week's) and open it under *Local Playlists*;
  scenarios you don't have yet download by themselves.
  - A low headshot rate gets micro-adjusting and head-level scenarios, losing first duels gets reaction and peeking
    ones, and so on. Each scenario shows what it trains, its level and your best and last score.
  - The coach's warm-up is a routine like the others: tick it off, make it your or the team's warm-up (match screen,
    Home, practice plan, the push before the match). Anyone with imported scores gets it as the default warm-up.
- **Your KovaaK's scores:** import the `.csv` files from `FPSAimTrainer › stats` (or the folder as a zip; runs already
  imported are skipped). Per scenario: runs, best, last, a small chart and the trend. Once you're steady near your best
  on a scenario, the next playlists use harder ones of the same kind. Days with a KovaaK's run count as warm-up days
  in *Does warming up help?*
- **More scenarios for the coach:** 53 are built in (all from well-known playlists). Add your own: import playlist
  files (every scenario in them joins the list, and the playlist itself becomes a routine with its share code), add
  one by hand with what it trains and its level, or let them come in with your scores. Per user or for the whole team.
- German: messages made of several sentences are translated sentence by sentence.

## 4.0.0
- **Deutsch:** the whole interface in German, picked per user under Account › Look & feel › Language (English stays
  the default). Menus, every page, buttons, messages, confirmations, the minimap replay and notifications on your
  phone. The login page follows the browser's language and has a Deutsch / English switch.
  - **Discord posts** have their own language per team (Team settings › Discord › Language of the posts).
  - The coach's texts (reports, reviews, tips, quiz) stay in each player's coaching language, as before. People's
    own notes, strat names and drafts are never changed.
  - The change notes on *What's new* stay in English.
  - How it works: pages are written in English and translated on the way out from one list
    (`valcoach/i18n/de.json`). Text that scripts add later goes through the same list in the browser. Anything
    missing from the list simply stays English, so a new feature never breaks the German interface.
- **Menu at the top fits any width:** the bar measures itself and shrinks step by step only as far as needed
  (icons, your name and uptime, the picker names, the logo text, spacing, finally group icons only). Long player and team
  names or the longer German labels no longer run into the icons on the right.
- Examples and placeholders are generic now (`Name#TAG`, *teammate1* in the example playbook, all regions in the
  region hint) instead of one player's names.

## 3.8.0
- **Aim** (Practice, per player): aim routines and a warm-up before matches.
  - **Routines:** five built-in ones for the Range and Deathmatch (warm-up, headshot-only, peeking, micro-adjusting,
    spray), plus your own and your team's: an **Aimlabs share link** (opens Aimlabs and offers the playlist), a
    **KovaaK's share code** (with a copy button), any other link, or steps. Each says what it trains.
  - **For you:** the routines that fit what your matches show: a low headshot rate → crosshair placement and
    micro-adjusting, losing first duels → peeking and flicks. Match data shows *that* you lose duels, not *why*,
    so the page says so and you can pick anything else.
  - **Your warm-up:** the one you pick, else the team's warm-up (the owner sets it), else the
    shortest routine marked *Warm-up* (yours and the team's before the built-in ones).
    It shows on the match screen and the Home banner on match days, is the warm-up item in the practice plan, and
    comes as a notification 30 minutes before the match (Account › Notifications › Warm-up).
  - **Done today**, with an optional score you type in (valcoach can't read Aimlabs or KovaaK's). Your scores per
    routine are listed, and after a few weeks the page compares your headshot rate on warm-up days with the other days.
- Inputs without a type no longer look greyed out (review evening note, new aim form).

## 3.7.0
- **Review evening** (Practice): go through one match round by round together, on a shared screen or each on his own.
  - Pick any match two or more of you played (or *Review it together* on a Premier review). Whoever starts it hosts:
    he moves from round to round, everyone who follows the host jumps along. Arrow keys move, *Key rounds only*
    jumps through the rounds that decided the match.
  - Every round: won or lost and how, both teams' buys, the first kill, the plant, who was alive at the end, deaths
    nobody traded, the kill feed, your five players' numbers and the minimap replay.
  - Everyone marks his own round: **my fault**, **good** or **talk about it** (keys 1, 2, 3), with a short note.
    The strip at the top shows which rounds are marked; everyone's marks show up live.
  - **Summary:** the rounds to talk about with the notes, every player's rounds, and what keeps coming up in the
    rounds you flagged (deaths nobody traded, thrown leads, post-plants...). The host puts that into this week's
    practice plan (it stays in when the plan is made again), the owner can post it to Discord.
- **Round types for scouted opponents** (Opponents › a team): their pistol, eco, force and full-buy win rates, what
  they buy after a lost pistol, the round after a won pistol, post-plants and retakes, with lines like *after a lost
  pistol they force-buy 70% of the time*. The important ones also show up in *How to play them* and on the match
  screen. Teams scouted before 3.7 get it with *Scout again* (the matches are cached, so it's quick).
- **Server page:** how much of the model is in GPU memory (*9.1 of 12 GB on the GPU*), a warning when part of it
  runs on the CPU, and the context length.
- Fixes: sub-points on *What's new* are a list again instead of one long line; a damaged draft no longer breaks the
  Drafts page; error pages no longer show a menu entry as the current page.

## 3.6.0
- **Agents & roles › an agent in detail** (*Details* next to every agent):
  - **Progress over time:** your combat score game by game (5-game average) with each win and loss, and your first
    games on the agent against your latest (ACS, win rate, K/D).
  - **Utility per agent:** how often you use each ability per round (by name, e.g. Updraft, Tailwind), against
    everyone else on that agent in your matches, with a note when you use something much less than others.
  - **You against your lobbies:** combat score, kills, deaths, assists, first duels and headshot rate against every
    other player on the same agent in your matches, with where you stand (*better than 63 %*).
- **Agent × map:** win rate and games for every agent on every map in one grid, good and bad cells coloured.
- **Rounds & economy** (Performance): pistol, eco, force and full-buy win rates (per side), uneven buys (anti-eco,
  force against a full buy, eco against a full buy...), the bonus round after a won pistol, post-plants, retakes,
  and rounds where you bought while the team saved. Plain-language findings when something stands out.
- **Teammates** (Performance): everyone you played with 3+ times: games, win rate, your combat score with them, premade
  or random, on which maps; best and weakest duo; solo against with a party.
- Games now also store ability use, every round's buys, your teammates and everyone's numbers by agent. Games loaded
  before 3.6 get them with the next *Load new games* (rebuilt from the stored matches, nothing is downloaded again;
  the nightly sync does it for team members). The pages say when that's still missing.

## 3.5.0
- **Habit tracker** (Practice › Habits, per player): six habits that cost rounds, measured game by game: dying far
  from the team, deaths nobody trades, losing the first duel, rounds without impact, a low headshot rate, and dying
  at the same spot (named, e.g. *Dying at B Main on attack*).
  - Your last 10 games with round data against the 20 before: **Gone**, **Getting better**, **Still there**,
    **Getting worse** or **Fine**, with both numbers, the line where it starts to cost rounds, and a small chart of
    the last 20 games.
  - **What the coach said:** problems named in your reports and Premier reviews are matched to a habit by their
    words, with the numbers before and after that report: *better since*, *no change since*, *worse since*. Tips that
    don't match a number are listed below, the most repeated first.
  - A drill for every habit that's still there, and *Make it my focus* for this week.
- **Practice plan** (Practice › Practice plan, per team): this week's sessions, made instantly every Monday (no
  model needed) from the team's habits, this week's map and its strats and lineups, and the newest Premier review.
  - Every session: warm-up, a team drill for the habit most players still have (with who it's for), the week's map
    (attack strats one day, defense the next, then lineups), a review together, and play time. The practice before a
    match day becomes match prep with the brief and the match screen.
  - Anyone in the team ticks items off and adds their own; the owner sets days, start time and length, makes it again
    and posts it to Discord. Below: each starter's two open habits with a solo drill.
  - Reminder 60 minutes before each session: on Discord (switch it on) and as a push notification (*Practice*,
    can be switched off under Account).
- **Menu at the top:** your name and the uptime next to your avatar, like in the left menu (hidden on narrow
  screens).
- Ctrl+K finds Habits, Match screen and Practice plan.

## 3.4.0
- **Match screen** (Match day › Match screen): everything for the match you're playing on one page, made for a
  second monitor or a phone next to you. The map, an **Attack / Defense** switch (keys `A` / `D`), the comp with
  everyone's agent and weekly focus, who's playing, the game plans for that side with every player's step, your
  strats (*Play* opens them right there), lineups for that side (your agent first) and, once you know who you got,
  the opponent's scouting. Your own lines are highlighted. `F` for full screen.
- **"Live" from your match times:** valcoach doesn't read the game, but it knows your match days and match time
  (*Brief before each match*). From 90 minutes before until 3 hours after, Home shows *Open match screen* first and
  the menu marks *Match screen* as **Live**.
- **Install valcoach as an app** (Account › Install as an app): on Android, iPhone, Windows and Mac. Own icon,
  own window, starts fast (the look is kept on the device), and an *offline* page when the server isn't reachable.
  No app store. Pages and your data are never stored on the device.
- **Push notifications** (Account, per device): *Report ready* when a coaching report you started is done (or
  failed), and *Match day* 90 minutes before your match with a link to the match screen. Switch each kind on or off;
  *Send a test*. iPhone and iPad need the installed app (iOS 16.4+). The server makes its own keys; nothing goes
  through a third-party service except the browser's own push service. Needs HTTPS (you have it through NPM).
- **Share a report:** *Make a share link* on a finished report's page: a read-only link a teammate can open
  without an account (the recording plays too). *Stop sharing* turns the link off at once.
- New dependency: `pywebpush` (installed by `pip install -e .`).

## 3.3.0
- **Unrated counts too:** *Import match history* / *Load new games* now also load your Unrated games (the last
  ~60 with round data and up to 300 older ones, like Competitive and Premier). The first import after the update
  takes a bit longer and uses more HenrikDev requests; later ones only fetch what's new.
- Two more queue tabs on Stats & maps, Agents & roles, Rank & progress and Pros & videos: **Unrated** and
  **Everything** (ranked + Unrated). *All ranked* stays Competitive + Premier, so your ranked numbers don't change.
  Team comps can use *Everything* too (Team settings › Use games from).
- Rank over time still only uses Competitive (Unrated has no RR).

## 3.2.0
- **Agents & roles** (Performance › Agents & roles, per player):
  - **What you pick:** the agent class you play most (Duelist, Initiator, Controller, Sentinel) with games and win
    rate per class, your most played agent, the class where your numbers are best compared with your own average,
    and the role a team owner set for you.
  - **What your habits fit:** the team role your games point to (Entry, Second entry, Lurker, Anchor, Support) with
    the numbers behind it, all role scores 0–100, and IGL / Operator on top when they score high. Says *clear fit*,
    *leaning* or *no clear role yet*.
  - **Suggestion:** whether the two match, if not which class suits your habits better, a note when your team gave
    you a different role, and three agents to try (the most picked at your level first).
  - **All your agents:** every agent you played with games, win rate, ACS, K/D, ADR, KAST, first duels and how many
    of them you won, best map; sort by any column, open the numbers per map. Agents you haven't played yet below.
  - All ranked / Competitive / Premier like the other pages.
- *Stats & agents* is now called **Stats & maps** (its focus is the maps; the agents have their own page).
- Ctrl+K finds the new page and the newer team pages (This week, Availability, Match-day brief, Opponents).

## 3.1.0
- **Menu at the top or on the left** (Account › Look & feel › Menu). *At the top* puts the same menu in a bar across
  the page: the team and player pickers, then *Home* and the five groups as dropdowns (they close when you click
  elsewhere or press Escape), and What's new, Server, Users, Settings, your account, light/dark and log out as
  icons on the right. The group you're in is underlined. On narrower screens the bar drops the icons and labels it
  can do without; on a phone the menu is always behind ☰. Works with every style.

## 3.0.2
- **Fix:** on the match-day brief the comp's agent pictures overlapped the player names. The comp now shows as five
  tiles (agent picture, agent, player, backup pick) like on *This week*; long names are shortened with "…" and shown
  in full on hover.

## 3.0.1
- **Fix:** the team and player pickers at the top of the menu were see-through in the *Neon glass* and *Tactical
  HUD* styles, so the open list overlapped the menu behind it. Lists, the search box, messages and the phone menu
  now always have a solid background.
- The pickers close when you click anywhere else or press Escape.

## 3.0.0
**New design.** Every page was rebuilt on one design system; all features, data and links stay the same.
- **One menu for everything**, on the left (a ☰ button on phones). At the top you pick the *team* and the *player*
  it works on (opening a team or player page picks it for you). Below, five groups that open and close:
  *Match day* (This week, Availability, Match-day brief, Opponents), *Strategy* (Comps, Drafts, Game plans,
  Strat book, Lineups), *Performance* (Matches & reports, Stats & agents, Rank & progress), *Practice* (Training,
  Weekly focus, Quiz, Pros & videos) and *Roster & setup* (Roles, Team notes, Player & playbook, Team settings).
  The menu remembers which groups you opened; *This week* shows the week's map, *Quiz* how many questions wait.
- **Every page starts the same way:** where you are, a title that matches the menu, one line of context, and the
  page's buttons on the right. Map and queue switches are one kind of tab everywhere.
- **Home:** the week's map large at the top (with the minimap behind it), who can play on the next match day as
  one chip per player and your Yes / Maybe / No right there.
- **This week (Premier):** the comp as five agent tiles, the season as week tiles with the current week marked,
  match days as toggle buttons, results as *Won* / *Lost*.
- **Reports** use the same colours and type, with the score green or red.
- **Light and dark** with the moon button at the bottom of the menu (standard style).
- **Styles rebuilt** for the new layout: Esports broadcast, Clean minimal, Neon glass, Tactical HUD, Data
  terminal, Editorial magazine, Coach's playbook, Retro arcade, and new *Original red* (the colours before 3.0).
  Account › Look & feel shows a real preview of each.
- **Fonts ship with valcoach** (Archivo and the styles' fonts, all OFL licensed, in `static/fonts`): nothing is
  loaded from Google any more.
- Colours mean one thing each: amber = something you can do, teal = good or won, coral = bad or lost.
  Labels are no longer in capitals.

## 2.25.0
- **Home page "Today":** everything for today in one place, instead of clicking through five pages.
  - Per team: this week's map with the match-day brief, the next match day with who's playing (and who could sub),
    your own ✓ / ? / ✗ for it right there, and your focus.
  - For you: warm-up done or not and your streak, your rank and the change in 14 days, a quiz waiting, your last
    report.
  - Jobs running or failed in the last day, and what teammates changed since your last visit (strats, drafts,
    notes, Premier reviews). New accounts get three first steps instead.
- **Simpler navigation:** *Home*, *Teams*, your own player (the one named like your in-game name under Account) and
  everyone else under *Players ▾*, instead of every player in the top bar. Player links open Stats & agents.
- **Team tabs grouped:** *Match prep* (Premier first, then Comps, Drafts, Game plans, Strat book), *Players* (Weekly
  focus, Roles, Notes) and *⚙ Settings* (members, maps & Discord).
- **Faster pages:** players' game files are read once per change instead of on every page, and a team's comps,
  roles and tips are kept until the team or someone's games change.
- **Backups** (Settings › Backups, on by default): every night from 04:00 the database, players, teams, notes,
  strats and reports go into one .tar.gz, the newest 14 are kept. Set the folder to your NAS. *Back up now*, and
  the last backup shows in Settings and on the server overview.
- **Reports:** filter the rounds: ★ lessons, leads thrown, your deaths, lost rounds.
- **Discord:** optional channels for Premier reviews and for clips (empty = #match-prep as before).
- **Settings:** a section menu at the top (match data, local model, Claude, video, pros, server, backups).
- Smaller: the empty Progress and Training pages have an *Import history* button; schedule times say which time
  zone the server uses.

## 2.24.0
- **Ask the coach about a round:** under every round of a report opened in valcoach, ask a question ("Should I
  have saved?", "What if I'd waited for the flash?"). The model gets that round's facts and its own feedback,
  answers in a few sentences, and the questions and answers stay with the report. Pick the model next to *Ask*.
  Works on older reports too.
- **Clips:** next to the VOD jump buttons in a report (round start, first kill, your death…), *⬇ clip* cuts 15
  seconds from there as an MP4 (720p, with sound) and *→ Discord* posts it to your team's channel. Clips are
  kept, so the second time is instant. Needs ffmpeg on the server: `sudo apt install ffmpeg`.
- **On the map** (Stats & agents › a map): where you die (red) and get kills (green), drawn on the minimap at the
  callout, for attack and defense; bigger = more often.
- **AFK in reports:** rounds where a teammate was AFK or never left spawn (Riot's own flags) get a chip.
- **Strat history:** *History* in the strat editor lists earlier versions of the board (one per 10 minutes of
  editing, and one whenever someone else edits) with who saved it; *Restore* brings one back, and the board as it
  was stays in the history.
- **Test buttons** in Settings for the HenrikDev key, the Anthropic key (also says if an offered model isn't
  available to the key) and the Ollama model.
- **Tests on GitHub:** every pull request and every push to main runs the test suite (GitHub Actions). The PR
  shows a green check or a red cross before you merge.

## 2.23.1
- **Last active** on Users: when each user was last on the site (any page, updated at most once a minute), with
  "● online now" for the last 5 minutes. *Last login* only changes when someone types their password, and logins
  last a long time, so it said little. Also on each user's page, and the server overview counts who's online.

## 2.23.0
- **Claude as a model, picked per run.** Next to every button that runs the model (Start coaching, tips, what to
  watch, game plans, weekly focus, Premier reviews, the quiz) there's now a model picker: your local default, the
  other models installed in Ollama, and with an Anthropic API key Claude Haiku 5.5, Sonnet 5.5 and Opus 5.5 (☁).
  - Your last pick is remembered as the default for the next run. *All maps* and *Run again* use the same model.
  - *Settings › Claude*: API key (also `ANTHROPIC_API_KEY`), which Claude models are offered, a **monthly budget**
    (Claude stops when it's spent), and **fallback**: if Claude can't be used (no key, no credit, budget used up,
    API down), the local model finishes the job and the report says so.
  - *Model for automatic jobs*: what the nightly Premier reviews and the weekly focus use.
  - Only admins and users with **Can use Claude** (Users › user) see the Claude models; the server checks it too.
  - What it costs: every request is priced from its tokens (Anthropic's October 2026 prices). The report header
    shows the cost of that run; the server overview shows today, this month per model, the budget and the last
    30 days.
- Any other installed Ollama model can be picked per run too, to compare models on the same match.

## 2.22.0
- **Quiz → practice:**
  - After each answer: *🎯 Make this my focus* sets the best call as your own focus for this week. It shows on
    Training, on the team's Weekly focus page next to the coach's pick, and in the match-day brief.
  - Every answer is saved per category (alone at the end, first death far from the team, a lead that slipped). The
    quiz page shows how often you pick the best call in each one. A category under 60% (with 3+ answers) shows up
    on Training under *What to work on*, with a decision drill.
  - Rate each question as *good*, *unrealistic* or *too obvious*. The next quiz gets the good ones as examples and
    the others as what to avoid.
- **👍 / 👎 on reports:** every line of the coach's round feedback (key moment, mistakes, better option) can be
  rated. Liked lines become examples for your next coaching runs, next to your own notes; disliked ones are what
  the coach should avoid. On your own lines, *🎯* makes one your focus for the week. Works on reports made from
  2.22 on, opened from valcoach.
- **Faster notes:** one-click tags under every round ("died alone", "late rotate", "util too early"…), and what the
  coach said about the round last time is shown greyed out, so you can correct it in your own words. It's never
  filled in for you: the notes only help because they're yours.
- **Strat playback for the IGL:** each step can have a call ("1:20 Omen smokes B Main, Jett dash in behind"), shown
  big on the map while it plays. *Step by step* makes the playback wait for a click (or Space / →) before each
  step, for walking the team through it in voice.
- **Availability:**
  - Notes like "from 21:00" show on the day cards, in the brief and in the Discord brief.
  - *🔔 Remind* posts who hasn't answered for the next match days to Discord.
  - With a player's Discord user ID (Availability › Discord IDs, owner only), the reminder pings them; only those
    IDs can be pinged, never @everyone.
- **Rank over time:** games with a coaching report are ringed and open the report on click.
- Fixed: a Premier roster sync forgot "Use my own list" (the team maps went back to following the stage pool).

## 2.21.0
- **"This week" works again on the Premier tab.** HenrikDev's season data still lists an older season, and that
  replaced the built-in stage, so no week matched today. Now the API's schedule is only used when it covers today;
  otherwise the built-in stage (V26A6) is, with a note saying why. Between two weeks the card names the next map.
  Team owners get a *Raw season data* link under the stage schedule to see what HenrikDev returns.
- **Availability** (Premier › Availability): everyone marks ✓ / ? / ✗ for the match days of the next two weeks (the
  days from *Brief before each match*), with a short note on right-click ("from 21:00"). Each day shows who's
  confirmed, who hasn't answered, and the five planned for that day's map (your *main* draft, else the suggested
  comp). If a planned player can't play, the free players are ranked by games on that agent, then on that role.
  Players change their own row once linked to their player; the team owner can change all rows. The brief, the
  Premier overview and the Discord brief show "who's playing" too.
- **Rank over time** on Progress: your rank and RR after every ranked game as a line with tier bands, the change
  in the last 14 days and your peak. The RR history is loaded on *Import* and kept locally (HenrikDev only keeps a
  window of it); without it, the rank shown in each match is used.
- **Strat playback:** *▶ Play* in the strat editor (or ▶ on a board in the list) animates the steps: agents and
  abilities move to their next spot, new things fade in, removed ones fade out, with the step name on the map.
  0.5×, 1× or 2×; Esc or a click on *Stop* ends it. New steps remember what they were copied from, older boards
  are matched by agent.
- **Quiz** (new player tab): moments from your own last games (left alone in a 1vX, a first death far from your
  team that nobody traded, a lead of two or more that slipped) become questions with 3-4 calls. The model writes
  them from what you could know at that moment; after you answer you see the best call, why, and what really
  happened. Scores are kept.
- **Server overview** (click the uptime clock, or Users › Server overview): HenrikDev requests per minute and per
  day, rate limits hit, whether the model is online and loaded, background jobs running or failed, the scheduler,
  and disk use per folder. Admins can give it to anyone (Users › user › *Can see the server overview*) without
  making them admin. It shows no keys, logs or anyone's games.
- Fixed: the progress text of running scouting, match reviews and schedule jobs on the Premier pages never
  updated (the status check treated them as players).

## 2.20.0
- **Nine styles**, picked per user under *Account › Look & feel*. Each one changes the whole look and layout, not
  just the colours: **Classic** (as before), **Esports broadcast** (VCT overlay: condensed type, angled red bars),
  **Clean minimal** (light, soft cards), **Neon glass** (purple and teal glow, frosted panels), **Tactical HUD**
  (like Valorant's own interface: teal lines, cut corners, a grid), **Data terminal** (menu on the side, dense,
  monospace numbers), **Editorial magazine** ("The Valcoach" masthead, serif headlines on paper), **Coach's
  playbook** (a clipboard with lined paper and sticky notes) and **Retro arcade** (pixel font, CRT scanlines).
- **Animations with a switch each** (Account › Look & feel): numbers count up, clickable cards lift on hover,
  smooth page changes, progress bars with the current step instead of the raw log for running jobs (the log is
  one click away), and toasts for messages like "Saved". With *reduce motion* set on your computer they stay off.
- **Quick search:** Ctrl+K (or /, or the search button in the top bar) jumps to any player and their tabs, any team
  tab, a map's game plans or drafts, a draft or a strat board.
- **Lineups library** (Strat book › Lineups): one entry per lineup with the agent, ability, side, site, a clip link
  (YouTube shows a thumbnail) and a note, per map and filterable. In the strat editor, a selected ability shows its
  lineups for the map. Only https links are accepted.
- **Phones:** every page checked at phone width, nothing scrolls sideways any more (wide tables scroll inside
  their card).

## 2.19.1
- **Premier stage schedule:** which map is played in which week, read from the Premier season data (HenrikDev),
  refreshed once a day and with the nightly sync. If the API doesn't give the maps, the current stage (V26A6: Bind,
  Corrode, Sunset, Haven, Summit, Abyss, Lotus, playoffs 6 December) is built in.
  - The Premier tab shows the stage week by week with dates, this week highlighted, and your results per week.
  - **A Premier team's maps follow the stage's map pool** (in week order), so Corrode and Summit show up everywhere
    (Comps, Drafts, Game plans, Strat book). *Use my own list* on the Premier tab switches back to the maps you set.
  - Game plans, Drafts and Comps open on this week's map.
  - Monday/Tuesday between two weeks already counts as the coming week, so the brief and plans are for the next map.
- **Summit** added to the known maps.

## 2.19.0
- **Progress** (new player tab): the last 10 weeks, week by week, for win rate, ACS, K/D, KAST, first duels won,
  deaths traded, deaths far from the team, rounds survived, headshots, clutches, retakes and ADR. Each one shows
  the trend (last 2 weeks vs the 6 before) in green or red.
  - **Did the weekly focus work?** For every focus you got, the number it was about, before and in the games since,
    with the goal and a verdict (goal reached / better / no change / worse). The *Weekly focus* tab shows the same
    for last week's focus next to every player.
- **Clutches, retakes, post-plants** (on Progress): 1v1 to 1v5 won/played, retakes won when they planted while you
  were alive, and post-plants won when your team planted.
- **Training** (new player tab):
  - **Aim fundamentals:** your headshot share, and your fights by range (under 10 m, 10–25 m, over 25 m): how many
    you take and how many you win. Also first duels and deaths far from the team.
  - **What to work on**, and **your warm-up**: about 20 minutes of drills in Valorant's Range and modes, picked
    for your weak spots. *Done today* keeps a streak (last 14 days shown).
  - **Learn from your teammates:** who in your team is best at what you're weakest at.
  - **Agents to learn: up to 5 instead of 1**, each with a learning path: learn the kit (guide videos), watch a pro
    who plays it, 5 unrated games, lineups for your maps, 10 ranked games, Premier-ready (15 games, 50%+ won). The
    steps tick themselves from your games on that agent. The *Roles* tab lists the 5 too.
- **Timing windows** (Game plans): when your first fight, your plant and the flank kills usually happen on each map,
  and when attackers first make contact on each site on defense, on a 0–100 s timeline, plus when your lurker
  should be in position.
- Game data is read again from the match cache once (new numbers: shots, fight distances, clutches, retakes):
  nothing to download.

## 2.18.0
- **Premier tab** (new team tab), built around how Premier works: the map is fixed for the week, the opponent is
  found only when you queue, and always from your own division.
  - **This week:** the week's map (from the Premier schedule, from your first match this week, or set by hand),
    your comp for it (the draft marked *Our comp*, else the suggested comp), your record on the map, and who in your
    division is strongest there.
  - **Match-day brief:** one page (made for the phone) with the comp, your numbers on the map, the game plans,
    everyone's weekly focus and who you might meet. Posted to #match-prep automatically before your matches: pick
    the match days, the time and how many minutes before. *Post brief to Discord now* works any time.
  - **Division & scouting:** every team in your division is scouted in advance from its recent Premier matches,
    and refreshed every night. When you get matched their page is already there. Teams from outside the list
    (playoffs) can be scouted by Name#TAG.
  - **A team's page:** how to play them (strong and weak maps, who takes their first duels, sites they hit, fast
    or slow executes, lost retakes, pistols), their players and agents, their comps per map.
  - **Map veto for playoffs:** your record against theirs on every map, with which maps to ban first, which to
    pick, and which side to start on.
  - **Automatic match reviews:** every night, new Premier matches get a team review (MVP, the rounds that decided
    it, one thing for each player, who traded whom), posted to #match-prep. The page shows every player's review.
    Only new matches, never old ones; *Review new matches* runs it right away.
- **Phones:** the top navigation turns into a menu button on small screens, and the team tabs scroll sideways.

## 2.17.1
- **VOD uploads go up in 16 MB pieces.** Size limit, report limit and free disk are now checked before the first
  byte is sent, not after the whole file has arrived, and a lost connection only repeats one piece. No request may
  be bigger than 17 MB any more, so nobody can fill the disk without logging in. Temp files stay in `data/tmp`.
  A proxy in front of valcoach must allow bodies of at least 17 MB.
- **API keys stay out of error messages.** A network error could show the YouTube key or a Discord webhook URL on
  pages teammates can open. The YouTube key now goes in a header, and Discord errors no longer contain the URL.
- **A report no longer says "done" when the model failed.** If it fails on every round, the job ends with an error
  and the reason. If it stops answering, the run stops waiting after a few rounds instead of timing out on all of
  them. If only some rounds fail, the report says which ones at the top.
- **A playbook with the wrong structure no longer breaks a run.** `maps` must list each map by name; the profile
  form now says so when you save it.

## 2.17.0
- **Drafts** (new team tab): roster drafts per map, made together.
  - Five player slots (starters or subs). Drag agents from the list onto a player, add a backup pick, drag between
    slots to swap, drag out to remove, or click a slot and then an agent. Works with mouse, pen and touch.
  - Start empty (your starters already in the slots) or from one of the 3 suggested comps for the map.
  - Every slot shows that player's numbers on the agent (games and win rate on this map and overall) and their
    best agents on the map to pick with one click.
  - *Check*: role mix, and warnings for the same agent twice, a player in two slots, no controller / initiator /
    sentinel, 3+ duelists, and players who haven't played their agent yet.
  - Status *Idea / Trying / Our comp*, a role or job per player ("IGL", "lurk B"), notes from your discussions,
    *Duplicate*, *Post to Discord* (#match-prep). Saves by itself; the list shows everyone's drafts per map.
  - Only team members and real agents are stored (same idea as the strat board): nothing another member saves
    can run in your browser.
- **VOD fixes from the first real recording** (in 2.16.0 on GitHub, details in [notes/review-fixes-2.15.md](notes/review-fixes-2.15.md)): big
  uploads no longer fill `/tmp`, ultrawide recordings (black bars) work, "Based on side" minimap orientation is
  calibrated, the minimap summary no longer counts 11 allies, your own icon is followed from your API positions.

## 2.16.0
- **Pro & videos: pick the pro.** Click any of the 3 pro cards to select it. Everything below then follows that pro:
  - the white marks on your playstyle bars,
  - a "Copying <pro>" box with what to take over from them and habits to practise,
  - **What to watch**: searches built around that pro (them on your shared agent and map, how they do the thing
    they're better at than you, their other agent, your weakest map with their VODs), plus your own habit fixes.
  - Each pro gets its own guide. *Write what to watch for <pro>* writes the selected one; *All 3 pros* writes all
    three in one go (one model run each) so switching is instant. Cards show "✓ guide written".
  - Guides written before this version still show for your closest pro.
- **Includes Manuel's review fixes on 2.15.0** (details in [notes/review-fixes-2.15.md](notes/review-fixes-2.15.md)): real utility numbers from the
  live API, the model now sees the field descriptions (also for the new per-pro watch guide), no "check the VOD"
  without a VOD, deathmatch / team deathmatch / gauntlet can't be coached, time-outs are detected, the strat board
  only stores typed fields (stored XSS), forms from other sites are blocked (CSRF), limits per user (reports at
  once, upload size, free disk), a job can't run twice, safer match IDs and inputs. Requires Flask 3.1+.
- The project is a git repo now: updates come as a commit on top of `main` instead of a zip over the folder.
- **Uptime clock** in the top bar: how long valcoach has been running, ticking live. Hover it for the start time
  and how long the server itself has been up.

## 2.15.0
- **Nightly sync.** Every team syncs by itself every night at 02:00 (server time): the Premier roster first (if the
  team is linked to Premier), then everyone's stats, just like pressing the two buttons. On by default; change the
  hour or turn it off under *Members, maps & Discord* → *Automatic sync*. If the server was off at that hour it
  catches up within 3 hours. The buttons still work any time, and the team header shows "syncs nightly 02:00".
- **Roles table sorts.** Click a column (IGL, Entry, …, or Player): ascending, click again for descending, a third
  time for the normal order. Your ticked roles move with the rows.
- **Game plans:** the 3 comps are tidy now: each comp is one row of 5 (agent + player), with the role mix written
  out underneath ("1 duelist, 2 initiators, …") instead of wrapping onto a second line.

## 2.14.0
- **Strat book: abilities look and size like in the game.**
  - Smokes are drawn at their real radius as clouds in the agent's colour (Omen purple, Brimstone tan, Viper green,
    Astra violet, Clove pink, Harbor blue, Jett pale blue, Cypher white), so you can tell whose smoke is whose. The
    outline still shows us / enemy.
  - Line and area abilities are full shapes you aim from where they're cast: **Fault Line** (7.5 m wide, 8–56 m),
    Rolling Thunder, Armageddon, Hunter's Fury, Nightfall, Paranoia, Cascade, Contingency, Kill Contract... Drag the
    yellow handle to aim, and stretch where the ability can.
  - Walls have their length: Toxic Screen (up to 60 m), Blaze, High Tide, Barrier Orb, Trapwire, Cosmic Divide;
    Fast Lane is two walls.
  - Mollies, slows, stuns and reveals are circles at their size (Snake Bite, Nanoswarm, Lockdown...).
  - Sizes from the Valorant wiki where it lists them; the rest are marked *estimated* on the board. Every radius
    and length can be changed per item (↺ puts it back).
- Click an ability (no drag) to drop it at that agent on the board: lines start at the agent and point into the map.
- Select an agent on the board and its abilities show up under *Selected*.
- The generic Smoke and Molly shapes are gone from the palette (use the agent's ability instead); boards that
  already have them still show them.

## 2.13.0
- **Strat book** (new team tab): boards on the real minimap, saved per team and map, editable by everyone in the team.
  - Drag any agent and every ability of every agent (icons from valorant-api.com) onto the map, plus smokes,
    mollies, stun/slow/flash zones, markers and numbers. Draw arrows (dashed for rotates/lurks), paths, walls, text.
  - Us / enemy colours, a player name under each agent, ability areas with a real radius in meters.
  - Steps (e.g. Setup → Fake A → Lurk timing): a new step starts as a copy, the step before shows faded.
  - Undo/redo, copy, delete, zoom, callouts on/off, keyboard shortcuts; saves by itself.
  - Download a step as a picture, or post it with the notes to #match-prep.
- **Draw it** on every game plan opens it on the strat board, with the plan's steps as notes.

## 2.12.0
- **Shared teams:** add teammates' accounts under *Members, maps & Discord*. They see the team (comps,
  game plans, weekly focus, roles, notes) and their teammates' stats, read-only; only the owner changes settings.
  Each picks *Which one is you?* on the team page; an in-game name that matches a player links them automatically.
- **In-game names:** accounts have a display name (e.g. `adv1ce#LFT`), set under Account or when signing up.
- **Notes tab:** notes about the team or a player, per map if you like; everyone in the team sees them.
  Next to them, tips from your matches together (who dies outnumbered or alone where, which duos trade each other).
- **Game plans tab:** per map, the model writes 3 plays (2 attack, 1 defense) with a step for every player by
  name, agent and role, timings, if/then adjustments and the numbers behind it (sites you hit, first-fight timing,
  where you get killed from behind, mid control, what opponents plant). Your notes and roles are used.
- **Weekly focus tab:** one focus per player for the week, from their last 2 weeks vs. before, their team role,
  the data tips and notes about them, with a number to watch. Shown on everyone's dashboard.
- **Discord:** webhooks for #match-prep (top 3 comps per map + game plans) and #weekly-focus; test message;
  automatic weekly focus post on a day and hour you choose. Posts never ping anyone.
- Comps tab: 2nd and 3rd comp options per map.

## 2.11.4
- **What's new page:** click the version next to the logo to see this changelog in the app. After an
  update, everyone sees a one-time note with a link (and a red dot on the version until they've looked).

## 2.11.3
- Fix: Premier import with no member list and only one Premier match so far (start of a season).
  The roster now comes from the team's Premier roster inside the match data, or else from the side
  of the match your own player was on; only then from players who appear in 2+ matches.

## 2.11.2
- Fix: Premier import failed with "returned the team without members" when HenrikDev sends the roster
  with only player ids (name/tag empty). Names now come from the team's Premier matches, then from
  HenrikDev's account-by-id lookup; with no member list at all, the regulars of the team's matches are used.
  The import log says how many members came back and how many had names.

## 2.11.1
- Version number shown in the web app (next to the logo and in Settings), in every report,
  in `valcoach --version`, in the README and in this changelog. Zips are named with the version.

## 2.11.0
- **Premier import:** create a team from your Premier `Name#TAG` + region. Loads the roster, adds the
  players (existing ones reused), picks starters from the last 10 Premier matches, imports everyone.
  *Sync Premier roster* keeps your starter/sub choices and roles. Division, points and record on the team page.
- **Roles tab:** 0–100 fit per player for IGL (a guess), Entry, Second entry, Lurker, Anchor, Support,
  Operator, Flex; assign roles yourself; suggested lineup keeps them; checks when an assigned role doesn't
  show in the data; an agent to learn per player.
- **Whole-team match review:** every teammate gets went well / to fix / how the team can help them;
  *Together* tab with trades, untraded, alone and outnumbered deaths. CLI: `coach --team`.
- Game rows store more per-game numbers (rebuilt from cached matches on the next *Update*).

## 2.10.0
- **Pro & videos tab:** your playstyle as four percentiles vs. your lobbies, the 3 closest pros
  (editable list in Settings), up to 6 targeted YouTube searches, and model-written "watch for" notes.
  Optional YouTube Data API key shows the videos inline.

## 2.9.1
- Teams first in the top bar and on the dashboard; team page split into Comps (all maps at a glance)
  and Members & maps; a role mix set in the map meta is followed whenever possible.

## 2.9.0
- **Stats & agents:** history import (recent full matches + archive), per map / agent numbers, opening
  duels and death spots per side, findings, model-written tips per map, solo-queue pick helper.
- **Teams:** comps per map from everyone's stats, substitutes ("if someone is missing"), map meta.

## 2.8.0
- With a VOD, teammates' paths are measured from your minimap; spotted enemies drawn on the replay.
- Estimated movement between kills at running speed (hold, then move just in time).

## 2.7.0
- Report: round list on the left, sticky replay / video panel on the right; smaller map;
  plain mouse wheel scrolls (Ctrl + wheel zooms); generic "Round N review" summaries hidden.

## 2.6.1 and earlier
- Headless OpenCV (servers without libGL); playable continuous round replay with agent portraits;
  older matches via HenrikDev's archive; accounts, workspaces, systemd/Docker; VOD sync + minimap tracking.
