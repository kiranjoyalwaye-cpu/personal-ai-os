/* SPDX-FileCopyrightText: 2026 Kiran Joy Pynadath and contributors
 * SPDX-License-Identifier: MIT */
async function request(path, method="GET", data) {
  const opts={method,headers:{"Content-Type":"application/json"}};
  if(data!==undefined) opts.body=JSON.stringify(data);
  const response=await fetch(path,opts);
  const result=await response.json();
  if(!response.ok) throw Error(typeof result.detail==="string"?result.detail:JSON.stringify(result.detail));
  return result;
}
function node(tag,text,cls){
  const el=document.createElement(tag);
  if(text!==undefined) el.textContent=String(text);
  if(cls) el.className=cls;
  return el;
}
function button(label,action,cls="secondary"){
  const el=node("button",label,cls); el.type="button";
  el.onclick=()=>perform(action); return el;
}
function clear(id){const el=document.getElementById(id);el.replaceChildren();return el;}
function value(id){return document.getElementById(id).value.trim();}
function message(text,error=false){
  const el=document.getElementById("status"); el.textContent=text; el.classList.toggle("error",error);
}
async function perform(task){
  try{await task();}catch(error){message(error.message,true);}
}
function submit(id,action){
  document.getElementById(id).addEventListener("submit",event=>{
    event.preventDefault();perform(()=>action(event.target));
  });
}
function card(response){
  const el=node("article",undefined,"agent-card");
  el.append(node("h3",response.name),node("small",response.mode||"legacy"),node("p",response.output));
  const detail=node("details"); detail.append(node("summary","Execution metadata"));
  for(const row of response.reasoning_trace||[]) detail.append(node("p",row));
  el.append(detail);return el;
}
