"""5.95: writing a file in one step, so a crash, a full disk or two writers at once never leave it half-written.

The new content goes into a temporary file next to it first, and only a finished file replaces the old one
(os.replace swaps them in one step). Readers see the old file or the new one, never a mix; if writing fails,
the old file stays as it was and the temporary file is removed.

    from nexus import atomic
    atomic.write_json(path, data)                 # json.dumps(data) with the same keyword arguments
    atomic.write_text(path, text)

Files that go into the database (docstore.write) are already safe; this is for the files in data/ that don't."""
from __future__ import annotations

import json
import os
import secrets
from pathlib import Path


def write_bytes(path, data: bytes) -> None:
    path = Path(path)
    tmp = path.with_name(f".{path.name}.{secrets.token_hex(4)}.tmp")   # its own name: two writers never share one
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o666)      # 0o666 minus the umask, like a plain write
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        os.replace(tmp, path)
    except BaseException:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise


def write_text(path, text: str, encoding: str = "utf-8") -> None:
    write_bytes(path, text.encode(encoding))


def write_json(path, data, **dumps) -> None:
    """json.dumps(data, **dumps), written in one step."""
    write_text(path, json.dumps(data, **dumps))
