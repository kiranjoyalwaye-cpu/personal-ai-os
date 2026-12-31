/* SPDX-FileCopyrightText: 2026 Kiran Joy Pynadath and contributors
 * SPDX-License-Identifier: MIT */
async function refresh(){
  const [state,health]=await Promise.all([request("/agents/summary"),request("/health")]);
  const model=document.getElementById("use-model");
  model.disabled=!health.model_configured;
  document.getElementById("model-status").textContent=health.model_configured?"Model available (opt in to use)":"Offline mode (no model configured)";
  document.getElementById("pause-btn").disabled=state.paused;
  document.getElementById("resume-btn").disabled=!state.paused;
  document.getElementById("run-btn").disabled=state.paused;
  document.getElementById("override-current").textContent=state.override||"No override set";
  const cards=clear("agent-cards"), timeline=clear("timeline"), sync=clear("memory-sync"), proposals=clear("proposals");
  const latest=state.history.at(-1);
  if(latest){
    document.getElementById("synthesis").textContent=latest.synthesis?.summary||"No synthesis available";
    for(const response of latest.responses){
      cards.append(card(response));
      sync.append(node("li",response.name+": "+(response.memory_ids.join(", ")||"No memories")));
    }
  }else{
    cards.append(node("p","Run a question to inspect the stages."));
    document.getElementById("synthesis").textContent="No run yet.";
  }
  for(const run of state.history.slice().reverse().slice(0,30)){
    timeline.append(node("li",run.query+" · "+(run.status||"completed")+" · "+run.run_id));
  }
  for(const proposal of state.proposals||[]){
    const item=node("li"),info=node("div");
    info.append(node("strong",proposal.action+" · "+proposal.status),node("p",proposal.text),node("small",proposal.reason));
    item.append(info);
    if(proposal.status==="pending"){
      const controls=node("div");
      for(const approve of [true,false])controls.append(button(approve?"Approve":"Reject",async()=>{
        await request("/agents/proposals/"+encodeURIComponent(proposal.id),"POST",{approve});await refresh();
      },approve?"primary":"secondary"));
      item.append(controls);
    }
    proposals.append(item);
  }
  if(!(state.proposals||[]).length)proposals.append(node("li","No proposed changes."));
  message(state.paused?"Paused. Resume to run agents.":"Ready.");
}
submit("agent-run-form",async form=>{
  document.getElementById("run-btn").disabled=true;
  message("Running pipeline…");
  try{
    const result=await request("/agents/run","POST",{
      query:value("agent-query"),agent_name:value("agent-select")||null,
      use_model:document.getElementById("use-model").checked,
      share_context:document.getElementById("share-context").checked
    });
    await refresh();message(result.message||"Run "+result.status+".");
  }catch(e){await refresh();throw e;}
});
document.getElementById("pause-btn").onclick=()=>perform(async()=>{await request("/agents/pause","POST");await refresh();});
document.getElementById("resume-btn").onclick=()=>perform(async()=>{await request("/agents/resume","POST");await refresh();});
document.getElementById("snapshot-btn").onclick=()=>perform(async()=>{await request("/snapshot","POST");message("Snapshot saved.");});
document.getElementById("rollback-btn").onclick=()=>perform(async()=>{
  const {snapshots}=await request("/snapshots");
  if(!snapshots.length){message("No snapshots available.",true);return;}
  if(confirm("Restore the latest snapshot?")){await request("/rollback/"+encodeURIComponent(snapshots.at(-1)),"POST");await refresh();}
});
submit("override-form",async form=>{await request("/agents/override","POST",{message:value("override-text")});form.reset();await refresh();});
document.getElementById("clear-override").onclick=()=>perform(async()=>{await request("/agents/override","POST",{message:""});await refresh();});
perform(refresh);
