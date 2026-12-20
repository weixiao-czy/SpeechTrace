"use strict";
const $ = id => document.getElementById(id);
const paths = {
 globe:"M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M2 12h20M12 2Q4 12 12 22Q20 12 12 2",
 activity:"M2 12h4l4-9 4 18 4-9h4", history:"M3 11a9 9 0 1 1 2 7M3 4v7h6M12 7v5l4 2",
 terminal:"M3 5h18v14H3zM7 9l3 3-3 3m6 0h4",help:"M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0M9 9a3 3 0 1 1 4 2.8q-1 .5-1 2M12 17h.01",
 plus:"M5 12h14M12 5v14",minus:"M5 12h14", down:"m6 9 6 6 6-6",right:"m9 6 6 6-6 6",x:"M6 6l12 12M6 18 18 6",
 download:"M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5", play:"M6 4.5v15l13-7.5z",pause:"M6 5h4v14H6zM15 5h4v14h-4z",
 headphones:"M3 17v-5a9 9 0 1 1 18 0v5M3 14h4v7H5q-2 0-2-2zM21 14h-4v7h2q2 0 2-2z",
 fit:"M3 9V4h5M3 15v5h5M21 9V4h-5m5 11v5h-5M8 12h8",
 filter:"M3 5h18l-7 8v5l-4 2v-7z", wave:"M2 10v4m4-8v12m4-16v20M14 7v10m4-12v14m4-9v4",
 file:"M5 3h9l5 5v13H5zM14 3v6h5M9 14v2m3-4v6m3-4v2",arrow:"M4 12h16m-5-5 5 5-5 5",
 clock:"M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0M12 6v6l4 2",
 target:"M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M16 12a4 4 0 1 1-8 0 4 4 0 1 1 8 0M12 12h.1",
 trend:"M3 18l7-7 4 3 7-9m-7 0h7v7",check:"M4 12l5 5L20 6",
 list:"M8 5h13M8 12h13M8 19h13M3 5h.2M3 12h.2M3 19h.2",
 light:"M9 17h6c0-3 4-4 4-8a7 7 0 0 0-14 0c0 4 4 5 4 8M10 21h4",
 copy:"M8 8h12v13H8zM4 16V3h12",folder:"M2 6h8l2 2h10v12H2z",
};
const icon = k => `<svg aria-hidden="true" viewBox="0 0 24 24" fill="${['play','pause'].includes(k)?'currentColor':'none'}" stroke="currentColor" stroke-linejoin="round" stroke-linecap="round" stroke-width="1.8"><path d="${paths[k]}"/></svg>`;
document.querySelectorAll("[data-i]").forEach(i=>i.outerHTML=icon(i.dataset.i));
const esc = s => String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"})[c]);
const fmt = x => {
  let ms=Math.max(0,Math.round(x)), ss=Math.floor(ms/1000);
  return String(Math.floor(ss/60)).padStart(2,"0")+":"+String(ss%60).padStart(2,"0")+"."+String(ms%1000).padStart(3,"0");
};
const signed=x=> x==null?"—":(x>0?"+":"")+x;
const pad=i=>String(i+1).padStart(2,"0");
const severity={error:"错误",warning:"警告",info:"提示"};
const badge=e=>`<span class="pill ${e.severity}">${T(severity[e.severity])}</span>`;
let notice, historyItems;
function toast(message){
  clearTimeout(notice);$("toast").textContent=message;$("toast").hidden=false;
  notice=setTimeout(()=>$("toast").hidden=true,4000);
}
async function api(path,body){
  const res=await fetch("/"+path,{method:body?"POST":"GET",headers:{"X-SpeechTrace":document.querySelector('[name=session]').content},body});
  if(!res.ok) throw Error(diagnostic((await res.json().catch(()=>({}))).error) || T("请求失败，请检查文件及本地服务。"));
  if(res.status===204) return;
  return path.startsWith("audio?")?res.arrayBuffer():res.json();
}
let report, waves, stages, stage, selected, playable, position=0, zoom=1, tab="events", config;
let context, source, animation, playTicket=0, buffers=new Map(), loading=false, navigation=0;
const current=()=>stages[stage], events=()=>current().events, offset=()=>$("align").checked?(current().alignment.offset_ms??0):0;
const duration=()=>Math.max(report.reference.duration_ms,current().track.duration_ms-offset());
const playing=()=>!!source;
const pct=ms=>100*ms/duration()+"%";
const readText=(id,text)=>{$(id).textContent=text};
function seek(t,follow=false){
  position=Math.min(duration(),Math.max(t,0));
  readText("elapsed",fmt(position));
  $("cursor").style.left=pct(position);
  if(follow){
    const view=$("scroll"),x=position/duration()*$("plot").clientWidth;
    if(x<view.scrollLeft || x>view.scrollLeft+view.clientWidth-2)view.scrollLeft=x-view.clientWidth*.25;
  }
}
function stop(){
  ++playTicket;
  if(source){source.stop();source.disconnect();source=null;}
  cancelAnimationFrame(animation);
  $("play").innerHTML=icon("play"); $("play").ariaLabel=T("播放");
}
async function play(to=duration()){
  stop();
  if(!playable)return;
  const ticket=playTicket;
  try{
    context ||= new AudioContext();
    await context.resume();
    const index=+$("monitor").value===0?0:stage+1;
    if(!buffers.has(index)){
      const raw=await api("audio?id="+report.id+"&track="+index);
      if(ticket!==playTicket)return;
      const audio=await context.decodeAudioData(raw);
      if(ticket!==playTicket)return;
      buffers.set(index,audio);
    }
    if(ticket!==playTicket)return;
    if(position>=to-1)seek(0,true);
    const buffer=buffers.get(index), start=position, shift=index?offset():0;
    const from=Math.max(0,start+shift), end=Math.min(buffer.duration*1000,to+shift);
    if(end<=from){toast(T("该音轨在此处没有音频。"));return;}
    const speed=parseFloat($("speed").value), now=context.currentTime;
    source=context.createBufferSource();source.buffer=buffer;
    source.playbackRate.value=speed;source.connect(context.destination);
    source.start(now+Math.max(0,-start-shift)/1000/speed,from/1000,(end-from)/1000);
    $("play").innerHTML=icon("pause");$("play").ariaLabel=T("暂停");
    function tick(){
      if(ticket!==playTicket)return;
      const t=start+(context.currentTime-now)*1000*speed;
      seek(Math.min(to,t),true);
      if(t>=to)stop();else animation=requestAnimationFrame(tick);
    }
    tick();
  }catch(e){stop();toast(e.message);}
}
function togglePlay(){if(playing())stop();else play();}
$("play").onclick=togglePlay;
$("speed").onchange=$("monitor").onchange=()=>{if(playing())play();};
document.addEventListener("keydown",ev=>{
  if(ev.code==="Space"&&!$("modal").open&&!$("workbench").hidden&&!ev.target.matches("input,textarea,select,button")){
    ev.preventDefault();togglePlay();
  }
});

// The canvas only covers the visible slice so 32× zoom works without giant bitmaps.
function paint(){
  if(!report||$("workbench").hidden)return;
  const plot=$("plot"), view=$("scroll"), canvas=$("wave"), left=view.scrollLeft;
  const width=view.clientWidth, height=plot.clientHeight, full=plot.clientWidth;
  const ruler=$("ruler").offsetHeight, row=(height-ruler)/2;
  const ratio=window.devicePixelRatio||1, c=canvas.getContext("2d");
  canvas.width=Math.floor(width*ratio);canvas.height=Math.floor(height*ratio);
  Object.assign(canvas.style,{width:width+"px",height:height+"px",left:left+"px"});
  c.scale(ratio,ratio);
  const total=duration(), unit=total/full, rough=unit*79;
  const mag=10**Math.floor(Math.log10(rough)), step=[1,2,5,10].find(k=>k*mag>=rough)*mag;
  c.fillStyle="#fafbfe";c.fillRect(0,0,width,ruler);
  c.fillStyle="#fcfcff";c.fillRect(0,ruler,width,row);
  c.fillStyle="#fbfefd";c.fillRect(0,ruler+row,width,row);
  c.fillStyle="#e6ebf3"; c.fillRect(0,ruler+row,width,1);
  let ticks="";
  for(let j=Math.floor(left*unit/step);j*step<total;j++){
    const t=j*step,x=Math.round(t/unit-left);
    if(x>width+32)break;
    c.fillStyle="#ebeff6";c.fillRect(x,ruler,1,height-ruler);
    for(let k=0;k<5;k++){
      const h=k===0?7:4;c.fillStyle="#c9d0df";c.fillRect(Math.round(x+k*step/unit/5),ruler-h,1,h);
    }
    if(t/unit<full-22)ticks+=`<span style="left:${pct(t)}">${+(t/1000).toFixed(4)}s</span>`;
  }
  $("ruler").innerHTML=ticks;
  [0,stage+1].forEach((n,i)=>{
    const data=waves[n], track=i?current().track:report.reference, slide=i?offset():0;
    const center=ruler+row*(i+.5), scale=data.length/track.duration_ms;
    c.fillStyle=i?"#afe5df":"#c5cdfc";c.fillRect(0,center,width,1);
    c.fillStyle=i?"#0eb5a4":"#5265f5";
    const stride=2;
    for(let x=0;x<width;x+=stride){
      const a=((left+x)*unit+slide)*scale, b=a+stride*unit*scale;
      if(b<0||a>=data.length) continue;
      let peak=0;
      for(let k=Math.max(0,Math.floor(a));k<Math.min(data.length,Math.ceil(b));k++)peak=Math.max(peak,data[k]);
      const h=Math.max(.6,Math.min(1,(peak/200)**.68)*row*.42);
      c.fillRect(x,center-h,1.55,h*2);
    }
  });
}
function marks(){
  $("regions").innerHTML=events().map((e,i)=>{
    if(["low_confidence","mismatch"].includes(e.kind)&&e.end_ms-e.start_ms>=report.reference.duration_ms*.98)return "";
    return `<button title="${esc(T(e.title))} · ${fmt(e.start_ms)}" data-event="${i}" class="region ${e.severity} ${selected===i?"selected":""}" style="left:${pct(e.start_ms)};width:${pct(e.end_ms-e.start_ms)}"><span class="flag">${pad(i)}</span></button>`;
  }).join("");
}
function setZoom(z){
  zoom=Math.max(1,Math.min(32,z));$("plot").style.width=zoom*100+"%";
  readText("scale",zoom+"×");$("minus").disabled=zoom===1;$("plus").disabled=zoom===32;
  paint();marks();seek(position);
  const view=$("scroll");
  const left=position/duration()*$("plot").clientWidth-view.clientWidth*.45;
  view.scrollTo({left,behavior:"instant"});
  paint();
}
$("minus").onclick=()=>setZoom(zoom/2);
$("plus").onclick=()=>setZoom(zoom*2);
$("fit").onclick=()=>setZoom(1);
$("align").onchange=()=>{
  stop();readText("length",fmt(duration()));setZoom(zoom);
};
$("scroll").onscroll=paint;
new ResizeObserver(paint).observe($("scroll"));
$("plot").onclick=ev=>{
  const hit=ev.target.closest("[data-event]");
  if(hit){choose(+hit.dataset.event);return;}
  const bounds=$("plot").getBoundingClientRect(), resume=playing();
  stop();seek((ev.clientX-bounds.left)/bounds.width*duration());if(resume)play();
};
function choose(i){
  stop();selected=i;tab="events";
  $("filter").value="";seek(events()[i].start_ms,true);results();marks();
}
function render(keepView=false){
  const info=current(), a=info.alignment, compensated=a.offset_ms!=null;
  $("align").disabled=!compensated;
  if(!keepView)$("align").checked=compensated;
  $("play").disabled=!playable;
  $("monitor").options[1].text=stage===stages.length-1?T("采集音频"):T("中间音频");
  $("monitor").disabled=$("speed").disabled=!playable;
  readText("length",fmt(duration()));readText("count",events().length);
  $("tracklabels").innerHTML=[report.reference,info.track].map((t,i)=>`<div class="track" title="${esc(trackName(report,t.name))} · ${fmt(t.duration_ms)}">
    <div class="label-title">${icon("wave")}${i?(stage===stages.length-1?T("采集音频"):T("中间音频")):T("参考音频")}</div>
    <small>${t.sample_rate/1000} kHz · ${channels(t.channels)}</small></div>`).join("");
  $("metrics").innerHTML=[
    ["clock",T("起始偏移"),signed(a.offset_ms),"ms",T("正数表示采集晚于参考。偏移补偿仅平移起点。")],
    ["target",T("对齐置信度"),compensated?(a.confidence*100).toFixed(1):"—","%",T("局部相关性与匹配覆盖率的综合评分，非统计概率。")],
    ["activity",T("时间抖动"),a.jitter_ms??"—","ms",T("局部偏移去除趋势后的均方根误差。")],
    ["trend",T("时钟漂移"),signed(a.drift_ppm),"ppm",T("根据匹配点估计的相对时钟偏差。")]
  ].map(([ic,name,value,unit,note],i)=>`<div class="metric" title="${note}">${icon(ic)}${name}<strong class="${i===1&&a.confidence>.8?"success":""}">${value}<small>${value==="—"?"":unit}</small></strong></div>`).join("");
  const notes=[];
  if(!playable)notes.push(T("此报告仅保存了波形摘要，无法回听。"));
  if(report.lead_in_ms)notes.push(T("回环采集包含 200 ms 前导静音，起始偏移不能直接作为硬件延迟。"));
  if(stages.length>1)notes.push(T("当前对比轨")+" · "+info.track.name);
  readText("playnote",notes.join(" "));$("playnote").hidden=!notes.length;
  if(!keepView)setZoom(1);
  results();
}

function highlighted(diff,side){
  let html="",p=0;
  const chars=Array.from(diff[side]);
  for(const change of diff.changes){
    const span=change[side+"_span"];
    if(!span)continue;
    html+=esc(chars.slice(p,span[0]).join(""))+`<mark class="${side==="capture"?"add":""}">${esc(chars.slice(...span).join(""))}</mark>`;
    p=span[1];
  }
  return html+esc(chars.slice(p).join(""));
}
function results(){
  const holder=$("resultbody"), detail=$("detail"), rows=events(), f=$("filter").value;
  document.querySelectorAll("[data-tab]").forEach(b=>b.classList.toggle("current",b.dataset.tab===tab));
  $("filterbox").hidden=tab!=="events";
  if(tab==="text"){
    const d=report.transcript;
    holder.innerHTML=d?`<div class="transcript"><h3>${T("参考转写")}</h3><p>${highlighted(d,"reference")||T("（空）")}</p><h3>${T("采集转写")}</h3><p>${highlighted(d,"capture")||T("（空）")}</p></div>`:
      `<div class="empty">${icon("file")}${T("本次未提供转写。新建诊断时可填写两侧文本。")}<br><button class="link" id="retry">${T("新建诊断")}</button></div>`;
    if(!d)$("retry").onclick=newJob;
    detail.innerHTML=`<h2>${T("转写差异")}</h2>${d?`<h3>${T("缺少")} ${d.missing} · ${T("新增")} ${d.added} · ${T("替换")} ${d.replaced}</h3>
      <p>${d.model?T("本地 Whisper")+" · "+esc(T(d.model)):T("手动提供的转写")} · ${T("按中文字、英文词比较，忽略标点和大小写。只比较首尾两轨。")}</p>
      ${d.changes.map(c=>c.start_ms!=null?`<p><button class="link" data-seek="${c.start_ms}">${icon("target")}${fmt(c.start_ms)} · ${esc(c.reference.slice(0,30))}</button></p>`:"").join("")}`:""}
      <p class="tip"><b>${T("判读提示")}</b>${T("模型可能补全缺失的声音，也可能漏识完整语音。请结合波形与试听核对。")}</p>`;
    return;
  }
  if(tab==="stages"){
    holder.innerHTML=`<div class="stage muted"><span>${T("对比轨")}</span><span>${T("起始偏移")}</span><span>${T("置信度")}</span><span>${T("异常")}</span></div>`+
      stages.map((s,i)=>`<button class="stage ${stage===i?"current":""}" data-stage="${i}"><span class="ellipsis" title="${esc(trackName(report,s.track.name))}">${i+1} · ${esc(trackName(report,s.track.name))}</span><span>${signed(s.alignment.offset_ms)} ms</span><span>${(s.alignment.confidence*100).toFixed(1)}%</span><span>${s.events.length}${english()?"":" 处"}</span></button>`).join("");
    const first=stages.findIndex(s=>s.events.length);
    detail.innerHTML=`<h2>${T("链路分析")}</h2><h3>${first<0?T("各阶段均未检出异常"):stages.length===1?T("仅有首尾两轨"):english()?"First event at stage "+(first+1):"第 "+(first+1)+" 条对比轨首次检出异常"}</h3>
     <p>${T("点击对比轨查看它与参考音频的差异。所有音频统一为 16 kHz 单声道进行分析。")}</p>
     <p class="tip">${stages.length===1?T("缺少中间轨时无法确定问题出在采集、重采样还是分段。新建诊断时可按顺序添加。"):T("首次出现异常的位置可用于缩小排查范围。相邻阶段的设置与日志仍需核对。")}</p>`;
    return;
  }
  const visible=rows.map((e,i)=>i).filter(i=>!f||rows[i].severity===f);
  if(!visible.includes(selected))selected=visible[0];
  holder.innerHTML=visible.length?`<div class="event tablehead"><span>${T("编号")}</span><span>${T("事件类型")}</span><span>${T("开始时间")}</span><span>${T("持续时间")}</span><span>${T("级别")}</span><span></span></div>`+
    visible.map(i=>{
      const e=rows[i];
      return `<button data-event="${i}" class="event ${selected===i?"active":""}"><span class="num">${pad(i)}</span><strong>${esc(T(e.title))}</strong>
      <span class="tm">${fmt(e.start_ms)}</span><span>${e.end_ms>e.start_ms?+(e.end_ms-e.start_ms).toFixed(2)+" ms":"—"}</span>${badge(e)}${icon("right")}</button>`;
    }).join(""):`<div class="empty">${icon("check")}${rows.length?T("筛选后没有匹配的事件"):T("未检出明显异常")}</div>`;
  const e=rows[selected];
  detail.innerHTML=`<h2 class="flex">${T("事件详情")}<span class="space"></span>${e&&playable?`<button class="link" id="excerpt">${icon("headphones")}${T("试听片段")}</button>`:""}</h2>`+
   (e?`<div class="flex"><h3>${esc(T(e.title))}</h3>${badge(e)}</div>
   <div class="time">${fmt(e.start_ms)} – ${fmt(e.end_ms)}</div><p>${esc(diagnostic(e.detail))}</p>
   <p class="tip"><b>${icon("light")} ${T("排查建议")}</b>${esc(T(e.advice))}</p>`:
   `<p>${rows.length?T("请切换事件级别查看其他结果。"):T("当前轨道未发现明显的静音替换、片段缺失或削波。仍可结合转写和听感复核。")}</p>`);
  if($("excerpt"))$("excerpt").onclick=()=>{
    const shift=+$("monitor").value===0?0:(current().alignment.offset_ms??0)-offset();
    seek(e.start_ms+shift-600,true);play(Math.min(duration(),e.end_ms+shift+600));
  };
  marks();
}
$("detail").onclick=ev=>{
  const b=ev.target.closest("[data-seek]");
  if(b){stop();if(stage!==stages.length-1){stage=stages.length-1;render();}seek(+b.dataset.seek,true);}
};
$("resultbody").onclick=ev=>{
  const hit=ev.target.closest("[data-event]"), s=ev.target.closest("[data-stage]");
  if(hit)choose(+hit.dataset.event);
  if(s){stop();stage=+s.dataset.stage;position=0;selected=0;$("filter").value="";tab="events";render();}
};
document.querySelectorAll("[data-tab]").forEach(b=>b.onclick=()=>{tab=b.dataset.tab;results();});
$("filter").onchange=results;
function workspace(){
  $("workbench").hidden=false;$("archive").hidden=true;$("work").classList.add("current");$("history").classList.remove("current");
  $("export").parentNode.hidden=false;$("export").disabled=false;
  readText("heading",T("音频对齐诊断"));$("demo").hidden=report.source!=="demo";
  $("subtitle").innerHTML=`<div class="subline">${icon("file")}<span>${esc(report.reference.name)}</span>${icon("arrow")}<span>${esc(trackName(report,report.capture.name))}</span></div>`;
  render();
}
function loadJob(data){
  navigation++;stop();buffers.clear();
  ({report,waves,playable}=data);
  stages=[...report.intermediate, {track:report.capture,events:report.events,alignment:report.alignment}];
  stage=stages.length-1;selected=0;position=0;tab="events";$("filter").value="";$("monitor").value="1";
  workspace();
}
async function openJob(id="demo"){
  const ticket=++navigation;
  try{
    const data=await api("report?id="+encodeURIComponent(id));
    if(ticket===navigation)loadJob(data);
  }
  catch(e){toast(e.message);if(!report)readText("subtitle",e.message);}
}
$("work").onclick=()=>{navigation++;if($("workbench").hidden){if(report)workspace();else openJob();}};
document.querySelector(".brand").onclick=ev=>{ev.preventDefault();$("work").click();};
$("history").onclick=async()=>{
  const ticket=++navigation;
  try{
    stop();const list=await api("reports");
    if(ticket!==navigation)return;
    showHistory(list);
  }catch(e){toast(e.message);}
};
function showHistory(list){
    historyItems=list;
    $("workbench").hidden=true;$("archive").hidden=false;$("work").classList.remove("current");$("history").classList.add("current");
    $("export").parentNode.hidden=true;$("demo").hidden=true;
    readText("heading",T("历史报告"));readText("subtitle",english()?`${list.length} local report${list.length===1?"":"s"} · Shared with MCP`:"共 "+list.length+" 份本地报告 · 与 MCP 共享");
    $("archive").innerHTML=`<div class="panel"><div class="hist head"><span>${T("诊断名称")}</span><span>${T("时间")}</span><span>${T("偏移")}</span><span>${T("异常")}</span><span>${T("置信度")}</span><span></span></div>${list.map(r=>
      `<button class="hist" data-job="${r.id}"><span class="ellipsis">${esc(r.label)}<small class="ellipsis">${esc(trackName(r,r.capture))} · ${{mcp:"MCP",loopback:T("回环"),files:T("文件")}[r.source]}</small></span><span>${esc(r.created.slice(0,16).replace("T"," "))}</span><span>${signed(r.offset_ms)} ms</span><span>${r.events}${english()?"":" 处"}</span><span>${(r.confidence*100).toFixed(1)}%</span>${icon("right")}</button>`
    ).join("")||`<div class="empty">${T("还没有历史报告。新建诊断后，结果会保存在本机。")}</div>`}</div>
    <div class="flex"><button class="link" data-job="demo">${icon("activity")}${T("查看模拟示例")}</button><span class="space"></span><button id="compare" class="link">${icon("trend")}${T("版本对比")}</button><button id="refresh" class="link">${icon("history")}${T("刷新报告")}</button></div>
    <p class="note">${T("存储位置")} · ${esc(config?.storage)}</p>`;
    $("refresh").onclick=$("history").onclick;
    $("compare").onclick=()=>comparison(list);
}
$("archive").onclick=ev=>{const btn=ev.target.closest("[data-job]");if(btn)openJob(btn.dataset.job);};
function comparison(list){
  const groups=new Map();
  for(const r of list){
    if(!r.reference_key)continue;
    if(!groups.has(r.reference_key))groups.set(r.reference_key,[]);
    groups.get(r.reference_key).push(r);
  }
  const eligible=list.filter(r=>groups.get(r.reference_key)?.length>1);
  if(!eligible.length){
    modal(T("版本对比"),`<p class="copy">${T("尚未找到使用相同参考音频的两份报告。请用同一个参考文件分别对两个版本做诊断，然后在这里比较。")}</p>`);
    return;
  }
  const options=items=>items.map(r=>`<option value="${r.id}">${esc(r.label)} · ${esc(r.created.slice(0,19).replace("T"," "))} · ${r.id.slice(0,6)}</option>`).join("");
  modal(T("版本对比"),`<p class="copy">${T("仅列出参考音频一致的诊断，比较每次的最终采集轨。")}</p>
    <label class="field">${T("待测版本")}<select id="candidate">${options(eligible)}</select></label>
    <label class="field">${T("基线版本")}<select id="baseline"></select></label>
    <div id="diff"></div>`);
  let seq=0;
  const compare=async()=>{
    const token=++seq;
    try{
      const data=await api("compare?baseline="+$("baseline").value+"&candidate="+$("candidate").value);
      if(seq!==token||!$("diff"))return;
      $("diff").innerHTML=`<table><thead><tr><th>${T("指标")}</th><th>${T("基线")}</th><th>${T("待测")}</th><th>${T("变化")}</th></tr></thead>
        <tbody>${data.metrics.map(m=>`<tr><td>${esc(T(m.label))}${english()?" (":"（"}${esc(T(m.unit))}${english()?")":"）"}</td><td>${m.before??"—"}</td><td>${m.after??"—"}</td><td>${signed(m.delta)}</td></tr>`).join("")}</tbody></table>
        <p class="copy">${T("变化为待测值减去基线值，置信度变化以百分点计。")} ${esc(data.notes.map(T).join(english()?" ":""))}</p>`;
    }catch(e){if($("diff"))readText("diff",e.message);}
  };
  $("candidate").onchange=()=>{
    const c=eligible.find(r=>r.id===$("candidate").value);
    $("baseline").innerHTML=options(groups.get(c.reference_key).filter(r=>r.id!==c.id));
    compare();
  };
  $("baseline").onchange=compare;$("candidate").onchange();
}
function modal(title,html){
  stop();document.querySelector("#modal h2").textContent=title;$("modalbody").innerHTML=html;
  $("modal").showModal();$("modal").scrollTop=0;
}
$("close").onclick=()=>$("modal").close();
$("modal").oncancel=e=>{if(loading)e.preventDefault();};
function newJob(){
  const models=config?.models||[];
  modal(T("新建诊断"),`<form id="job">
    <div class="choices"><button type="button" id="files" class="active">${icon("folder")}${T("文件对比")}</button><button id="loop" type="button">${icon("wave")}${T("WASAPI 回环")}</button></div>
    <label class="field">${T("诊断名称（可选）")}<input name="label" maxlength="80" placeholder="${T("例如，降噪开启 · v1.2")}"></label>
    <label class="field">${T("参考音频")}<input type="file" name="reference" required accept=".wav,.flac,.mp3,.ogg"></label>
    <div id="second"><label class="field">${T("采集音频")}<input name="capture" type="file" required accept=".wav,.flac,.mp3,.ogg"></label>
    <p class="note">${T("支持 WAV、FLAC、MP3 和 OGG。单个文件最长 5 分钟，最大 64 MB，总计最多 160 MB。")}</p>
    <details><summary>${T("添加中间轨（可选，按处理顺序）")}</summary>
    <p class="note">${T("最多三条，例如重采样、缓冲和分段后分别导出的音频。")}</p>
    ${[0,1,2].map(i=>`<label class="field">${T("中间轨")} ${i+1}<input type="file" name="stage${i}" accept=".wav,.flac,.mp3,.ogg"></label>`).join("")}</details></div>
    <div id="output" hidden>
    <label class="field">${T("播放设备")}<select name="device"></select></label>
    <p class="note" id="deviceinfo"></p>
    <label class="field"><input type="checkbox" name="confirm" value="yes"> ${T("我确认播放参考音频，并采集该设备此时的全部系统输出。请先暂停其他应用的声音，最长 120 秒。")}</label></div>
    <details><summary>${T("转写对比（可选）")}</summary>
    ${models.length?`<label class="field">${T("识别方式")}<select id="model" name="model"><option value="">${T("手动输入转写")}</option>${models.map(m=>`<option value="${esc(m)}">${T("离线 Whisper")} · ${esc(m)}</option>`).join("")}</select></label>`:""}
    <div id="manual"><label class="field">${T("参考转写")}<textarea name="reference_text" rows="2" maxlength="20000"></textarea></label>
    <label class="field">${T("采集转写")}<textarea name="capture_text" rows="2" maxlength="20000"></textarea></label></div></details>
    <p class="note">${T("诊断报告、波形摘要和转写将保存在本机，可由 MCP 读取。")}</p>
    <label class="field"><input type="checkbox" name="keep" value="yes"> ${T("额外保存 16 kHz 单声道音频副本，供历史回听")}</label>
    <div id="problem" class="problem" role="alert"></div>
    <div class="form-end"><button type="button" id="cancel" class="btn">${T("取消")}</button><button class="btn primary" id="run">${T("开始诊断")}</button></div>
    </form>`);
  const form=$("job"), fields=form.elements;
  localizePickers(form);
  let loop=false;
  if($("model"))$("model").onchange=()=>{$("manual").hidden=!!$("model").value;};
  $("cancel").onclick=$("close").onclick;
  async function mode(isLoop){
    loop=isLoop;$("files").classList.toggle("active",!loop);$("loop").classList.toggle("active",loop);
    $("second").hidden=loop;$("output").hidden=!loop;
    fields.capture.required=!loop;fields.confirm.required=loop;$("run").disabled=loop;
    readText("run",loop?T("播放并诊断"):T("开始诊断"));readText("problem","");
    if(loop){
      readText("deviceinfo",T("正在查找输出设备…"));
      try{
        const devices=await api("outputs");
        if(!loop||form!==$("job"))return;
        fields.device.innerHTML=devices.map(d=>`<option value="${esc(d.id)}" ${d.default?"selected":""}>${esc(d.name)}${d.default?" · "+T("默认"):""}</option>`).join("");
        readText("deviceinfo",devices.length?T("仅使用系统回环，不调用麦克风。"):T("未找到可用设备，请检查系统音频设置。"));
        $("run").disabled=!devices.length;
      }catch(e){if(loop&&form===$("job"))readText("deviceinfo",e.message);}
    }
  }
  $("files").onclick=()=>mode(false);$("loop").onclick=()=>mode(true);
  form.onsubmit=async ev=>{
    ev.preventDefault();if(loading)return;
    const data=new FormData(form);data.set("mode",loop?"loopback":"files");
    for(const [key,v] of [...data]){
      if(v instanceof File&&(!v.name||(loop&&key!=="reference")))data.delete(key);
    }
    loading=true;readText("problem","");
    const controls=[...form.querySelectorAll("input,button,select,textarea"),$("close")];
    controls.forEach(b=>b.disabled=true);readText("run",loop?T("正在回环测试…"):T("正在分析…"));
    try{
      const response=await api("diagnose",data);$("modal").close();loadJob(response);
    }catch(e){readText("problem",e.message);}
    finally{loading=false;controls.forEach(b=>b.disabled=false);readText("run",loop?T("播放并诊断"):T("开始诊断"));}
  };
}
$("new").onclick=newJob;

$("connect").onclick=async()=>{
  try{config=await api("config");}catch(e){toast(e.message);return;}
  modal(T("MCP 接入"),`<p class="copy">${T("使用本机 stdio 服务，按需启动。请填入允许读取音频的本地目录，将下方片段加入 Codex 的 config.toml 或兼容客户端配置。")}</p>
   <label class="field">${T("音频输入目录")}<input id="root" spellcheck="false" value="${esc(config.root)}"></label>
   <div class="field choices"><button class="active" id="toml">Codex · TOML</button><button id="json">MCP · JSON</button></div>
   <pre id="snippet"></pre><p class="copy">${T("仅限制音频输入目录。客户端也可读取本机全部 SpeechTrace 报告，包括文件名和转写文本。请只接入可信客户端。")}</p>
   <div class="form-end"><button class="btn primary" id="copy">${icon("copy")}${T("复制配置")}</button></div>`);
  let toml=true;
  const update=()=>{
    $("toml").classList.toggle("active",toml);$("json").classList.toggle("active",!toml);
    const command=config.command,args=[...config.args,"--root",$("root").value.trim()];
    readText("snippet",toml?`[mcp_servers.speechtrace]\ncommand = ${JSON.stringify(command)}\nargs = ${JSON.stringify(args)}`:
      JSON.stringify({mcpServers:{speechtrace:{command,args}}},null,2));
  };
  $("root").oninput=update;$("toml").onclick=()=>{toml=true;update();};$("json").onclick=()=>{toml=false;update();};update();
  $("copy").onclick=async()=>{
    try{await navigator.clipboard.writeText($("snippet").textContent);readText("copy",T("已复制"));}
    catch{readText("copy",T("请手动复制上方配置"));}
  };
};
$("help").onclick=()=>modal(T("使用帮助"),`<div class="copy help">
  <h3>${T("准备同一段声音")}</h3>${T("新建诊断，选择原始音频和同一内容的录制结果。也可以选择 WASAPI 回环，在本机播放并采集。不要使用纯音或长时间重复的音乐测试偏移。")}
  <h3>${T("对齐与回听")}</h3>${T("偏移为正表示采集晚于参考。偏移补偿只平移起点，保留局部错位。点击波形可跳转，空格键播放或暂停，耳机菜单切换音轨。异常时间以参考轨为准。")}
  <h3>${T("判断发生在哪一步")}</h3>${T("可在文件对比中依次加入中间轨，在链路分析中切换。诊断只反映可观测的信号变化。报告中的抖动反映匹配点残差，不代表设备回调时间。")}
  <h3>${T("隐私和存储")}</h3>${T("默认仅保存诊断数据、波形摘要和转写，可勾选额外保存音频副本。原始文件保持不变。导出的报告不包含音频。")}
  </div><div class="form-end"><button id="example" class="btn">${T("打开模拟示例")}</button></div>`);
$("modalbody").addEventListener("click",e=>{if(e.target.id==="example"){$("modal").close();openJob();}});
function printable(r){
  const label=esc(r.source==="demo"?T(r.label):r.label);
  const tr=r.transcript;
  return `<!doctype html><html lang="${language}"><meta charset="utf-8"><title>SpeechTrace · ${label}</title>
  <style>body{font:15px/1.7 "Segoe UI","Microsoft YaHei",sans-serif;max-width:860px;margin:36px auto;padding:0 22px;color:#171a21;overflow-wrap:anywhere}h2{border-bottom:2px solid #222;padding-bottom:5px;margin:32px 0 10px;font-size:20px}h3{font-size:16px}section{break-inside:avoid}small{color:#444}p{margin:6px 0}mark{background:#ffddde}.add{background:#c7f6e7}</style>
  <h1>${T("音频对齐诊断")} · ${label}</h1><small>SpeechTrace ${r.version} · ${esc(r.created)} · ${r.id}</small>
  <p>${{demo:T("模拟示例"),files:T("文件对比"),loopback:T("WASAPI 回环 · 含 200 ms 前导静音"),mcp:T("MCP 文件对比")}[r.source]} · ${T("参考音频")} ${esc(r.reference.name)} · ${r.reference.sample_rate} Hz · ${fmt(r.reference.duration_ms)}</p>
  <p>${T("以参考时间为准，偏移为正表示采集较晚。抖动反映局部偏移的残差。内部处理的具体原因仍需结合应用日志核对。")}</p>
  ${stages.map((s,i)=>`<h2>${i+1}. ${esc(trackName(report,s.track.name))}</h2>
  <p>${s.track.sample_rate} Hz · ${s.track.channels} ${T("声道")} · ${fmt(s.track.duration_ms)} · ${T("分析采样率")} ${r.analysis_rate} Hz</p>
  <p>${T("起始偏移")} ${signed(s.alignment.offset_ms)} ms　${T("置信度")} ${(s.alignment.confidence*100).toFixed(1)}%　${T("抖动")} ${s.alignment.jitter_ms??"—"} ms　${T("漂移")} ${signed(s.alignment.drift_ppm)} ppm</p>
  ${s.events.map(e=>`<section><h3>${fmt(e.start_ms)} – ${fmt(e.end_ms)} · ${T(severity[e.severity])} · ${esc(T(e.title))}</h3><p>${esc(diagnostic(e.detail))}</p><p>${T("建议")}　${esc(T(e.advice))}</p></section>`).join("")||T("未检出明显异常")}`).join("")}
  ${tr?`<h2>${T("转写差异")}</h2><p>${T("缺少")} ${tr.missing} · ${T("新增")} ${tr.added} · ${T("替换")} ${tr.replaced}</p><p>${T("参考")}　${highlighted(tr,"reference")}</p><p>${T("采集")}　${highlighted(tr,"capture")}</p>`:""}</html>`;
}
$("export").onclick=()=>{$("exports").hidden=!$("exports").hidden;};
document.addEventListener("click",ev=>{
  if(!ev.target.closest("#export"))$("exports").hidden=true;
  const kind=ev.target.dataset.export;
  if(!kind)return;
  const html=kind==="html";
  const url=URL.createObjectURL(new Blob([html?printable(report):JSON.stringify(report,null,2)],{type:html?"text/html;charset=utf-8":"application/json"}));
  const a=document.createElement("a");a.href=url;a.download="SpeechTrace-"+report.id.slice(0,8)+"."+kind;a.click();setTimeout(()=>URL.revokeObjectURL(url),5000);
});
let online = true;
function connection(connected) {
  online = connected;
  $("status").innerHTML = online ? "<b></b>" + T("本地运行") : T("服务断开");
}
const localizeShell = bindShell();
localizeShell();
$("language").onclick = async () => {
  const button = $("language");
  button.disabled = true;
  language = english() ? "zh-CN" : "en";
  localizeShell();
  connection(online);
  $("toast").hidden = true;
  $("play").ariaLabel = T(playing() ? "暂停" : "播放");
  if (!$("archive").hidden) showHistory(historyItems);
  else if (report) {
    readText("heading", T("音频对齐诊断"));
    render(true);
    marks();
  }
  try {
    await api("language?value=" + language, new URLSearchParams());
  } catch {
    toast(T("语言偏好无法保存。"));
  } finally {
    button.disabled = false;
  }
};

setInterval(()=>api("ping").then(()=>connection(true)).catch(()=>connection(false)),20000);
api("config").then(data=>config=data).catch(e=>toast(e.message));
openJob();
