# SPDX-FileCopyrightText: 2026 Kiran Joy Pynadath and contributors
# SPDX-License-Identifier: MIT
"""Core kernel orchestrating memory, identity, goals, and reasoning."""
from __future__ import annotations

import json
import os
import re
import stat
import uuid
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

from ai_os.audit import AuditLogger
from ai_os.goals import GoalStore
from ai_os.identity import IdentityStore
from ai_os.memory import MemoryStore
from ai_os.reasoner import Reasoner
from ai_os.storage import write_json, synchronized


class AIOperatingSystem:
    """Kernel that coordinates modules and exposes high-level actions."""

    snapshot_interval = 5

    @synchronized
    def __init__(self, storage_root: Path) -> None:
        self.storage_root = storage_root
        self.audit = AuditLogger(storage_root / "audit.log")
        self.memory = MemoryStore(storage_root / "memory.json", self.audit)
        self.identity = IdentityStore(storage_root / "identity.json", self.audit)
        self.goals = GoalStore(storage_root / "goals.json", self.audit)
        self.reasoner = Reasoner()
        self.snapshots_dir = storage_root / "snapshots"
        self.snapshots_dir.mkdir(parents=True, exist_ok=True)
        self.counter_path = self.snapshots_dir / "counter.json"
        if not self.counter_path.exists():
            self._write_counter(0)

    def _read_counter(self) -> int:
        raw = json.loads(self.counter_path.read_text(encoding="utf-8") or "0")
        return int(raw)

    def _write_counter(self, value: int) -> None:
        write_json(self.counter_path, value)

    @synchronized
    def _maybe_snapshot(self) -> None:
        counter = self._read_counter() + 1
        self._write_counter(counter)
        if counter % self.snapshot_interval == 0:
            self.create_snapshot()

    def handle_user_input(self, text: str, use_model: bool = False, share_context: bool = False) -> str:
        self.audit.log("USER_INPUT", {"length": len(text), "model": use_model, "context_shared": share_context})
        if use_model and not share_context:
            identity, goals, memories = None, [], []
        else:
            identity = self.identity.list_identity()
            goals = self.goals.list_goals()
            memories = self.memory.retrieve_relevant(query=text, mark_accessed=not use_model)
        response = self.reasoner.respond(identity, goals, memories, text, use_model, share_context)
        self.audit.log("AI_OUTPUT", {"length": len(response)})
        self._maybe_snapshot()
        return response

    @synchronized
    def remember(self, text: str, emotion_score: float, importance: float) -> str:
        entry = self.memory.add_memory(text, emotion_score, importance)
        return f"Stored memory {entry.id}."

    @synchronized
    def update_identity(self, trait: str, category: str = "personality_hints") -> str:
        identity = self.identity.update_identity(trait, category)
        return f"Identity updated. Traits: {len(identity.personality_hints)}"

    @synchronized
    def add_goal(self, text: str) -> str:
        goal = self.goals.add_goal(text)
        return f"Goal added {goal.id}."

    @synchronized
    def delete_memory(self, memory_id: str) -> str:
        if self.memory.delete_memory(memory_id):
            return f"Memory {memory_id} deleted."
        return "Memory not found."

    @synchronized
    def show_memories(self) -> List[Dict[str, str]]:
        return [asdict(memory) for memory in self.memory.list_memories()]

    @synchronized
    def show_goals(self) -> List[Dict[str, str]]:
        return [asdict(goal) for goal in self.goals.list_goals()]

    @synchronized
    def show_identity(self) -> Dict[str, str]:
        return asdict(self.identity.list_identity())

    @synchronized
    def create_snapshot(self) -> str:
        snapshot_id = f"snapshot_{datetime.now(timezone.utc).replace(tzinfo=None).strftime('%Y%m%d%H%M%S')}_{uuid.uuid4().hex[:8]}"
        payload = {
            "id": snapshot_id,
            "created_at": datetime.now(timezone.utc).replace(tzinfo=None).isoformat() + "Z",
            "memory": self.show_memories(),
            "identity": self.show_identity(),
            "goals": self.show_goals(),
        }
        snapshot_path = self.snapshots_dir / f"{snapshot_id}.json"
        write_json(snapshot_path, payload)
        self.audit.log("SNAPSHOT_CREATE", {"id": snapshot_id})
        return snapshot_id

    @synchronized
    def rollback_snapshot(self, snapshot_id: str) -> str:
        if not re.fullmatch(r"snapshot_[0-9]{14}_[a-f0-9]{8}", snapshot_id):
            return "Snapshot not found."
        # Select an existing entry from the private directory instead of
        # constructing a filesystem path from a caller-supplied identifier.
        try:
            directory = self.snapshots_dir.resolve(strict=True)
            if self.snapshots_dir.is_symlink() or directory != self.storage_root.resolve(strict=True) / "snapshots":
                return "Snapshot not found."
            snapshot_path = next(
                (entry for entry in directory.iterdir() if entry.stem == snapshot_id and entry.suffix == ".json"),
                None,
            )
            if snapshot_path is None or snapshot_path.is_symlink() or not snapshot_path.is_file():
                return "Snapshot not found."
            if snapshot_path.resolve(strict=True).parent != directory:
                return "Snapshot not found."
            # On platforms supporting it, refuse links at open time as well.
            flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
            with os.fdopen(os.open(snapshot_path, flags), "r", encoding="utf-8") as source:
                if not stat.S_ISREG(os.fstat(source.fileno()).st_mode):
                    return "Snapshot not found."
                payload = json.load(source)
        except (OSError, ValueError, RuntimeError):
            return "Snapshot not found."
        if not isinstance(payload, dict) or payload.get("id") != snapshot_id:
            return "Snapshot not found."
        if not (isinstance(payload.get("memory"), list) and isinstance(payload.get("identity"), dict)
                and isinstance(payload.get("goals"), list)):
            return "Snapshot not found."
        self.memory.rollback(payload.get("memory", []))
        self.identity.rollback(payload.get("identity", {}))
        self.goals.rollback(payload.get("goals", []))
        self.audit.log("ROLLBACK", {"snapshot": snapshot_id})
        return f"Rolled back to {snapshot_id}."
