[← README](../README.md)

# Coaching quality and comms review

## Comms review (5.15, optional)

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

## Findings and the quality check (5.11)

Every report starts with **what the data shows**: moments code found in the match data that likely cost rounds
(first deaths, untraded and lone deaths, leads thrown, plants and retakes lost, full buys lost to an eco), numbered
F1, F2… *Training › Habits* (5.43) lists what keeps coming up in your findings (same kind, same place, same map),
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
