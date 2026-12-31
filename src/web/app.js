"use strict";
const $=id=>document.getElementById(id);
const session=document.querySelector('meta[name="session"]').content;
const headers={"X-StarAudit-Session":session};
let current=null;
const put=(id,value)=>{$(id).textContent=value??"—"};
const fmt=n=>typeof n==="number"?n.toLocaleString("en-US"):"—";
function status(message,error=false){put("status",message);$("status").classList.toggle("error",error)}
function draw(){
 if(!current)return;
 const canvas=$("chart"),w=canvas.clientWidth,h=canvas.clientHeight,scale=window.devicePixelRatio||1;
 if(!w||!h)return;
 canvas.width=w*scale;canvas.height=h*scale;
 const ctx=canvas.getContext("2d");ctx.scale(scale,scale);
 const entries=Object.entries(current.daily), dates=entries.map(e=>Date.parse(e[0]+"T00:00:00Z")),values=entries.map(e=>e[1]);
 const max=Math.max(1,...values),left=38,bottom=h-18,top=10,plotW=w-left-8,plotH=bottom-top;
 ctx.font="11px Segoe UI";ctx.fillStyle="#91a1b3";ctx.strokeStyle="#283344";ctx.lineWidth=1;
 for(let i=0;i<=4;i++){let y=bottom-i*plotH/4;ctx.beginPath();ctx.moveTo(left,y);ctx.lineTo(w-8,y);ctx.stroke();ctx.fillText(String(Math.round(max*i/4)),2,y+4)}
 if(!entries.length){ctx.fillText(current.detail_available===false?"Dated star details unavailable":"No observed stars",left+15,h/2);return}
 let days=Math.max(1,Math.round((dates.at(-1)-dates[0])/86400000)+1),barWidth=Math.max(2,Math.min(18,plotW/days*.75));
 for(let i=0;i<entries.length;i++){const pos=(dates[i]-dates[0])/86400000, x=left+(pos+.5)*plotW/days, bh=values[i]/max*plotH;ctx.fillStyle=entries[i][0]===current.peak_day?"#f6b85f":"#5de1b8";ctx.fillRect(x-barWidth/2,bottom-bh,barWidth,bh)}
}
function gauge(){
 const canvas=$("gauge"),ctx=canvas.getContext("2d");ctx.clearRect(0,0,220,220);
 ctx.lineWidth=12;ctx.lineCap="round";ctx.strokeStyle="#283344";ctx.beginPath();ctx.arc(110,110,85,-Math.PI/2,Math.PI*1.5);ctx.stroke();
 if(current.score!==null&&current.score>0){ctx.strokeStyle="#5de1b8";ctx.beginPath();ctx.arc(110,110,85,-Math.PI/2,-Math.PI/2+Math.PI*2*current.score/100);ctx.stroke()}
}
function setExports(enabled){for(const b of document.querySelectorAll("[data-export],#print"))b.disabled=!enabled}
function render(r){
 if(!r){current=null;put("source","READY");put("repository","No audit yet");setExports(false);return}
 current=r;setExports(true);put("source",r.source.startsWith("Synthetic")?"SYNTHETIC DEMO":r.detail_available===false?"PUBLIC METADATA ONLY":"LIVE DATA");
 put("repository",r.repository);put("timestamp","Analyzed "+new Date(r.generated_at).toLocaleString());
 put("observed",fmt(r.observed));put("coverage",r.coverage===null?"Detailed coverage unavailable":r.coverage+"% of reported total");
 put("total",fmt(r.total_stars));put("peak",fmt(r.peak_count));put("peak-day",r.peak_day||(r.detail_available===false?"Token required":"No dated stars"));put("enriched",fmt(r.enriched));
 put("score",r.score);put("score-coverage",r.available_points+" / 100 indicator weight available");
 put("chart-description",r.peak_share===null?"Dated star details unavailable":r.peak_share+"% of observed stars on the peak day");let days=Object.keys(r.daily);put("first",days[0]||"");put("last",days.at(-1)||"");
 const container=$("signal-list");container.replaceChildren();
 for(const s of r.signals){let row=document.createElement("div");row.className="signal";let desc=document.createElement("div");let label=document.createElement("strong");label.textContent=s.label;let p=document.createElement("p");p.textContent=s.description;desc.append(label,p);let bar=document.createElement("progress");bar.className="bar";bar.max=s.maximum;bar.value=s.points??0;bar.setAttribute("aria-label",s.label);let points=document.createElement("div");points.className="points";points.textContent=s.points===null?"N/A":s.points+" / "+s.maximum;row.append(desc,bar,points);container.append(row)}
 const warnings=$("warnings");warnings.replaceChildren();for(const warning of r.warnings){let li=document.createElement("li");li.textContent=warning;warnings.append(li)}
 draw();gauge();
}
async function request(path,options={}){
 const response=await fetch(path,{...options,headers:{...headers,...options.headers}});
 if(!response.ok){let msg="Request failed ("+response.status+")";try{msg=(await response.json()).error||msg}catch{}throw Error(msg)}
 return response;
}
async function audit(mode){
 $("run").disabled=$("demo").disabled=true;
 status(mode==="live"?"Reading authorized GitHub data…":"Loading synthetic demo…");
 try{const response=await request("/api/audit",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({mode,repository:$("repo").value,limit:Number($("limit").value),profiles:Number($("profiles").value),token:mode==="live"?$("token").value.trim():undefined})});const r=await response.json();render(r);status(r.detail_available===false?"Public total retrieved. Add an authorized token for dated stars and profile analysis.":"Analysis complete. Results remain local and aggregate.")}
 catch(error){status(error.message+(current?" Previous result shown; this audit did not complete.":""),true)}finally{$("run").disabled=$("demo").disabled=false}
}
$("audit-form").addEventListener("submit",e=>{e.preventDefault();audit("live")});
$("demo").addEventListener("click",()=>audit("demo"));
$("print").addEventListener("click",()=>window.print());
for(const button of document.querySelectorAll("[data-export]"))button.addEventListener("click",async()=>{
 const type=button.dataset.export;try{const response=await request("/export/"+type);const url=URL.createObjectURL(await response.blob());const a=document.createElement("a");a.href=url;a.download=type==="csv"?"staraudit-timeline.csv":"staraudit."+type;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}catch(e){status(e.message,true)}
});
window.addEventListener("resize",draw);
setExports(false);
request("/api/result").then(r=>r.json()).then(render).catch(e=>status(e.message,true));
