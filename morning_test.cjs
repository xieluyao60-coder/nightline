// DOM and arithmetic checks. No requests leave this process.
"use strict";
const fs=require("node:fs"),path=require("node:path"),assert=require("node:assert/strict");
const {JSDOM}=require("jsdom"), crypto=require("node:crypto");
const repo=path.resolve(__dirname);
const read=f=>fs.readFileSync(path.join(repo,"docs",f),"utf8");
const book=JSON.parse(read("morning.json"));
const until=async check=>{
  for(let i=0;i<400;i++){
    if (check()) return;
    await new Promise(resolve=>setTimeout(resolve,5));
  }
  throw Error("Timed out waiting for the replay");
};
async function visit(error,hash="#morning") {
  const page=new JSDOM(read("rail.html"),{url:"https://example.invalid/rail.html"+hash,runScripts:"outside-only"});
  const win=page.window, doc=win.document, get=id=>doc.getElementById("morning-"+id), hits=[];
  win.HTMLElement.prototype.scrollIntoView=function(){this.dataset.scrolled="yes";};
  win.TextDecoder=TextDecoder;
  Object.defineProperty(win,"crypto",{value:crypto.webcrypto});
  win.fetch=async(url,opts)=>{
    hits.push(url);
    assert.equal(opts.credentials,"omit");
    if(url==="morning.json"){
      const data=structuredClone(book);
      if(error==="total")data.stats.n++;
      if(error==="url")data.batches.m1.full.url="https://example.invalid/other";
      if(error==="slack")data.batches.m2.rows[0].slack="15";
      return {ok:error!=="unavailable",json:async()=>data};
    }
    const files=Object.entries(book.batches);
    for (const [name,b] of files) {
      for (const key of ["full","kiosk"]) {
        const p=b[key];
        let content;
        if(url==="https://api.github.com/repos/xieluyao60-coder/nightline/actions/runs/"+p.databaseId)
          content=Buffer.from(JSON.stringify({id:p.databaseId,head_sha:p.headSha,created_at:p.createdAt,
            repository:{full_name:"xieluyao60-coder/nightline"},html_url:p.url,conclusion:p.conclusion}));
        for(const suffix of ["board",key==="kiosk"?"kiosk":"picks"]){
          const f="evidence/rail/"+name+"-"+suffix+".json";
          if(url==="https://raw.githubusercontent.com/xieluyao60-coder/nightline/"+p.headSha+"/"+f)
            content=error==="bytes"&&suffix==="picks"?Buffer.from("changed"):fs.readFileSync(path.join(repo,f));
        }
        if(content)return {ok:true,arrayBuffer:async()=>Uint8Array.from(content).buffer};
      }
    }
    throw Error("Unexpected URL");
  };
  win.eval(read("arrivals.js"));
  win.eval(read("rail-replay.js"));
  win.eval(read("morning.js"));
  await until(()=>!get("sim").hidden||get("error").textContent);
  return {win,doc,get,hits};
}
async function main(){
  const {win,get,hits}=await visit();
  assert.equal(get("sim").hidden,false);
  assert.equal(get("wave").options.length,6);
  if (book.swap) {
    const sw=name=>win.document.getElementById("swap-"+name);
    assert.equal(sw("lab").hidden,false);
    const original=sw("options").querySelectorAll(".swap-service");
    assert.deepEqual(Array.from(original,x=>x.textContent),["I 8812","R 9625"]);
    assert.equal(sw("options").querySelector(".picked .swap-service").textContent,"R 9625");
    assert.ok(sw("aggregate").textContent.includes("63/63"));
    sw("letters").click();
    assert.equal(sw("options").querySelector(".picked .swap-service").textContent,"I 8812");
    assert.ok(sw("aggregate").textContent.includes("0/63"));
    assert.ok(sw("result").textContent.includes("3 min 39 s"));
    assert.equal(sw("letters").getAttribute("aria-pressed"),"true");
    assert.deepEqual(Array.from(sw("options").querySelectorAll(".swap-label"),el=>el.textContent),["B","A"]);
    sw("normal").click();
    assert.equal(sw("normal").getAttribute("aria-pressed"),"true");
    assert.ok(sw("inputs").textContent.includes("Reply B"));
    assert.ok(sw("trace").textContent.includes("810d2553"));
    assert.equal(sw("window").options.length,7);
    for (const [k,row] of Object.entries({...book.swap.windows,all:book.swap.total})) {
      sw("window").value=k;
      sw("window").dispatchEvent(new win.Event("change"));
      const scores=Array.from(sw("counts").querySelectorAll("strong"),el=>el.textContent);
      assert.deepEqual(scores,row.by_view.map(x=>x+"/"+row.n));
    }
  }
  assert.ok(book.misses?.length>=2);
  assert.equal(get("misses").hidden,false);
  assert.equal(get("miss").options.length,book.misses.length);
  const sample=book.misses.find(m=>m.key==="m2-031");
  assert.equal(sample.penalty,132);
  assert.equal(sample.effect,"hurt");
  assert.ok(sample.forecast.startsWith("48f62254") && sample.settled.startsWith("8d463da2"));
  for (const [i,m] of book.misses.entries()) {
    get("miss").value=String(i);
    get("miss").dispatchEvent(new win.Event("change"));
    const panel=get("miss-view"), s=panel.textContent;
    assert.equal(panel.querySelectorAll("a").length,5);
    assert.ok(panel.querySelector(".miss-page").href.endsWith("?miss="+m.key+"#morning-misses"));
    assert.equal(panel.querySelector(".miss-pick a").href,win.NightlineRail.serviceURL(m.rides[m.picked]));
    assert.ok(s.includes(m.forecast) && s.includes(m.settled) && s.includes(m.penalty+" seconds"));
    if (m.archived.some(result=>result!=="matched")) {
      assert.equal(m.refresh,null);
      assert.ok(s.includes("could not confirm both original forecasts"));
    } else {
      assert.ok(s.includes(m.refresh===null?"could not establish":"A refresh would"));
    }
    assert.equal(s.includes("VERIFY switched"),m.effect==="hurt");
    assert.doesNotMatch(s,/undefined|NaN|Invalid/);
  }
  const rows=Object.values(book.batches).flatMap(b=>b.rows);
  const scores=Array.from(get("bars").querySelectorAll(".morning-score"));
  assert.equal(scores.length,6);
  let previous=book.stats.policies.clock.correct;
  for(let i=0;i<=60;i++){
    get("delay").value=String(i);
    get("delay").dispatchEvent(new win.Event("input"));
    const expected=rows.filter(r=>r.win&&r.slack>i*60).length;
    assert.ok(expected<=previous);
    assert.ok(get("explain").textContent.includes(expected+"/"+rows.length+" wins"));
    assert.ok(get("explain").textContent.startsWith(i===0?"Recorded":"Simulation"));
    previous=expected;
    Object.values(book.batches).forEach((b,j)=>{
      const n=b.rows.filter(r=>r.win&&r.slack>i*60).length;
      assert.equal(scores[j].textContent,n+"/"+b.rows.length);
    });
  }
  get("reset").click();
  assert.equal(get("delay").value,"0");
  assert.equal(hits.length,1);
  for(const w of Object.keys(book.batches)){
    get("wave").value=w;
    get("wave").dispatchEvent(new win.Event("change"));
    assert.equal(get("fast").href,book.batches[w].kiosk.url);
    assert.equal(get("models").href,book.batches[w].full.url);
    get("verify").click();
    await until(()=>!get("verify").disabled);
    assert.ok(get("verified").textContent.startsWith("Verified "+w.toUpperCase()),get("verified").textContent);
  }
  assert.equal(hits.length,37);
  win.close();
  const target=book.misses.at(-1);
  const detail=await visit(null,"?miss="+target.key+"#morning-misses");
  assert.equal(detail.get("misses").open,true);
  assert.equal(detail.get("misses").dataset.scrolled,"yes");
  assert.ok(detail.get("miss-view").textContent.includes(target.settled));
  detail.win.close();
  for(const bad of ["unavailable","total","url","slack","bytes"]){
    const alt=await visit(bad);
    if(bad==="bytes"){
      alt.get("verify").click();
      await until(()=>!alt.get("verify").disabled);
      assert.ok(alt.get("verified").textContent.includes("incomplete"));
    } else {
      assert.equal(alt.get("sim").hidden,true);
      assert.ok(alt.get("error").textContent);
    }
    alt.win.close();
  }
  console.log("Checked 61 delays across six windows, twelve receipts and five failure cases in the local DOM.");
}
main().catch(err=>{console.error(err);process.exitCode=1;});
