"""What a game mode is called. Riot's match data names some modes by an internal word ("hurm" is Team Deathmatch);
everything that shows a mode goes through mode_name, the data keeps Riot's word."""
from __future__ import annotations

NAMES = {"competitive": "Competitive", "premier": "Premier", "unrated": "Unrated", "swiftplay": "Swiftplay", "spikerush": "Spike Rush",
         "deathmatch": "Deathmatch", "hurm": "Team Deathmatch", "teamdeathmatch": "Team Deathmatch", "ggteam": "Escalation",
         "onefa": "Replication", "snowball": "Snowball Fight", "custom": "Custom", "customgame": "Custom Game"}


def mode_name(q) -> str:
    """"hurm" -> "Team Deathmatch"; an unknown mode as Riot writes it, with a capital letter; "" for nothing."""
    q = str(q or "").strip()
    known = NAMES.get(q.lower().replace(" ", "").replace("_", ""))
    return known or (q.replace("_", " ").title() if q == q.lower() else q)
