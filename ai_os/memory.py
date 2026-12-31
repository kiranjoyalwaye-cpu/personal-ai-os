# SPDX-FileCopyrightText: 2026 Kiran Joy Pynadath and contributors
# SPDX-License-Identifier: MIT
"""Memory engine with persistence, decay, and retrieval."""
from __future__ import annotations

import json
import math
import heapq
import re
import uuid
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from ai_os.audit import AuditLogger
from ai_os.storage import write_json, synchronized
from ai_os.decay import apply_decay


@dataclass
class MemoryEntry:
    """Structured memory entry stored on disk."""

    id: str
    text: str
    timestamp: str
    emotion_score: float
    importance: float
    last_accessed: str
    last_decayed: str | None = None


class MemoryStore:
    """Persistent memory store with decay and retrieval logic."""

    @synchronized
    def __init__(self, storage_path: Path, audit: AuditLogger) -> None:
        self.storage_path = storage_path
        self.audit = audit
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        if not self.storage_path.exists():
            self._write_memories([])

    def _read_memories(self) -> List[MemoryEntry]:
        raw = json.loads(self.storage_path.read_text(encoding="utf-8") or "[]")
        return [MemoryEntry(**entry) for entry in raw]

    def _write_memories(self, memories: List[MemoryEntry]) -> None:
        payload = [asdict(memory) for memory in memories]
        write_json(self.storage_path, payload)

    @synchronized
    def add_memory(self, text: str, emotion_score: float, importance: float, entry_id: str | None = None) -> MemoryEntry:
        if not isinstance(text,str) or not text.strip() or len(text)>10000 or not all(isinstance(v,(int,float)) and math.isfinite(v) and 0<=v<=1 for v in (emotion_score,importance)):
            raise ValueError("Invalid memory data")
        memories = self._read_memories()
        if entry_id:
            existing=next((m for m in memories if m.id==entry_id),None)
            if existing:return existing
        now = datetime.now(timezone.utc).replace(tzinfo=None).isoformat() + "Z"
        entry = MemoryEntry(
            id=entry_id or str(uuid.uuid4()),
            text=text,
            timestamp=now,
            emotion_score=emotion_score,
            importance=importance,
            last_accessed=now,
        )
        memories.append(entry)
        self._write_memories(memories)
        self.audit.log("MEMORY_ADD", {"id": entry.id, "text": text})
        return entry

    @synchronized
    def delete_memory(self, memory_id: str, reason: str = "manual") -> bool:
        memories = self._read_memories()
        remaining = [m for m in memories if m.id != memory_id]
        if len(remaining) == len(memories):
            return False
        self._write_memories(remaining)
        self.audit.log("MEMORY_DELETE", {"id": memory_id, "reason": reason})
        return True

    @synchronized
    def decay_memories(self) -> None:
        memories = self._read_memories()
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        remaining: List[MemoryEntry] = []
        for memory in memories:
            last_accessed = datetime.fromisoformat(max(memory.last_decayed or "", memory.last_accessed).replace("Z", ""))
            age_days = max((now - last_accessed).total_seconds() / 86400, 0.0)
            new_importance = apply_decay(memory.importance, memory.emotion_score, age_days)
            if new_importance < 0.1:
                self.audit.log(
                    "MEMORY_DELETE",
                    {"id": memory.id, "reason": "auto_decay"},
                )
                continue
            memory.importance = new_importance
            memory.last_decayed = now.isoformat() + "Z"
            remaining.append(memory)
        self._write_memories(remaining)
        self.audit.log("MEMORY_DECAY", {"remaining": len(remaining)})

    @synchronized
    def retrieve_relevant(self, limit: int = 5, query: str = "", *, mark_accessed: bool = True) -> List[MemoryEntry]:
        """Rank by lexical overlap, importance, emotion and recency.

        Read-only callers can opt out of access bookkeeping. The CLI retains
        its existing access-time semantics; empty retrievals never write.
        """
        if limit <= 0:
            return []
        memories = self._read_memories()
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        words = set(re.findall(r"\w+", query.casefold()))
        denominator = max(len(words), 1)

        def score(memory: MemoryEntry) -> tuple[bool, float]:
            timestamp = datetime.fromisoformat(memory.timestamp.replace("Z", ""))
            age_days = max((now - timestamp).total_seconds() / 86400, 0.0)
            recency = 1 / (1 + age_days)
            overlap = len(words & set(re.findall(r"\w+", memory.text.casefold()))) / denominator
            return bool(overlap), (memory.importance * 0.4) + (memory.emotion_score * 0.1) + (recency * 0.1) + (overlap * 0.4)

        selected = heapq.nlargest(limit, memories, key=score)
        if selected and mark_accessed:
            now_iso = now.isoformat() + "Z"
            for memory in selected:
                memory.last_accessed = now_iso
            self._write_memories(memories)
        return selected

    @synchronized
    def list_memories(self) -> List[MemoryEntry]:
        return self._read_memories()

    @synchronized
    def rollback(self, snapshot: List[Dict[str, Any]]) -> None:
        memories = [MemoryEntry(**entry) for entry in snapshot]
        self._write_memories(memories)
        self.audit.log("ROLLBACK", {"scope": "memory"})
