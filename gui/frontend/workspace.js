/* SPDX-FileCopyrightText: 2026 Kiran Joy Pynadath and contributors
 * SPDX-License-Identifier: MIT */
"use strict";
const $=id=>document.getElementById(id);
const collections=["today","memory","goals","identity","files","review"];
const titles={today:"A place to begin.",memory:"Worth remembering.",goals:"One step at a time.",identity:"What makes you, you.",files:"Things you bring.",review:"Your decision."};
let current="today", index=0, state="idle", lastMessage="", lastReply="", retryMessage="";
const PAGE_SIZE=50;
let page=null,focusLoading=false,focusError="",viewVersion=0;
let selectedFiles=[],urls=[],fileFilter="all",fileSort="name";
let mic=null, micPending=false, micActive=false, micDiscard=false, requestActive=false;
const SpeechRecognition=window.SpeechRecognition||window.webkitSpeechRecognition;
const mode=$("use-model"), share=$("share-context"), speak=$("speak-replies");
mode.disabled=true;
function el(tag,text,cls){
  const n=document.createElement(tag);
  if(text!==undefined)n.textContent=text;
  if(cls)n.className=cls;
  return n;
}
function action(label,fn,secondary=false){
  const b=el("button",label,"card-button"+(secondary?" secondary":""));b.type="button";
  b.addEventListener("click",fn);return b;
}
async function api(path,method="GET",data){
  const options={method,headers:{"Content-Type":"application/json"}};
  if(data!==undefined) options.body=JSON.stringify(data);
  const r=await fetch(path,options);
  if(!r.ok){let error;try{error=await r.json();}catch{}
    throw new Error(typeof error?.detail==="string"?error.detail:"The workspace couldn't complete that request.");
  }
  return r.json();
}
function setState(next,label){
  state=next;$("conversation").dataset.state=next;
  $("state-label").textContent=label||({idle:"At your pace",listening:"Listening",thinking:"Making space",error:"Let's try again"}[next]);
  $("voice-button").disabled=requestActive;
  $("send-message").disabled=requestActive;
  syncMic();
}
function syncMic(){
  const active=micActive;
  $("mute-toggle").classList.toggle("active",active);
  $("mute-toggle").setAttribute("aria-label",active?"Mute microphone":micPending?"Cancel microphone":"Start listening");
  $("mic-label").textContent=active?"Mic on":micPending?"Mic requested":"Mic off";
  $("voice-button").setAttribute("aria-label",active?"Stop listening":micPending?"Cancel microphone":"Start listening");
  $("voice-label").textContent=active?"Listening · tap to stop":micPending?"Waiting for permission":requestActive?"Thinking quietly":"Tap to speak";
  $("voice-subtitle").textContent=active?"You can mute at any moment.":micPending?"Your browser controls permission.":requestActive?"Take your time.":"Microphone opens only when you ask.";
}
function showExchange(user,reply,failed=false){
  $("exchange").hidden=false;$("user-words").textContent=user;
  $("reply").textContent=reply;$("retry").hidden=!failed;
  $("headline").hidden=true;$("conversation-caption").hidden=true;
}
function showComposer(open=true){
  $("composer").hidden=!open;$("type-toggle").setAttribute("aria-expanded",String(open));
  $("type-toggle").textContent=open?"Hide text input →":"Type instead →";
  if(open)$("message").focus();
}
function speakReply(text){
  if(!speak.checked||!window.speechSynthesis)return;
  speechSynthesis.cancel();
  const utterance=new SpeechSynthesisUtterance(text);
  const voice=speechSynthesis.getVoices().find(v=>v.localService&&v.lang.startsWith("en"));
  if(voice)utterance.voice=voice;
  utterance.rate=.88;speechSynthesis.speak(utterance);
}
function stopSpeaking(){if(window.speechSynthesis)speechSynthesis.cancel();}
function stopMic(discard=true){
  micDiscard=discard;
  const recognition=mic;
  // Detach before aborting so queued callbacks cannot revive an inactive mic.
  if(discard)mic=null;
  if(recognition){try{discard?recognition.abort():recognition.stop();}catch{mic=null;}}
  micActive=false;micPending=false;syncMic();
  if(!requestActive)setState("idle",discard?"Microphone off":"At your pace");
}
function micFailure(message){
  micActive=false;micPending=false;mic=null;syncMic();
  setState("error","Voice unavailable");
  showExchange("",message,false);showComposer();
}
function startMic(){
  if(requestActive)return;
  if(mic){stopMic(true);return;}
  stopSpeaking();
  if(!SpeechRecognition){
    micFailure("Voice input isn't available in this browser. You can type instead.");return;
  }
  const recognition=new SpeechRecognition();
  mic=recognition;micDiscard=false;micPending=true;micActive=false;
  recognition.lang=navigator.language||"en-IN";recognition.interimResults=true;recognition.continuous=false;
  let finalText="";
  syncMic();setState("idle","Microphone permission");
  recognition.onstart=()=>{
    if(mic!==recognition||micDiscard){try{recognition.abort();}catch{}return;}
    micPending=false;micActive=true;setState("listening");
    showExchange("","I'm listening…");
  };
  recognition.onresult=event=>{
    if(mic!==recognition||micDiscard)return;
    let interim="";
    for(let i=event.resultIndex;i<event.results.length;i++){
      const value=event.results[i][0].transcript;
      if(event.results[i].isFinal) finalText+=value+" ";else interim+=value;
    }
    if(finalText.trim()||interim.trim())showExchange((finalText+interim).trim(),"");
  };
  recognition.onerror=event=>{
    if(mic!==recognition)return;
    if(micDiscard||event.error==="aborted"){mic=null;micPending=false;micActive=false;syncMic();return;}
    micFailure(event.error==="not-allowed"||event.error==="service-not-allowed"
      ?"Microphone access wasn't granted. You can change browser permissions or type instead."
      :event.error==="no-speech"?"I didn't catch anything. Tap to try again, or type instead."
      :"Voice input didn't work this time. Try again or use text.");
  };
  recognition.onend=()=>{
    if(mic!==recognition)return;
    const discard=micDiscard;mic=null;micPending=false;micActive=false;syncMic();
    if(!discard&&finalText.trim())send(finalText.trim());
    else if(!requestActive)setState("idle",discard?"Microphone off":"At your pace");
  };
  try{recognition.start();}catch{micFailure("I couldn't open the microphone. Type instead or check browser permissions.");}
}
$("voice-button").addEventListener("click",()=>{
  if(mic){stopMic(false);}else{startMic();}
});
$("mute-toggle").addEventListener("click",()=>{if(mic)stopMic(true);else startMic();});
$("type-toggle").addEventListener("click",()=>showComposer($("composer").hidden));
$("composer").addEventListener("submit",e=>{
  e.preventDefault();const value=$("message").value.trim();if(!value)return;
  $("message").value="";send(value);
});
$("retry").addEventListener("click",()=>{if(retryMessage)send(retryMessage);});
function localFocusInstruction(message){
  const value=message.toLowerCase().replace(/[.!?]$/,"").trim();
  if(/^(show|open|browse) (my )?(files|photos|media|videos|audio)$/.test(value)){
    fileFilter=value.endsWith("photos")?"photos":value.endsWith("videos")||value.endsWith("audio")||value.endsWith("media")?"media":"all";
    choose("files");
    return selectedFiles.length?"I've brought your selected files into focus.":"Choose some local files to preview them here. Nothing will be uploaded.";
  }
  if(value==="show today"||value==="go home"){choose("today");return "Here is your space.";}
  return null;
}
async function send(message){
  if(requestActive)return;
  if(mic)stopMic(true);
  stopSpeaking();requestActive=true;retryMessage=message;$("retry").onclick=null;setState("thinking");showExchange(message,"A moment to think…");
  try{
    const local=localFocusInstruction(message);
    const response=local?{reply:local,mode:"local"}:await api("/conversation","POST",{
      message,use_model:mode.checked,share_context:mode.checked&&share.checked,
      previous_message:lastMessage,previous_reply:lastReply.slice(0,10000)
    });
    lastMessage=message;lastReply=response.reply;
    if(response.focus&&collections.includes(response.focus)){await choose(response.focus);}
    showExchange(message,response.reply);setState("idle","Here with you");speakReply(response.reply);
  }catch(error){
    setState("error");showExchange(message,error.message||"Something went wrong. Try again or use local mode.",true);showComposer();
  }finally{requestActive=false;syncMic();$("voice-button").disabled=false;$("send-message").disabled=false;}
}
function artwork(){
  const container=el("div",undefined,"artwork");
  container.setAttribute("aria-hidden","true");
  for(const cls of ["sun","hill-a","hill-b","paper-fold"])container.append(el("span",undefined,cls));
  return container;
}
function items(){
  if(current==="today"){
    const goal=page?.rows[0];
    return [{label:"A little intention",title:goal?goal.text:"What feels important today?",detail:goal?"Your active goal. Progress "+(goal.progress||0)+"%.":"Start with a thought, a goal, or something you'd like to remember.",action:goal?"See goals":"Set a goal",handler:goal?()=>choose("goals"):()=>{showComposer();$("message").value="Goal: ";$("message").focus();}}];
  }
  if(current==="memory")return (page?.rows||[]).map(m=>({label:"Saved memory",title:m.text,detail:"Importance "+Number(m.importance).toFixed(2)+" · Emotion "+Number(m.emotion_score).toFixed(2)}));
  if(current==="goals")return (page?.rows||[]).map(g=>({label:g.status==="active"?"Active goal":g.status+" goal",title:g.text,detail:(g.progress||0)+"% complete"}));
  if(current==="identity")return page?.rows||[];
  if(current==="review")return (page?.rows||[]).map(p=>({label:"Waiting for approval · "+p.action.replace(".add",""),title:p.text,detail:p.reason,proposal:p}));
  if(current==="files"){
    let files=selectedFiles.filter(f=>fileFilter==="all"||f.category===fileFilter);
    files=files.slice().sort((a,b)=>fileSort==="recent"?b.file.lastModified-a.file.lastModified:a.file.name.localeCompare(b.file.name));
    return files.map(f=>({label:f.category==="photos"?"Photo":f.category==="media"?"Media":"Local file",title:f.file.name,detail:formatSize(f.file.size)+" · "+(f.file.type||"File")+" · Session only",file:f}));
  }
  return [];
}
function formatSize(n){return n<1024?n+" B":n<1048576?(n/1024).toFixed(1)+" KB":(n/1048576).toFixed(1)+" MB";}
function placeholder(){
  const map={memory:["Keep what matters.","Nothing saved yet. Tell me a memory to keep."],goals:["One small step.","Set an intention and give it room to grow."],identity:["A sense of self.","Your preferences and traits will appear here."],files:["Open something.","Select photos, media, or other files to preview locally."],review:["Nothing waiting.","Any proposed changes will live here until you decide."]};
  const v=map[current]||["A place to begin.","Bring something into focus."];
  return {label:"A quiet space",title:v[0],detail:v[1],empty:true};
}
function render(restoreFocusId){
  const list=items(), total=recordCount(list);
  index=Math.max(0,Math.min(index,Math.max(0,total-1)));
  const localIndex=index-(page?.offset||0);
  const item=focusLoading?{label:"One moment",title:"Bringing things into focus.",detail:"Loading this collection."}
    :focusError?{label:"Let's try again",title:"This collection is unavailable.",detail:focusError,action:"Retry",handler:()=>refresh()}
    :list[localIndex]||placeholder();
  $("focus-title").textContent=titles[current];$("focus-select").value=current;
  $("focus-count").textContent=String(total?index+1:0).padStart(2,"0")+" / "+String(total).padStart(2,"0");
  $("focus-prev").disabled=focusLoading; $("focus-next").disabled=focusLoading;
  const container=$("artifact");container.replaceChildren();container.dataset.kind=current;
  const visual=el("div",undefined,"artifact-visual");
  visual.append(artwork(),el("span",item.label,"visual-caption"));
  if(item.file){
    const {file,url}=item.file;
    if(file.type.startsWith("image/")){const img=el("img");img.src=url;img.alt=file.name;visual.append(img);}
    else if(file.type.startsWith("video/")){const video=el("video");video.src=url;video.controls=true;video.preload="metadata";visual.append(video);}
    else if(file.type.startsWith("audio/")){const audio=el("audio");audio.src=url;audio.controls=true;audio.preload="metadata";visual.append(audio);}
  }
  const body=el("div",undefined,"artifact-body");
  body.append(el("p",item.label,"eyebrow"),el("h3",item.title),el("p",item.detail,"description"));
  const actions=el("div",undefined,"artifact-actions");
  if(item.action)actions.append(action(item.action,item.handler));
  if(item.proposal){
    for(const approve of [true,false])actions.append(action(approve?"Approve change":"Dismiss",async()=>{
      actions.querySelectorAll("button").forEach(b=>b.disabled=true);
      try{await api("/agents/proposals/"+encodeURIComponent(item.proposal.id),"POST",{approve});await refresh();
        showExchange("",approve?"Saved to your space.":"Dismissed. Nothing was changed.");setState("idle","Your choice");
      }catch(e){showExchange("",e.message);setState("error");actions.querySelectorAll("button").forEach(b=>b.disabled=false);}
    },!approve));
  }
  if(item.empty&&["memory","identity","goals"].includes(current)){
    const prefix={memory:"Remember: ",identity:"Identity: ",goals:"Goal: "}[current];
    actions.append(action("Add to your space",()=>{showComposer();$("message").value=prefix;$("message").focus();}));
  }
  if(current==="files"){
    actions.append(action(selectedFiles.length?"Add files":"Choose files",()=>$("file-input").click()));
    if(item.file) actions.append(action("Remove from view",()=>{URL.revokeObjectURL(item.file.url);selectedFiles=selectedFiles.filter(f=>f!==item.file);render();},true));
    const controls=el("div",undefined,"file-tools");
    const filter=el("select");filter.id="file-filter";filter.setAttribute("aria-label","Filter files");
    for(const [value,label] of [["all","All files"],["photos","Photos"],["media","Audio & video"],["files","Documents & other"]]){
      const o=el("option",label);o.value=value;filter.append(o);
    }filter.value=fileFilter;filter.onchange=()=>{fileFilter=filter.value;index=0;render(document.activeElement===filter?filter.id:undefined);};
    const sort=el("select");sort.id="file-sort";sort.setAttribute("aria-label","Sort files");
    for(const [value,label] of [["name","Name A–Z"],["recent","Newest first"]]){const o=el("option",label);o.value=value;sort.append(o);}
    sort.value=fileSort;sort.onchange=()=>{fileSort=sort.value;index=0;render(document.activeElement===sort?sort.id:undefined);};
    controls.append(filter,sort);body.append(controls);
  }
  if(actions.childElementCount)body.append(actions);
  container.append(visual,body);
  // Re-rendering removes the old select. Keep keyboard focus on its replacement.
  if(restoreFocusId)$(restoreFocusId)?.focus();
}
function recordCount(list=items()){
  if(current==="files"||current==="today")return list.length;
  return page?.total||0;
}
async function loadCollection(targetIndex=0, atEnd=false){
  const token=++viewVersion, name=current;
  if(name==="files"){
    page=null;focusLoading=false;focusError="";
    index=atEnd?Math.max(0,items().length-1):targetIndex;render();return;
  }
  const offset=atEnd?-1:Math.floor(targetIndex/PAGE_SIZE)*PAGE_SIZE;
  focusLoading=true;focusError="";render();
  try{
    const result=await api("/workspace/"+name+"?offset="+offset+"&limit="+PAGE_SIZE);
    if(token!==viewVersion)return;
    page=result;
    index=atEnd?Math.max(0,result.total-1):Math.min(targetIndex,Math.max(0,result.total-1));
  }catch(error){
    if(token!==viewVersion)return;
    page=null; index=0; focusError=error.message||"Please try again.";
  }finally{
    if(token===viewVersion){focusLoading=false;render();}
  }
}
function choose(name, atEnd=false){
  current=name;index=0;page=null;focusError="";
  return loadCollection(0,atEnd);
}
function move(delta){
  if(focusLoading)return;
  const next=index+delta, total=recordCount();
  if(next>=0&&next<total){
    if(current==="files"||current==="today"||(page&&next>=page.offset&&next<page.offset+page.rows.length)){
      index=next;render();
    }else loadCollection(next);
    return;
  }
  const nextCollection=(collections.indexOf(current)+delta+collections.length)%collections.length;
  choose(nextCollection,delta===-1);
}
$("focus-prev").addEventListener("click",()=>move(-1));$("focus-next").addEventListener("click",()=>move(1));
$("focus-select").addEventListener("change",e=>choose(e.target.value));
let gesture=null;
$("artifact").addEventListener("pointerdown",e=>{
  if(e.target.closest("button,select,input,video,audio,a"))return;
  gesture={x:e.clientX,y:e.clientY,id:e.pointerId};
});
$("artifact").addEventListener("pointerup",e=>{
  if(!gesture||gesture.id!==e.pointerId)return;
  const dx=e.clientX-gesture.x,dy=e.clientY-gesture.y;gesture=null;
  if(Math.abs(dx)>60&&Math.abs(dx)>Math.abs(dy)*1.5)move(dx<0?1:-1);
});
$("artifact").addEventListener("pointercancel",()=>gesture=null);
$("artifact").addEventListener("keydown",e=>{
  if(e.target!==$("artifact"))return;
  if(e.key==="ArrowRight"||e.key==="ArrowLeft"){e.preventDefault();move(e.key==="ArrowRight"?1:-1);}
});
$("open-picker").addEventListener("click",()=>$("file-input").click());
$("file-input").addEventListener("change",e=>{
  for(const file of e.target.files){
    const url=URL.createObjectURL(file);urls.push(url);
    selectedFiles.push({file,url,category:file.type.startsWith("image/")?"photos":/^(audio|video)\//.test(file.type)?"media":"files"});
  }
  e.target.value="";fileFilter="all";choose("files");
});
window.addEventListener("pagehide",()=>{stopMic(true);stopSpeaking();for(const url of urls)URL.revokeObjectURL(url);});
function refresh(){return loadCollection(index);}
async function loadHealth(){
  try{
    const health=await api("/health");
    mode.disabled=!health.model_configured;
    $("model-availability").textContent=health.model_configured?"Configured. Enable to send your message and the last turn to the model.":"No model configured. Local functions remain available.";
  }catch{
    mode.disabled=true;
    $("model-availability").textContent="Model availability could not be checked. Local functions remain available.";
  }
  if(mode.disabled){mode.checked=false;share.checked=false;}
  updateMode();
}
function updateMode(){
  share.disabled=!mode.checked;
  if(!mode.checked)share.checked=false;
  $("mode-label").textContent=mode.checked?"Model enabled":"Local mode";
}
mode.addEventListener("change",updateMode);
if(!window.speechSynthesis)speak.disabled=true;
speak.addEventListener("change",()=>{if(!speak.checked)stopSpeaking();});
$("open-settings").onclick=()=>{loadHealth();$("preferences").showModal();$("open-settings").setAttribute("aria-expanded","true");if(mic)stopMic(true);};
$("close-settings").onclick=()=>$("preferences").close();
$("preferences").addEventListener("close",()=>$("open-settings").setAttribute("aria-expanded","false"));
$("today-date").textContent=new Intl.DateTimeFormat(undefined,{weekday:"long",day:"numeric",month:"long"}).format(new Date());
render();
refresh();
loadHealth();
