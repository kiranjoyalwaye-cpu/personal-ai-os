# SPDX-FileCopyrightText: 2026 Kiran Joy Pynadath and contributors
# SPDX-License-Identifier: MIT
"""Paginated, collection-specific read API for the ambient workspace."""
from dataclasses import asdict
from typing import Literal
from fastapi import APIRouter, Query
from ai_os.storage import storage_root
from ai_os.os_kernel import AIOperatingSystem
from multi_agent.agent_memory import AgentStateStore

router = APIRouter(prefix="/workspace")


@router.get("/{collection}")
def workspace_collection(
    collection: Literal["today", "memory", "goals", "identity", "review"],
    offset: int = Query(0, ge=-1),
    limit: int = Query(50, ge=1, le=100),
):
    """Return at most one page; offset=-1 selects the last page."""
    root = storage_root()
    if collection == "review":
        rows = [p for p in reversed(AgentStateStore(root / "agent_state.json").read_state()["proposals"])
                if p["status"] == "pending"]
    else:
        kernel = AIOperatingSystem(root)
        if collection == "today":
            goal = next((g for g in reversed(kernel.goals.list_goals()) if g.status == "active"), None)
            rows = [goal] if goal else []
        elif collection == "memory":
            rows = list(reversed(kernel.memory.list_memories()))
        elif collection == "goals":
            rows = list(reversed(kernel.goals.list_goals()))
        else:
            identity = kernel.identity.list_identity()
            rows = [{"label": label, "title": trait, "detail": "Part of your saved identity."}
                    for key, label in (("preferences", "Preference"), ("personality_hints", "Personality"),
                                       ("long_term_characteristics", "Long-term characteristic"))
                    for trait in getattr(identity, key)]
    total = len(rows)
    last_offset = ((total - 1) // limit) * limit if total else 0
    start = last_offset if offset == -1 or offset >= total else offset
    page = rows[start:start + limit]
    return {"rows": [row if isinstance(row, dict) else asdict(row) for row in page],
            "offset": start, "total": total}
