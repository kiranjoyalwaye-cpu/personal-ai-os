# SPDX-FileCopyrightText: 2026 Kiran Joy Pynadath and contributors
# SPDX-License-Identifier: MIT
"""FastAPI routes for the Personal AI OS GUI."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ai_os.os_kernel import AIOperatingSystem
from ai_os.storage import storage_root


class MemoryCreate(BaseModel):
    """Payload for creating a memory entry."""

    text: str = Field(min_length=1, max_length=10000)
    emotion_score: float = Field(ge=0.0, le=1.0)
    importance: float = Field(ge=0.0, le=1.0)


class IdentityUpdate(BaseModel):
    """Payload for updating identity traits."""

    trait: str = Field(min_length=1, max_length=10000)
    category: str = "personality_hints"


class GoalCreate(BaseModel):
    """Payload for creating goals."""

    text: str = Field(min_length=1, max_length=10000)


def build_kernel() -> AIOperatingSystem:
    """Create a kernel instance bound to the shared storage directory."""
    return AIOperatingSystem(storage_root())


router = APIRouter()


@router.get("/memory")
def list_memory() -> List[Dict[str, Any]]:
    """Return all stored memories."""
    kernel = build_kernel()
    return kernel.show_memories()


@router.post("/memory")
def create_memory(payload: MemoryCreate) -> Dict[str, Any]:
    """Create a new memory entry."""
    kernel = build_kernel()
    try:
        message = kernel.remember(payload.text, payload.emotion_score, payload.importance)
    except ValueError as exc:
        raise HTTPException(400,str(exc)) from None
    return {"message": message}


@router.delete("/memory/{memory_id}")
def delete_memory(memory_id: str) -> Dict[str, Any]:
    """Delete a memory entry by id."""
    kernel = build_kernel()
    message = kernel.delete_memory(memory_id)
    if message == "Memory not found.":
        raise HTTPException(status_code=404, detail=message)
    return {"message": message}


@router.get("/identity")
def get_identity() -> Dict[str, Any]:
    """Return current identity data."""
    kernel = build_kernel()
    return kernel.show_identity()


@router.post("/identity")
def update_identity(payload: IdentityUpdate) -> Dict[str, Any]:
    """Add an identity trait."""
    kernel = build_kernel()
    try:
        message = kernel.update_identity(payload.trait, payload.category)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None
    return {"message": message}


@router.get("/goals")
def list_goals() -> List[Dict[str, Any]]:
    """Return all goals."""
    kernel = build_kernel()
    return kernel.show_goals()


@router.post("/goals")
def create_goal(payload: GoalCreate) -> Dict[str, Any]:
    """Create a new goal."""
    kernel = build_kernel()
    try:
        message = kernel.add_goal(payload.text)
    except ValueError as exc:
        raise HTTPException(400,str(exc)) from None
    return {"message": message}


@router.delete("/goals/{goal_id}")
def delete_goal(goal_id: str) -> Dict[str, Any]:
    """Delete a goal by id."""
    kernel = build_kernel()
    if kernel.goals.remove_goal(goal_id):
        return {"message": f"Goal {goal_id} deleted."}
    raise HTTPException(status_code=404, detail="Goal not found.")


@router.get("/audit")
def get_audit() -> Dict[str, Any]:
    """Return audit log lines."""
    kernel = build_kernel()
    log_path = kernel.audit.log_path
    lines = log_path.read_text(encoding="utf-8").splitlines()
    return {"lines": lines}


@router.get("/snapshots")
def list_snapshots() -> Dict[str, Any]:
    """Return available snapshots."""
    kernel = build_kernel()
    snapshots = []
    for path in sorted(kernel.snapshots_dir.glob("*.json"), key=lambda p: (p.stat().st_mtime_ns, p.name)):
        if path.name == "counter.json":
            continue
        snapshots.append(path.stem)
    return {"snapshots": snapshots}


@router.post("/snapshot")
def create_snapshot() -> Dict[str, Any]:
    """Create a snapshot of current state."""
    kernel = build_kernel()
    snapshot_id = kernel.create_snapshot()
    return {"snapshot_id": snapshot_id}


@router.post("/rollback/{snapshot_id}")
def rollback(snapshot_id: str) -> Dict[str, Any]:
    """Rollback to a snapshot."""
    kernel = build_kernel()
    message = kernel.rollback_snapshot(snapshot_id)
    if message == "Snapshot not found.":
        raise HTTPException(status_code=404, detail=message)
    return {"message": message}

class GoalUpdate(BaseModel):
    status: str
    progress: int = Field(ge=0,le=100)

@router.patch("/goals/{goal_id}")
def update_goal(goal_id: str, payload: GoalUpdate):
    try:
        if build_kernel().goals.update_goal(goal_id,payload.status,payload.progress):
            return {"message":"Goal updated."}
    except ValueError as exc:
        raise HTTPException(400,str(exc)) from None
    raise HTTPException(404,"Goal not found.")

@router.post("/memory/decay")
def apply_decay():
    kernel=build_kernel()
    snapshot_id=kernel.create_snapshot()
    kernel.memory.decay_memories()
    return {"message":"Decay applied","snapshot_id":snapshot_id}

@router.get("/health")
def health():
    from ai_os.model import Model
    return {"status":"ready","model_configured":Model().configured}
