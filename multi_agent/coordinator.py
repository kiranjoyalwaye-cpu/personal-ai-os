# SPDX-FileCopyrightText: 2026 Kiran Joy Pynadath and contributors
# SPDX-License-Identifier: MIT
"""Run role-specific agents with explicit controls and review."""
from __future__ import annotations
import uuid
from datetime import datetime, timezone
from pathlib import Path
from dataclasses import asdict
from time import monotonic
from ai_os.context import saved_context
from ai_os.os_kernel import AIOperatingSystem
from ai_os.model import Model
from multi_agent.agent_memory import AgentStateStore, STATE_LOCK
from multi_agent.agents import default_agents

class Coordinator:
    def __init__(self,storage_root:Path):
        self.kernel=AIOperatingSystem(storage_root)
        self.audit=self.kernel.audit
        self.state_store=AgentStateStore(storage_root/"agent_state.json")
        self.agents=default_agents()

    def pause(self):
        self.state_store.set_paused(True)
        self.audit.log("AGENT_PAUSE",{"paused":True})
    def resume(self):
        self.state_store.set_paused(False)
        self.audit.log("AGENT_PAUSE",{"paused":False})
    def override(self,message):
        self.state_store.set_override(message)
        self.audit.log("AGENT_OVERRIDE",{"length":len(message),"paused":True})
    def resolve(self,proposal_id,approve):
        return self.state_store.resolve(proposal_id,approve,self.kernel)

    def run(self,query,agent_name=None,use_model=False,share_context=False):
        if not isinstance(query,str) or not query.strip() or len(query)>10000:
            raise ValueError("Query must contain 1–10000 characters")
        if agent_name and agent_name not in {a.name for a in self.agents}:
            raise ValueError("Unknown agent")
        state=self.state_store.controls()
        if state["paused"]:
            return {"status":"paused","message":"Coordinator is paused. Resume before running."}
        model=Model() if use_model else None
        if model and not model.configured:
            raise ValueError("No model configured")
        with STATE_LOCK:
            # Model runs without consent and deterministic curator-only commands
            # need no personal context. Keep full existing staged behavior for
            # explicit control-room runs, but rank recall by the input query.
            if (model and not share_context) or (not model and agent_name == "Memory Curator"):
                identity, goals, memories = {}, [], []
            elif model:
                context = saved_context(self.kernel, query)
                identity, goals, memories = context["identity"], context["goals"], context["memories"]
            else:
                identity=self.kernel.show_identity()
                goals=self.kernel.show_goals()[-50:][::-1]
                memories=[asdict(m) for m in self.kernel.memory.retrieve_relevant(
                    limit=20, query=query, mark_accessed=False)]
        run_id="run_"+uuid.uuid4().hex
        self.audit.log("AGENT_RUN",{"run_id":run_id,"mode":"model" if model else "offline",
                                     "context_shared":bool(model and share_context)})
        outputs=[]
        status="completed"
        deadline = monotonic() + 120 if model else None
        try:
            for agent in self.agents:
                if agent_name and agent.name!=agent_name:
                    continue
                if self.state_store.controls()["paused"]:
                    status="paused"
                    break
                if deadline is not None and monotonic() >= deadline:
                    status = "timed_out"
                    break
                remaining=60 if deadline is None else max(0.1, min(60, deadline-monotonic()))
                response=agent.respond(query,memories,identity,goals,outputs,model=model,
                                       share_context=share_context,override=state["override"],
                                       timeout_seconds=remaining)
                outputs.append(response)
                self.audit.log("AGENT_OUTPUT",{"agent":agent.name,"run_id":run_id,"mode":response.mode})
            if self.state_store.controls()["paused"]:
                status="paused"
            synthesis={"summary":"\n\n".join(f"{r.name}: {r.output}" for r in outputs),
                       "mode":"model" if model else "offline"}
            proposals=[p for r in outputs for p in r.proposals] if status=="completed" else []
            approved_for_review=self.state_store.append_run(run_id,query,outputs,synthesis,status,proposals)
            self.audit.log("AGENT_FINISH",{"run_id":run_id,"status":status,"proposal_count":len(approved_for_review)})
        except Exception:
            self.audit.log("AGENT_ERROR",{"run_id":run_id})
            raise
        return {"status":status,"run_id":run_id,"query":query,
                "outputs":[r.__dict__ for r in outputs],"synthesis":synthesis,"proposals":approved_for_review}

    def state(self):
        return self.state_store.read_state()
