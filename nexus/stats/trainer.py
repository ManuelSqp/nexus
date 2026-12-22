"""Practice › Aim trainer: Nexus's own aim trainer in the browser (static/trainer.js) and the mouse & monitor check
(static/gearcheck.js). This file is what the server knows about them: the scenarios, which ones today's warm-up
and training play (from what the matches show, stats/aim.py needs()), checking what a page sends, scores per
scenario, and the Valorant numbers (eDPI, cm per 360).

Stored per player in data/profiles/<pid>/stats/trainer.json:
  {"runs": [{s, score, t, d, hits, shots, ms, acc}], "setup": {sens, dpi, measured_dpi, ...}}"""
from __future__ import annotations

import math
import random
import re
import time
from datetime import date

from . import kovaaks as kv

VALORANT_YAW = 0.07                 # degrees per mouse count at sensitivity 1 (Valorant)
MAX_RUNS = 2000

# id -> what it is. "kind": click (score from hits, speed and accuracy) or track (time on target).
# The page (trainer.js) has the matching behaviour under the same id.
SCENARIOS: dict[str, dict] = {
    "grid": {"name": "Grid flicks", "kind": "click", "seconds": 60, "focus": ["flicks", "switching", "warmup"],
             "about": "Three targets on a wall: hit one, the next appears somewhere else. Fast, clean flicks."},
    "headline": {"name": "Head-line flicks", "kind": "click", "seconds": 45, "focus": ["crosshair", "flicks", "warmup"],
                 "about": "Small targets anywhere left or right, always at head height. Flick sideways, never up or down."},
    "micro": {"name": "Micro taps", "kind": "click", "seconds": 45, "focus": ["micro", "crosshair"],
              "about": "Tiny targets far away, each close to the last one. Small, calm corrections."},
    "peek": {"name": "Peek reaction", "kind": "click", "seconds": 45, "focus": ["peeking", "reaction", "flicks"],
             "about": "Enemies peek out from behind cover for a moment. Hit them before they're gone."},
    "flick_close": {"name": "Close flicks", "kind": "click", "seconds": 45, "group": "flicks",
                    "focus": ["flicks", "reaction", "switching"],
                    "about": "Big targets close to you, far to the side. Like an enemy right next to you: turn fast, hit, stop."},
    "flick_far": {"name": "Far flicks", "kind": "click", "seconds": 45, "group": "flicks",
                  "focus": ["micro", "crosshair", "flicks"],
                  "about": "Small targets far away, a short flick each. Like a long angle: small, exact movements."},
    "holdangle": {"name": "Hold the angle", "kind": "click", "seconds": 60, "group": "duels",
                  "focus": ["peeking", "crosshair", "reaction"],
                  "about": "Hold a doorway: an enemy swings wide, jiggles or runs through, from the left or the right. "
                           "Only a headshot kills."},
    "track": {"name": "Strafe tracking", "kind": "track", "seconds": 45, "focus": ["tracking", "spray"],
              "about": "One target strafes left and right like a player. Hold the mouse button and stay on it."},
}
PLANS = {"warmup": "Warm-up", "training": "Training"}
# the rest of the tracking scenarios (after "track" so the page keeps its order: flicks, duels, tracking)
SCENARIOS.update({
    "track_close": {"name": "Close tracking", "kind": "track", "seconds": 45, "group": "tracking",
                    "focus": ["tracking", "spray"],
                    "about": "An enemy 4–5 m away strafing fast: big, quick movements to stay on them."},
    "track_far": {"name": "Far tracking", "kind": "track", "seconds": 45, "group": "tracking",
                  "focus": ["tracking", "micro"],
                  "about": "A small target far away, moving slowly: small, smooth corrections."},
    "track_react": {"name": "Reactive tracking", "kind": "track", "seconds": 45, "group": "tracking",
                    "focus": ["tracking", "peeking", "reaction"],
                    "about": "Short left-right strafes and sudden stops, like a player dodging. React to each change."},
})

# 4.23: the library. level: 1 easy, 2 medium, 3 hard. Same ids in static/trainer.js.
def _sc(name, kind, group, level, focus, about, seconds=45):
    return {"name": name, "kind": kind, "seconds": seconds, "group": group, "level": level, "focus": focus, "about": about}


SCENARIOS.update({
    "flick_mid": _sc("Mid-range flicks", "click", "flicks", 1, ["flicks", "warmup"],
                     "Medium targets 12–16 m away, 15–45° from the crosshair. The everyday flick: fast, then stop on it."),
    "flick_wide": _sc("Wide flicks", "click", "flicks", 2, ["flicks", "reaction"],
                      "Targets 50–70° to the side, close. Someone you didn't check: one big, controlled turn."),
    "flick_vert": _sc("Vertical flicks", "click", "flicks", 2, ["flicks", "crosshair"],
                      "Up and down as much as sideways: high ledges, boxes, stairs. Your vertical flicks are usually the weak ones."),
    "flick_tiny": _sc("Tiny flicks", "click", "flicks", 3, ["flicks", "micro"],
                      "Small targets 14–18 m away. Speed only counts if you hit: slow down at the end of the flick."),
    "spider": _sc("Spider flicks", "click", "flicks", 1, ["flicks", "warmup", "crosshair"],
                  "A target in the middle, then one around it, back to the middle. Flick out, come back to your crosshair spot."),
    "spider_far": _sc("Far spider", "click", "precision", 3, ["micro", "crosshair", "flicks"],
                      "The spider far away with small targets: short, exact flicks out and back."),
    "six_shot": _sc("Six shot", "click", "switching", 1, ["switching", "warmup", "flicks"],
                    "Six targets on a wall at once: clear them in a smooth order, the shortest way from one to the next."),
    "head_switch": _sc("Head-line switching", "click", "switching", 2, ["switching", "crosshair"],
                       "Four targets, all at head height, spread wide. Move along the line, never up or down."),
    "close_switch": _sc("Close switching", "click", "switching", 2, ["switching", "flicks", "reaction"],
                        "Three big targets around you, up to 65° apart: a site full of enemies at close range."),
    "tiny_switch": _sc("Tiny switching", "click", "switching", 3, ["switching", "micro"],
                       "Five small targets far away, close together: short, exact switches without overshooting."),
    "double_tap": _sc("Double tap", "click", "switching", 2, ["switching", "spray", "crosshair"],
                      "Each target needs two hits (it shrinks after the first). Stay on it for the second shot, then switch."),
    "reflex": _sc("Reflex flicks", "click", "reflex", 1, ["reaction", "flicks"],
                  "A target shows up for about a second, then it's gone. Each hit makes the next one shorter."),
    "reflex_small": _sc("Reflex: small", "click", "reflex", 3, ["reaction", "micro"],
                        "Small, far targets that vanish fast: react and hit, no second try."),
    "reflex_wide": _sc("Reflex: wide", "click", "reflex", 2, ["reaction", "flicks", "peeking"],
                       "Close targets far to the side, there for a moment: like an enemy appearing beside you."),
    "pinpoint": _sc("Pinpoint", "click", "precision", 3, ["micro", "crosshair"],
                    "One tiny target 24–28 m away, the next close to it. Calm, exact taps: accuracy over speed."),
    "headline_far": _sc("Far head-line", "click", "precision", 2, ["crosshair", "micro", "flicks"],
                        "Small heads far away, always at head height. Long-range crosshair placement."),
    "micro_spider": _sc("Micro spider", "click", "precision", 3, ["micro", "crosshair"],
                        "Tiny steps out of the middle and back: the small corrections after a flick."),
    "peek_far": _sc("Far peeks", "click", "duels", 2, ["peeking", "reaction", "micro"],
                    "Enemies peek out from cover 28 m away: small and quick, like a long corridor."),
    "peek_fast": _sc("Fast peeks", "click", "duels", 3, ["peeking", "reaction"],
                     "Shorter peeks that get faster with every hit. Pure reaction from a held crosshair."),
    "angle_close": _sc("Close angle", "click", "duels", 2, ["peeking", "reaction", "flicks"],
                       "Hold a doorway 5–8 m away: they come out fast and big. Head only."),
    "angle_long": _sc("Long angle", "click", "duels", 3, ["peeking", "micro", "crosshair"],
                      "Hold a narrow gap 24–32 m away: a small head for a short moment. Head only."),
    "angle_jiggle": _sc("Jiggle peeks", "click", "duels", 3, ["peeking", "reaction"],
                        "Mostly jiggles: a shoulder and the head, straight back. Wait for the real swing or hit the head in time."),
    "angle_wide": _sc("Wide swings", "click", "duels", 1, ["peeking", "crosshair"],
                      "Only wide swings that stop in the opening: the easiest duel, perfect your crosshair placement. Head only."),
    "angle_runners": _sc("Runners", "click", "duels", 3, ["peeking", "reaction", "tracking"],
                         "Every enemy runs through the doorway without stopping: shoot the head as they cross."),
    "track_smooth": _sc("Smooth tracking", "track", "tracking", 1, ["tracking", "warmup"],
                        "A big target moving slowly and evenly: stay on it with smooth movement, no jerks."),
    "track_fast": _sc("Fast strafes", "track", "tracking", 3, ["tracking", "reaction"],
                      "Fast, short strafes 7 m away: react to every change of direction."),
    "track_tiny": _sc("Small target tracking", "track", "tracking", 2, ["tracking", "micro"],
                      "A small target 14 m away: small, precise corrections to stay on it."),
    "track_jump": _sc("Jumping strafes", "track", "tracking", 2, ["tracking", "spray"],
                      "A strafing target that jumps now and then: follow it up and down too."),
    "track_crouch": _sc("Crouch spam", "track", "tracking", 2, ["tracking", "spray", "crosshair"],
                        "A strafing target that crouches suddenly: drop your crosshair with it."),
    "orbit": _sc("Around you", "track", "tracking", 2, ["tracking", "flicks"],
                 "A target running in a circle around you, up to 75° to each side: big, smooth turns."),
    "orbit_air": _sc("Air tracking", "track", "tracking", 3, ["tracking", "reaction"],
                     "Running around you and jumping: follow it in the air and when it lands."),
    "orbit_vert": _sc("Up and down", "track", "tracking", 3, ["tracking", "crosshair"],
                      "Moves sideways and up and down at the same time: tracking in two directions."),
})
# 4.24: the drill types the big aim trainers (KovaaK's, Aim Lab) are known for, in our own versions and words.
SCENARIOS.update({
    "bounce_shot": _sc("Bouncing targets", "click", "moving", 1, ["flicks", "tracking", "switching"],
                       "Three targets fly around a wall and bounce off its edges. Hit them while they move."),
    "bounce_fast": _sc("Fast bouncers", "click", "moving", 3, ["flicks", "reaction", "switching"],
                       "The same three bouncing targets, a lot faster and a bit smaller. Read where they're going."),
    "bounce_close": _sc("Close bouncers", "click", "moving", 2, ["flicks", "reaction"],
                        "Two targets bouncing around close to you, far apart: big, fast turns onto moving targets."),
    "bounce_tiny": _sc("Tiny movers", "click", "moving", 3, ["micro", "crosshair"],
                       "Four small targets drifting slowly. Calm, exact clicks on targets that don't stand still."),
    "jink": _sc("Jinking target", "click", "moving", 2, ["tracking", "reaction", "flicks"],
                "One target that changes direction every fraction of a second. Click it the moment you're on it."),
    "jink_small": _sc("Small jinking target", "click", "moving", 3, ["tracking", "micro", "reaction"],
                      "A smaller, farther jinking target: small corrections and a clean click."),
    "hops": _sc("Hop shots", "click", "moving", 2, ["flicks", "crosshair"],
                "Two targets that hop up and fall down again. Catch them at the top, or on the way down."),
    "hops_small": _sc("Small hop shots", "click", "moving", 3, ["flicks", "micro"],
                      "Smaller targets that hop higher and fall faster."),
    "motion_shot": _sc("Moving shot", "click", "moving", 1, ["flicks", "warmup", "tracking"],
                       "One target drifting across the wall. Hit it and the next one comes: follow, then click."),
    "motion_far": _sc("Far moving shot", "click", "moving", 2, ["micro", "tracking"],
                      "A small moving target far away. Match its speed, then click."),
    "strafe_shot": _sc("Strafing targets", "click", "moving", 2, ["switching", "tracking", "flicks"],
                       "Three targets running left and right only, like strafing players. Switch and click."),
    "strafe_heads": _sc("Strafing heads", "click", "moving", 3, ["crosshair", "tracking", "micro"],
                        "Two small targets at head height, strafing left and right. Keep the crosshair level."),
    "horde": _sc("Horde", "click", "moving", 2, ["switching", "reaction", "flicks"],
                 "Targets walk at you from far away and grow as they come. Take them before they get close."),
    "horde_fast": _sc("Fast horde", "click", "moving", 3, ["switching", "reaction"],
                      "More of them, coming faster. Pick the closest first."),
    "shrinking": _sc("Shrinking targets", "click", "moving", 2, ["flicks", "reaction", "micro"],
                     "Slow targets that shrink until they're gone. Hit them early, while they're big."),
    "flick_180": _sc("Behind you", "click", "flicks", 3, ["flicks", "reaction"],
                     "Targets anywhere around you, even behind: a full turn, then a clean stop."),
    "spider_180": _sc("Spider 180", "click", "flicks", 3, ["flicks", "crosshair"],
                      "Back to the middle after every target, and the next one can be far to the side or behind."),
    "flick_speed": _sc("Flicks: speed", "click", "flicks", 1, ["flicks", "warmup"],
                       "Big targets, short to medium flicks. Go as fast as you can and keep the misses low."),
    "flick_precise": _sc("Flicks: precision", "click", "precision", 3, ["flicks", "micro", "crosshair"],
                         "The same flicks with small targets. Slow down enough to hit every one."),
    "flick_low": _sc("Low flicks", "click", "flicks", 2, ["flicks", "crosshair"],
                     "Targets below eye level, like enemies on stairs or down a ramp."),
    "flick_high": _sc("High flicks", "click", "flicks", 2, ["flicks", "crosshair"],
                      "Targets above eye level, like enemies on a ledge or up in heaven."),
    "grid_speed": _sc("Grid: speed", "click", "switching", 1, ["switching", "warmup", "flicks"],
                      "Four big targets close together on a wall. Clear them as fast as you can."),
    "grid_precise": _sc("Grid: precision", "click", "precision", 3, ["switching", "micro", "crosshair"],
                        "Three small targets on a wall. Every click has to land."),
    "six_precise": _sc("Six shot: precision", "click", "precision", 3, ["switching", "micro"],
                       "Six targets on a wall like Six shot, but small."),
    "wide_three": _sc("Wide wall, three", "click", "switching", 2, ["switching", "flicks"],
                      "Three targets spread over a very wide wall: long switches between them."),
    "wide_five": _sc("Wide wall, five", "click", "switching", 3, ["switching", "flicks", "reaction"],
                     "Five smaller targets over the wide wall. Plan the shortest way through them."),
    "heads_range": _sc("Heads at any range", "click", "precision", 2, ["crosshair", "micro", "flicks"],
                       "Head-sized targets at head height, some close, some far. The size changes, the height doesn't."),
    "triple_tap": _sc("Triple tap", "click", "switching", 2, ["spray", "crosshair", "switching"],
                      "Each target needs three hits and gets smaller after each one. Stay on it."),
    "burst": _sc("Burst flicks", "click", "switching", 2, ["flicks", "switching", "micro"],
                 "Three targets close together appear somewhere else: one long flick, then two small ones."),
    "burst_wide": _sc("Wide bursts", "click", "switching", 3, ["flicks", "switching", "reaction"],
                      "Groups of four, far apart: big flick, quick clean-up, big flick."),
    "burst_micro": _sc("Micro bursts", "click", "precision", 3, ["micro", "crosshair"],
                       "Small groups of tiny targets far away. Short flicks, tiny corrections."),
    "side_vision": _sc("Side vision", "click", "reflex", 2, ["reaction", "flicks", "peeking"],
                       "Targets pop up far to the sides for a short moment. Notice them out of the corner of your eye."),
    "friend_foe": _sc("Friend or foe", "click", "reflex", 2, ["reaction", "crosshair"],
                      "Red and blue targets pop up. Only shoot the red ones: a blue one costs points."),
    "friend_foe_fast": _sc("Friend or foe: fast", "click", "reflex", 3, ["reaction"],
                           "More targets, shorter, half of them blue. Decide fast and don't shoot the wrong one."),
    "popups": _sc("Pop-ups", "click", "reflex", 1, ["reaction", "flicks", "warmup"],
                  "Targets pop up on their own, sometimes two or three at once, and vanish after a second."),
    "reflex_close": _sc("Reflex: close", "click", "reflex", 2, ["reaction", "flicks"],
                        "Targets close to you, far to the side, only there for a moment. Turn and click."),
    "reflex_head": _sc("Reflex: head height", "click", "reflex", 3, ["reaction", "crosshair"],
                       "Small targets at head height that vanish quickly. Crosshair level, flick sideways."),
    "line_trace": _sc("Line tracing", "track", "tracking", 1, ["tracking", "warmup"],
                      "A target slides in straight lines over the wall. Smooth, steady tracking."),
    "line_trace_small": _sc("Small line tracing", "track", "tracking", 3, ["tracking", "micro"],
                            "Straight lines with a small target farther away."),
    "arc_track": _sc("Arc tracking", "track", "tracking", 2, ["tracking", "crosshair"],
                     "The target moves in curves that bend one way, then the other. Follow the curve."),
    "star_track": _sc("Star tracking", "track", "tracking", 2, ["tracking", "reaction"],
                      "Out from the middle and back again, in a new direction each time."),
    "star_micro": _sc("Micro star", "track", "tracking", 3, ["tracking", "micro"],
                      "Small star paths with a tiny target far away. Very small, smooth movements."),
    "circle_track": _sc("Circle tracking", "track", "tracking", 2, ["tracking"],
                        "The target circles around a point that drifts. Keep circling with it."),
    "circle_small": _sc("Small circles", "track", "tracking", 3, ["tracking", "micro"],
                        "Tight, small circles with a small target: wrist control."),
    "blink_track": _sc("Blink tracking", "track", "tracking", 3, ["tracking", "reaction", "flicks"],
                       "The target jumps somewhere else every second or two. Find it again and stay on it."),
    "track_above": _sc("Tracking above", "track", "tracking", 2, ["tracking", "crosshair"],
                       "A target strafing high above eye level, like a player on a ledge."),
    "track_below": _sc("Tracking below", "track", "tracking", 2, ["tracking", "crosshair"],
                       "A target strafing low, like a player below you on a ramp."),
    "track_long": _sc("Long strafes", "track", "tracking", 1, ["tracking", "spray", "warmup"],
                      "Long, steady strafes with few direction changes. Match the speed exactly."),
    "track_close_long": _sc("Close long strafes", "track", "tracking", 2, ["tracking", "spray"],
                            "Long strafes close to you: big, steady arm movement."),
    "track_zigzag": _sc("Zig-zag", "track", "tracking", 3, ["tracking", "reaction"],
                        "Very short strafes, constant direction changes. Stay calm and centred on it."),
    "orbit_fast": _sc("Fast around you", "track", "tracking", 3, ["tracking", "flicks"],
                      "Circles around you, fast, and turns around now and then."),
    "tswitch": _sc("Switch tracking", "track", "trackswitch", 1, ["tracking", "switching"],
                   "Three moving targets, each goes down after a moment of fire on it. Track one, switch to the next."),
    "tswitch_fast": _sc("Fast switch tracking", "track", "trackswitch", 2, ["tracking", "switching", "reaction"],
                        "Faster targets that go down quicker: switch more often."),
    "tswitch_evasive": _sc("Evasive switching", "track", "trackswitch", 3, ["tracking", "switching", "reaction"],
                           "The targets dodge the moment you're on them. React to the turn."),
    "tswitch_wide": _sc("Wide switch tracking", "track", "trackswitch", 2, ["tracking", "switching", "flicks"],
                        "The three targets spread wide and close to you: big switches between them."),
    "tswitch_small": _sc("Small switch tracking", "track", "trackswitch", 3, ["tracking", "switching", "micro"],
                         "Small targets far away. Precise tracking, short switches."),
    "tswitch_float": _sc("Floating switch tracking", "track", "trackswitch", 2, ["tracking", "switching"],
                         "Targets moving up and down as well as sideways. Switch and track in two directions."),
})
# 4.28: holding a real map's angles (stats/mapangles.py: where you stand and the spots come from the callouts)
SCENARIOS["map_angles"] = _sc("Map angles", "click", "duels", 2, ["peeking", "crosshair", "reaction"],
                              "Stand on a real site (pick the map and the spot above the library). Enemies peek from the "
                              "callouts in front of you, at their real direction and distance. Only a headshot kills.", 60)
# 4.32: one taps. Head-sized targets at head height and only the first shot counts: a miss and the target is gone.
SCENARIOS.update({
    "onetap_heads": _sc("One taps", "click", "onetap", 1, ["crosshair", "flicks"],
                        "A head at head height, 10–14 m away. One shot each: hit it and the next comes, miss and it's gone."),
    "onetap_close": _sc("One taps: close", "click", "onetap", 2, ["crosshair", "flicks", "reaction"],
                        "Heads close to you and far to the side. Turn, stop, one clean click."),
    "onetap_far": _sc("One taps: far", "click", "onetap", 3, ["crosshair", "micro"],
                      "Small heads 22–28 m away, like a long angle. Slow down enough that the one shot lands."),
    "onetap_multi": _sc("One taps: three heads", "click", "onetap", 2, ["crosshair", "switching"],
                        "Three heads at once. One shot each, then the next head: a miss costs you that one."),
    "onetap_timed": _sc("One taps: quick", "click", "onetap", 3, ["crosshair", "reaction"],
                        "Heads that are gone after a moment. Fast and clean, one shot each."),
    "onetap_peek": _sc("One taps: peeks", "click", "onetap", 2, ["peeking", "crosshair", "reaction"],
                       "Heads peek out from behind cover. One shot while they're out: a miss and they're back in cover."),
    "onetap_angle": _sc("One taps: hold the angle", "click", "onetap", 3, ["peeking", "crosshair", "reaction"],
                        "The doorway with an enemy model, and one shot: the head kills, a body shot or a miss and he's gone."),
})
GROUPS = {"flicks": "Flicks", "switching": "Switching", "moving": "Moving targets", "reflex": "Reflex",
          "precision": "Precision", "duels": "Duels", "onetap": "One taps", "tracking": "Tracking",
          "trackswitch": "Switch tracking"}
LEVELS = {1: "Easy", 2: "Medium", 3: "Hard"}
_OLD = {"grid": ("switching", 1), "headline": ("flicks", 1), "micro": ("precision", 2), "peek": ("duels", 1),
        "flick_close": ("flicks", 2), "flick_far": ("precision", 2), "holdangle": ("duels", 2), "track": ("tracking", 1),
        "track_close": ("tracking", 2), "track_far": ("tracking", 2), "track_react": ("tracking", 3)}
for _k, _v in SCENARIOS.items():
    if _k in _OLD:
        _v["group"], _v["level"] = _OLD[_k]
    _v.setdefault("group", "tracking")
    _v.setdefault("level", 2)

WARMUP = [("grid", 30), ("headline", 30), ("micro", 30)]       # short and the same every day


HIDDEN = {"map_angles"}          # 4.94: map prep is on the real map now; old runs still count, it's no longer offered


def scenario_list() -> list[dict]:
    return [dict(v, id=k) for k, v in SCENARIOS.items() if k not in HIDDEN]


def plan(kind: str, need: list[dict], runs: list[dict]) -> dict:
    """Today's warm-up (always the same three, short) or training: the scenarios that fit what the matches show
    (stats/aim.py needs()), the one that's furthest below its best first, two rounds each.
    -> {kind, name, minutes, items: [{id, name, seconds, why}]}"""
    if kind == "warmup":
        items = warmup_items(runs)
    else:
        weight: dict[str, float] = {}
        why: dict[str, str] = {}
        for x in need:
            for s, d in SCENARIOS.items():
                if s in HIDDEN:
                    continue
                hit = len(set(d["focus"]) & set(x["focus"]))
                if hit:
                    weight[s] = weight.get(s, 0) + hit * x["weight"]
                    why.setdefault(s, x["why"])
        picked = sorted(weight, key=lambda s: -weight[s])[:3] or ["grid", "headline", "track"]
        for s in ("grid", "track", "headline"):                      # always three different ones
            if len(picked) >= 3:
                break
            if s not in picked:
                picked.append(s)
        gap = {x["name"]: (x["best"] - x["last"]) / x["best"] if x["best"] else 0 for x in kv.summary(runs)}
        picked.sort(key=lambda s: -gap.get(s, 0))
        items = [{"id": s, "name": SCENARIOS[s]["name"], "seconds": SCENARIOS[s]["seconds"],
                  "why": why.get(s, "a bit of everything")} for s in picked for _ in range(2)]
    out = {"kind": kind, "name": PLANS[kind], "minutes": math.ceil(sum(i["seconds"] + 5 for i in items) / 60),
           "items": items}
    if kind == "warmup" and (weak := weakest_skill(runs)):
        out["weak"] = SKILLS[weak]["name"]
    return out


def _num(v, lo: float, hi: float, digits: int = 2) -> float | None:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or not lo <= v <= hi:
        return None
    return round(float(v), digits)


def clean_run(d: dict, extra: dict | None = None) -> dict | None:
    """One finished run as the page sends it -> what's stored, or None if it doesn't add up. extra: the player's
    sandbox scenarios (id -> {kind, ...}), which count like the built-in ones."""
    known = dict(SCENARIOS, **(extra or {}))
    if not isinstance(d, dict) or d.get("scenario") not in known:
        return None
    sc = known[d["scenario"]]
    seconds = _num(d.get("seconds"), 10, 600, 1)
    score = _num(d.get("score"), 0, 100000, 0)
    if seconds is None or score is None:
        return None
    out = {"s": d["scenario"], "score": score, "sec": seconds, "t": time.time(), "d": date.today().isoformat()}
    sens = _num(d.get("sens"), 0.01, 20, 4)             # 4.69.1: the sens it was played at (perfect sens, if asked)
    if sens is not None:
        out["sens"] = sens
    if sc["kind"] == "click":
        hits = _num(d.get("hits"), 0, 2000, 0)
        shots = _num(d.get("shots"), 0, 5000, 0)
        if hits is None or shots is None or hits > shots:
            return None
        out.update(hits=int(hits), shots=int(shots), acc=round(hits / shots, 3) if shots else 0.0)
        ms = _num(d.get("ms"), 0, 5000, 0)
        if ms is not None and hits:
            out["ms"] = int(ms)
        where = d.get("where")                           # map angles: the map and the spot ("Ascent · Hold A Site")
        if d["scenario"] == "map_angles" and isinstance(where, str) and where.strip():
            out["w"] = " ".join(where.split())[:80]
        for k in ("body", "escaped"):                    # hold the angle: body shots, enemies that got away
            v = _num(d.get(k), 0, 5000, 0)
            if v is not None and k in d:
                out[k] = int(v)
    else:
        on = _num(d.get("on_target"), 0, 1, 3)
        if on is None:
            return None
        out["on"] = on
    k = d.get("k")                                   # a skill session made it harder or easier: [size, speed]
    if isinstance(k, list) and len(k) == 2 and all(_num(v, 0.5, 1.6, 3) is not None for v in k) and (
            k != [1, 1] or d.get("smart") is True):        # 5.136.0: a smart session's round, also at normal size
        out["k"] = [_num(k[0], 0.5, 1.6, 3), _num(k[1], 0.5, 1.6, 3)]
    x = clean_detail(d.get("detail"))                   # what Aim insights needs (see trainer.js ixNew)
    if x:
        out["x"] = x
    return out


def add_run(data: dict, run: dict) -> dict:
    """Into the player's trainer data -> {best_before, is_best}."""
    runs = data.setdefault("runs", [])
    before = [r["score"] for r in runs if r["s"] == run["s"]]
    runs.append(run)
    del runs[:-MAX_RUNS]
    return {"best_before": max(before) if before else None, "is_best": not before or run["score"] > max(before)}


def summary(runs: list[dict], extra: dict | None = None) -> list[dict]:
    """Per scenario (in the scenarios' order, then the sandbox ones in extra): runs, best, last, recent scores, trend,
    steady at best."""
    runs = [r for r in runs if not r.get("k")]       # skill-session rounds made harder or easier don't set bests
    by = {x["name"]: x for x in kv.summary(runs)}
    out = []
    for sid, sc in dict(SCENARIOS, **(extra or {})).items():
        if sid in HIDDEN:                            # 4.94: not in the library any more
            continue
        x = by.get(sid)
        acc = [r["acc"] for r in runs if r["s"] == sid and "acc" in r][-10:]
        out.append({"id": sid, "name": sc["name"], "focus": sc.get("focus", []), "group": sc.get("group", "sandbox"),
                    "runs": x["runs"] if x else 0,
                    "best": x["best"] if x else None, "last": x["last"] if x else None,
                    "spark": x["spark"] if x else [], "trend": x["trend"] if x else None,
                    "steady": bool(x and x["mastered"]), "last_day": x["last_day"] if x else None,
                    "acc": sum(acc) / len(acc) if acc else None})
    return out


SETUP_KEYS = {"sens": (0.01, 20, 3), "dpi": (50, 64000, 0), "measured_dpi": (20, 100000, 0),
              "polling_hz": (10, 16000, 0), "refresh_hz": (20, 1000, 0), "scale": (0.25, 4, 3)}


def clean_setup(d: dict) -> dict:
    """The settings the pages save (Valorant sensitivity and mouse DPI) and what the check measured."""
    out: dict = {}
    if not isinstance(d, dict):
        return out
    for k, (lo, hi, digits) in SETUP_KEYS.items():
        if k in d:
            v = _num(d[k], lo, hi, digits)
            if v is not None:
                out[k] = int(v) if digits == 0 else v
    if "raw" in d and isinstance(d["raw"], bool):
        out["raw"] = d["raw"]
    if d.get("grip") in GRIPS:
        out["grip"] = d["grip"]
    if d.get("hand") in ("right", "left"):
        out["hand"] = d["hand"]
    if d.get("goal") in ("easy", "normal", "hard"):      # 5.136.0: how hard the training should be (smartsession.GOALS)
        out["goal"] = d["goal"]
    x = clean_crosshair(d.get("crosshair"))
    if x:
        out["crosshair"] = x
    tg = clean_targets(d.get("targets"))
    if tg is not None:
        out["targets"] = tg
    return out


# 4.87: the colours of what you shoot at (trainer spheres, the bodies of agent targets and enemies in the 3D map
# drills, the don't-shoot targets); an empty value is the default. Presets: VALORANT's enemy highlight colours first.
TARGET_KEYS = ("color", "enemy", "bad")
TARGET_DEFAULTS = {"color": "#f2544d", "enemy": "#c74242", "bad": "#4d9ef2"}
TARGET_PRESETS = [("Red", "#f2544d"), ("Yellow", "#f2e63c"), ("Purple", "#b44dff"), ("Cyan", "#3cdcf0"),
                  ("Green", "#4ddf6a"), ("Orange", "#ff9a3c"), ("Pink", "#ff5fc8"), ("White", "#f0f2f5")]


def clean_targets(d) -> dict | None:
    """{color, enemy, bad}: "#rrggbb" each (only the ones set); None if it isn't a dict at all."""
    if not isinstance(d, dict):
        return None
    out = {}
    for k in TARGET_KEYS:
        v = d.get(k)
        if isinstance(v, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", v):
            out[k] = v.lower()
    return out


# the trainer's crosshair (like Valorant's primary crosshair; see trainer.js): number keys with their range, switches
CROSSHAIR_NUM = {"ot": (1, 6), "oo": (0, 1), "dt": (1, 6), "da": (0, 1), "it": (0, 10), "il": (0, 20), "iv": (0, 20),
                 "io": (0, 20), "ia": (0, 1), "ot2": (0, 10), "ol": (0, 20), "ov": (0, 20), "oo2": (0, 40), "oa": (0, 1)}
CROSSHAIR_BOOL = ("outline", "dot", "inner", "ig", "outer", "og")


GRIPS = {"palm": "Palm", "claw": "Claw", "fingertip": "Fingertip", "unsure": "Not sure"}


def clean_detail(x) -> dict | None:
    """The per-run sums for Aim insights (trainer.js ixNew): only the expected shape, only sane numbers."""
    if not isinstance(x, dict):
        return None

    def nums(v, n, hi):
        if not isinstance(v, list) or len(v) != n:
            return None
        out = [_num(a, -hi, hi, 3) for a in v]
        return None if any(a is None for a in out) else out
    try:
        f, tk, p = x.get("f") or {}, x.get("t") or {}, x.get("p") or {}
        d = [nums(a, 5, 10 ** 6) for a in f.get("d", [])]
        s = [nums(a, 2, 10 ** 6) for a in f.get("s", [])]
        m = f.get("m") or {}
        if len(d) != 8 or len(s) != 3 or any(a is None for a in d + s):
            return None
        grid = {}
        for k, v in (m.get("g") or {}).items():
            parts = str(k).split(",")
            if len(parts) == 2 and all(q.lstrip("-").isdigit() and abs(int(q)) <= 6 for q in parts):
                n = _num(v, 0, 10000, 0)
                if n:
                    grid[f"{int(parts[0])},{int(parts[1])}"] = int(n)
        miss = {k: int(_num(m.get(k), 0, 10000, 0) or 0) for k in ("n", "l", "r", "h", "lo")}
        track = {k: nums(tk.get(k, [0, 0]), 2, 10 ** 6) for k in ("L", "R", "lead", "re")}
        peek = {k: nums(p.get(k, [0, 0, 0]), 3, 10 ** 6) for k in ("L", "R", "place")}
        if any(v is None for v in list(track.values()) + list(peek.values())):
            return None
        peek["body"] = int(_num(p.get("body"), 0, 10000, 0) or 0)
        return {"f": {"d": d, "s": s, "m": dict(miss, g=grid)}, "t": track, "p": peek}
    except (AttributeError, TypeError):
        return None


def clean_crosshair(x) -> dict | None:
    if not isinstance(x, dict) or not isinstance(x.get("color"), str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", x["color"]):
        return None
    out: dict = {"color": x["color"].lower()}
    for k, (lo, hi) in CROSSHAIR_NUM.items():
        v = _num(x.get(k), lo, hi, 3)
        if v is None:
            return None
        out[k] = v
    for k in CROSSHAIR_BOOL:
        out[k] = x.get(k) is True
    return out


def numbers(setup: dict) -> dict:
    """eDPI and how many cm one full turn takes in Valorant, with the DPI you set and the DPI measured."""
    sens, dpi, real = setup.get("sens"), setup.get("dpi"), setup.get("measured_dpi")
    out: dict = {}
    if sens and dpi:
        out["edpi"] = round(sens * dpi)
        out["cm360"] = round(360 / (VALORANT_YAW * sens) / dpi * 2.54, 1)
    if sens and real:
        out["cm360_real"] = round(360 / (VALORANT_YAW * sens) / real * 2.54, 1)
    if dpi and real:
        out["dpi_off"] = round((real - dpi) / dpi, 3)
    return out


# ---------------------------------------------------------------------- sens finder
# The page plays a 20-second mixed test (flicks, micro corrections, tracking) at several sensitivities, blind and in
# random order: round 1 from 70% to 130% of the current sens, round 2 close around round 1's best. Each test sends
# its click score (points × accuracy), time on the moving target, and how the flicks went (overshoot: past the
# target; undershoot: stopped short and needed another correction). Sessions are kept; the recommendation uses all
# of the last 90 days, each session scaled to its own best so a good or bad day doesn't count more.
# Two modes: quick (1 warm-up, 5 + 5 rounds of 20 s, about 5 minutes) and thorough (2 warm-ups, your sens counted at
# the start and the end, 7 wide + 6 close played twice, 25 s each, about 11 minutes). The thorough one measures how
# much you tired between its first and last round at your own sens and corrects the rounds in between for it, and it
# counts twice in the recommendation.
MODE_WEIGHT = {"quick": 1, "thorough": 2, "standard": 2, "full": 3, "parts": 2}     # thorough: 4.6's 11-minute mode
MODES = {"quick": "5 min", "standard": "15 min", "full": "30 min", "thorough": "11 min", "parts": "some parts again"}
PARTS = {"fc": "Close flicks", "ff": "Far flicks", "tc": "Close tracking", "tf": "Far tracking", "tr": "Reactive tracking",
         # 4.95: a fresh mix every session from more parts (tracking parts start with t: their values are 0..1)
         "fw": "Wide flicks", "fv": "Up and down", "fm": "Mid flicks", "sp": "Spider", "sw": "Head switches", "rf": "Reflex",
         "bs": "Moving targets", "mi": "Micro corrections", "ts": "Smooth tracking", "tt": "Small target tracking",
         "tj": "Jumping target", "to": "Orbit"}
SENS_KEEP_DAYS = 90
MAX_SESSIONS = 60


def clean_sens_session(d: dict) -> dict | None:
    if not isinstance(d, dict):
        return None
    base = _num(d.get("base"), 0.01, 20, 4)
    tests = d.get("tests")
    mode = d.get("mode") if d.get("mode") in MODE_WEIGHT else "quick"
    if base is None or not isinstance(tests, list) or not 4 <= len(tests) <= 40:
        return None
    out = []
    for x in tests:
        if not isinstance(x, dict):
            return None
        s = _num(x.get("sens"), 0.01, 20, 4)
        click = _num(x.get("click"), 0, 100000, 1)
        track = _num(x.get("track"), 0, 1, 3)
        if s is None or click is None or track is None:
            return None
        t = {"sens": s, "click": click, "track": track}
        parts = x.get("parts")
        if isinstance(parts, dict):                      # per part of the round (15 and 30 minutes)
            pt = {}
            for k, v in parts.items():
                if k in PARTS:
                    n = _num(v, 0, 1, 3) if k.startswith("t") else _num(v, 0, 100000, 1)
                    if n is not None:
                        pt[k] = n
            if pt:
                t["parts"] = pt
        order = x.get("i")
        if isinstance(order, int) and not isinstance(order, bool) and 0 <= order < 100:
            t["i"] = order
        for k, hi in (("over", 5), ("under", 5), ("acc", 1), ("ms", 5000)):
            v = _num(x.get(k), 0, hi, 3)
            if v is not None:
                t[k] = v
        out.append(t)
    return {"base": base, "mode": mode, "tests": out, "t": time.time(), "d": date.today().isoformat()}


def _tiring(session: dict) -> float:
    """How much worse you got per round, from the rounds at your own sens (start, end, and the middle in the
    30-minute mode): a straight line through them, as a share per round (0.01 = 1% worse each round). 0 when
    there's nothing to compare or it got better."""
    ts = [t for t in session["tests"] if "i" in t]
    own = sorted((t for t in ts if abs(t["sens"] - session["base"]) < 1e-3), key=lambda t: t["i"])
    if session.get("mode") == "quick" or len(own) < 2 or own[-1]["i"] == own[0]["i"]:
        return 0.0
    cmax = max(t["click"] for t in own) or 1e-9
    tmax = max(t["track"] for t in own) or 1e-9
    q = [(t["i"], (t["click"] / cmax + t["track"] / tmax) / 2) for t in own]
    mx = sum(i for i, _ in q) / len(q)
    my = sum(v for _, v in q) / len(q)
    slope = sum((i - mx) * (v - my) for i, v in q) / sum((i - mx) ** 2 for i, _ in q)
    per = -slope / my if my else 0.0
    return min(max(per, 0.0), 0.02)                      # at most 2% a round: more is a bad round, not tiring


def _points(session: dict) -> list[tuple[float, float, dict]]:
    """(sens, 0..1 how well it went, the test) for one session: click score and tracking each scaled to the
    session's best, then averaged."""
    ts = session["tests"]
    per = _tiring(session)
    fix = [1 + per * t.get("i", 0) for t in ts]           # a later round gets back what tiring took
    cmax = max((t["click"] * k for t, k in zip(ts, fix)), default=0) or 1
    tmax = max((t["track"] * k for t, k in zip(ts, fix)), default=0) or 1
    return [(t["sens"], (t["click"] * k / cmax + t["track"] * k / tmax) / 2, t) for t, k in zip(ts, fix)]


def _chart_points(session: dict) -> list[tuple[float, float, dict]]:
    """5.133.1: the chart's dots for one session: with parts, each round as the average of its parts (each scaled to
    that part's best in the session, as the curve is), so dots and curve show the same; without parts, _points."""
    keys = sorted({k for t in session["tests"] for k in t.get("parts", {})})
    if not keys:
        return _points(session)
    per = _tiring(session)
    fix = [1 + per * t.get("i", 0) for t in session["tests"]]
    top = {k: max((t.get("parts", {}).get(k, 0) * f for t, f in zip(session["tests"], fix)), default=0) or 1 for k in keys}
    out = []
    for t, f in zip(session["tests"], fix):
        vals = [t["parts"][k] * f / top[k] for k in keys if k in t.get("parts", {})]
        out.append((t["sens"], sum(vals) / len(vals) if vals else 0.0, t))
    return out


def _fit(points: list[tuple]) -> tuple[float, float, float] | None:
    """Least squares y = a·x² + b·x + c over x = ln(sens); points (x, y) or (x, y, weight). None if it can't be
    solved."""
    pts = [(p[0], p[1], p[2] if len(p) > 2 else 1.0) for p in points]
    if len({round(x, 4) for x, _, _ in pts}) < 3:
        return None
    s = [sum(w * x ** k for x, _, w in pts) for k in range(5)]
    t = [sum(w * y * x ** k for x, y, w in pts) for k in range(3)]
    m = [[s[4], s[3], s[2], t[2]], [s[3], s[2], s[1], t[1]], [s[2], s[1], s[0], t[0]]]
    for i in range(3):                                   # Gauss elimination with pivoting
        p = max(range(i, 3), key=lambda r: abs(m[r][i]))
        if abs(m[p][i]) < 1e-12:
            return None
        m[i], m[p] = m[p], m[i]
        for r in range(3):
            if r != i:
                f = m[r][i] / m[i][i]
                m[r] = [a - f * b for a, b in zip(m[r], m[i])]
    return m[0][3] / m[0][0], m[1][3] / m[1][1], m[2][3] / m[2][2]


NORMAL_WEIGHT = 0.5         # 4.69.1: a sens point from normal scenarios counts half a quick sens-test round
NORMAL_SKIP = {"map_angles"}


def normal_points(runs: list[dict], now: float | None = None) -> tuple[list[tuple[float, float, dict]], list[float], int]:
    """4.69.1: points for the sens curve from normal scenario runs: per scenario played at 2 or more sens values (in
    the last 90 days, not made harder or easier by a skill session), each run's score scaled to that scenario's best,
    averaged per sens. -> (points (sens, 0..1, {"normal": n runs}), weights, runs used)"""
    now = now or time.time()
    by: dict[str, list[dict]] = {}
    for r in runs or []:
        if ("sens" in r and not r.get("k") and r.get("s") not in NORMAL_SKIP and r.get("score", 0) > 0
                and now - r.get("t", 0) <= SENS_KEEP_DAYS * 86400):
            by.setdefault(r["s"], []).append(r)
    pts, wts, used = [], [], 0
    for rs in by.values():
        groups: dict[float, list[float]] = {}
        for r in rs:
            groups.setdefault(round(r["sens"], 3), []).append(r["score"])
        if len(groups) < 2:
            continue                                     # one sens only: says nothing about which is better
        best = max(r["score"] for r in rs)
        for sv, scores in sorted(groups.items()):
            pts.append((sv, sum(scores) / len(scores) / best, {"normal": len(scores)}))
            wts.append(NORMAL_WEIGHT * min(1.0, len(scores) / 3))
            used += len(scores)
    return pts, wts, used


def recommend(sessions: list[dict], now: float | None = None, runs: list[dict] | None = None) -> dict | None:
    """What the sessions of the last 90 days say: {sens, low, high, edge, sessions, sure, curve, points, over_trend,
    per_session}. "edge": the best was at the end of what was tested ("higher"/"lower"). runs (4.69.1, when the
    player turned it on): normal scenario runs count too (normal_points)."""
    now = now or time.time()
    recent = [s for s in sessions if now - s.get("t", 0) <= SENS_KEEP_DAYS * 86400]
    npts, nwts, nused = normal_points(runs, now) if runs is not None else ([], [], 0)
    if not recent and len({p[0] for p in npts}) < 3:
        return None
    pts = [p for s in recent for p in _chart_points(s)] + npts
    meta = [(s.get("d", ""), s.get("mode", "quick")) for s in recent for _ in s["tests"]] + [("", "normal")] * len(npts)
    wts = [_weight(s) for s in recent for _ in s["tests"]] + nwts
    xs = [math.log(s) for s, _, _ in pts]
    lo, hi = min(xs), max(xs)
    best = _best(recent, npts, nwts)
    if best:                                             # 5.133.1: from the parts (see _best)
        x, low, high, curve = best
    else:                                                # sessions without parts (old 5-minute tests): one curve
        x, low, high, curve = _best_total(pts, wts, lo, hi)
    sens = math.exp(x)
    edge = "higher" if x >= hi - 1e-6 and sens > 0 else "lower" if x <= lo + 1e-6 else ""
    per = []
    for s in recent:
        one = _best([s], [], []) or _best_total(_points(s), [1.0] * len(s["tests"]),
                                                min(math.log(t["sens"]) for t in s["tests"]),
                                                max(math.log(t["sens"]) for t in s["tests"]))
        per.append(math.exp(one[0]))
    spread = (max(per) - min(per)) / sens if len(per) > 1 else None
    weight = sum(MODE_WEIGHT.get(s.get("mode"), 1) for s in recent)        # a thorough test counts as two quick ones
    sure = ("low" if weight <= 1 else
            "high" if weight >= 3 and len({s.get("d") for s in recent}) >= 2 and spread is not None and spread < 0.15
            else "medium")
    over = [(math.log(s), t["over"]) for s, _, t in pts if "over" in t]
    trend = None
    if len(over) >= 4:                                   # does overshooting grow with the sens?
        mx = sum(a for a, _ in over) / len(over)
        my = sum(b for _, b in over) / len(over)
        cov = sum((a - mx) * (b - my) for a, b in over)
        trend = "up" if cov > 0 else "down"
    return {"sens": round(sens, 3), "low": round(low, 3), "high": round(high, 3), "edge": edge,
            "sessions": len(recent), "long": sum(1 for s in recent if MODE_WEIGHT.get(s.get("mode"), 1) > 1),
            "tiring": round(_tiring(recent[-1]), 4) if recent else 0.0, "sure": sure, "curve": curve, "over_trend": trend,
            "normal": {"runs": nused, "points": len(npts)} if runs is not None else None,
            "parts": _part_best(recent), "part_info": _part_info(recent),
            "unclear": sum(1 for s in recent if _unclear(s)),
            "per_session": [round(p, 3) for p in per],
            "points": [{"sens": s, "y": round(y, 3), "over": t.get("over"), "under": t.get("under"), "d": d, "mode": mode}
                       for (s, y, t), (d, mode) in zip(pts, meta)]}


def _part_points(sessions: list[dict]) -> dict[str, list[tuple[float, float, float]]]:
    """Per part of the test: (ln sens, 0..1 scaled to that part's best in its session, weight of the session's mode)."""
    out: dict[str, list] = {}
    for k in PARTS:
        pts = []
        for s in sessions:
            per = _tiring(s)                             # later rounds get back what tiring took, as in _points
            vals = [(t["sens"], t["parts"][k] * (1 + per * t.get("i", 0))) for t in s["tests"] if k in t.get("parts", {})]
            top = max((v for _, v in vals), default=0)
            if top > 0:
                w = _weight(s)
                pts += [(math.log(a), v / top, w) for a, v in vals]
        if len({round(x, 4) for x, _, _ in pts}) >= 3:
            out[k] = pts
    return out


def _curve(pts: list[tuple[float, float, float]]) -> dict | None:
    """A curve through one part's points: the parabola (when it has a top) or, when not, a straight line (the
    part gets better towards one end of what was tested). Evaluated only inside the sens this part was tested at."""
    lo, hi = min(x for x, _, _ in pts), max(x for x, _, _ in pts)
    fit = _fit(pts)
    if fit is None:
        return None
    if fit[0] >= 0:                                      # no top: a line, so it pulls towards its better end only
        sw = sum(w for _, _, w in pts)
        mx = sum(w * x for x, _, w in pts) / sw
        my = sum(w * y for _, y, w in pts) / sw
        vx = sum(w * (x - mx) ** 2 for x, _, w in pts) or 1e-9
        b = sum(w * (x - mx) * (y - my) for x, y, w in pts) / vx
        fit = (0.0, b, my - b * mx)
    return {"fit": fit, "lo": lo, "hi": hi}


def _at(c: dict, x: float) -> float:
    x = min(max(x, c["lo"]), c["hi"])                    # outside what this part was tested at: flat
    a, b, k = c["fit"]
    return a * x * x + b * x + k


def _top(c: dict) -> float:
    a, b, _ = c["fit"]
    if a < 0:
        return min(max(-b / (2 * a), c["lo"]), c["hi"])
    return c["hi"] if b > 0 else c["lo"]


GRID = 100


def _best(sessions: list[dict], npts: list, nwts: list) -> tuple[float, float, float, list] | None:
    """5.133.1: the recommendation from the parts of the test. Before, one curve went through the whole round's
    score (all points × the whole round's accuracy, plus time on target): it could contradict every part (a test
    said 0.198 while each part said 0.22 to 0.46), and with no top it fell back to the single best round.
    Now: each part's curve (as shown per part), the sessions without parts (5-minute tests) as one more curve and
    the normal scenarios (when turned on) as one more; the recommendation is the top of their average. With every
    part's curve having a top, it lies between the lowest and the highest part. -> (ln sens, low, high, chart curve)
    or None without parts."""
    curves = [c for c in (_curve(p) for p in _part_points(sessions).values()) if c]
    if not curves:
        return None
    rest = [s for s in sessions if not any(t.get("parts") for t in s["tests"])]
    extra = [(math.log(sv), y, _weight(s)) for s in rest for sv, y, _ in _points(s)]
    extra += [(math.log(sv), y, w) for (sv, y, _), w in zip(npts, nwts)]
    if len({round(x, 4) for x, _, _ in extra}) >= 3:
        c = _curve(extra)
        if c:
            curves.append(c)
    lo, hi = min(c["lo"] for c in curves), max(c["hi"] for c in curves)

    def vals_at(xs: list[float]) -> list[float]:          # the average of the curves at each x (one pass per curve)
        tot = [0.0] * len(xs)
        for c in curves:
            a2, b2, k2, clo, chi = c["fit"][0], c["fit"][1], c["fit"][2], c["lo"], c["hi"]
            for n, x in enumerate(xs):
                z = clo if x < clo else chi if x > chi else x
                tot[n] += a2 * z * z + b2 * z + k2
        return [t / len(curves) for t in tot]
    grid = [lo + (hi - lo) * i / GRID for i in range(GRID + 1)] if hi > lo else [lo]
    vals = vals_at(grid)
    i = max(range(len(grid)), key=lambda j: vals[j])
    if hi > lo:                                          # finer around the top: between its neighbours on the grid
        a0, a1 = grid[max(i - 1, 0)], grid[min(i + 1, GRID)]
        fine = [a0 + (a1 - a0) * n / 40 for n in range(41)]
        fv = vals_at(fine)
        m = max(range(len(fine)), key=lambda j: fv[j])
        x, top = fine[m], fv[m]
    else:
        x, top = grid[i], vals[i]
    j = i                                                # within 3% of the top around it: "anything in here is fine"
    while j > 0 and vals[j - 1] >= top - 0.03 * abs(top):
        j -= 1
    k = i
    while k < len(grid) - 1 and vals[k + 1] >= top - 0.03 * abs(top):
        k += 1
    low, high = math.exp(grid[j]), math.exp(grid[k])
    chart = [(round(math.exp(grid[n]), 4), round(vals[n], 4)) for n in range(0, len(grid), GRID // 24)]
    return x, low, high, chart


def _best_total(pts: list, wts: list, lo: float, hi: float) -> tuple[float, float, float, list]:
    """Sessions without parts (5-minute tests before 4.95): one curve through the whole round's score, as before."""
    fit = _fit([(math.log(s), y, w) for (s, y, _), w in zip(pts, wts)])
    if fit and fit[0] < 0:
        x = min(max(-fit[1] / (2 * fit[0]), lo), hi)
        top = fit[0] * x * x + fit[1] * x + fit[2]
        span = math.sqrt(0.03 * abs(top) / -fit[0]) if top else 0.05
        low, high = math.exp(max(lo, x - span)), math.exp(min(hi, x + span))
    else:
        x = math.log(max(pts, key=lambda p: p[1])[0])
        low = high = math.exp(x)
    curve = []
    if fit:
        for i in range(25):
            cx = lo + (hi - lo) * i / 24
            curve.append((round(math.exp(cx), 4), round(fit[0] * cx * cx + fit[1] * cx + fit[2], 4)))
    return x, low, high, curve


def _part_best(sessions: list[dict]) -> dict:
    """Which sens each part of the test likes on its own (close and far flicks, close, far and reactive tracking),
    from the sessions that have parts: each part scaled to its session's best, a curve through it, its top."""
    out = {}
    for k, pts in _part_points(sessions).items():
        c = _curve(pts)
        out[k] = round(math.exp(_top(c) if c else max(pts, key=lambda p: p[1])[0]), 3)
    return out


# 5.137.0: how sure is it? The rounds are drawn again at random (some twice, some not at all) and worked out again,
# BOOT times: what most of the answers agree on is the range. A noisy test gives very different answers.
BOOT = 40
UNCLEAR = 1.6                 # a part whose range's top is 60% above its bottom: not clear yet
TEST_UNCLEAR = 1.35           # a whole test (stricter: it averages six parts): it couldn't tell the sens values apart
CLEAR = 1.25
_RANGE_CACHE: dict = {}


def _middle(vals: list[float]) -> tuple[float, float]:
    """The middle 80%."""
    v = sorted(vals)
    return v[int(0.1 * (len(v) - 1))], v[math.ceil(0.9 * (len(v) - 1))]


def sens_range(session: dict) -> tuple[float, float] | None:
    """What this one test can say: the sens range most redraws of its rounds agree on. None: too few rounds."""
    tests = session["tests"]
    key = (session.get("t"), session.get("base"), len(tests), tests[0]["sens"], tests[0]["click"], tests[-1]["click"])
    if key in _RANGE_CACHE:
        return _RANGE_CACHE[key]
    rnd = random.Random(1)
    out = []
    for _ in range(BOOT):
        again = [tests[rnd.randrange(len(tests))] for _ in tests]
        if len({t["sens"] for t in again}) < 3:
            continue
        x = dict(session, tests=again, _plain=True)      # _plain: its weight doesn't matter here (and would come back here)
        b = _best([x], [], [])
        if not b:
            ls = [math.log(t["sens"]) for t in again]
            b = _best_total(_points(x), [1.0] * len(again), min(ls), max(ls))
        out.append(math.exp(b[0]))
    val = _middle(out) if len(out) >= BOOT // 2 else None
    if len(_RANGE_CACHE) > 500:
        _RANGE_CACHE.clear()
    _RANGE_CACHE[key] = val
    return val


def _unclear(session: dict) -> bool:
    if session.get("_plain"):
        return False
    r = sens_range(session)
    return bool(r and r[1] / r[0] > TEST_UNCLEAR)


def _weight(session: dict) -> float:
    """How much a test counts: its length, and half when it couldn't tell the sens values apart (5.137.0)."""
    return MODE_WEIGHT.get(session.get("mode"), 1) * (0.5 if _unclear(session) else 1)


def _part_info(sessions: list[dict]) -> dict[str, dict]:
    """Per part: {low, high (the range most redraws agree on), edge ("higher"/"lower": the best was at the end of what
    was tested), sure ("clear"/"rough"/"unclear")}."""
    key = ("parts", *((x.get("t"), x.get("mode"), len(x["tests"]), x["tests"][0]["click"], x["tests"][-1]["click"]) for x in sessions))
    if key in _RANGE_CACHE and None not in [x.get("t") for x in sessions]:       # the same tests: the same answer
        return _RANGE_CACHE[key]
    out = {}
    rnd = random.Random(1)
    by_test: dict[str, list] = {}                        # redraw whole tests first, then their rounds: days differ too
    for one in sessions:
        for k, v in _part_points([one]).items():
            by_test.setdefault(k, []).append(v)
    for k, pts in _part_points(sessions).items():
        groups = by_test.get(k) or [pts]
        c = _curve(pts)
        x = _top(c) if c else max(pts, key=lambda p: p[1])[0]
        tops = []
        for _ in range(BOOT):
            drawn = [groups[rnd.randrange(len(groups))] for _ in groups]
            again = [g[rnd.randrange(len(g))] for g in drawn for _ in g]
            if len({round(q[0], 4) for q in again}) >= 3 and (cc := _curve(again)):
                tops.append(_top(cc))
        lo, hi = _middle(tops) if len(tops) >= BOOT // 2 else (min(q[0] for q in pts), max(q[0] for q in pts))
        lo, hi = min(lo, x), max(hi, x)
        ratio = math.exp(hi - lo)
        a, b = min(q[0] for q in pts), max(q[0] for q in pts)
        out[k] = {"low": round(math.exp(lo), 3), "high": round(math.exp(hi), 3),
                  "edge": "higher" if x >= b - 1e-6 else "lower" if x <= a + 1e-6 else "",
                  "sure": "clear" if ratio <= CLEAR else "rough" if ratio <= UNCLEAR else "unclear"}
    _RANGE_CACHE[key] = out
    return out


def retest(info: dict[str, dict], n: int = 3) -> list[str]:
    """The parts worth testing again: the least clear ones, widest range first (n at most)."""
    bad = [(v["high"] / v["low"], k) for k, v in info.items() if v["sure"] == "unclear"]
    return [k for _, k in sorted(bad, reverse=True)[:n]]


_SINCE_CACHE: dict = {}
SENS_LAST = (0, 10, 5, 3, 1)      # 5.135.0: how many of the latest sens tests count (0: all of the last 90 days)


def pick_last(sessions: list[dict], runs: list[dict] | None, last: int = 0) -> tuple[list[dict], list[dict] | None]:
    """5.135.0: only the latest `last` sens tests (0: all), and only the scenario runs since the oldest of them,
    so older data doesn't come back in through the scenarios."""
    whole = sorted((s for s in sessions if s.get("mode") != "parts"), key=lambda s: s.get("t", 0))
    if not last or len(whole) <= last:
        return sessions, runs
    first = whole[-last].get("t", 0)                     # 5.137.0: testing some parts again isn't a test of its own
    keep = [s for s in sessions if s.get("t", 0) >= first]
    if runs is not None:
        start = keep[0].get("t", 0)
        runs = [r for r in runs if r.get("t", 0) >= start]
    return keep, runs


def _sens_only(sessions: list[dict], now: float, runs: list[dict] | None) -> float | None:
    """recommend()'s number alone (no chart, per-session values or confidence), for since()."""
    recent = [s for s in sessions if now - s.get("t", 0) <= SENS_KEEP_DAYS * 86400]
    npts, nwts, _ = normal_points(runs, now) if runs is not None else ([], [], 0)
    if not recent and len({p[0] for p in npts}) < 3:
        return None
    best = _best(recent, npts, nwts)
    if not best:
        pts = [p for s in recent for p in _chart_points(s)] + npts
        wts = [_weight(s) for s in recent for _ in s["tests"]] + nwts
        xs = [math.log(sv) for sv, _, _ in pts]
        best = _best_total(pts, wts, min(xs), max(xs))
    return round(math.exp(best[0]), 3)


def since(sessions: list[dict], runs: list[dict] | None, key=None, now: float | None = None,
          last: int = 0) -> dict | None:
    """5.134.0: since when the recommendation is what it is. Worked out from what's saved (no history kept): the
    result as it stood right after each sens test and each day with scenario runs (when those count), and the last
    moment it changed. -> {since (time), before (the value until then, None: it was the first), last_test (time of
    the newest sens test)} or None. Goes back from the newest moment and stops at the first change. key (what the data looks like:
    counts and newest times): worked out once per change, per player (a small cache)."""
    if key is not None and key in _SINCE_CACHE:
        return _SINCE_CACHE[key]
    now = now or time.time()
    cut = now - SENS_KEEP_DAYS * 86400
    events = {s.get("t", 0) for s in sessions if s.get("t", 0) >= cut}
    if runs is not None:                                 # one moment per day with runs (the end of that day's runs)
        days: dict[str, float] = {}
        for r in runs:
            t = r.get("t", 0)
            if "sens" in r and t >= cut:
                d = time.strftime("%Y-%m-%d", time.localtime(t))
                days[d] = max(days.get(d, 0), t)
        events |= set(days.values())
    out = None
    if events:
        def value(t: float):
            ss, rs = pick_last([x for x in sessions if x.get("t", 0) <= t],
                               [x for x in runs if x.get("t", 0) <= t] if runs is not None else None, last)
            return _sens_only(ss, t, rs)
        order = sorted(events)
        cur = value(order[-1])
        if cur is not None:
            since_t, before = order[0], None
            for n in range(len(order) - 2, -1, -1):      # back from the newest: stop at the first other value
                v = value(order[n])
                if v != cur:
                    since_t, before = order[n + 1], v
                    break
            tests = [x.get("t", 0) for x in sessions if x.get("t", 0) >= cut]
            out = {"since": since_t, "before": before, "last_test": max(tests) if tests else None}
    if key is not None:
        if len(_SINCE_CACHE) > 200:
            _SINCE_CACHE.clear()
        _SINCE_CACHE[key] = out
    return out


def round2(round1: list[dict]) -> list[float]:
    """Round 2's sensitivities: close around round 1's best (by its parts when it has them, as trainer.js does)."""
    best = max(_chart_points({"tests": round1, "base": 0, "mode": "quick"}), key=lambda p: p[1])[0]
    return [round(best * f, 4) for f in (0.9, 0.95, 1.0, 1.05, 1.1)]


def sens_step(current: float | None, rec: float, low: float | None = None, high: float | None = None) -> dict:
    """How to get there: big changes in steps of about 10% a week, so muscle memory keeps up. 5.134.1: when your
    sens is already inside what works about as well (low..high), nothing to change: {"in_range": True}."""
    if not current:
        return {"steps": [rec]}
    change = rec / current - 1
    if low is not None and high is not None and low <= current <= high:
        return {"change": round(change, 3), "steps": [], "in_range": True}
    if abs(change) <= 0.12:
        return {"change": round(change, 3), "steps": [rec]}
    n = math.ceil(abs(math.log(rec / current)) / math.log(1.1))
    return {"change": round(change, 3), "steps": [round(current * (rec / current) ** (i / n), 3) for i in range(1, n + 1)]}


# ------------------------------------------------------------------ 4.32: train one skill
# Per skill: the scenarios from easy to hard. A session walks up the ladder from where you are, two rounds each,
# and the page makes each round a bit harder or easier from how the last one went (sizes and speeds, "k").
SKILLS = {
    "tracking": {"name": "Tracking", "about": "Stay on a moving target: smooth strafes, then curves, stops and dodges.",
                 "ladder": ["track_smooth", "line_trace", "track", "track_long", "arc_track", "track_close", "circle_track",
                            "track_tiny", "track_react", "blink_track", "track_fast", "track_zigzag", "orbit_fast"]},
    "flicks": {"name": "Snappy flicks", "about": "Fast, clean flicks: big targets first, then wide, vertical, behind you and small.",
               "ladder": ["flick_speed", "flick_mid", "spider", "flick_close", "reflex", "flick_wide", "flick_vert",
                          "flick_far", "spider_180", "flick_180", "flick_precise"]},
    "onetap": {"name": "One taps", "about": "One shot, one head: crosshair at head height, stop, click. A miss costs the target.",
               "ladder": ["onetap_heads", "headline", "onetap_close", "onetap_multi", "onetap_peek", "headline_far",
                          "onetap_far", "onetap_timed", "onetap_angle"]},
    "micro": {"name": "Micro-adjusting", "about": "Tiny, calm corrections on small targets far away.",
              "ladder": ["micro", "micro_spider", "tiny_switch", "flick_tiny", "burst_micro", "star_micro", "pinpoint", "spider_far"]},
    "switching": {"name": "Target switching", "about": "Several targets: clear one, go straight to the next.",
                  "ladder": ["grid_speed", "six_shot", "grid", "wide_three", "close_switch", "burst", "double_tap",
                             "tswitch", "wide_five", "tswitch_fast", "tswitch_evasive"]},
    "reaction": {"name": "Reaction", "about": "See it, hit it: targets that pop up and vanish, decoys you mustn't shoot.",
                 "ladder": ["popups", "reflex", "reflex_close", "side_vision", "friend_foe", "reflex_small", "reflex_head",
                            "friend_foe_fast"]},
    "peeks": {"name": "Peeks and angles", "about": "Hold an angle and win the duel: wide swings, jiggles, runners, real map angles.",
              "ladder": ["peek", "angle_wide", "holdangle", "peek_far", "angle_close", "angle_jiggle",
                         "peek_fast", "angle_long", "angle_runners"]},
}
SESSION_MINUTES = (10, 20, 30)
ROUND_S = 40


def skill_of(sid: str) -> list[str]:
    return [k for k, v in SKILLS.items() if sid in v["ladder"]]


def plan_skill(skill: str, minutes: int, runs: list[dict], extra: dict | None = None) -> dict:
    """A session for one skill: a warm-up round on the easiest, then up the ladder from the first scenario you aren't
    steady at yet, two rounds each (40 s, and every round adapts). -> a plan like plan()'s, kind "skill:<id>"."""
    sk = SKILLS[skill]
    ladder = [s for s in sk["ladder"] if s in SCENARIOS]
    names = {k: v["name"] for k, v in SCENARIOS.items()}
    for cid, c in (extra or {}).items():             # your sandbox scenarios for this skill join at their level
        if c.get("skill") == skill:
            at = max((i + 1 for i, s in enumerate(ladder) if SCENARIOS[s]["level"] <= c.get("level", 2)), default=0)
            ladder.insert(at, cid)
            names[cid] = c["name"]
    steady = {x["id"] for x in summary(runs, extra) if x["steady"]}
    played = {r["s"] for r in runs}
    start = next((i for i, s in enumerate(ladder) if s not in steady), len(ladder) - 1)
    start = max(0, min(start, len(ladder) - 2))
    if ladder[start] not in played and start > 0 and ladder[start - 1] not in played:
        start = 0
    items = [{"id": ladder[0], "name": names[ladder[0]], "seconds": 30, "why": "warm-up"}] if start else []
    budget, i = minutes * 60 - (35 if start else 0), start
    while budget >= 2 * (ROUND_S + 5):
        sid = ladder[i % len(ladder)]
        for _ in range(2):
            items.append({"id": sid, "name": names[sid], "seconds": ROUND_S, "why": sk["name"].lower()})
        budget -= 2 * (ROUND_S + 5)
        i += 1
        if i >= len(ladder):                     # past the hardest: from the middle up again
            i = len(ladder) // 2
    return {"kind": f"skill:{skill}", "name": sk["name"], "minutes": math.ceil(sum(x["seconds"] + 5 for x in items) / 60),
            "items": items, "adaptive": True, "skill": skill}


def _run_value(r: dict) -> float | None:
    """How well one run went, 0..1-ish, the same way for every scenario of a kind (for the skill ratings)."""
    if "on" in r:
        v = r["on"]
    elif "acc" in r:
        if r.get("shots", 0) < 3:
            return None
        v = r["acc"]
        hits, gone = r.get("hits", 0), r.get("escaped", 0) + r.get("body", 0)
        if "escaped" in r or "body" in r:
            v *= hits / (hits + gone) if hits + gone else 0
        elif r.get("ms"):
            v *= min(1.0, 450 / r["ms"]) ** 0.5
    else:
        return None
    lvl = SCENARIOS.get(r["s"], {}).get("level", 2) if r["s"] in SCENARIOS else 2
    v *= {1: 0.85, 2: 1.0, 3: 1.15}[lvl]
    if r.get("k"):
        v *= (1 / r["k"][0]) ** 0.5 * r["k"][1] ** 0.5
    return v


def skill_ratings(runs: list[dict], extra: dict | None = None) -> dict[str, dict]:
    """Per skill: a rating 0–100 from your last 12 runs of its scenarios (accuracy, time on target, speed, how hard
    the scenario and the round were), and one value per day for the last 30 days. It compares you with yourself."""
    out = {}
    for k, sk in SKILLS.items():
        mine = {cid for cid, c in (extra or {}).items() if c.get("skill") == k}
        rs = [r for r in runs if r["s"] in sk["ladder"] or r["s"] in mine]
        vals = [(r, v) for r in rs if (v := _run_value(r)) is not None]
        last = [v for _, v in vals[-12:]]
        days: dict[str, list] = {}
        for r, v in vals:
            days.setdefault(r["d"], []).append(v)
        series = [(d, round(min(100, 100 * sum(x) / len(x)))) for d, x in sorted(days.items())][-30:]
        out[k] = {"name": sk["name"], "about": sk["about"], "rating": round(min(100, 100 * sum(last) / len(last))) if last else None,
                  "runs": len(vals), "days": series,
                  "change": series[-1][1] - series[0][1] if len(series) >= 2 else None}
    return out


# ------------------------------------------------------------------ 4.36: the warm-up follows your weakest skill
WARMUP_MIN_RUNS = 3          # a skill counts once it has this many runs


def weakest_skill(runs: list[dict]) -> str | None:
    """The skill with the lowest rating, among those with enough runs to have one."""
    r = skill_ratings(runs)
    rated = [(v["rating"], k) for k, v in r.items() if v["rating"] is not None and v["runs"] >= WARMUP_MIN_RUNS]
    return min(rated)[1] if len(rated) >= 2 else None


def warmup_items(runs: list[dict]) -> list[dict]:
    """Three 30 s rounds: grid flicks to get going, then the two easiest scenarios of your weakest skill. Until two
    skills have a rating: grid flicks, head-line flicks, micro taps (the same every day)."""
    weak = weakest_skill(runs)
    if not weak:
        return [{"id": s, "name": SCENARIOS[s]["name"], "seconds": sec, "why": "warm-up"} for s, sec in WARMUP]
    ladder = [x for x in SKILLS[weak]["ladder"] if x != "grid"][:2]
    why = f"warm-up · your weakest skill: {SKILLS[weak]['name'].lower()}"
    return [{"id": s, "name": SCENARIOS[s]["name"], "seconds": 30, "why": why} for s in ["grid", *ladder]]




# ---------------------------------------------------------------- 5.81: your own routine from several goals
def plan_mix(skills: list[str], minutes: int, runs: list[dict], extra: dict | None = None) -> dict | None:
    """One session for several skills: each skill's own session for its share of the minutes, one after the other
    (warm-up round first), so a 15-minute "flicks + tracking" routine is about 7 minutes of each."""
    skills = [s for s in skills if s in SKILLS][:4]
    if not skills:
        return None
    minutes = max(5, min(45, int(minutes)))
    each = max(4, minutes // len(skills))
    items = []
    for s in skills:
        items += plan_skill(s, each, runs, extra)["items"]
    return {"kind": "mix", "name": "Your routine: " + " + ".join(SKILLS[s]["name"] for s in skills),
            "minutes": math.ceil(sum(i["seconds"] + 5 for i in items) / 60), "items": items, "adaptive": True}



# ---------------------------------------------------------------- 5.87: short on time, before ranked, the micro drill
QUICK = {"quick5": 5, "quick10": 10, "quick15": 15}


def _fit_time(items: list[dict], minutes: float) -> list[dict]:
    """The first items that fit in the minutes (5 s between rounds), at least one."""
    out, total = [], 0
    for it in items:
        if out and total + it["seconds"] + 5 > minutes * 60:
            break
        out.append(it)
        total += it["seconds"] + 5
    return out


def quick_plans(runs: list[dict], extra: dict | None = None) -> dict:
    """{quick5, quick10, quick15, ranked, micro}: a warm-up for the time you have (it ticks off like the warm-up),
    7 minutes before ranked (warm-up, then your weakest skill) and a 5-minute drill on your weakest skill."""
    weak = weakest_skill(runs) or "flicks"
    warm = warmup_items(runs)
    out = {}
    for k, mins in QUICK.items():
        items = list(warm)
        if mins > 5:
            more = plan_mix([weak, "tracking" if weak != "tracking" else "flicks"], mins - 2, runs, extra) or {"items": []}
            items += more["items"]
        items = _fit_time(items, mins)
        out[k] = {"kind": "warmup", "name": f"Warm-up: {mins} min", "minutes": mins, "items": items, "adaptive": True}
    rk = _fit_time(warm + plan_skill(weak, 10, runs, extra)["items"][1:], 7)
    out["ranked"] = {"kind": "warmup", "name": "Before ranked: 7 min", "minutes": 7, "items": rk, "adaptive": True}
    mi = _fit_time(plan_skill(weak, 10, runs, extra)["items"], 5)
    out["micro"] = {"kind": "training", "name": f"5-minute drill: {SKILLS[weak]['name'].lower()}", "minutes": 5,
                    "items": [dict(i, why=f"your weakest skill: {SKILLS[weak]['name'].lower()}") for i in mi], "adaptive": True,
                    "weak": SKILLS[weak]["name"]}
    return out
