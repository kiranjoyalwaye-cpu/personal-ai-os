# SPDX-FileCopyrightText: 2026 Kiran Joy Pynadath and contributors
# SPDX-License-Identifier: MIT
"""Private runtime storage and atomic JSON writes."""
from __future__ import annotations
import json
import os
import tempfile
from pathlib import Path

def storage_root() -> Path:
    path = Path(os.environ.get("PAIOS_STORAGE", "~/.local/share/paios")).expanduser()
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    return path

def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd,name = tempfile.mkstemp(dir=path.parent,prefix=".tmp-")
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as out:
            json.dump(value,out,ensure_ascii=False,indent=2,allow_nan=False)
            out.flush()
            os.fsync(out.fileno())
        os.replace(name,path)
    finally:
        if os.path.exists(name):
            os.unlink(name)

from functools import wraps
from threading import RLock

STATE_LOCK=RLock()

def synchronized(fn):
    """Serialize state operations within the single kernel process."""
    @wraps(fn)
    def wrapped(*args,**kwargs):
        with STATE_LOCK:
            return fn(*args,**kwargs)
    return wrapped
