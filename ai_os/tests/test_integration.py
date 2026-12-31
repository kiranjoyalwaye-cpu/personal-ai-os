from pathlib import Path
from fastapi.testclient import TestClient
from gui.backend.server import create_app
from gui.backend.conversation import parse_local_request
from ai_os.os_kernel import AIOperatingSystem
from multi_agent.coordinator import Coordinator
from ai_os.model import Model
import pytest
import json
import subprocess
import sys
import os

@pytest.fixture
def client(tmp_path,monkeypatch):
    monkeypatch.setenv("PAIOS_STORAGE",str(tmp_path))
    monkeypatch.delenv("PAIOS_MODEL_ENDPOINT",raising=False)
    monkeypatch.delenv("OPENAI_API_KEY",raising=False)
    return TestClient(create_app())

def test_dashboard_and_assets(client):
    assert client.get("/").status_code==200
    assert "A mindful workspace" in client.get("/").text
    assert "Personal AI OS Dashboard" in client.get("/archive.html").text
    assert "Multi-Agent Control Room" in client.get("/agents.html").text
    assert client.get("/common.js").status_code==200
    assert client.get("/workspace.js").status_code==200
    assert client.get("/health").json()=={"status":"ready","model_configured":False}
    assert client.get("/",headers={"host":"evil.test"}).status_code==400
    assert client.post("/snapshot",headers={"origin":"http://evil.test"}).status_code==403

def test_state_restart_and_snapshot(client,tmp_path):
    assert client.post("/memory",json={"text":"example","emotion_score":0.5,"importance":0.8}).status_code==200
    assert client.post("/identity",json={"trait":"example trait","category":"preferences"}).status_code==200
    assert client.post("/goals",json={"text":"ship"}).status_code==200
    goal=client.get("/goals").json()[0]
    assert client.patch("/goals/"+goal["id"],json={"status":"active","progress":40}).status_code==200
    snapshot=client.post("/snapshot").json()["snapshot_id"]
    memory=client.get("/memory").json()[0]
    assert client.delete("/memory/"+memory["id"]).status_code==200
    assert client.get("/memory").json()==[]
    assert client.post("/rollback/"+snapshot).status_code==200
    k=AIOperatingSystem(tmp_path)
    assert k.show_memories()[0]["text"]=="example"
    assert k.show_goals()[0]["progress"]==40
    assert k.show_identity()["preferences"]==["example trait"]
    assert "MEMORY_DELETE" in "\n".join(client.get("/audit").json()["lines"])
    assert k.rollback_snapshot("../memory")=="Snapshot not found."

def test_agent_pipeline_review_pause_resume(client,tmp_path):
    r=client.post("/agents/run",json={"query":"remember: I like chess"}).json()
    assert r["status"]=="completed"
    assert len(r["outputs"])==6
    assert {x["mode"] for x in r["outputs"]}=={"offline"}
    assert len({x["output"] for x in r["outputs"]})==6
    assert client.get("/memory").json()==[]
    p=r["proposals"][0]["id"]
    assert client.post("/agents/proposals/"+p,json={"approve":True}).status_code==200
    assert client.get("/memory").json()[0]["text"]=="I like chess"
    assert client.post("/agents/proposals/"+p,json={"approve":True}).status_code==400
    client.post("/agents/pause")
    assert client.post("/agents/run",json={"query":"help"}).json()["status"]=="paused"
    client.post("/agents/override",json={"message":"Focus on local data"})
    assert client.get("/agents/state").json()["override"]=="Focus on local data"
    client.post("/agents/resume")
    r=client.post("/agents/run",json={"query":"help","agent_name":"Analyst"}).json()
    assert "Focus on local data" in r["outputs"][0]["output"]
    assert len(Coordinator(tmp_path).state()["history"])==2

def test_invalid_inputs_and_refusal(client):
    assert client.post("/agents/run",json={"query":"hi","agent_name":"not real"}).status_code==400
    assert client.post("/agents/run",json={"query":"hi","use_model":True}).status_code==400
    assert client.post("/identity",json={"trait":"x","category":"bad"}).status_code==400
    assert client.post("/memory",json={"text":" ","importance":0.5,"emotion_score":0.5}).status_code==400
    r=client.post("/agents/run",json={"query":"goal: Build"}).json()
    assert client.post("/agents/proposals/"+r["proposals"][0]["id"],json={"approve":False}).status_code==200
    assert client.get("/goals").json()==[]

def test_model_adapter_no_secret_forwarding_and_context(monkeypatch,client):
    monkeypatch.setenv("PAIOS_MODEL_ENDPOINT","http://127.0.0.1:1234/v1/chat/completions")
    monkeypatch.setenv("OPENAI_API_KEY","not-for-custom-endpoint")
    assert Model().key is None
    calls=[]
    def fake(self,role,payload,**kwargs):
        calls.append(payload)
        return {"answer":"done","proposals":[]} if kwargs.get("json_response") else "Role output"
    monkeypatch.setattr(Model,"complete",fake)
    client.post("/memory",json={"text":"private fact","emotion_score":0.5,"importance":0.8})
    r=client.post("/agents/run",json={"query":"help","use_model":True}).json()
    assert r["status"]=="completed"
    assert all("private fact" not in json.dumps(c) for c in calls)
    calls.clear()
    client.post("/agents/run",json={"query":"help","use_model":True,"share_context":True})
    assert all("private fact" in json.dumps(c) for c in calls)

def test_cli_entrypoint(tmp_path):
    env=dict(os.environ,PAIOS_STORAGE=str(tmp_path))
    result=subprocess.run([sys.executable,"-m","ai_os.main"],input="/remember chess\n\n\n/show memory\n/exit\n",text=True,capture_output=True,env=env,check=True)
    assert "Stored memory" in result.stdout
    assert AIOperatingSystem(tmp_path).show_memories()[0]["text"]=="chess"

def test_voice_workspace_conversation_and_consent(client,monkeypatch):
    r=client.post("/conversation",json={"message":"Remember that I enjoy chess"})
    assert r.status_code==200 and r.json()["focus"]=="review"
    assert client.get("/memory").json()==[]
    proposal=client.get("/agents/state").json()["proposals"][0]
    assert client.post("/agents/proposals/"+proposal["id"],json={"approve":True}).status_code==200
    assert client.get("/memory").json()[0]["text"]=="I enjoy chess"
    assert client.post("/conversation",json={"message":"show memories"}).json()["focus"]=="memory"
    assert client.post("/conversation",json={"message":"What should I do?"}).json()["mode"]=="local"
    monkeypatch.setenv("PAIOS_MODEL_ENDPOINT","http://127.0.0.1:1234/v1/chat/completions")
    calls=[]
    def reply(self,role,payload,**kwargs):
        calls.append(payload)
        return "reply"
    monkeypatch.setattr(Model,"complete",reply)
    assert client.post("/conversation",json={"message":"hello","use_model":True}).json()["reply"]=="reply"
    assert "saved_context" not in calls[-1]
    assert client.post("/conversation",json={"message":"hello","use_model":True,"share_context":True}).json()["reply"]=="reply"
    assert "saved_context" in calls[-1]


def test_workspace_page_and_agent_summary(client):
    for i in range(103):
        client.post("/memory", json={"text": f"synthetic memory {i}", "importance": .5, "emotion_score": .5})
    first = client.get("/workspace/memory").json()
    assert first["total"] == 103 and first["offset"] == 0 and len(first["rows"]) == 50
    assert first["rows"][0]["text"] == "synthetic memory 102"
    second = client.get("/workspace/memory?offset=50").json()
    assert second["offset"] == 50 and second["rows"][0]["text"] == "synthetic memory 52"
    last = client.get("/workspace/memory?offset=-1").json()
    assert last["offset"] == 100 and [m["text"] for m in last["rows"]] == [
        "synthetic memory 2", "synthetic memory 1", "synthetic memory 0"]
    assert client.get("/workspace/memory?limit=101").status_code == 422
    assert client.get("/workspace/today").json()["rows"] == []
    client.post("/goals", json={"text": "active goal"})
    assert client.get("/workspace/today").json()["rows"][0]["text"] == "active goal"
    first_run = client.post("/agents/run", json={"query": "remember: first"}).json()
    client.post("/agents/proposals/" + first_run["proposals"][0]["id"], json={"approve": False})
    client.post("/agents/run", json={"query": "remember: second"})
    assert [r["text"] for r in client.get("/workspace/review").json()["rows"]] == ["second"]
    summary = client.get("/agents/summary").json()
    assert len(summary["history"]) == 2 and "responses" not in summary["history"][0]
    assert len(summary["history"][1]["responses"]) == 6
    assert len(client.get("/agents/state").json()["history"][0]["responses"]) == 6
    assert "proposals" not in client.get("/agents/summary?history_limit=1&include_proposals=false").json()


def test_recall_and_model_budget(client, monkeypatch, tmp_path):
    monkeypatch.setenv("PAIOS_MODEL_ENDPOINT", "http://127.0.0.1:1234/v1/chat/completions")
    calls = []
    def fake(self, role, payload, **kwargs):
        calls.append(payload)
        return {"answer": "done", "proposals": []} if kwargs.get("json_response") else "z" * 6000
    monkeypatch.setattr(Model, "complete", fake)
    for i in range(30):
        client.post("/memory", json={"text": f"unrelated text {i}" + "x"*2000, "importance": .9, "emotion_score": .9})
    client.post("/memory", json={"text": "Orchard, apples.", "importance": .1, "emotion_score": .1})
    before = (tmp_path/"memory.json").read_bytes()
    client.post("/conversation", json={"message": "ORCHARD apples?", "use_model": True, "share_context": True})
    assert calls[-1]["saved_context"]["memories"][0]["text"] == "Orchard, apples."
    assert len(calls[-1]["saved_context"]["memories"]) <= 20
    assert sum(len(m["text"]) for m in calls[-1]["saved_context"]["memories"]) <= 12000
    assert (tmp_path/"memory.json").read_bytes() == before
    calls.clear()
    client.post("/conversation",json={"message":"show memories","use_model":True,"share_context":True})
    assert not calls
    client.post("/conversation",json={"message":"remember: local command","use_model":True,"share_context":True})
    assert not calls
    assert any(x["text"]=="local command" for x in client.get("/workspace/review").json()["rows"])
    client.post("/agents/run",json={"query":"orchard apples","use_model":True,"share_context":True})
    assert len(calls) == 6
    assert all(c["memory"][0]["text"] == "Orchard, apples." for c in calls)
    assert all(len(o["output"]) <= 2000 for c in calls for o in c["previous_outputs"])
    assert (tmp_path/"memory.json").read_bytes() == before


def test_cached_controls_observe_other_coordinator(client,tmp_path):
    first=Coordinator(tmp_path)
    second=Coordinator(tmp_path)
    assert first.state_store.controls()["paused"] is False
    second.override("updated direction")
    assert first.state_store.controls()=={"paused":True,"override":"updated direction"}
    assert first.run("work")["status"]=="paused"
    second.resume()
    assert first.state_store.controls()["paused"] is False


def test_model_pipeline_budget_stops_new_stages(client,monkeypatch):
    monkeypatch.setenv("PAIOS_MODEL_ENDPOINT", "http://127.0.0.1:1234/v1/chat/completions")
    times=iter([0,1,1,121])
    monkeypatch.setattr("multi_agent.coordinator.monotonic",lambda:next(times))
    calls=[]
    def fake(self,role,payload,**kwargs):
        calls.append(kwargs["timeout_seconds"])
        return "done"
    monkeypatch.setattr(Model,"complete",fake)
    result=client.post("/agents/run",json={"query":"work","use_model":True}).json()
    assert result["status"]=="timed_out" and len(result["outputs"])==1
    assert calls==[60] and result["proposals"]==[]


@pytest.mark.parametrize(("message", "expected"), [
    ("Remember that I enjoy chess", ("remember", "I enjoy chess")),
    ("  remember  THAT  morning study  ", ("remember", "morning study")),
    ("GOAL \t: \nfinish a project", ("goal", "finish a project")),
    ("identity: prefer quiet work", ("identity", "prefer quiet work")),
    ("remember: text with: colons", ("remember", "text with: colons")),
    ("remember that", ("remember", "that")),
    ("goal:", None),
    ("goal" + " " * 9990 + "x", None),
    ("ordinary text: not a command", None),
])
def test_explicit_local_command_parser(message, expected):
    assert parse_local_request(message) == expected


def test_long_noncommand_preserves_consent(client):
    result = client.post("/conversation", json={"message": "goal" + " " * 9990 + "x"})
    assert result.status_code == 200
    assert result.json()["mode"] == "local"
    assert result.json()["focus"] is None
    assert client.get("/agents/state").json()["proposals"] == []
    assert client.get("/goals").json() == []
    assert client.post("/conversation", json={"message": "x" * 10001}).status_code == 422


def test_snapshot_rejects_invalid_objects_without_changing_state(client, tmp_path):
    kernel = AIOperatingSystem(tmp_path)
    kernel.remember("keep this", .5, .5)
    before = kernel.show_memories()
    snapshot_id = kernel.create_snapshot()
    path = kernel.snapshots_dir / f"{snapshot_id}.json"
    original = path.read_text(encoding="utf-8")
    path.write_text("not a snapshot", encoding="utf-8")
    assert client.post("/rollback/" + snapshot_id).status_code == 404
    assert kernel.show_memories() == before
    path.write_text(json.dumps({"id": "different", "memory": [], "identity": {}, "goals": []}), encoding="utf-8")
    assert client.post("/rollback/" + snapshot_id).status_code == 404
    assert kernel.show_memories() == before
    path.write_text(original, encoding="utf-8")
    assert client.post("/rollback/" + snapshot_id).status_code == 200
    assert kernel.show_memories() == before


def test_snapshot_rejects_symbolic_links(client, tmp_path):
    kernel = AIOperatingSystem(tmp_path)
    kernel.remember("keep this", .5, .5)
    snapshot_id = kernel.create_snapshot()
    snapshot = kernel.snapshots_dir / f"{snapshot_id}.json"
    outside = tmp_path / "external-fixture.json"
    outside.write_text(snapshot.read_text(encoding="utf-8"), encoding="utf-8")
    snapshot.unlink()
    try:
        snapshot.symlink_to(outside)
    except (OSError, NotImplementedError):
        pytest.skip("This environment does not permit symbolic links")
    before = kernel.show_memories()
    assert client.post("/rollback/" + snapshot_id).status_code == 404
    assert kernel.show_memories() == before
