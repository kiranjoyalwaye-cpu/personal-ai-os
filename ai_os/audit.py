# SPDX-FileCopyrightText: 2026 Kiran Joy Pynadath and contributors
# SPDX-License-Identifier: MIT
"""Audit logging for the Personal AI OS."""
from __future__ import annotations

from datetime import datetime, timezone
import os
import json
from pathlib import Path
from typing import Any, Dict
from ai_os.storage import synchronized


class AuditLogger:
    """Append-only audit logger that records every system action."""

    @synchronized
    def __init__(self, log_path: Path) -> None:
        self.log_path = log_path
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        if not self.log_path.exists():
            fd = os.open(self.log_path, os.O_CREAT | os.O_APPEND | os.O_WRONLY, 0o600)
            os.close(fd)

    @synchronized
    def log(self, action: str, details: Dict[str, Any]) -> None:
        """Write an audit entry with a UTC timestamp.

        Log format: timestamp | action | details
        """
        timestamp = datetime.now(timezone.utc).replace(tzinfo=None).isoformat() + "Z"
        entry = f"{timestamp} | {action} | {json.dumps(details, ensure_ascii=False)}"
        with self.log_path.open("a", encoding="utf-8") as handle:
            handle.write(entry + "\n")
