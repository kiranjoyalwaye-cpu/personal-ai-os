# SPDX-FileCopyrightText: 2026 Kiran Joy Pynadath and contributors
# SPDX-License-Identifier: MIT
"""Multi-agent API with explicit model use, pause/resume and owner review."""
from typing import Optional
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from ai_os.storage import storage_root
from multi_agent.coordinator import Coordinator

class AgentRunRequest(BaseModel):
    query: str = Field(min_length=1,max_length=10000)
    agent_name: Optional[str] = None
    use_model: bool = False
    share_context: bool = False

class OverrideRequest(BaseModel):
    message: str = Field(max_length=10000)

class Decision(BaseModel):
    approve: bool

def build_coordinator():
    return Coordinator(storage_root())

router=APIRouter()
@router.post("/agents/run")
@router.post("/agents")
def run_agents(payload:AgentRunRequest):
    try:
        return build_coordinator().run(payload.query,payload.agent_name,payload.use_model,payload.share_context)
    except ValueError as e:
        raise HTTPException(400,str(e)) from None
@router.get("/agents/state")
@router.get("/agents")
def get_state():
    return build_coordinator().state()
@router.get("/agents/summary")
def get_summary(history_limit: int = Query(30, ge=1, le=100), include_proposals: bool = True):
    """Compact control-room projection. Full history remains available through /agents/state."""
    state = build_coordinator().state()
    history = state["history"][-history_limit:]
    state["history"] = [
        {key: run.get(key) for key in ("run_id", "query", "status")}
        for run in history[:-1]
    ] + history[-1:]
    if not include_proposals:
        state.pop("proposals", None)
    return state


@router.post("/agents/pause")
def pause_agents():
    build_coordinator().pause()
    return {"message":"Coordinator paused."}
@router.post("/agents/resume")
def resume_agents():
    build_coordinator().resume()
    return {"message":"Coordinator resumed."}
@router.post("/agents/override")
def override_agents(payload:OverrideRequest):
    build_coordinator().override(payload.message)
    return {"message":"Override saved; coordinator paused. Resume to use it on the next run."}
@router.post("/agents/proposals/{proposal_id}")
def resolve_proposal(proposal_id:str,payload:Decision):
    try:
        return build_coordinator().resolve(proposal_id,payload.approve)
    except ValueError as e:
        raise HTTPException(400,str(e)) from None
