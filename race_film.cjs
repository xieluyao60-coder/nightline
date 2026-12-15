// A silent, data-driven film about one decision. No screen captures or live requests.
// Render with @resvg/resvg-js 2.6.2 and FFmpeg. Write all output outside the published folder.
"use strict";
const fs=require("node:fs"),path=require("node:path"),assert=require("node:assert/strict");
const {spawn}=require("node:child_process"),{once}=require("node:events");
const {Resvg}=require("@resvg/resvg-js");
const api=require("./docs/rail-replay.js"),rail=require("./docs/arrivals.js");
const args=process.argv.slice(2);
const choice=(flag,fallback)=>path.resolve(args.find(x=>x.startsWith(flag+"="))?.slice(flag.length+1)||fallback);
const src=choice("--dir","docs/rail"),dst=choice("--out","out/film");
const load=f=>JSON.parse(fs.readFileSync(path.join(src,f+".json"),"utf8"));
const data=Object.fromEntries(["board","picks","results","links"].map(k=>[k,load("w1-"+k)]));
const key="w1-040";
const o=api.inspect(data,key,load("overview").models[0]);
const {rides,record:r,loss,facts,linked,sealed}=o;
const name=i=>api.code(rides[i]),hh=rail.when;
const route=rail.title(rides[0].origin+"-"+rides[0].stop);
const positions=api.titles.map((_,v)=>api.decode(r.labels,v));
assert.equal(r.model,"Qwen3-0.6B-4bit");
assert.equal(r.pattern,"row");
assert.deepEqual(positions,[0,1,0,1]);
assert.deepEqual(loss,[314,0]);
assert.equal(r.choice,1);
assert.ok(facts[1].left>facts[0].left&&rides[0].dep>sealed);
const departGap=api.seconds(facts[1].left-facts[0].left);
const fmt=n=>n.toFixed(3).replace(/0+$/,"").replace(/\.$/,"");
const started=r.trace.slice(0,8),settled=linked[0].slice(0,8);
const ink="#081e2b",faint="#325160",muted="#b7cfd4",light="#fff8e9",col=["#ffd18c","#8aedd0"],panel="#103342";
const [gold,mint]=col;
const safe=x=>String(x).replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;");
const W=1440,H=900,FPS=24,duration=30;
const clamp=t=>Math.min(1,Math.max(0,t));
const ease=t=>(1-Math.cos(Math.PI*clamp(t)))/2;
let a;
const add=s=>a.push(s);
const box=(x,y,w,h,color,rx=0)=>add('<rect x="'+x+'" y="'+y+'" width="'+Math.max(0,w)+'" height="'+h+'" rx="'+rx+'" fill="'+color+'"/>');
const disk=(x,y,r,fill)=>add('<circle cx="'+x+'" cy="'+y+'" r="'+r+'" fill="'+fill+'"/>');
function text(x,y,s,val,color=light,weight=700,align="start",mono=false) {
  add('<text x="'+x+'" y="'+y+'" font-family="'+(mono?"Menlo, monospace":"Arial, sans-serif")+'" font-size="'+s+
    '" font-weight="'+weight+'" text-anchor="'+align+'" fill="'+color+'">'+safe(val)+'</text>');
}
const tag=(x,y,s,val,color=muted,align)=>text(x,y,s,val,color,700,align,true);
function layer(alpha,draw,x=0,y=0) {
  if(alpha<=0)return;
  add('<g opacity="'+clamp(alpha)+'" transform="translate('+x+' '+y+')">');
  draw();add("</g>");
}
function station(x,y,color,scale=1) {
  disk(x,y,12*scale,color);disk(x,y,5*scale,ink);
}
function intro(t) {
  const starts=[0,3.2,5.25,7.3];
  const v=starts.findLastIndex(s=>s<=t);
  const phase=t-starts[v],switching=v?ease(phase/.52):1;
  const done=ease((phase-(v? .56:1.3))/.28);
  text(64,165,62,["Which train arrives first?","Same board, rows reversed.","Original rows, letters exchanged.","Both rows and letters reversed."][v]);
  text(66,222,32,route+"    /    Qwen3 0.6B    /    Published by "+hh(sealed),muted,400);
  const heads=[[100,"LABEL"],[305,"TRAIN"],[606,"LEAVES"],[910,"DUE"],[1190,"MODEL"]];
  heads.forEach(([x,label])=>tag(x,301,25,label));
  for (const i of [0,1]) {
    const color=col[i],j=i^(v&1);
    const y=329+(switching<.5?1-j:j)*130;
    const selected=positions[v]===i;
    const p=selected?done:0;
    layer(1-Math.sin(Math.PI*switching),()=>{
      box(62,y,1316,112,panel,18);box(62,y+15,7,82,color,4);
      box(106,y+20,75,72,color,12);
      const label=api.alias(switching<.5?v-1:v,i);
      tag(143,y+72,46,label,ink,"middle");
      tag(304,y+72,44,name(i),color);
      tag(605,y+72,42,hh(rides[i].etd??rides[i].dep),light);
      tag(909,y+72,42,hh(rides[i].eta??rides[i].arr),light);
      layer(p,()=>{
        box(1171,y+25,172,62,color,31);text(1257,y+68,32,"Picked",ink,700,"middle");
      },10*(1-p));
    },(i?1:-1)*70*Math.sin(Math.PI*switching));
  }
  for (let m=0;m<4;m++) {
    const x=62+m*334;
    box(x,625,311,114,panel,17);
    tag(x+20,663,22,["NORMAL","ROWS","LETTERS","BOTH"][m],m===v?light:muted);
    const show=m<v?1:(m===v?done:0);
    if (show<1) layer(1-show,()=>tag(x+20,713,30,"···",muted));
    layer(show,()=>tag(x+20,715,34,r.labels[m]+"  "+name(positions[m]),col[positions[m]]));
  }
  text(66,791,27,"Four independent calls. Each change is relative to the original layout.",muted,400);
}
function spanStory(t) {
  text(64,165,59,"The model picked the top row every time.");
  text(66,222,33,"The agent returned a different train on the original board.",muted,400);
  box(64,268,1312,430,panel,23);
  tag(100,329,29,"SENTRY   /   "+started+"   /   AGENT",mint);
  tag(1333,329,30,fmt(r.spans.agent[1])+" ms",light,"end");
  const order=[0,1,2,3].map(j=>(r.rotation+j)%4);
  const start=106,width=1222;
  let x=start;
  order.forEach((v,i)=>{
    const k=positions[v],w=width/4-8;
    const alpha=ease((t-.18-i*.40)/.30);
    box(x,372,w,15,faint,6);
    layer(alpha,()=>{
      box(x,372,w*alpha,15,col[k],6);
      tag(x,432,23,api.stages[v].toUpperCase(),muted);
      tag(x,484,33,r.labels[v]+"  "+name(k),col[k]);
    });
    x+=width/4;
  });
  box(105,527,1225,2,faint);
  const normal=ease((t-2)/.42);
  layer(normal,()=>{
    tag(105,577,22,"NORMAL REPLY",muted);
    tag(105,642,46,name(r.proposed),gold);
  },0,18*(1-normal));
  const check=ease((t-2.9)/.52);
  layer(check,()=>{
    box(373,611,673*check,5,muted,2);
    tag(717,586,25,"VERIFY   "+fmt(r.spans.VERIFY[1])+" ms",light,"middle");
    tag(717,661,24,"EARLIER POSTED ARRIVAL",muted,"middle");
  });
  const answer=ease((t-3.55)/.36);
  layer(answer,()=>{
    tag(1325,577,22,"AGENT REPLY",muted,"end");tag(1325,642,46,name(r.choice),mint,"end");
  },0,18*(1-answer));
  text(67,770,31,"One board tool. Four chats in execution order. "+r.tokens+" tokens. One verifier.",light,400);
}
function journey(t) {
  const start=facts[0].left,end=facts[0].reached;
  const where=sec=>350+(sec-start)/(end-start)*956;
  const now=Math.round(start+(end-start)*clamp((t-.5)/6.75));
  const finished=now>=end;
  const winner=now>=facts[1].reached;
  text(63,166,62,finished?name(1)+" arrived "+loss[0]+" seconds sooner.":"Now the railway answers.");
  text(65,226,31,route+"    /    Actual departure and arrival times",muted,400);
  box(65,270,1310,360,panel,22);
  tag(98,327,24,"ELAPSED TIME",muted);
  tag(1322,329,29,hh(now),light,"end");
  const marker=where(now);
  box(marker-1,352,3,233,faint,1);
  for (const [i,f] of facts.entries()) {
    const y=412+i*130,beg=where(f.left),stop=where(f.reached);
    tag(98,y+13,39,name(i),col[i]);
    box(350,y-4,956,8,faint,4);
    if(now>=f.left) {
      const at=Math.min(marker,stop);
      box(beg,y-8,at-beg,16,col[i],8);
      station(beg,y,col[i]);disk(at,y,9,col[i]);
      tag(beg,y+52,28,hh(f.left),light);
      if(now>=f.reached) {
        station(stop,y,col[i]);
        tag(stop,y+52,28,hh(f.reached),light,"end");
      }
    }
  }
  if(finished){
    text(65,700,42,"It left "+departGap+" later and still beat "+name(0)+" by "+api.seconds(loss[0])+".",light);
    tag(66,775,26,"FORECAST "+started+"    /    LINKED ARRIVAL "+settled+"    /    HELPED",mint);
  }else{
    const status=winner?name(1)+" is in Kerava. "+name(0)+" is still running.":
      now>=facts[1].left?name(1)+" left "+departGap+" after "+name(0)+".":name(0)+" left first.";
    text(65,700,41,status,light);
    text(66,773,27,"Time is compressed. The bars show elapsed time, with no assumed positions.",muted,400);
  }
}
function frame(t) {
  a=['<svg xmlns="http://www.w3.org/2000/svg" width="'+W+'" height="'+H+'" viewBox="0 0 '+W+" "+H+'">'];
  box(0,0,W,H,ink);
  tag(66,70,26,"NIGHTLINE  /  "+key.toUpperCase(),mint);
  tag(1374,70,24,"15 DEC 2026  /  HELSINKI",muted,"end");
  const x=504;
  box(x,58,428,4,faint,2);box(x,58,428*clamp(t/29.5),4,mint,2);
  for(const threshold of [0,9.6,16.75,29.5])station(x+428*threshold/29.5,60,threshold<=t?mint:faint,.74);
  layer(1-ease((t-9.3)/.3),()=>intro(t));
  layer(Math.min(ease((t-9.6)/.25),1-ease((t-16.5)/.25)),()=>spanStory(t-9.6));
  layer(ease((t-16.75)/.25),()=>journey(t-16.75));
  box(65,826,1310,2,faint);
  text(65,870,22,"© Fintraffic / digitraffic.fi · CC BY 4.0 · Paired calls. Model received aliases and shifted clocks.",muted,400);
  add("</svg>");
  return new Resvg(a.join("")).render();
}
async function render() {
  fs.mkdirSync(dst,{recursive:true});
  if(args.includes("--stills")){
    for(const time of [0,2,4.4,6.8,9,15.5,19,22.3,23.25,29]){
      fs.writeFileSync(path.join(dst,"at-"+time+".png"),frame(time).asPng());
    }
    console.log("Rendered stills",dst);
  }
  if(!args.includes("--movie"))return;
  const movie=path.join(dst,"rail-film.mp4");
  const processVideo=spawn("ffmpeg",["-nostdin","-n","-loglevel","error","-filter_threads","1","-f","rawvideo","-pix_fmt","rgba",
    "-s",W+"x"+H,"-r",String(FPS),"-i","pipe:0","-c:v","libx264","-threads","1","-crf","17",
    "-preset","fast","-pix_fmt","yuv420p","-an","-movflags","+faststart",movie],{stdio:["pipe","ignore","inherit"]});
  const done=once(processVideo,"exit");
  for(let i=0;i<duration*FPS;i++){
    const raw=frame(i/FPS).pixels;
    if(!processVideo.stdin.write(raw))await once(processVideo.stdin,"drain");
  }
  processVideo.stdin.end();
  const [code]=await done;
  assert.equal(code,0);
  console.log(movie,fs.statSync(movie).size,"bytes",duration*FPS,"frames");
}
render().catch(e=>{console.error(e);process.exitCode=1;});
