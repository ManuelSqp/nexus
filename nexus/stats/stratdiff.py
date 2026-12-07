"""5.69: what changed between two versions of a strat (the strat's History › Changes): steps added or removed, a
step renamed, its call changed, things added, removed or moved on it (agents, abilities, smokes, arrows…), the jobs
and the notes. Plain data: two board dicts in, lines out."""
from __future__ import annotations

NAMES = {"agent": "agent", "ab": "ability", "smoke": "smoke", "molly": "molly", "wall": "wall", "zone": "zone",
         "arrow": "arrow", "path": "path", "mark": "mark", "text": "text", "line": "line"}
MOVED = 0.02            # board units (0-1): moved further than this


def _label(it: dict) -> str:
    kind = NAMES.get(str(it.get("t") or ""), str(it.get("t") or "thing"))
    who = it.get("a") or it.get("label") or it.get("text") or ""
    side = {"us": "", "them": " (them)"}.get(str(it.get("c") or ""), "")
    return f"{kind} {who}".strip() + side


def _items(step: dict) -> dict[str, dict]:
    out = {}
    for i, it in enumerate(step.get("items") or []):
        if isinstance(it, dict):
            out[str(it.get("id") or f"{_label(it)}#{i}")] = it
    return out


def _num(v) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def diff(old: dict, new: dict) -> list[str]:
    old, new = old or {}, new or {}
    out = []
    os_, ns = old.get("steps") or [], new.get("steps") or []
    for i in range(max(len(os_), len(ns))):
        a = os_[i] if i < len(os_) else None
        b = ns[i] if i < len(ns) else None
        name = (b or a or {}).get("name") or f"Step {i + 1}"
        if a is None:
            out.append(f"+ step {i + 1} “{name}” added ({len(b.get('items') or [])} things)")
            continue
        if b is None:
            out.append(f"− step {i + 1} “{name}” removed")
            continue
        if (a.get("name") or "") != (b.get("name") or ""):
            out.append(f"~ step {i + 1}: renamed “{a.get('name') or ''}” → “{b.get('name') or ''}”")
        if (a.get("call") or "").strip() != (b.get("call") or "").strip():
            out.append(f"~ {name}: call “{(a.get('call') or '').strip()}” → “{(b.get('call') or '').strip()}”")
        ia, ib = _items(a), _items(b)
        for k in ib.keys() - ia.keys():
            out.append(f"+ {name}: {_label(ib[k])}")
        for k in ia.keys() - ib.keys():
            out.append(f"− {name}: {_label(ia[k])}")
        for k in ia.keys() & ib.keys():
            x, y = ia[k], ib[k]
            if abs(_num(x.get("x")) - _num(y.get("x"))) > MOVED or abs(_num(x.get("y")) - _num(y.get("y"))) > MOVED:
                out.append(f"~ {name}: {_label(y)} moved")
    ja, jb = old.get("jobs") or {}, new.get("jobs") or {}
    for ag in sorted(set(ja) | set(jb)):
        if (ja.get(ag) or "") != (jb.get(ag) or ""):
            out.append(f"~ job {ag}: “{ja.get(ag) or ''}” → “{jb.get(ag) or ''}”")
    if (old.get("notes") or "").strip() != (new.get("notes") or "").strip():
        out.append("~ notes changed")
    return out
