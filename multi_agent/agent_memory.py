# SPDX-FileCopyrightText: 2026 Kiran Joy Pynadath and contributors
# SPDX-License-Identifier: MIT
"""Persist agent control state, run history and human review proposals."""
from __future__ import annotations
import json
from dataclasses import asdict
from pathlib import Path
from collections import OrderedDict
from uuid import uuid4
from ai_os.storage import write_json, STATE_LOCK

class AgentStateStore:
    _controls_cache = OrderedDict()
    def __init__(self, storage_path: Path):
        self.storage_path=storage_path
        with STATE_LOCK:
            if not storage_path.exists():
                self.write_state({"paused":False,"override":"","history":[],"proposals":[]})

    def read_state(self):
        with STATE_LOCK:
            raw=json.loads(self.storage_path.read_text(encoding="utf-8"))
            return {"paused":raw.get("paused",False),"override":raw.get("override",""),
                    "history":raw.get("history",[]),"proposals":raw.get("proposals",[])}

    def _cache_controls(self, stat, state):
        key = self.storage_path.resolve()
        signature = (stat.st_ino, stat.st_mtime_ns, stat.st_size)
        controls = {"paused": state.get("paused", False), "override": state.get("override", "")}
        self._controls_cache[key] = signature, controls
        self._controls_cache.move_to_end(key)
        while len(self._controls_cache) > 16:
            self._controls_cache.popitem(last=False)
        return controls.copy()

    def controls(self):
        """Read only pause/override between stages; unchanged history is not reparsed."""
        with STATE_LOCK:
            stat = self.storage_path.stat()
            key = self.storage_path.resolve()
            cached = self._controls_cache.get(key)
            if cached and cached[0] == (stat.st_ino, stat.st_mtime_ns, stat.st_size):
                self._controls_cache.move_to_end(key)
                return cached[1].copy()
            state = self.read_state()
            return self._cache_controls(stat, state)

    def write_state(self,state):
        with STATE_LOCK:
            write_json(self.storage_path,state)
            self._cache_controls(self.storage_path.stat(), state)

    def append_run(self,run_id,query,responses,synthesis,status,proposals):
        validated=[]
        if not isinstance(proposals,list) or len(proposals)>10:
            raise ValueError("Invalid proposal batch")
        for item in proposals:
            if not isinstance(item,dict) or set(item)!={"action","text","reason"}:
                raise ValueError("Invalid agent proposal")
            if item["action"] not in ("memory.add","identity.add","goal.add"):
                raise ValueError("Unsupported agent proposal")
            if not all(isinstance(item[k],str) and 0<len(item[k].strip())<=10000 for k in ("text","reason")):
                raise ValueError("Invalid proposal text or reason")
            validated.append(dict(item,id=str(uuid4()),run_id=run_id,status="pending"))
        with STATE_LOCK:
            state=self.read_state()
            state["history"].append({"run_id":run_id,"query":query,
                "responses":[asdict(r) for r in responses],"synthesis":synthesis,"status":status})
            state["proposals"].extend(validated)
            self.write_state(state)
        return validated

    def set_paused(self,paused):
        with STATE_LOCK:
            state=self.read_state()
            state["paused"]=paused
            self.write_state(state)

    def set_override(self,message):
        with STATE_LOCK:
            state=self.read_state()
            state["override"]=message
            state["paused"]=True
            self.write_state(state)

    def resolve(self,proposal_id,approve,kernel):
        with STATE_LOCK:
            state=self.read_state()
            proposal=next((p for p in state["proposals"] if p["id"]==proposal_id),None)
            if not proposal or proposal["status"]!="pending":
                raise ValueError("Proposal not found or already resolved")
            if approve:
                text=proposal["text"]
                # Only these explicit capabilities are exposed; no arbitrary actions.
                if proposal["action"]=="memory.add":
                    kernel.memory.add_memory(text,0.5,0.5,entry_id=proposal_id)
                elif proposal["action"]=="identity.add":
                    kernel.identity.update_identity(text,change_id=proposal_id)
                elif proposal["action"]=="goal.add":
                    kernel.goals.add_goal(text,goal_id=proposal_id)
                else:
                    raise ValueError("Unsupported proposal action")
            proposal["status"]="approved" if approve else "rejected"
            self.write_state(state)
            kernel.audit.log("PROPOSAL_RESOLVED",{"id":proposal_id,"status":proposal["status"]})
            return proposal
