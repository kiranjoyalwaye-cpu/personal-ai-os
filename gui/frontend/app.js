/* SPDX-FileCopyrightText: 2026 Kiran Joy Pynadath and contributors
 * SPDX-License-Identifier: MIT */
async function refresh(){
  const [memories,identity,goals,state,logs,snapshots]=await Promise.all([
    request("/memory"),request("/identity"),request("/goals"),request("/agents/summary?history_limit=1&include_proposals=false"),request("/audit"),request("/snapshots")]);
  const memoryList=clear("memory-list");
  for(const m of memories){
    const item=node("li"), info=node("div");
    info.append(node("strong",m.text),node("p",`Importance ${Number(m.importance).toFixed(2)} · Emotion ${m.emotion_score}`,"muted"));
    item.append(info,button("Delete",async()=>{if(confirm("Remove this active memory? History may retain it.")){await request("/memory/"+encodeURIComponent(m.id),"DELETE");await refresh();}}));
    memoryList.append(item);
  }
  if(!memories.length) memoryList.append(node("li","No memories yet."));
  for(const [key,id] of Object.entries({preferences:"identity-preferences",personality_hints:"identity-personality",long_term_characteristics:"identity-longterm"})){
    const list=clear(id);for(const trait of identity[key]||[])list.append(node("li",trait));
  }
  const goalList=clear("goals-list");
  for(const g of goals){
    const item=node("li"),info=node("div"),status=node("select"),progress=node("input");
    info.append(node("strong",g.text),node("p",g.status+" · "+(g.progress||0)+"%","muted"));
    for(const s of ["active","paused","completed","cancelled"]){const o=node("option",s);o.value=s;status.append(o);}
    status.value=g.status;status.setAttribute("aria-label","Goal status");
    progress.type="number";progress.min=0;progress.max=100;progress.value=g.progress||0;progress.setAttribute("aria-label","Progress percentage");
    const controls=node("div",undefined,"goal-controls");
    controls.append(status,progress,button("Save",async()=>{await request("/goals/"+encodeURIComponent(g.id),"PATCH",{status:status.value,progress:Number(progress.value)});await refresh();}),
      button("Remove",async()=>{if(confirm("Remove this goal?")){await request("/goals/"+encodeURIComponent(g.id),"DELETE");await refresh();}}));
    item.append(info,controls);goalList.append(item);
  }
  if(!goals.length)goalList.append(node("li","No goals yet."));
  const agentList=clear("agent-output-list");
  const latest=state.history.at(-1);
  if(latest)for(const response of latest.responses)agentList.append(card(response));
  else agentList.append(node("p","No agent runs recorded."));
  const list=clear("snapshot-list");
  for(const id of snapshots.snapshots){
    const item=node("li");item.append(node("span",id),button("Restore",async()=>{
      if(confirm("Restore this saved memory, identity and goals state?")){await request("/rollback/"+encodeURIComponent(id),"POST");await refresh();}
    }));list.append(item);
  }
  if(!snapshots.snapshots.length)list.append(node("li","No snapshots yet."));
  document.getElementById("audit-log").textContent=logs.lines.join("\n");
  message("Local state up to date.");
}
submit("memory-form",async form=>{
  await request("/memory","POST",{text:value("memory-text"),emotion_score:Number(value("memory-emotion")),importance:Number(value("memory-importance"))});form.reset();await refresh();
});
submit("identity-form",async form=>{await request("/identity","POST",{trait:value("identity-trait"),category:value("identity-category")});form.reset();await refresh();});
submit("goals-form",async form=>{await request("/goals","POST",{text:value("goal-text")});form.reset();await refresh();});
document.getElementById("snapshot-create").onclick=()=>perform(async()=>{await request("/snapshot","POST");await refresh();});
document.getElementById("audit-refresh").onclick=()=>perform(refresh);
document.getElementById("decay-btn").onclick=()=>perform(async()=>{
  if(confirm("Apply memory decay? Memories below threshold will be removed; a snapshot is saved first.")){
    await request("/memory/decay","POST");await refresh();
  }
});
perform(refresh);
