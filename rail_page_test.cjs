// Optional DOM checks. Use jsdom 26.1.0 and css-tree 3.1.0. The fixture network is local only.
"use strict";
const fs = require("node:fs"), path = require("node:path"), assert = require("node:assert/strict");
const css = require("css-tree"), {JSDOM} = require("jsdom");
const read = name => fs.readFileSync(path.join(__dirname,"docs",name),"utf8");
const folder = path.resolve(process.argv[2] || "docs/rail");
const data = file => JSON.parse(fs.readFileSync(path.join(folder,file),"utf8"));
const book = data("overview.json");
const tree = css.parse(read("rail.css"), {parseValue:true,onParseError:e=>{throw e;}});
let count = 0;
css.walk(tree,n=>{
  if (n.type!=="Declaration" || n.property.startsWith("--") || /\b(var|min|clamp|calc)\(/.test(css.generate(n.value))) return;
  assert.ok(css.lexer.matchProperty(n.property,n.value).matched,css.generate(n));count++;
});
const tick = () => new Promise(r=>setImmediate(r));
async function until(predicate){
  for(let i=0;i<500;i++){
    if(predicate()) return;
    await new Promise(r=>setTimeout(r,4));
  }
  throw new Error("DOM condition not reached");
}
async function visit(query="",broken=""){
  const doc = new JSDOM(read("rail.html"),{
    url:"https://example.invalid/rail.html"+query,runScripts:"outside-only",pretendToBeVisual:true
  });
  const w=doc.window,d=w.document,$=k=>d.getElementById(k);
  const requests=[], errors=[];
  w.addEventListener("error",e=>errors.push(e.message));
  w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.TextDecoder=TextDecoder;
  Object.defineProperty(w,"crypto",{value:require("node:crypto").webcrypto});
  w.fetch=async(url,opts)=>{
    requests.push(url);
    if(url==="ride.json"){
      assert.equal(opts.credentials,"omit");
      if(broken===url) return {ok:false,status:503};
      return {ok:true,json:async()=>JSON.parse(read(url))};
    }
    if (url.startsWith("https://")) {
      if (url.startsWith("https://rata.digitraffic.fi/api/v1/trains/")) {
        assert.equal(opts.credentials,"omit");
        assert.equal(opts.referrerPolicy,"no-referrer");
        assert.ok(opts.headers["Digitraffic-User"]);
        const n=Number(url.split("/").at(-1)), key=$("board-caption").textContent.split(" ")[0];
        const prefix=key.split("-")[0],board=data(prefix+"-board.json"), result=data(prefix+"-results.json");
        const pair=board.races.find(z=>z.id===key);
        const r=board.offers.find(z=>z.number===n && [pair.left,pair.right].includes(z.id));
        const a=result.facts[r.id], iso=x=>new Date(1000*x).toISOString();
        const rows=[];
        rows[r.leave]={stationShortCode:r.origin,type:"DEPARTURE",scheduledTime:iso(r.dep),actualTime:iso(a.left),
          trainStopping:true,commercialStop:true,cancelled:false};
        rows[r.reach]={stationShortCode:r.stop,type:"ARRIVAL",scheduledTime:iso(r.arr),actualTime:iso(a.reached),
          trainStopping:true,commercialStop:true,cancelled:false};
        const t={departureDate:r.date,trainNumber:n,commuterLineID:r.line,timeTableRows:rows,cancelled:false};
        if (url.includes("/trains/history/")) {
          if (broken==="history") return {ok:false,status:503};
          t.trainCategory="Commuter";t.version=r.version;
          for(const [i,estimate] of [[r.leave,r.etd],[r.reach,r.eta]]) {
            delete rows[i].actualTime;
            if(estimate!==null)rows[i].liveEstimateTime=iso(estimate);
          }
          const id={trainNumber:n,departureDate:r.date,fetchDate:board.feeds[r.origin].served};
          return {ok:true,json:async()=>[{id,json:t,version:r.version}]};
        }
        return {ok:true,json:async()=>[t]};
      }
      if (url.startsWith("https://api.github.com/")){
        const id=Number(url.split("/").at(-1));
        const e=[...Object.values(book.seals),...Object.values(book.kiosk?.batches||{}),...Object.values(book.evening?.seals||{})].find(x=>x.proof.databaseId===id);
        return {ok:true,arrayBuffer:async()=>Buffer.from(JSON.stringify({
          id,head_sha:e.proof.headSha,created_at:e.proof.createdAt,html_url:e.proof.url,
          repository:{full_name:"xieluyao60-coder/nightline"},conclusion:"success"
        }))};
      }
      assert.ok(url.startsWith("https://raw.githubusercontent.com/xieluyao60-coder/nightline/"));
    }else assert.match(url,/^rail\/[a-z1-6-]+\.json$/);
    assert.equal(opts.credentials,"omit");
    const name=url.split("/").at(-1);
    if (name === broken) return {ok:false,status:503};
    return {ok:true,arrayBuffer:async()=>fs.readFileSync(path.join(folder,name)),json:async()=>data(name)};
  };
  for(const script of ["arrivals.js","rail-replay.js","rail-history.js","rail.js","current.js"]) w.eval(read(script));
  await until(()=> $("load-message").hidden || /could not|Could not/.test($("load-message").textContent));
  assert.equal(requests.filter(x=>x.startsWith("https://")).length,0,"Unexpected off-site connection");
  const check=()=>{
    assert.deepEqual(errors,[]);
    const ids=Array.from(d.querySelectorAll("[id]"),n=>n.id);
    assert.equal(new Set(ids).size,ids.length);
    assert.doesNotMatch(d.body.textContent,/\b(undefined|NaN|Infinity)\b/);
    for(const node of d.querySelectorAll("button")){
      assert.ok((node.textContent.trim() || node.getAttribute("aria-label")),"Unlabelled button");
    }
  };
  return {w,d,$,check,requests};
}
(async()=>{
  const {w,d,$,check,requests}=await visit();
  assert.equal($("board").hidden,false);
  const all=q=>Array.from(d.querySelectorAll(q));
  const change=(id,value)=>{
    $(id).value=value;
    $(id).dispatchEvent(new w.Event("change",{bubbles:true}));
  };
  const click=async(id)=>{$(id).click();await tick();};
  assert.equal(all("#scores tbody tr").length,book.models.length);
  assert.equal(all(".spans li").length,7);
  assert.equal(all(".spans details").length,4);
  assert.equal(all(".spans details[open]").length,1);
  assert.equal($("arrival").hidden,true);
  assert.equal($("matches").options.length,book.rows.length);
  assert.equal($("direction").options.length,16);
  assert.equal($("windows").children.length,Object.keys(book.windows).length+1);
  for(const b of [...$("windows").children].reverse()){
    b.click();
    const wave=b.dataset.wave, expected=wave ? book.windows[wave] : book.stats;
    assert.equal(b.getAttribute("aria-pressed"),"true");
    assert.equal(all("#windows [aria-pressed=true]").length,1);
    assert.match($("timing").textContent,new RegExp(expected.policies.clock.observed+" of "+expected.n+" pairs"));
    assert.ok($("sample-time").textContent.includes("ms"));
    const {clock,schedule}=expected.policies;
    const moments=all("#cost-bars strong").map(node=>Number(node.textContent.replace(/[^0-9]/g,"")));
    assert.deepEqual(moments,clock.observed ? [schedule.seconds,clock.seconds] : []);
    const changes=book.rows.filter(r=>(!wave||r.k.startsWith(wave+"-")) && r.cost && r.pick!==r.scheduled);
    assert.equal(all("#cost-changes a").length,changes.length);
    assert.equal(changes.reduce((sum,r)=>sum+r.cost[r.pick]-r.cost[r.scheduled],0),clock.seconds-schedule.seconds);
    for(const a of all("#cost-changes a"))assert.ok(changes.some(r=>a.href.includes("pair="+r.k+"&show=1")));
    assert.doesNotMatch(d.body.textContent,/NaN|undefined/);
  }
  check();
  const first=$("offers").children[0];
  const physical=first.dataset.ride;
  first.click();
  await click("reverse");
  assert.equal($("offers").children[1].dataset.ride,physical);
  assert.equal($("offers").children[1].getAttribute("aria-pressed"),"true");
  await click("rename");
  assert.equal($("offers").children[1].dataset.ride,physical);
  assert.equal($("offers").children[1].getAttribute("aria-pressed"),"true");
  await click("reveal");
  assert.equal($("arrival").hidden,false);
  const featured=book.rows.find(x=>x.k===book.featured.example);
  if (featured.cost) {
    assert.equal(all("#race svg").length,2);
    assert.match($("verdict").textContent,/You chose/);
  } else assert.match($("verdict").textContent,/zero credit|denominator/);
  assert.doesNotMatch($("waterfall").textContent,/hidden until/);
  check();
  await click("reset");
  assert.equal($("arrival").hidden,true);
  assert.equal(d.querySelectorAll("#offers [aria-pressed=true]").length,0);
  for(const name of book.models){
    change("model",name);await tick();
    assert.equal($("find-model").value,name);
    for(let v=0;v<4;v++){
      $("views").children[v].click();
      assert.equal($("views").children[v].getAttribute("aria-pressed"),"true");
      assert.equal(all("#waterfall .current").length,1);
    }
    check();
  }
  for(const value of ["","unconfirmed","wrong","+","-","r","l","t","m"]){
    change("effect",value);
    const n=book.rows.filter(r=>w.NightlineReplay.filtered(r,book.models.length-1,"",value)).length;
    assert.equal($("matches").options.length,Math.max(1,n));
  }
  change("effect","");
  for(const route of w.NightlineRail.routes){
    change("line",route);
    assert.equal($("matches").options.length,Math.max(1,book.rows.filter(r=>r.route===route).length));
  }
  change("line","");
  for(const story of all("#stories button")){
    story.click();
    await until(()=>$("board-caption").textContent.includes(story.dataset.key));
    check();
  }
  for(const b of all("#rules button")){
    b.click();assert.equal(b.getAttribute("aria-pressed"),"true");
    assert.equal(all(".meters>div").length,3);
  }
  $("prefix").value="<img>";
  await click("open");await until(()=>$("found").textContent.includes("hexadecimal"));
  const lookup=data("traces.json");
  for(const id of [Object.keys(lookup)[0],Object.keys(lookup).at(-1)]){
    $("prefix").value=id;await click("open");
    await until(()=>$(lookup[id][2]?"repair-lab":"waterfall").textContent.includes(id));
    assert.equal($("model").value,book.models[lookup[id][1]]);
    assert.equal($("prefix").value,"");
    check();
  }
  const old=$("board-caption").textContent;
  await click("next");
  await until(()=>$("board-caption").textContent!==old);
  assert.equal(requests.filter(s=>s.startsWith("https:")).length,0);
  const activeKey=()=>$("board-caption").textContent.split(" ")[0];
  const scope=activeKey().split("-")[0];
  const apiCalls=book.seals[scope].hashes.answers ? 4 : 3;
  await click("verify");
  await until(()=>$("verified").textContent.startsWith("Verified"));
  assert.equal(requests.filter(s=>s.startsWith("https:")).length,apiCalls);
  await click("verify");
  assert.equal(requests.filter(s=>s.startsWith("https:")).length,apiCalls);
  check();
  await click("reveal");
  if (book.rows.find(r=>r.k===activeKey()).cost) {
    await click("check-trains");
    await until(()=>$("train-status").textContent.startsWith("Verified"));
    assert.equal(requests.filter(s=>s.startsWith("https:")).length,apiCalls+2);
    await click("check-trains");
    assert.equal(requests.filter(s=>s.startsWith("https:")).length,apiCalls+2);
  }
  if(book.history?.summary) {
    const {matched}=book.history.summary.pairs;
    assert.match($("coverage-history").textContent,new RegExp(matched+" / 750"));
    assert.equal($("coverage-history").parentElement.hidden,false);
  }
  const historyCount=()=>requests.filter(s=>s.includes("trains/history/")).length;
  await click("check-history");
  await until(()=>$("history-status").textContent.startsWith("Verified"));
  assert.equal(historyCount(),2);
  await click("check-history");
  assert.equal(historyCount(),2);
  const noHistory=await visit("?show=1#board","history");
  noHistory.$("check-history").click();
  await until(()=>noHistory.$("history-status").textContent.includes("Could not read"));
  assert.equal(noHistory.$("check-history").disabled,false);
  assert.equal(noHistory.$("arrival").hidden,false);
  noHistory.check();noHistory.w.close();
  if (book.study) {
    const hit=Object.keys(lookup).find(id=>lookup[id][2]==="free");
    $("prefix").value=hit;
    await click("open");
    await until(()=>$("repair-lab").textContent.includes(hit));
    assert.ok(!$("repair").hidden);
    for(let i=0;i<3;i++){
      $("trial-arms").children[i].click();
      assert.equal(d.activeElement,$("trial-arms").children[i]);
      for(let j=0;j<4;j++){
        $("trial-layouts").children[j].click();
        assert.equal(d.activeElement,$("trial-layouts").children[j]);
        assert.equal($("trial-arms").children[i].getAttribute("aria-pressed"),"true");
        assert.equal($("trial-layouts").children[j].getAttribute("aria-pressed"),"true");
        assert.equal($("views").children[j].getAttribute("aria-pressed"),"true");
        assert.match($("trial-pick").textContent,i===0?/earlier train/:/earlier time/);
        check();
      }
    }
    if ($("trial-reveal")) await click("trial-reveal");
    assert.equal($("arrival").hidden,false);
    if (book.kiosk) {
      const before=requests.filter(s=>s.startsWith("https:")).length;
      await click("verify-kiosk");
      await until(()=>$("kiosk-checked").textContent.startsWith("Verified"));
      assert.equal(requests.filter(s=>s.startsWith("https:")).length,before+3);
    }
    const direct=await visit("#repair");
    assert.ok(direct.$("trial-arms"));
    assert.match(direct.$("repair-intro").textContent,/earn zero/);
    direct.check();direct.w.close();
    if(book.kiosk){
      const kiosk=await visit("#kiosk-result");
      assert.ok(kiosk.$("verify-kiosk"));
      assert.ok(!kiosk.$("kiosk-result").hidden);
      kiosk.check();kiosk.w.close();
    }
    const trial=await visit("?trace="+hit+"&view=1#repair");
    assert.ok(trial.$("repair-lab").textContent.includes(hit));
    assert.equal(trial.$("trial-arms").children[2].getAttribute("aria-pressed"),"true");
    trial.check();trial.w.close();
  }
  if(book.evening) {
    assert.ok($("opposite").closest(".light"));
    const s=book.evening.stats;
    for(const kind of ["clock","contrast"]) {
      assert.ok($("evening-baseline").textContent.includes(s.strategies[kind].all_four+" / "+s.pairs));
    }
    $("evening-lab").open=true;
    await until(()=>$("evening-verify"));
    const keys=book.evening.rows;
    assert.equal($("evening-select").options.length,keys.length);
    for(const row of [keys[0],keys.at(-1)]) {
      change("evening-select",row.k);
      await until(()=>$("evening-compare").textContent.includes(row.trace));
      for(const n of [0,1,2,3]){
        change("evening-layout",String(n));
        for(const b of $("evening-direction").children) {
          b.click();
          await until(()=>$("evening-compare").textContent.includes("Write the "+b.dataset.word));
          assert.ok($("evening-compare").textContent.includes(row.trace));
          assert.equal(b.getAttribute("aria-pressed"),"true");
          check();
        }
      }
    }
    for (const shortcut of $("evening-stories").children) {
      const filter={"Contrast helped":"gained","Contrast hurt":"lost","Same reply":"same"}[shortcut.textContent];
      if (!filter) continue;
      const row=keys.find(r=>r[filter]);
      const source=row.k.split("-")[0], cost=data(source+"-results.json").scores[row.k].loss;
      const picks=data(source+"-picks.json").runs.find(r=>r.key===row.k).picks;
      shortcut.click();
      await until(()=>$("evening-compare").textContent.includes(row.trace));
      const v=Number($("evening-layout").value);
      if(filter==="same") {
        assert.notEqual(picks.earlier[v],null);
        assert.equal(picks.earlier[v],picks.later[v]);
      } else {
        const passed=choice=>choice!==null && cost[choice]===0;
        assert.equal(passed(picks.earlier[v]),filter==="lost");
        assert.equal(passed(picks.contrast[v]),filter==="gained");
        assert.equal($("evening-compare").querySelector("details").open,true);
      }
      check();
    }
    const n=requests.filter(s=>s.startsWith("https:")).length;
    await click("evening-verify");
    await until(()=>$("evening-status").textContent.startsWith("Verified"));
    assert.equal(requests.filter(s=>s.startsWith("https:")).length,n+3);
    const deep=await visit("?evening="+keys[0].k+"&layout=2&side=later#opposite");
    await until(()=>deep.$("evening-compare").textContent.includes("later.letters"));
    deep.check();deep.w.close();
  }
  w.close();
  const id=Object.keys(lookup).find(t=>!lookup[t][2]);
  const deep=await visit("?trace="+id+"&view=2&show=1#trace");
  assert.ok(deep.$("waterfall").textContent.includes(id));
  assert.equal(deep.$("arrival").hidden,false);
  assert.equal(deep.$("rename").getAttribute("aria-pressed"),"true");
  deep.check();deep.w.close();
  if (book.twins) {
    const twin=await visit("#twins");
    const selected=()=>Array.from(twin.d.querySelectorAll("#twin-cards .picked strong"),e=>e.textContent);
    const controls=twin.$("twin-buttons").children;
    assert.ok(twin.$("twin-panel").open);
    assert.equal(twin.$("twin-labels").textContent,"A · B · B · A");
    assert.deepEqual(selected(),["✓ R 9681","✓ R 9715"]);
    assert.ok(twin.$("twin-cards").textContent.includes("12m 54s later"));
    assert.ok(twin.$("twin-detail").textContent.includes("19:22:51"));
    assert.ok(twin.$("twin-detail").textContent.includes("12m 51s behind"));
    assert.ok(twin.$("twin-prompt").textContent.includes(book.twins.example[1].digest));
    controls[0].click();
    assert.deepEqual(selected(),["✓ K 9209","✓ K 9309"]);
    assert.ok(twin.$("twin-cards").textContent.includes("5m 14s later"));
    assert.equal(controls[0].getAttribute("aria-pressed"),"true");
    controls[1].click();
    assert.equal(controls[0].getAttribute("aria-pressed"),"false");
    assert.equal(twin.d.querySelectorAll("#twin-cards .first").length,1);
    assert.equal(twin.requests.filter(x=>x.startsWith("https:")).length,0);
    if(book.history) {
      const steps=twin.$("updates-at").children;
      const observed=()=>twin.$("updates-board").textContent;
      assert.equal(steps.length,5);
      assert.ok(observed().includes("K would leave in 1m 27s"));
      assert.ok(observed().includes("19:32:38"));
      for(const [i,item] of book.history.timeline.entries()) {
        steps[i].click();
        assert.equal(steps[i].textContent,twin.w.NightlineRail.when(item.at));
        assert.equal(steps[i].getAttribute("aria-pressed"),"true");
        for(const v of item.versions)assert.ok(observed().includes(String(v)));
        for(const t of item.due)assert.ok(observed().includes(twin.w.NightlineRail.when(t)));
      }
      assert.ok(observed().includes("16m 52s earlier"));
      assert.ok(observed().includes("K 9309 ahead"));
      steps[0].click();
      assert.ok(observed().includes("R 9715 ahead by 2m 30s"));
    }
    twin.check();twin.w.close();
  }
  if (book.explore) {
    const a=await visit("#audit");
    const list=id=>Array.from(a.$(id).children);
    const picker=a.$("audit-matches"), action=a.$("audit-open");
    assert.equal(a.$("audit").open,true);
    const totals=new Set();
    const entries=book.explore.byEffect;
    for(const [f,kind] of ["helped","hurt"].entries()){
      list("audit-switch")[f].click();
      assert.ok(a.$("audit-query").textContent.includes("nightline.effect:"+kind));
      for(const [j,name] of ["row","letter","mixed","train"].entries()){
        const selected=list("audit-groups")[j];
        selected.click();
        const n=entries[kind][name]||0;
        assert.equal(Number(selected.lastElementChild.textContent),n);
        assert.equal(selected.getAttribute("aria-pressed"),"true");
        assert.equal(picker.disabled,!n);
        assert.equal(action.disabled,!n);
        assert.doesNotMatch(a.$("audit-result").textContent,/differ/);
        if(!n)continue;
        assert.equal(picker.length,n);
        for (const option of Array.from(picker.options)){
          const [,id,model]=option.text.split(" · ");
          const row=book.rows.find(r=>r.k===id),i=book.models.findIndex(m=>book.titles[m]===model);
          assert.equal(row.e[i],f?"-":"+");
          assert.equal(row.p[i],name[0]);
          assert.ok(!totals.has(id+model));
          totals.add(id+model);
        }
        picker.selectedIndex=n-1;
        const [,key,title]=picker.options[n-1].text.split(" · ");
        action.click();
        await until(()=>a.$("waterfall").querySelector("h3")?.textContent===title+" · "+key &&
          a.d.activeElement===a.$("waterfall").querySelector("h3"));
        assert.equal(a.w.location.hash,"#trace");
        assert.equal(a.$("arrival").hidden,false);
        assert.match(a.$("waterfall").querySelector(".joined").textContent,f?/A later arrival/:/An earlier arrival/);
        assert.ok(a.d.querySelector(".trace-name a").href.includes("show=1"));
        a.check();
      }
    }
    const effects=book.explore.effects;
    assert.equal(totals.size,effects.helped+effects.hurt);
    assert.equal(a.requests.filter(u=>u.startsWith("https:")).length,0);
    a.w.close();
  }
  if(book.recovery) {
    const incident=await visit("?trace="+book.recovery.trace.slice(0,8)+"#trace");
    const marker=incident.d.querySelector(".incident");
    const controls=marker.querySelectorAll("button");
    const visibility=()=>Array.from(incident.d.querySelectorAll('.receipt-tag[data-present=true]'),
      tag=>tag.closest("li").dataset.span.slice(0,8)).sort();
    assert.equal(controls.length,2);
    assert.equal(controls[0].getAttribute("aria-pressed"),"true");
    assert.deepEqual(visibility(),book.recovery.before.slice().sort());
    assert.ok(marker.textContent.includes("1 of 7 spans") && marker.textContent.includes("1,099"));
    assert.equal(incident.d.querySelectorAll(".receipt-tag").length,7);
    const first=incident.d.querySelector(".spans").textContent;
    controls[1].click();
    assert.equal(controls[0].getAttribute("aria-pressed"),"false");
    assert.equal(controls[1].getAttribute("aria-pressed"),"true");
    assert.ok(marker.textContent.includes("7 of 7 spans") && marker.textContent.includes("1,100"));
    assert.deepEqual(visibility(),book.recovery.after.slice().sort());
    controls[0].click();
    assert.equal(incident.d.querySelector(".spans").textContent,first);
    assert.equal(incident.requests.filter(x=>x.startsWith("https://")).length,0);
    incident.check();incident.w.close();
  }
  if(book.context) {
    const local=await visit("?pair=w1-040&view=2#context");
    const body=()=>local.$("context-rows").textContent;
    assert.equal(local.$("context").open,true);
    assert.ok(body().includes("BABA") && body().includes("AAAA"));
    assert.ok(body().includes("19 / 93") && body().includes("6 / 93"));
    local.$("context-rows").querySelector("button").click();
    assert.ok(body().includes("90 / 93") && body().includes("92 / 93"));
    local.check();local.w.close();
  }
  const dated=await visit("?ride=HKI-KE#live");
  await until(()=>dated.$("live-status").dataset.source==="recorded");
  assert.equal(dated.$("direction").value,"HKI-KE");
  assert.match(dated.d.querySelector(".wait-warning").textContent,
    /Waiting for R 9679 means letting K 9199 go.*no live arrival estimate.*Recheck/);
  dated.$("later").click();
  await until(()=>dated.$("live-score").textContent.includes("0m 55s later"));
  const trainName=r=>r.line+" "+r.number;
  const visible=()=>Array.from(dated.d.querySelectorAll("#live-board h4"),e=>e.textContent);
  for(const item of JSON.parse(read("ride.json"))){
    dated.$("direction").value=item.route;
    dated.$("direction").dispatchEvent(new dated.w.Event("change"));
    assert.equal(dated.$("live-score").textContent,"");
    dated.$("recorded").click();
    await until(()=>!dated.$("live-actions").hidden);
    assert.match(dated.$("live-status").textContent,/Recorded trip/);
    assert.equal(dated.$("miss").hidden,false);
    assert.deepEqual(visible(),item.rides.slice(0,2).map(trainName));
    for(const offset of [0,1]){
      if(offset===1){
        dated.$("miss").click();
        assert.deepEqual(visible(),item.rides.slice(1).map(trainName));
        assert.equal(dated.$("miss").hidden,true);
        assert.equal(dated.$("live-score").textContent,"");
      }
      dated.$("later").click();
      await until(()=>dated.$("live-score").textContent.includes("Recorded check"));
      const actual=item.facts.slice(offset,offset+2).map(x=>x.reached);
      const pick=dated.w.NightlineRail.pick(item.rides.slice(offset,offset+2)).winner;
      const [first,next]=item.rides.slice(offset,offset+2);
      const waiting=pick===1 && (next.etd??next.dep)>(first.etd??first.dep);
      assert.equal(!!dated.d.querySelector(".wait-warning"),waiting);
      const late=actual[pick]!==Math.min(...actual);
      assert.equal(dated.$("live-score").textContent.endsWith("later."),late);
      for(const t of actual)assert.ok(dated.$("live-score").textContent.includes(dated.w.NightlineRail.when(t)));
    }
    dated.check();
  }
  assert.equal(dated.requests.filter(x=>x==="ride.json").length,1);
  assert.equal(dated.requests.filter(x=>x.startsWith("https:")).length,0);
  dated.w.close();
  // Live UI with a controlled clock. Make a change to the arrival estimate, then
  // simulate the feed failing and a missed train reappearing on a later board.
  const live=await visit("#live");
  const fixture=JSON.parse(read("ride.json")).find(r=>r.route==="HKI-KE");
  let time=fixture.at, calls=0;
  const iso=sec=>new Date(sec*1000).toISOString();
  const trains=fixture.rides.map(r=>({
    departureDate:r.date,trainNumber:r.number,commuterLineID:r.line,trainCategory:"Commuter",cancelled:false,
    timeTableRows:[
      {stationShortCode:r.origin,type:"DEPARTURE",trainStopping:true,commercialStop:true,cancelled:false,scheduledTime:iso(r.dep)},
      {stationShortCode:r.stop,type:"ARRIVAL",trainStopping:true,commercialStop:true,cancelled:false,scheduledTime:iso(r.arr)}
    ]
  }));
  live.w.Date.now=()=>time;
  live.w.fetch=async(url,opts)=>{
    assert.equal(url,live.w.NightlineRail.boardURL(fixture.route));
    assert.equal(opts.credentials,"omit");
    assert.equal(opts.referrerPolicy,"no-referrer");
    assert.equal(opts.method,"GET");
    assert.ok(opts.headers["Digitraffic-User"]);
    calls++;
    if (calls===3) return {ok:false,status:503};
    const rows=structuredClone(trains);
    if (calls>=2) rows[1].timeTableRows[1].liveEstimateTime=iso(fixture.rides[1].arr+220);
    if (calls===6) rows[0].cancelled=true;
    return {ok:true,json:async()=>rows};
  };
  const refresh=async(seconds)=>{
    time+=seconds*1000;
    live.$("fetch").click();
    await until(()=>!live.$("fetch").disabled);
    live.check();
    return live.$("live-status").textContent;
  };
  const headings=()=>Array.from(live.d.querySelectorAll("#live-board h4"),e=>e.textContent);
  assert.match(await refresh(0),/Board received/);
  assert.equal(live.$("fetch").textContent,"Check for changes");
  assert.deepEqual(headings(),["K 9199","R 9679"]);
  assert.match(live.d.querySelector(".wait-warning").textContent,/no live arrival estimate/);
  assert.match(await refresh(59),/Same saved board/);
  assert.equal(calls,1);
  assert.match(await refresh(1),/changed from R 9679 to K 9199/);
  assert.equal(live.d.querySelector(".wait-warning"),null);
  assert.match(await refresh(60),/Showing the old board/);
  assert.deepEqual(headings(),["K 9199","R 9679"]);
  assert.match(await refresh(5),/still shows K 9199 first/);
  live.$("miss").click();
  assert.deepEqual(headings(),["R 9679","K 9203"]);
  await refresh(60);
  assert.deepEqual(headings(),["R 9679","K 9203"]);
  live.$("direction").dispatchEvent(new live.w.Event("change"));
  assert.equal(live.$("fetch").textContent,"Read current board");
  await refresh(0);
  assert.deepEqual(headings(),["K 9199","R 9679"]);
  assert.match(await refresh(60),/eligible departures have changed/);
  assert.deepEqual(headings(),["R 9679","K 9203"]);
  live.$("miss").click();
  assert.equal(live.$("live-actions").hidden,true);
  assert.deepEqual(headings(),["K 9203"]);
  live.check();live.w.close();
  const missing=await visit("?ride=HKI-KE#live","ride.json");
  assert.match(missing.$("live-status").textContent,/could not/);
  assert.ok(!missing.$("fetch").disabled && missing.$("live-actions").hidden);
  assert.equal(missing.requests.filter(x=>x.startsWith("https:")).length,0);
  missing.w.close();
  const clip=await visit("#film");
  const film=clip.$("film"), player=film.querySelector("video");
  assert.equal(film.open,true);
  assert.ok(player.controls && !player.autoplay && !player.loop && player.preload==="none");
  assert.equal(player.getAttribute("src"),"rail-film.mp4");
  assert.ok(film.querySelector('a[href="rail-film.txt"]'));
  film.open=false;
  clip.w.document.querySelector('a[href="#film"]').click();
  assert.equal(film.open,true);
  clip.check();clip.w.close();
  const no=await visit("","overview.json");
  assert.match(no.$("load-message").textContent,/Could not/);
  assert.equal(no.$("board").hidden,true);
  assert.equal(no.$("direction").options.length,16);
  no.w.close();
  const corrupt=await visit("",book.featured.example.split("-")[0]+"-links.json");
  assert.match(corrupt.$("load-message").textContent,/could not be verified/);
  assert.equal(corrupt.$("board").hidden,true);
  corrupt.w.close();
  console.log("UI controls, model layouts, archive links, failure states, isolated network and",count,"CSS declarations checked.");
})().catch(e=>{console.error(e);process.exitCode=1;});
