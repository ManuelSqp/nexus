"""4.99: which role suits you: a short quiz about how you like to play, put together with what your games show
(stats/teamroles.py scores) and what your team is missing.

Each answer leans towards some team roles (Entry, Second entry, Lurker, Anchor, Support, IGL, Operator). The result:
the quiz's lean (0-100 per role), the games' scores when there are enough games with round data, and the team's open
roles; together they rank the roles, with the agents that fit the top one and the numbers to watch in it. "Ask the
coach about it" sends it all to the coach as a question.

4.99.1: about 5 minutes. A bank of questions (BANK); each run asks TOTAL of them, one at a time. It starts with
CORE_N broad ones picked at random, then each next question is the one that best tells apart the roles leading so
far (and roles that haven't been asked about enough), with a little randomness. So two players who answer
differently get different follow-ups, and the same player gets a different set when he takes it again. Answers
are shown in a shuffled order. The lean is measured against what the asked questions could give each role, so a
role isn't ahead just because it was asked about more often."""
from __future__ import annotations

import random
import secrets

ROLES = ["Entry", "Second entry", "Lurker", "Anchor", "Support", "IGL", "Operator"]

QUESTIONS = [
    {"id": "start", "q": "The round starts on attack. Where do you want to be?",
     "a": [("First through the door when we hit", {"Entry": 3}), ("Right behind the first one, ready to trade", {"Second entry": 3}),
           ("Somewhere else on the map, alone, waiting for the timing", {"Lurker": 3}),
           ("Behind the team, throwing utility for them", {"Support": 3})]},
    {"id": "clutch", "q": "You're last alive, 1v2. What's going on in your head?",
     "a": [("Find an isolated fight and take it fast", {"Entry": 1, "Lurker": 1}), ("Play time, sound and the spike", {"Anchor": 2, "Lurker": 1}),
           ("I'd rather not be the last one alive", {"Support": 1, "Second entry": 1}), ("Where they are and what they'll do next", {"IGL": 2})]},
    {"id": "calls", "q": "In comms you…",
     "a": [("call what we do next, also mid-round", {"IGL": 3}), ("give the info: where, how many, what utility", {"Support": 2, "Anchor": 1}),
           ("say little and play", {"Entry": 1, "Lurker": 1, "Operator": 1}), ("ask for the call and follow it", {"Second entry": 2})]},
    {"id": "defense", "q": "On defense you like most…",
     "a": [("holding a site alone and making it hard", {"Anchor": 3}), ("pushing for early info or a pick", {"Entry": 1, "Lurker": 1}),
           ("a long angle with a big gun", {"Operator": 3}), ("rotating to help where it's needed", {"Support": 2, "IGL": 1})]},
    {"id": "aim", "q": "Your aim is…",
     "a": [("my strength: I win most duels", {"Entry": 2, "Operator": 1}), ("solid, I win the ones I take", {"Second entry": 1, "Anchor": 1}),
           ("okay: I win rounds with utility and position", {"Support": 2, "IGL": 1}), ("best when I see them first", {"Lurker": 2, "Operator": 1})]},
    {"id": "util", "q": "Utility for you is…",
     "a": [("my own entry: flash and go", {"Entry": 2}), ("for the others: smokes, flashes, recon for them", {"Support": 3}),
           ("traps and holding ground", {"Anchor": 2}), ("a tool to make the call work", {"IGL": 2})]},
    {"id": "round", "q": "What you remember after a good game…",
     "a": [("the opening kills", {"Entry": 2}), ("the flank that broke their rotation", {"Lurker": 3}),
           ("the round we won because the call was right", {"IGL": 3}), ("the retake I held alone until help came", {"Anchor": 2}),
           ("the Operator picks", {"Operator": 3})]},
    {"id": "pressure", "q": "When the team is losing…",
     "a": [("I take the fights nobody wants", {"Entry": 2}), ("I change the plan and say it", {"IGL": 3}),
           ("I play safer so we don't throw rounds", {"Anchor": 1, "Support": 1}), ("I look for something they don't expect", {"Lurker": 2})]},
]

E, S, L, A, P, I, O = "Entry", "Second entry", "Lurker", "Anchor", "Support", "IGL", "Operator"
MORE = [
    {"id": "peek", "q": "Someone has to peek a contested angle to start the hit. You…",
     "a": [("go: that's my job", {E: 3}), ("want to be the one trading whoever peeks", {S: 3}),
           ("flash or recon it for the one who goes", {P: 3}), ("would rather already be somewhere else on the map", {L: 2})]},
    {"id": "trade", "q": "Your entry dies in the first second of the hit. What do you do?",
     "a": [("trade him right away, that's why I was there", {S: 3}), ("take the space he made and keep going", {E: 2, S: 1}),
           ("fall back and call a new plan", {I: 3}), ("hold my flank, it's not my fight", {L: 2, A: 1})]},
    {"id": "solo_site", "q": "You're alone on B and hear four coming. You…",
     "a": [("delay with utility and fall back for the retake", {A: 3}), ("take one aggressive duel, then fall back", {E: 1, A: 1}),
           ("call it fast and early and save myself", {P: 1, I: 2}), ("hold the long angle and take the first pick", {O: 3})]},
    {"id": "info", "q": "Early in a defense round, what helps the team most from you?",
     "a": [("an early pick or contact from pushing", {E: 2, L: 1}), ("recon or info utility on their default", {P: 3}),
           ("not dying and holding my site", {A: 3}), ("watching mid and telling them where to rotate", {I: 2, P: 1})]},
    {"id": "eco", "q": "We're on an eco round. You…",
     "a": [("stack up and rush with the team", {E: 1, S: 2}), ("play off an angle alone for a gun", {L: 3}),
           ("decide what the team buys and how we play it", {I: 3}), ("save utility and play for exit frags", {A: 1, P: 1})]},
    {"id": "op_round", "q": "The team has money for one Operator. Who gets it?",
     "a": [("me, I want it", {O: 3}), ("whoever holds the long angle, I'm fine either way", {A: 1, P: 1}),
           ("not me, I'd rather have a rifle and go in", {E: 2, S: 1}), ("I decide that based on the plan", {I: 2})]},
    {"id": "op_feel", "q": "Holding an angle with the Operator for a whole round feels…",
     "a": [("perfect, one shot one kill", {O: 3}), ("boring, I want to move", {E: 2, L: 1}),
           ("fine if it helps the call", {I: 1, P: 1}), ("okay, but I'd rather hold with utility", {A: 2})]},
    {"id": "late_round", "q": "Late in an attack round, 3v3, nobody has the spike planted. You want to…",
     "a": [("call the hit and where", {I: 3}), ("be the one who opens it", {E: 3}),
           ("already be behind them for the rotation", {L: 3}), ("throw what I have left for the team", {P: 2})]},
    {"id": "comms_mid", "q": "Mid-round your team is quiet. You…",
     "a": [("start calling what we do", {I: 3}), ("give what I see, short and clear", {P: 2, A: 1}),
           ("stay quiet and play my part", {L: 2, E: 1}), ("wait for someone to call it", {S: 2})]},
    {"id": "review", "q": "In the review after a lost round you're most interested in…",
     "a": [("why the call didn't work", {I: 3}), ("why the duel I took went wrong", {E: 2, O: 1}),
           ("where my utility should have gone", {P: 3}), ("why the site fell", {A: 3})]},
    {"id": "agent_pick", "q": "Agent select, everyone is waiting for you. You lock…",
     "a": [("a duelist", {E: 3, O: 1}), ("an initiator", {S: 1, P: 2}), ("a controller", {I: 2, P: 1}),
           ("a sentinel", {A: 3, L: 1})]},
    {"id": "fav_kill", "q": "The kill that feels best…",
     "a": [("the first kill of the round, going in", {E: 3}), ("the kill behind them they never saw", {L: 3}),
           ("the trade that saved my teammate", {S: 3}), ("the long Operator shot", {O: 3})]},
    {"id": "lose_duel", "q": "You lost three opening duels in a row. Next round you…",
     "a": [("take the fourth: someone has to", {E: 3}), ("let someone else go first and trade", {S: 2, P: 1}),
           ("change the plan so we don't need that duel", {I: 2}), ("play somewhere quieter", {L: 2, A: 1})]},
    {"id": "spike", "q": "Who should carry the spike, if it's up to you?",
     "a": [("me, I like deciding where it goes", {I: 2, L: 1}), ("the one behind the entry", {S: 2}),
           ("not me, I'm the first one in", {E: 2}), ("whoever plays safe and stays alive", {P: 1, A: 1})]},
    {"id": "retake", "q": "Retake time. Where do you want to be?",
     "a": [("first in, clearing close angles", {E: 2, S: 1}), ("with utility, clearing for the team", {P: 3}),
           ("coming from a different angle than the rest", {L: 2}), ("calling where and when we go", {I: 3})]},
    {"id": "post_plant", "q": "Spike is down. You…",
     "a": [("hold a cross angle and wait", {A: 2, O: 1}), ("play far away and hunt the defuser", {L: 3}),
           ("place utility to stop the defuse", {P: 3}), ("go for kills before they group up", {E: 2})]},
    {"id": "practice", "q": "Your favourite kind of practice…",
     "a": [("deathmatch and aim training", {E: 2, O: 1}), ("lineups and utility", {P: 3}),
           ("watching pro games and thinking about strats", {I: 3}), ("holding angles and crosshair placement", {A: 2, O: 1})]},
    {"id": "map_time", "q": "On a new map you first learn…",
     "a": [("the entry routes and common angles", {E: 2, S: 1}), ("the flank routes and timings", {L: 3}),
           ("the lineups", {P: 2, A: 1}), ("how the rotations work for the team", {I: 3})]},
    {"id": "teamwork", "q": "A good teammate is someone who…",
     "a": [("goes in first so others can play off him", {E: 2}), ("is right there to trade", {S: 3}),
           ("makes everyone else better with utility", {P: 3}), ("keeps calm and keeps everyone on the plan", {I: 3})]},
    {"id": "alone", "q": "Playing far from the team feels…",
     "a": [("great, that's where I make plays", {L: 3}), ("fine when I'm holding a site", {A: 2}),
           ("uncomfortable, I want a teammate close", {S: 2, P: 1}), ("okay with an Operator", {O: 2})]},
    {"id": "pressure_def", "q": "They hit your site with everything. Your instinct:",
     "a": [("hold with utility and stay alive", {A: 3}), ("swing and try to win it", {E: 2}),
           ("call the rotation right away", {I: 2, P: 1}), ("fall back and play the retake", {S: 1, P: 1})]},
    {"id": "strengths", "q": "Teammates would say your strength is…",
     "a": [("making space", {E: 3}), ("reading the game", {I: 2, L: 1}), ("utility", {P: 3}), ("holding", {A: 3})]},
    {"id": "risk", "q": "How much risk do you like?",
     "a": [("a lot: high risk, high impact", {E: 2, L: 1}), ("calculated: I take fights I can win", {S: 1, O: 1, A: 1}),
           ("little: alive and useful beats a risky kill", {P: 2, A: 1}), ("depends on the call", {I: 2})]},
    {"id": "timing", "q": "Timing for you means…",
     "a": [("hitting the second the utility lands", {E: 2, S: 1}), ("waiting for the rotation to go and then moving", {L: 3}),
           ("deciding when the team goes", {I: 3}), ("knowing when to fall back", {A: 2})]},
    {"id": "util_count", "q": "At round end, how much of your utility did you use?",
     "a": [("all of it, for my own fights", {E: 2}), ("all of it, mostly for others", {P: 3}),
           ("some, I keep traps for later", {A: 2, L: 1}), ("whatever the call needed", {I: 2})]},
    {"id": "first_death", "q": "You died first in the round. Usually because…",
     "a": [("I went in first: that's the job", {E: 3}), ("I pushed for info", {L: 1, P: 1}),
           ("they hit my site and I was alone", {A: 2}), ("I peeked the Operator angle", {O: 2})]},
    {"id": "voice", "q": "Your voice in comms is mostly…",
     "a": [("calls: go, wait, rotate", {I: 3}), ("info: two B, one main", {P: 2, A: 1}),
           ("short: 'going', 'one hit'", {E: 2, S: 1}), ("quiet, I listen", {L: 2, O: 1})]},
    {"id": "default", "q": "On an attack default you like to…",
     "a": [("take map control in the middle", {S: 1, I: 1, P: 1}), ("lurk the other side", {L: 3}),
           ("hold for a pick with the Operator", {O: 3}), ("wait with the team and go first when we hit", {E: 2})]},
    {"id": "rotate", "q": "Rotating between sites is…",
     "a": [("my thing: I go where it's needed", {P: 2, I: 1}), ("something I avoid: I hold my site", {A: 3}),
           ("something I call for others", {I: 3}), ("my chance to flank", {L: 2})]},
    {"id": "stats", "q": "Which number would you want to be best on the team?",
     "a": [("first kills", {E: 3}), ("assists", {P: 3}), ("KAST", {S: 2, I: 1}), ("clutches won", {A: 2, L: 1})]},
    {"id": "mistake", "q": "A teammate makes the same mistake again. You…",
     "a": [("say it calmly after the round and what to do instead", {I: 3}), ("play so it hurts less, say nothing", {P: 2, S: 1}),
           ("focus on my own game", {L: 2, E: 1}), ("bring it up in the review", {I: 1, A: 1})]},
]
# 5.4: concrete situations instead of the general questions above (those stay so old answers still score).
SITUATIONS = [
    # ---- broad ones (a run starts with CORE_N of these)
    {"id": "x_attack", "q": "Attack on Ascent, the team goes A. Where are you when the first shot is fired?",
     "a": [("first one on site, through the main door", {E: 3}), ("a step behind the first one, crosshair where he'll get shot from", {S: 3}),
           ("in mid or on B, waiting for their rotation", {L: 3}), ("behind the team, throwing the flashes and smokes", {P: 2, I: 1})]},
    {"id": "x_defense", "q": "Defense, first round on Bind. Where do you want to stand?",
     "a": [("alone on a site, holding it with my setup", {A: 3}), ("on a long angle with an Operator", {O: 3}),
           ("pushing out early for a pick", {E: 2, L: 1}), ("in between, ready to go where I'm needed", {P: 2, I: 1})]},
    {"id": "x_quiet", "q": "0:40 left, nothing has happened, nobody talks. You…",
     "a": [("say where we go and when", {I: 3}), ("go take a fight to get things moving", {E: 2, S: 1}),
           ("already sit behind their rotation", {L: 3}), ("ask for the plan and get my utility ready", {P: 2, S: 1})]},
    {"id": "x_review", "q": "You open the review of a lost match. The first thing you check is…",
     "a": [("whether my opening duels worked", {E: 2, O: 1}), ("who died without a trade and why", {S: 3}),
           ("whether our calls made sense", {I: 3}), ("how their hit broke my site", {A: 3}), ("where my utility went", {P: 3})]},
    {"id": "x_callout", "q": "A teammate shouts: \"one B long, low\". You…",
     "a": [("push it straight away", {E: 2}), ("swing with him to trade", {S: 2}), ("rotate through mid to cut him off", {L: 2}),
           ("throw a flash or recon for whoever takes it", {P: 3}), ("decide who takes it and say it", {I: 2})]},
    {"id": "x_best", "q": "The round you remember best from last week…",
     "a": [("I opened the site with the first kill", {E: 3}), ("I held B alone until they came", {A: 3}),
           ("my Operator shot took their entry", {O: 3}), ("I ended up behind them and got three", {L: 3}), ("my call won it", {I: 3})]},
    {"id": "x_buy", "q": "Full buy on a map with long angles. You get…",
     "a": [("an Operator, if the team lets me", {O: 3}), ("a Vandal and all my utility for the hit", {E: 1, S: 1, P: 1}),
           ("a rifle and my setup, I'm staying on my site", {A: 2}), ("whatever the plan needs; I tell the others what to buy", {I: 2})]},
    {"id": "x_losing", "q": "Your team lost three rounds in a row. You…",
     "a": [("take the fight nobody wants", {E: 3}), ("call a new plan", {I: 3}), ("play tighter and stay alive", {A: 2, P: 1}),
           ("go somewhere they don't expect", {L: 3})]},
    # ---- follow-ups that tell two or three roles apart
    {"id": "x_door", "q": "The door to the site opens. Honestly, you'd rather be…",
     "a": [("the first one through", {E: 3}), ("the second one, right behind to trade", {S: 3}),
           ("the last one, clearing up and watching the flank", {A: 1, L: 1}), ("the one who flashed it for them", {P: 3})]},
    {"id": "x_entry_dies", "q": "Your entry dies. Where was your crosshair?",
     "a": [("on the spot the shot came from: I trade", {S: 3}), ("I was the entry", {E: 3}),
           ("on my own angle somewhere else", {L: 2, A: 1}), ("on my utility, I'd just thrown it", {P: 2})]},
    {"id": "x_stats", "q": "Which line would you rather see on your stats?",
     "a": [("most first kills on the team, even if I die first a lot", {E: 3}), ("most trades, rarely the first to die", {S: 3}),
           ("most kills from behind them", {L: 3}), ("most assists", {P: 3}), ("fewest rounds lost on my site", {A: 3})]},
    {"id": "x_op_angle", "q": "Their Operator holds a long angle. You…",
     "a": [("flash or dash into his face", {E: 3}), ("take my own Operator and win the duel", {O: 3}),
           ("smoke it and take the team somewhere else", {I: 2, P: 1}), ("go around and get him from the side", {L: 3})]},
    {"id": "x_quiet_site", "q": "Defense: 30 seconds, nothing on your site. You…",
     "a": [("stay: they'll come, and I'll be ready", {A: 3}), ("push out to find a flank", {L: 3}),
           ("rotate to help the other site", {P: 2, S: 1}), ("tell the team where I think they are", {I: 2})]},
    {"id": "x_far", "q": "Attack, and you're alone on the far side of the map. That feels…",
     "a": [("right, that's where I make plays", {L: 3}), ("wrong, I want to be with the team", {S: 2, E: 1}),
           ("fine, I'm watching the flank for them", {A: 2}), ("fine, I can call from there", {I: 1, L: 1})]},
    {"id": "x_planted_other", "q": "They planted on the other site. You…",
     "a": [("hunt the defuser from behind them", {L: 3}), ("rotate fast and lead the retake", {E: 1, I: 1, S: 1}),
           ("wait for the team and throw utility for the retake", {P: 3}), ("hold my angle in case they come back", {A: 2, O: 1})]},
    {"id": "x_info", "q": "You see something the team doesn't know. You…",
     "a": [("say it short and let the caller decide", {P: 3}), ("turn it into a new call right away", {I: 3}),
           ("use it myself and take the fight", {E: 1, L: 2}), ("hold my angle, it's coming to me", {A: 2, O: 1})]},
    {"id": "x_pre", "q": "Before a round you'd rather…",
     "a": [("know my lineups and do my job", {P: 3}), ("think about what they'll do and set the plan", {I: 3}),
           ("think about where to get my first kill", {E: 2, O: 1}), ("think about where they'll rotate", {L: 3})]},
    {"id": "x_plan_fails", "q": "The plan falls apart mid-round. You…",
     "a": [("call something new", {I: 3}), ("change where my utility goes", {P: 3}), ("take a fight myself to save it", {E: 2, S: 1}),
           ("stay alive, hold, wait for the next chance", {A: 2, L: 1})]},
    {"id": "x_alone_site", "q": "Holding a site alone, you'd want…",
     "a": [("traps and utility that hold it with me", {A: 3}), ("an Operator and a way out", {O: 3}),
           ("a teammate close to trade me", {S: 2, P: 1}), ("to not be alone: I'd rather rotate", {L: 1, P: 1})]},
    {"id": "x_five", "q": "You hear all five come at your site. First thought?",
     "a": [("slow them down, call it, fall back", {A: 3}), ("one Operator shot, then I'm gone", {O: 3}),
           ("take as many as I can", {E: 2}), ("call the rotation and the retake", {I: 2, P: 1})]},
    {"id": "x_entry_goes", "q": "Your entry goes in. Your job right then is…",
     "a": [("be right behind him and trade", {S: 3}), ("I already flashed and scanned for him", {P: 3}),
           ("hold the flank so nobody comes behind us", {A: 2, L: 1}), ("tell him where they are", {I: 2})]},
    {"id": "x_talk", "q": "Someone has to talk mid-round. Is it you?",
     "a": [("yes, that's me", {I: 3}), ("I give info, someone else decides", {P: 2, A: 1}),
           ("not really, I focus on my aim", {E: 2, O: 1}), ("short calls only, I'm usually alone", {L: 2})]},
    {"id": "x_aim", "q": "Your aim is best when…",
     "a": [("I hold still on a long angle", {O: 3, A: 1}), ("I move in and flick close", {E: 3}),
           ("I know where he'll be and wait for him", {S: 2, L: 1}), ("my utility has done the work first", {P: 2})]},
    {"id": "x_eco_def", "q": "Eco on defense. You…",
     "a": [("stack with the team and push close", {E: 1, S: 2}), ("play off an angle alone for a gun", {L: 3}),
           ("save and play for the exit frag", {A: 2}), ("decide how we play it", {I: 3})]},
    {"id": "x_retake", "q": "Retake. You're…",
     "a": [("first in, clearing the close angles", {E: 2, S: 1}), ("throwing everything to clear for them", {P: 3}),
           ("coming from an angle they don't expect", {L: 2}), ("calling where and when we go", {I: 3})]},
    {"id": "x_op_buy", "q": "The team has money for one Operator. Who gets it?",
     "a": [("me, every time", {O: 3}), ("whoever holds the long angle, fine either way", {A: 1, P: 1}),
           ("not me, I want a rifle and go in", {E: 2, S: 1}), ("I decide by the plan", {I: 2})]},
    {"id": "x_spike", "q": "Who carries the spike, if you decide?",
     "a": [("me: I like choosing where it goes", {I: 2, L: 1}), ("the one behind the entry", {S: 2}),
           ("not me, I'm the first one in", {E: 2}), ("whoever plays safe at the back", {P: 1, A: 1})]},
    {"id": "x_steps", "q": "You hear steps behind the team on attack. You…",
     "a": [("turn and take him, that's my job back here", {A: 2, L: 1}), ("call it, the caller decides", {P: 2}),
           ("change the plan: we hit the other way", {I: 3}), ("keep going, the site is what matters", {E: 2, S: 1})]},
    {"id": "x_clutch", "q": "Last alive, 1v2. How do you win it?",
     "a": [("play time, sound and the spike", {A: 2, L: 1}), ("find one isolated and take him fast", {E: 2, O: 1}),
           ("be where they don't look", {L: 3}), ("I'd rather not be the last one alive", {S: 1, P: 2})]},
    {"id": "x_default", "q": "Attack default, the first 30 seconds you…",
     "a": [("take control of mid with the team", {S: 1, I: 1, P: 1}), ("lurk the other side", {L: 3}),
           ("hold for a pick with the Operator", {O: 3}), ("wait close to the site to go first", {E: 2})]},
    {"id": "x_practice", "q": "Your practice time goes mostly to…",
     "a": [("deathmatch and aim", {E: 2, O: 1}), ("lineups and utility", {P: 3}),
           ("watching games and thinking about strats", {I: 3}), ("holding angles and crosshair placement", {A: 2, O: 1})]},
    {"id": "x_new_map", "q": "On a new map you first learn…",
     "a": [("the ways onto each site", {E: 2, S: 1}), ("the flank routes and timings", {L: 3}),
           ("the lineups", {P: 2, A: 1}), ("how the rotations work", {I: 3})]},
    {"id": "x_rotate", "q": "Rotating between sites is…",
     "a": [("my thing: I go where it's needed", {P: 2, I: 1}), ("something I avoid: I hold my site", {A: 3}),
           ("something I call for the others", {I: 3}), ("my chance to flank", {L: 2})]},
    {"id": "x_risk", "q": "How much risk do you take?",
     "a": [("a lot: high risk, high impact", {E: 2, L: 1}), ("calculated: fights I can win", {S: 1, O: 1, A: 1}),
           ("little: alive and useful beats a risky kill", {P: 2, A: 1}), ("depends on the call", {I: 2})]},
    {"id": "x_util_end", "q": "At the end of a round, your utility went…",
     "a": [("into my own fights", {E: 2}), ("mostly into my teammates' fights", {P: 3}),
           ("partly saved, I keep traps for later", {A: 2, L: 1}), ("wherever the call needed it", {I: 2})]},
    {"id": "x_first_death", "q": "When you die first, it's usually because…",
     "a": [("I went in first: that's the job", {E: 3}), ("I pushed for info alone", {L: 1, P: 1}),
           ("they hit my site and I was alone", {A: 2}), ("I peeked their Operator angle", {O: 2})]},
    {"id": "x_mistake", "q": "A teammate makes the same mistake again. You…",
     "a": [("calmly say after the round what to do instead", {I: 3}), ("play around it so it hurts less", {P: 2, S: 1}),
           ("focus on my own game", {L: 2, E: 1}), ("bring it up in the review", {I: 1, A: 1})]},
]
BANK = SITUATIONS
BY_ID = {q["id"]: q for q in QUESTIONS + MORE + SITUATIONS}     # old answers (4.99, 4.99.1) still score
CORE = [q["id"] for q in SITUATIONS[:8]]   # the first questions of a run come from these broad ones
CORE_N = 6
TOTAL = 20                                  # about 5 minutes (~15 s a question)

WATCH = {           # the numbers to watch in each role (games' metrics)
    "Entry": [("first_in_att", "in the first fight on attack", True), ("opening_att", "opening duels on attack", True)],
    "Second entry": [("trade_share", "of your kills are trades", True), ("opening_att", "opening duels on attack", True)],
    "Lurker": [("iso_att", "of your attack fights away from the team", True), ("iso_att_kills", "of your attack kills come from there", True)],
    "Anchor": [("def_site_focus", "of your defense fights on one site", True), ("def_survive", "alive at the end of defense rounds", True)],
    "Support": [("apr", "assists per round", True), ("trade_share", "of your kills are trades", True)],
    "IGL": [("survive", "alive at round end", True), ("kast", "KAST", True)],
    "Operator": [("op_share", "of rounds with the Operator", True)],
}


def clean_answers(form) -> dict:
    """The 4.99 form (all questions at once); kept for old saved answers and scripts."""
    out = {}
    for q in BY_ID.values():
        try:
            i = int(form.get(q["id"], ""))
        except (TypeError, ValueError):
            continue
        if 0 <= i < len(q["a"]):
            out[q["id"]] = i
    return out


def possible(answers: dict) -> dict[str, int]:
    """What the asked questions could give each role at most."""
    top = {r: 0 for r in ROLES}
    for qid in answers:
        q = BY_ID.get(qid)
        if q:
            for r in ROLES:
                top[r] += max(w.get(r, 0) for _a, w in q["a"])
    return top


def picks(v, n: int) -> list[int]:
    """5.1: an answer is one option (int, as saved before) or several (list); valid, unique, in order."""
    vals = v if isinstance(v, list) else [v]
    out = []
    for x in vals:
        if isinstance(x, int) and not isinstance(x, bool) and 0 <= x < n and x not in out:
            out.append(x)
    return out


def lean(answers: dict) -> dict[str, int]:
    """0-100 per role: points got / points the asked questions could give that role (4.99.1). 5.1: with several
    options picked, each gives its share (the average), so ticking more doesn't score more."""
    raw = {r: 0.0 for r in ROLES}
    for qid, v in answers.items():
        q = BY_ID.get(qid)
        ps = picks(v, len(q["a"])) if q else []
        for i in ps:
            for r, w in q["a"][i][1].items():
                raw[r] += w / len(ps)
    top = possible(answers)
    return {r: round(100 * raw[r] / top[r]) if top[r] else 0 for r in ROLES}


def _splits(q: dict, roles: list[str]) -> int:
    """How many of these roles lead to different answers of q (1 role per answer counted once)."""
    seen = set()
    for _a, w in q["a"]:
        best = max(w, key=w.get) if w else None
        if best in roles:
            seen.add(best)
    return len(seen)


def next_question(answers: dict, seed: str) -> dict | None:
    """The next question of a run, or None when it's done. Deterministic for (answers, seed)."""
    if len(answers) >= TOTAL:
        return None
    rng = random.Random(f"{seed}:{len(answers)}:{','.join(answers)}")
    left = [q for q in BANK if q["id"] not in answers]
    if not left:
        return None
    if len(answers) < CORE_N:
        core = [q for q in left if q["id"] in CORE]
        if core:
            return rng.choice(core)
    le, poss = lean(answers), possible(answers)
    lead = sorted(ROLES, key=lambda r: (-le[r], r))[:3]
    thin = [r for r in ROLES if poss[r] < 6]                 # roles the run hasn't asked about enough yet

    def score(q):
        return 2 * _splits(q, lead[:2]) + _splits(q, lead) + 1.5 * _splits(q, thin) + 2 * rng.random()
    return max(left, key=score)


def options(q: dict, seed: str) -> list[tuple[int, str]]:
    """The answers of q in this run's order: [(original index, text)]."""
    idx = list(range(len(q["a"])))
    random.Random(f"{seed}:{q['id']}").shuffle(idx)
    return [(i, q["a"][i][0]) for i in idx]


def new_seed() -> str:
    return secrets.token_hex(6)


def sureness(le: dict) -> str:
    """How clearly the answers point to one role: clear / close."""
    v = sorted(le.values(), reverse=True)
    return "clear" if len(v) > 1 and v[0] - v[1] >= 15 else "close"


def result(answers: dict, games: dict | None, team_open: list[str] | None = None, metrics: dict | None = None,
           agents_for=None) -> dict:
    """answers: question id -> option index. games: teamroles.scores() ({} with too few games). team_open: roles
    nobody in the team holds. -> {rows (ranked), top, quiz_only, watch, agents}"""
    q = lean(answers)
    g = {r: (games or {}).get(r, {}).get("score") for r in ROLES}
    have_games = any(v is not None for v in g.values())
    team_open = team_open or []
    rows = []
    for r in ROLES:
        score = q[r] if not have_games or g[r] is None else round(0.5 * q[r] + 0.5 * g[r])
        bonus = 8 if r in team_open else 0
        rows.append({"role": r, "quiz": q[r], "games": g[r], "open": r in team_open, "score": min(100, score + bonus),
                     "evidence": (games or {}).get(r, {}).get("evidence", [])})
    rows.sort(key=lambda x: -x["score"])
    top = rows[0]["role"]
    watch = []
    for k, label, _up in WATCH.get(top, []):
        v = (metrics or {}).get(k)
        if v is not None:
            watch.append({"label": label, "value": f"{v:.2f}" if k == "apr" else f"{v:.0%}"})
    return {"rows": rows, "top": top, "second": rows[1]["role"], "quiz_only": not have_games, "watch": watch,
            "agents": agents_for(top) if agents_for else [], "answered": len(answers), "of": TOTAL, "sure": sureness(q)}


def coach_question(res: dict) -> str:
    """What "Ask the coach about it" asks."""
    lines = [f"I did the role quiz. It says {res['top']}, then {res['second']}."]
    tops = ", ".join(f"{r['role']} {r['score']}" for r in res["rows"][:4])
    lines.append(f"Scores: {tops}.")
    if not res["quiz_only"]:
        lines.append("That's my answers and my games together.")
    if any(r["open"] for r in res["rows"][:3]):
        lines.append("My team has nobody in " + ", ".join(r["role"] for r in res["rows"] if r["open"]) + ".")
    lines.append("Which role should I play, which agents should I learn for it, and what should I practise first?")
    return " ".join(lines)[:600]
