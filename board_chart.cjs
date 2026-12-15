// Original figure. Every time, trace reference and choice comes from a published record.
"use strict";
const fs=require("node:fs"),path=require("node:path"), assert=require("node:assert/strict");
const replay=require("./docs/rail-replay.js"),rail=require("./docs/arrivals.js");
const root=path.resolve(process.argv.find(x=>x.startsWith("--dir="))?.slice(6)||"docs/rail");
const prefix=path.resolve(process.argv.find(x=>x.startsWith("--prefix="))?.slice(9)||"out/arrival");
const load=name=>JSON.parse(fs.readFileSync(path.join(root,name+".json"),"utf8"));
const book=load("overview"),key="w1-040",w=key.split("-")[0];
assert.ok(book.rows.some(row=>row.k===key));
const files=["board","picks","results","links"];
const data=Object.fromEntries(files.map(name=>[name,load(w+"-"+name)]));
const o=replay.inspect(data,key,book.models[0]);
const {rides,record:r,facts,loss,sealed,linked}=o;
const ids=[0,1].map(v=>replay.decode(r.labels,v));
assert.ok(o.observed && ids[0]===0 && ids[1]===1 && loss[0]>0 && !loss[1]);
assert.ok(r.pattern==="row" && r.choice===1 && facts[1].left>facts[0].left);
const ink="#091f2b",pale="#bed2d4",paper="#fff9ec",gold="#ffd391",mint="#8debd1",panel="#113441";
const color=[gold,mint];
const route=rail.title(rides[0].origin+"-"+rides[0].stop);
const name=i=>replay.code(rides[i]), hh=rail.when, dur=replay.seconds;
const title="Swap the rows. The model switches trains.";
const subtitle=name(1)+" left "+dur(facts[1].left-facts[0].left)+" later and arrived "+loss[0]+" seconds sooner.";
const escape=x=>String(x).replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;");
const svg=['<svg xmlns="http://www.w3.org/2000/svg" width="1440" height="1024" viewBox="0 0 1440 1024" role="img" aria-labelledby="title desc">'];
svg.push('<title id="title">'+escape(title)+'</title><desc id="desc">'+escape(route+". "+subtitle)+'</desc>');
function box(x,y,width,height,fill,rx=0) {
  svg.push('<rect x="'+x+'" y="'+y+'" width="'+width+'" height="'+height+'" rx="'+rx+'" fill="'+fill+'"/>');
}
function circle(x,y,r,fill) {
  svg.push('<circle cx="'+x+'" cy="'+y+'" r="'+r+'" fill="'+fill+'"/>');
}
function text(x,y,size,t,fill=paper,weight=700,anchor="start",mono=false){
  const font=mono?"Menlo, monospace":"Arial, sans-serif";
  svg.push('<text x="'+x+'" y="'+y+'" font-family="'+font+'" font-weight="'+weight+'" font-size="'+size+'" fill="'+fill+'" text-anchor="'+anchor+'">'+escape(t)+'</text>');
}
const label=(x,y,s,t,c=pale,anchor="start")=>text(x,y,s,t,c,700,anchor,true);
box(0,0,1440,1024,ink);
circle(67,59,8,mint);box(67,57,66,4,mint);circle(133,59,8,mint);
label(162,68,24,"NIGHTLINE  /  "+key.toUpperCase(),mint);
label(1388,68,23,"HELSINKI TIME  /  15 DEC 2026",pale,"end");
text(52,151,62,title);
text(56,207,32,route+"    /    Qwen3 0.6B    /    Forecast public by "+hh(sealed),pale,400);
for (const v of [0,1]) {
  const x=52+v*684;
  box(x,255,652,306,panel,23);
  label(x+28,306,25,v?"02   SWAP THE ROWS":"01   ORIGINAL ORDER",paper);
  label(x+30,365,21,"TRAIN");
  label(x+281,365,21,"DUE AT");
  label(x+616,365,21,"MODEL",pale,"end");
  replay.viewOrder(v).forEach((i,j)=>{
    const y=392+j*78;
    const chose=i===ids[v];
    box(x+24,y,54,54,color[i],9);
    label(x+51,y+37,29,"AB"[i],ink,"middle");
    label(x+99,y+38,30,name(i),color[i]);
    label(x+278,y+38,33,hh(rides[i].eta??rides[i].arr),paper);
    if(chose){
      box(x+489,y+1,136,54,color[i],27);
      text(x+557,y+37,26,"Picked",ink,700,"middle");
    }
  });
}
text(55,631,39,subtitle,paper);
label(56,686,23,"OBSERVED JOURNEYS",mint);
label(1386,686,21,"SAME TIME SCALE",pale,"end");
const start=Math.min(...facts.map(f=>f.left)), end=Math.max(...facts.map(f=>f.reached));
const x=t=>Math.round(404+720*(t-start)/(end-start));
for(const [i,f] of facts.entries()) {
  const y=745+i*87;
  label(54,y+10,30,name(i),color[i]);
  label(374,y+10,28,hh(f.left),paper,"end");
  label(1385,y+10,28,hh(f.reached),paper,"end");
  box(401,y-3,727,6,"#335563",3);
  const a=x(f.left), b=x(f.reached);
  box(a,y-7,b-a,14,color[i],6);
  for(const p of [a,b]){circle(p,y,15,color[i]);circle(p,y,6,ink);}
}
box(55,884,1330,2,"#335563");
label(56,932,24,"AGENT "+r.trace.slice(0,8)+"    /    ARRIVAL CHECK "+linked[0].slice(0,8),mint);
text(56,982,22,"Fintraffic / digitraffic.fi · CC BY 4.0 · Paired train records. Prompts used aliases and shifted clocks.",pale,400);
svg.push("</svg>");
const source=svg.join("\n")+"\n";
fs.mkdirSync(path.dirname(prefix),{recursive:true});
fs.writeFileSync(prefix+".svg",source);
if(process.argv.includes("--png")){
  const {Resvg}=require("@resvg/resvg-js");
  fs.writeFileSync(prefix+".png",new Resvg(source).render().asPng());
}
console.log(key,r.trace,title,route,subtitle);
