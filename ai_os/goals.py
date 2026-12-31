# SPDX-FileCopyrightText: 2026 Kiran Joy Pynadath and contributors
# SPDX-License-Identifier: MIT
"""Goal engine with persistence."""
from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from ai_os.audit import AuditLogger
from ai_os.storage import write_json, synchronized


@dataclass
class Goal:
    """Goal entry that persists across sessions."""

    id: str
    text: str
    created_at: str
    status: str
    progress: int = 0


class GoalStore:
    """Store and manage goals."""

    @synchronized
    def __init__(self, storage_path: Path, audit: AuditLogger) -> None:
        self.storage_path = storage_path
        self.audit = audit
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        if not self.storage_path.exists():
            self._write_goals([])

    def _read_goals(self) -> List[Goal]:
        raw = json.loads(self.storage_path.read_text(encoding="utf-8") or "[]")
        return [Goal(**entry) for entry in raw]

    def _write_goals(self, goals: List[Goal]) -> None:
        write_json(self.storage_path, [asdict(goal) for goal in goals])

    @synchronized
    def add_goal(self, text: str, goal_id: str | None = None) -> Goal:
        if not isinstance(text,str) or not text.strip() or len(text)>10000:
            raise ValueError("Invalid goal text")
        goals=self._read_goals()
        if goal_id:
            existing=next((g for g in goals if g.id==goal_id),None)
            if existing:return existing
        goal = Goal(
            id=goal_id or str(uuid.uuid4()),
            text=text,
            created_at=datetime.now(timezone.utc).replace(tzinfo=None).isoformat() + "Z",
            status="active",
        )
        goals.append(goal)
        self._write_goals(goals)
        self.audit.log("GOAL_UPDATE", {"action": "add", "id": goal.id, "text": text})
        return goal

    @synchronized
    def remove_goal(self, goal_id: str) -> bool:
        goals = self._read_goals()
        remaining = [goal for goal in goals if goal.id != goal_id]
        if len(remaining) == len(goals):
            return False
        self._write_goals(remaining)
        self.audit.log("GOAL_UPDATE", {"action": "remove", "id": goal_id})
        return True

    @synchronized
    def update_goal(self, goal_id: str, status: str, progress: int) -> bool:
        if status not in {"active", "paused", "completed", "cancelled"} or type(progress) is not int or not 0 <= progress <= 100:
            raise ValueError("Invalid goal status or progress")
        if status == "completed":
            progress = 100
        elif progress == 100:
            status = "completed"
        goals = self._read_goals()
        for goal in goals:
            if goal.id == goal_id:
                goal.status, goal.progress = status, progress
                self._write_goals(goals)
                self.audit.log("GOAL_UPDATE", {"action":"update","id":goal_id,"status":status,"progress":progress})
                return True
        return False

    @synchronized
    def list_goals(self) -> List[Goal]:
        return self._read_goals()

    @synchronized
    def rollback(self, snapshot: List[Dict[str, Any]]) -> None:
        goals = [Goal(**entry) for entry in snapshot]
        self._write_goals(goals)
        self.audit.log("ROLLBACK", {"scope": "goals"})
