"""5.70: move a player's practice to another player of the same account (Trainer › "These runs belong to someone
else?"). Before 5.69 the Windows app could send runs to the account's first player instead of yours; this puts them
back. Lists are merged (nothing counted twice), the source keeps its settings and loses the moved lists."""
from __future__ import annotations

import json

TRAINER_LISTS = ("runs", "sensfind", "smart", "psa")
AIM_LISTS = ("kovaaks", "log")


def _key(x) -> str:
    return json.dumps(x, sort_keys=True, ensure_ascii=False)


def merge_lists(src: dict, dst: dict, keys: tuple[str, ...]) -> int:
    """Move src[k] into dst[k] for each k (sorted by "t"/"at"/"date" when there is one). -> how many moved."""
    moved = 0
    for k in keys:
        a, b = src.get(k) or [], dst.get(k) or []
        if not isinstance(a, list) or not a:
            continue
        seen = {_key(x) for x in b}
        new = [x for x in a if _key(x) not in seen]
        out = list(b) + new
        if all(isinstance(x, dict) for x in out):
            out.sort(key=lambda x: str(x.get("t") or x.get("at") or x.get("date") or ""))
        dst[k] = out
        src[k] = []
        moved += len(new)
    return moved


def counts(trainer: dict, aim: dict) -> dict:
    return {"runs": len(trainer.get("runs") or []), "sens": len(trainer.get("sensfind") or []),
            "kovaaks": len(aim.get("kovaaks") or [])}
