"""5.60: the loss bonus and the buy call, for the match screen. Nexus can't read the game while you play, so someone taps
each round's result (and whether your attackers planted); from that and the team's lowest credits now it says what
everyone has at least next round and whether to buy, force or save.

VALORANT's money (standard rules): 800 at the start of each half; a won round pays 3000; a lost one 1900, 2400 after
two losses in a row, 2900 after three or more; attackers get 300 each for a plant (won or lost); 200 a kill; at most
9000. Overtime (from round 25): everyone gets 5000 each round, no bonus. A full buy (rifle + heavy shields + some
utility) is about 3900; a light buy (Spectre or Bulldog + light shields) about 2400."""
from __future__ import annotations

START = 800
WIN = 3000
LOSS = (1900, 2400, 2900)
PLANT = 300
MAX = 9000
OVERTIME_FROM = 25            # round number
OVERTIME_MONEY = 5000
HALF = 12                     # rounds per half
FULL_BUY = 3900
LIGHT_BUY = 2400


def side_of(n: int, start: str) -> str:
    """The side in round n (1-based) when the team started on `start`; overtime swaps every round."""
    other = "defense" if start == "attack" else "attack"
    if n <= HALF:
        return start
    if n < OVERTIME_FROM:
        return other
    return start if (n - OVERTIME_FROM) % 2 == 0 else other


def loss_bonus(streak: int) -> int:
    """What a loss pays when it's the streak-th loss in a row (1, 2, 3+)."""
    return LOSS[min(max(streak, 1), len(LOSS)) - 1]


def state(rounds: list[dict], start: str = "attack") -> dict:
    """rounds: [{won, plant}] in order. -> {round (the next one, 1-based), us, them, side, streak (losses in a row
    going into it, this half), first (the half's first round: pistol), overtime, if_win, if_lose (guaranteed income
    after the next round, not counting kills)}."""
    us = them = streak = 0
    for i, r in enumerate(rounds, 1):
        if i in (HALF + 1, OVERTIME_FROM):
            streak = 0                         # the bonus starts over with the half
        if r.get("won"):
            us += 1
            streak = 0
        else:
            them += 1
            streak += 1
    n = len(rounds) + 1
    if n in (HALF + 1, OVERTIME_FROM):
        streak = 0
    side = side_of(n, start)
    ot = n >= OVERTIME_FROM
    plant = PLANT if side == "attack" else 0
    return {"round": n, "us": us, "them": them, "side": side, "streak": streak, "first": n in (1, HALF + 1),
            "overtime": ot, "over": us >= 13 and us - them >= 2 or them >= 13 and them - us >= 2,
            "if_win": OVERTIME_MONEY if ot else WIN, "if_lose": OVERTIME_MONEY if ot else loss_bonus(streak + 1),
            "if_lose_plant": OVERTIME_MONEY if ot else loss_bonus(streak + 1) + plant}


def call(st: dict, lowest: int | None) -> dict:
    """The buy call for the next round from the team's lowest credits now (before buying).
    -> {buy: full | force | save | pistol | overtime, text, after_full (what the lowest keeps after a full buy),
    next_if_lose (what he has next round if he buys full and loses)}."""
    if st["overtime"]:
        return {"buy": "overtime", "text": "Overtime: everyone has 5000, full buy every round.", "after_full": None, "next_if_lose": None}
    if st["first"]:
        return {"buy": "pistol", "text": "Pistol round: 800 each.", "after_full": None, "next_if_lose": None}
    if lowest is None:
        return {"buy": "", "text": f"If you lose: at least {st['if_lose']} next round. Type the lowest credits for the call.",
                "after_full": None, "next_if_lose": None}
    lowest = max(0, min(MAX, int(lowest)))
    lose = st["if_lose"]
    if lowest >= FULL_BUY:
        left = lowest - FULL_BUY
        nxt = min(MAX, left + lose)
        txt = "Full buy." + (" You can buy again if you lose it." if nxt >= FULL_BUY else
                             f" If you lose it, the next round is {nxt}: no full buy then.")
        return {"buy": "full", "text": txt, "after_full": left, "next_if_lose": nxt}
    if min(MAX, lowest + lose) >= FULL_BUY:
        return {"buy": "save", "text": f"Save: buy nothing (or a Sheriff); next round everyone has at least {min(MAX, lowest + lose)}, a full buy.",
                "after_full": None, "next_if_lose": min(MAX, lowest + lose)}
    if st["streak"] >= 2 or lowest >= LIGHT_BUY:
        return {"buy": "force", "text": "Force: buy what you can (light shields and an SMG or Bulldog). Saving wouldn't give a full buy next round anyway.",
                "after_full": None, "next_if_lose": min(MAX, lose)}
    return {"buy": "save", "text": f"Save: next round at least {min(MAX, lowest + lose)}.", "after_full": None,
            "next_if_lose": min(MAX, lowest + lose)}
