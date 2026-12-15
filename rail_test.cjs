// Full client-side replay against Python receipts. Local files only.
"use strict";
const fs=require("node:fs"),path=require("node:path");
const assert=require("node:assert/strict");
const crypto=require("node:crypto").webcrypto;
const replay=require("./docs/rail-replay.js"),rail=require("./docs/arrivals.js");
const base=path.resolve(process.argv[2] || "docs/rail");
const read=f=>JSON.parse(fs.readFileSync(path.join(base,f+".json"),"utf8"));
const overview=read("overview");
const traces=read("traces");
const models=overview.models;
const readLocal=async url=>{
  assert.match(url,/^rail\/(w[1-6]|e[12])-(board|picks|results|links|answers)\.json$/);
  return {ok:true,arrayBuffer:async()=>fs.readFileSync(path.join(base,url.slice(5)))};
};
async function test(){
  assert.deepEqual(overview.names,rail.names);
  if(overview.twins) {
    const [first,later]=overview.twins.example;
    assert.deepEqual(first.table,later.table);
    assert.equal(first.labels,later.labels);
    assert.equal(first.digest,later.digest);
    const queries=[replay.instruction,...replay.titles.map((_,i)=>replay.prompt(first.table,i))].join("\n\n");
    assert.equal(await replay.sha256(Buffer.from(queries),crypto),first.digest);
    for (const entry of [first,later]) {
      const wave=entry.key.split("-")[0],current=wave.startsWith("w");
      const seal=(current?overview.seals:overview.evening.seals)[wave];
      const payload=await replay.load(wave,seal,readLocal,crypto);
      const view=current ? replay.inspect(payload,entry.key,models[0]) : replay.opposite(payload,entry.key);
      assert.deepEqual(entry.loss,view.loss);
      assert.deepEqual(entry.reached,view.facts.map(r=>r.reached));
      assert.deepEqual(entry.left,view.facts.map(r=>r.left));
      assert.deepEqual(entry.scheduled,view.rides.map(r=>r.dep));
      assert.deepEqual(entry.lines,view.rides.map(replay.code));
      assert.deepEqual(entry.table,view.table);
      assert.equal(entry.trace,current?view.record.trace:view.run.trace);
      assert.equal(entry.labels,current?view.record.labels:view.presentations.map(p=>p.original.reply.text).join(""));
    }
  }
  assert.equal(models.length,11);
  assert.equal(Object.keys(traces).length,overview.rows.length*22 + (overview.study?.arms.time.pairs || 0)*3);
  const stats=overview.stats;
  const counts=Object.fromEntries(models.map(k=>[k,{correct:0,robust:0,pattern:{},effects:{},views:[0,0,0,0]}]));
  const physical=new Set(),known=new Set();
  let fromKiosk=0,kioskCorrect=0,kioskLoss=0;
  let pairs=0,runCount=0,firstCorrect=0,checkCorrect=0,records=0;
  for(const [s,entry] of Object.entries(overview.seals)){
    const payload=await replay.load(s,entry,readLocal,crypto);
    const keys=overview.rows.filter(r=>r.k.startsWith(s+"-"));
    assert.equal(keys.length,entry.count);
    for(const sample of keys){
      pairs++;
      const main=replay.inspect(payload,sample.k,models[0]);
      assert.equal(rail.pick(main.rides).winner,main.pick);
      assert.deepEqual(sample.codes,main.rides.map(replay.code));
      assert.deepEqual(sample.cost,main.loss);
      assert.equal(sample.pick,main.pick);
      assert.equal(sample.scheduled,Number(main.rides[1].arr<main.rides[0].arr));
      assert.equal(replay.lossesAt(main.rides,main.facts,main.rides[0].dep),null);
      assert.equal(replay.lossesAt(main.rides,main.facts,main.facts[0].left),null);
      const separate=overview.kiosk?.batches[s];
      if (separate){
        const loss=replay.lossesAt(main.rides,main.facts,replay.moment(separate.proof.createdAt));
        if (loss) {
          fromKiosk++;
          kioskCorrect+=Number(loss[main.pick]===0);
          kioskLoss+=loss[main.pick];
        }
      }
      assert.equal(sample.t,main.rides[0].dep);
      assert.ok(rail.routes.includes(sample.route));
      firstCorrect+=Number(main.loss?.[0]===0);
      checkCorrect+=Number(main.loss?.[main.pick]===0);
      for(const r of main.rides) physical.add(rail.serviceURL(r));
      if (entry.hashes.answers) {
        assert.ok(main.study);
        for(const arm of replay.arms){
          const trial=main.study[arm];
          assert.deepEqual(trial.choices,trial.record.picks);
          const id=trial.record.trace;
          assert.ok(!known.has(id));
          assert.deepEqual(traces[id],[sample.k,0,arm]);
          known.add(id);records++;
        }
      }
      const expected=[replay.instruction,...[0,1,2,3].map(v=>replay.prompt(main.table,v))].join("\n\n");
      assert.equal(await replay.sha256(new TextEncoder().encode(expected),crypto),main.controls.prompt);
      for(const [i,name] of models.entries()){
        const view=replay.inspect(payload,sample.k,name);
        const row=view.record;
        runCount++;
        const score=counts[name];
        const old=row.proposed;
        score.correct+=Number(view.loss?.[old]===0);
        score.pattern[row.pattern]=(score.pattern[row.pattern]||0)+1;
        score.effects[view.effect]=(score.effects[view.effect]||0)+1;
        let correct=0;
        for(const v of [0,1,2,3]){
          const index=replay.decode(row.labels,v);
          assert.equal(replay.alias(v,index),row.labels[v]);
          assert.equal(replay.viewOrder(v).length,2);
          const ok=Number(view.loss?.[index]===0);
          correct+=ok;score.views[v]+=ok;
        }
        score.robust+=Number(correct===4);
        assert.ok(replay.filtered(sample,i,sample.route,row.pattern[0]));
        assert.equal(replay.filtered(sample,i,"","wrong"),!!view.loss?.[view.pick]);
        assert.equal(replay.filtered(sample,i,"","+"),view.effect==="helped");
        assert.equal(replay.filtered(sample,i,"","-"),view.effect==="hurt");
        for(const id of [row.trace,view.linked[0]]){
          assert.ok(!known.has(id));
          assert.deepEqual(traces[id],[sample.k,i]);known.add(id);records++;
        }
      }
    }
    // Verify the published bytes offline. Live API checks are opt-in on the page.
    const fixture=async url=>{
      if(url.startsWith("https://api.github.com/"))return {ok:true,arrayBuffer:async()=>Buffer.from(JSON.stringify({
        id:entry.proof.databaseId,head_sha:entry.proof.headSha,created_at:entry.proof.createdAt,
        html_url:entry.proof.url,conclusion:"success",repository:{full_name:"xieluyao60-coder/nightline"}
      }))};
      assert.ok(url.startsWith("https://raw.githubusercontent.com/xieluyao60-coder/nightline/"+entry.proof.headSha+"/"));
      return readLocal("rail/"+url.split("/").pop());
    };
    let requests=0;
    const reset=Math.ceil(Date.now()/1000)+300;
    await assert.rejects(()=>replay.verify(s,entry,async()=>{
      requests++;
      return {ok:false,status:403,headers:new Map([["x-ratelimit-remaining","0"],["x-ratelimit-reset",String(reset)]])};
    },crypto),e=>e.limit&&e.reset===reset*1000);
    assert.equal(requests,1);
    const receipt=await replay.verify(s,entry,fixture,crypto);
    assert.equal(receipt.answersHash,entry.hashes.answers);
    if(entry.hashes.answers){
      const forged={...entry,hashes:{...entry.hashes,answers:"0".repeat(64)}};
      await assert.rejects(()=>replay.verify(s,forged,fixture,crypto),/differs/);
    }
    assert.equal(receipt.commit,entry.proof.headSha);
    const bad={...entry,hashes:{...entry.hashes,picks:"f".repeat(64)}};
    await assert.rejects(()=>replay.load(s,bad,readLocal,crypto),/mismatch/);
    await assert.rejects(()=>replay.verify(s,bad,fixture,crypto),/differs/);
  }
  for(const id of Object.keys(traces).slice(0,10))assert.deepEqual(replay.search(traces,id),traces[id]);
  assert.throws(()=>replay.search(traces,"<injection>"));
  assert.throws(()=>replay.search({aaaaaa1:1,aaaaaa2:2},"aaaaaa"));
  if (overview.evening) {
    const totals={original:0,earlier:0,later:0,contrast:0};
    let dual=0,reversals=0;
    for (const [w,entry] of Object.entries(overview.evening.seals)) {
      const payload=await replay.load(w,entry,readLocal,crypto);
      for(const row of overview.evening.rows.filter(r=>r.k.startsWith(w+"-"))) {
        const {run,presentations,loss}=replay.opposite(payload,row.k);
        assert.equal(row.trace,run.trace);
        assert.ok(!known.has(run.trace));known.add(run.trace);
        let both=true;
        for(const arm of Object.keys(totals)){
          const win=loss!==null&&presentations.every(r=>{
            const choice=arm==="contrast"?r.contrast:r[arm].id;
            return choice!==null&&loss[choice]===(arm==="later"?Math.max(...loss):0);
          });
          totals[arm]+=Number(win);
          if(arm==="earlier"||arm==="later") both=both&&win;
        }
        assert.equal(row.both,both);dual+=Number(both);
        for(const p of presentations){
          if(p.earlier.id!==null&&p.later.id!==null&&p.earlier.id!==p.later.id)reversals++;
        }
      }
    }
    const {strategies,totals:counts}=overview.evening.stats;
    for(const name of Object.keys(totals))assert.equal(totals[name],strategies[name].all_four);
    assert.equal(dual,counts.both_directions);
    assert.equal(reversals,counts.reversed_calls);
  }
  assert.equal(records,Object.keys(traces).length);
  assert.equal(pairs,stats.n);
  assert.equal(firstCorrect,stats.policies.first.correct);
  assert.equal(checkCorrect,stats.policies.clock.correct);
  assert.equal(physical.size,stats.trains);
  if (overview.kiosk) {
    const total=overview.kiosk.total;
    assert.deepEqual([fromKiosk,kioskCorrect,kioskLoss],[total.observed,total.correct,total.seconds]);
  }
  for(const [name,score]of Object.entries(counts)){
    const m=stats.models[name];
    assert.equal(m.normal.correct,score.correct);assert.equal(m.robust,score.robust);
    for(const field of ["pattern","effects","views"])assert.deepEqual(m[field],score[field]);
  }
  console.log("Verified",pairs,"boards,",physical.size,"trains,",runCount*4,"chats,",records,"trace references and every prompt digest.");
}
test().catch(err=>{console.error(err);process.exitCode=1;});
