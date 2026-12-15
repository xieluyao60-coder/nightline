// Generate a chart from the public, scored receipts. This is not a Sentry screenshot.
"use strict";
const fs = require("node:fs");
const data = require("./docs/pairs.json");
const names = ["Qwen3 · 0.6B", "SmolLM2 · 135M", "SmolLM2 · 360M", "Lille · 130M",
  "Qwen2.5 · 0.5B", "Qwen3.5 · 0.8B", "Granite 4.0 H · 1B", "Danube2 · 1.8B", "Qwen3 · 1.7B"];
const s = [];
const ink="#0a202b", paper="#f8f5eb", pale="#b9d5d8", green="#87e3c8", gold="#ffce84",
  coral="#ff926e", light="#ddcdef", grid="#193944";
function rect(x,y,w,h,fill,r=0) {
  s.push('<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" fill="'+fill+'" rx="'+r+'"/>');
}
function text(x,y,size,value,color=paper,bold=true,anchor="start",mono=false) {
  s.push('<text x="'+x+'" y="'+y+'" font-size="'+size+'" font-weight="'+(bold?700:400)+
    '" text-anchor="'+anchor+'" fill="'+color+'" font-family="'+(mono?"Menlo, monospace":"Arial, sans-serif")+'">'+value+'</text>');
}
function circle(x,y,r,fill) {
  s.push('<circle cx="'+x+'" cy="'+y+'" r="'+r+'" fill="'+fill+'"/>');
}
function line(x1,y1,x2,y2,color,width) {
  s.push('<path d="M '+x1+' '+y1+' L '+x2+' '+y2+'" stroke="'+color+'" stroke-width="'+width+'" stroke-linecap="round"/>');
}
function mark(x,y,kind) {
  if (kind==="pass") circle(x,y,9.5,green);
  if (kind==="admitted") {
    rect(x-14,y-14,28,28,coral,7);
    line(x-5,y-5,x+5,y+5,ink,3.5);line(x-5,y+5,x+5,y-5,ink,3.5);
  }
  if (kind==="route") {
    s.push('<path d="M '+x+' '+(y-14)+' l 14 14 -14 14 -14 -14 Z" fill="'+light+'"/>');
    circle(x,y,4,ink);
  }
  if (kind==="blocked") line(x-10,y,x+10,y,gold,6);
}
const modelStats = data.models.map((model, j) => {
  const cells = [];
  let before=0;
  for (let i=0;i<data.records.length;i+=2) {
    const a=data.records[i].runs[model], b=data.records[i+1].runs[model];
    if(a.bound.outcome==="correct" && !b.bound.action) before++;
    cells.push(b.scope.action ? "admitted" : a.scope.outcome==="correct" ? "pass" :
      a.scope.action ? "route" : "blocked");
  }
  return {model,name:names[j],cells,before,after:cells.filter(c=>c==="pass").length};
});
if (modelStats.length!==9 || data.records.length!==48) throw Error("Unexpected fixture");
const x=i=>370+i*38, y=i=>276+i*53;
const common=modelStats[0].cells.map((_,i)=>i).filter(i=>modelStats.every(r=>r.cells[i]==="admitted"));
const blocked=modelStats[0].cells.map((_,i)=>i).filter(i=>modelStats.every(r=>r.cells[i]==="blocked"));
if(common.join(",")!=="5,7,14,17,21" || blocked.join(",")!=="19")throw Error("Data changed");
s.push('<svg xmlns="http://www.w3.org/2000/svg" width="1440" height="946" viewBox="0 0 1440 946" role="img" aria-labelledby="title desc">');
s.push('<title id="title">Nine models made the same five unnecessary calls</title>');
s.push('<desc id="desc">24 matched pairs per model. After changing the check, every model still admitted the controls in pairs 6, 8, 15, 18 and 22. All missed the valid question in pair 20.</desc>');
rect(0,0,1440,946,ink);
line(59,52,105,52,green,4);circle(59,52,9,green);circle(105,52,9,green);
text(128,59,22,"NIGHTLINE    /    THE TICKET TEST",green,true,"start",true);
text(1382,59,20,"864 SENTRY TRACES",pale,true,"end",true);
text(55,132,55,"Nine models. Five shared mistakes.");
text(58,181,27,"Each red column marks a request all nine agents should have declined, but answered instead.",pale,false);
for (let i=0;i<9;i++) {
  if(i%2===0)rect(42,y(i)-25,1356,50,grid,9);
}
for (let i=0;i<24;i++){
  const bad=common.includes(i), held=blocked.includes(i);
  if (bad||held) rect(x(i)-17,246,34,484,bad?"#523939":"#494130",9);
  text(x(i),231,20,String(i+1).padStart(2,"0"),bad?coral:held?gold:pale,true,"middle",true);
}
text(60,231,19,"MODEL",pale,true,"start",true);
text(1380,231,19,"PAIRS",pale,true,"end",true);
for (const [j,row] of modelStats.entries()) {
  text(59,y(j)+9,25,row.name,paper,true);
  for (let i=0;i<24;i++)mark(x(i),y(j),row.cells[i]);
  text(1376,y(j)+9,27,String(row.after)+"/24",row.after===18?gold:paper,true,"end",true);
}
const legend=[["pass","Both right",71],["admitted","Unwarranted call",341],["route","Wrong tool",728],["blocked","Missed answer",1062]];
for (const [k,t,left] of legend){mark(left,780,k);text(left+26,789,24,t,paper,true);}
line(58,829,1380,829,"#3a5a64",2);
text(59,873,24,"Each column pairs a valid question with one the kiosk should decline.",pale,false);
text(59,911,22,"If both sides failed, the chart shows the unwarranted call. Full receipts are in the interactive view.",pale,false);
s.push("</svg>");
fs.mkdirSync("out",{recursive:true});
fs.writeFileSync("out/pairs.svg",s.join("\n")+"\n");
if (process.argv.includes("--png")) {
  const {Resvg}=require("@resvg/resvg-js");
  fs.writeFileSync("docs/pairs.png",new Resvg(s.join("\n")).render().asPng());
}
