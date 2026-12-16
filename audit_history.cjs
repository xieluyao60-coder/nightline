/* Cross-check the exact historical versions behind the eight station snapshots.
 * No network access. The optional archive holds the unmodified Digitraffic responses.
 */
"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs"), path = require("node:path");
const {gunzipSync} = require("node:zlib"), {createHash} = require("node:crypto");
const rail = require("./docs/arrivals.js"), history = require("./docs/rail-history.js");
const dir = path.join(__dirname,"evidence","rail");
const read = name => JSON.parse(fs.readFileSync(path.join(dir,name+".json")));
const versionFile = path.join(dir,"history.json");
const waves = ["w1","w2","w3","w4","w5","w6","e1","e2"];
const when = s => Date.parse(s)/1000;
const totals = values => {
  const n={};
  for (const v of values) n[v]=(n[v]||0)+1;
  return n;
};
function inventory(windows=waves, date="2026-12-15") {
  const byTrain=new Map(), pairs=[];
  for (const w of windows) {
    const board=read(w+"-board");
    const used=new Set();
    for (const r of board.races) {
      const ids=[r.left,r.right];
      ids.forEach(id=>used.add(id));
      pairs.push(ids.map(id=>w+"/"+id));
    }
    for (const r of board.offers.filter(t=>used.has(t.id))) {
      assert.equal(r.date,date);
      if (!byTrain.has(r.number)) byTrain.set(r.number,[]);
      const served=when(board.feeds[r.origin].served);
      assert.ok(Number.isInteger(served));
      byTrain.get(r.number).push({id:w+"/"+r.id,ride:r,served});
    }
  }
  return {byTrain,pairs};
}
function latest(events, ride, at) {
  const available=events.filter(e=>when(e.id.fetchDate)<=at);
  const state=history.project(available.at(-1),ride);
  assert.ok(state && !state.unknown && state.reached===null);
  return state;
}
// Merge changes to both estimates up to the first strict K lead, even after K has departed.
function timeline(pair,streams,served) {
  const times=new Set([served]);
  for (const events of streams) {
    for (const e of events) {
      const t=when(e.id.fetchDate);
      if(t>served) times.add(t);
    }
  }
  const changes=[];
  for (const at of [...times].sort((a,b)=>a-b)) {
    const states=pair.map((r,i)=>latest(streams[i],r,at));
    const due=states.map((s,i)=>s.eta??pair[i].arr);
    if (changes.length && due.every((d,i)=>changes.at(-1).due[i]===d)) continue;
    const versions=states.map(s=>s.version);
    changes.push({at,due,versions});
    if (due[0]<due[1]) break;
  }
  return changes;
}
function summarize(checks, pairs) {
  const groups=pairs.map(ids=>{
    const s=ids.map(id=>checks[id].status);
    if (s.every(v=>v==="matched")) return "matched";
    if (s.every(v=>v==="matched"||v==="later")) return "later";
    return "unconfirmed";
  });
  return {calls:totals(Object.values(checks).map(c=>c.status)),pairs:totals(groups)};
}
function loadStream(folder,n,date="2026-12-15") {
  const name=path.join(folder,n+".json");
  const raw=gunzipSync(fs.readFileSync(name+".gz"));
  const meta=JSON.parse(fs.readFileSync(name+".meta"));
  const events=JSON.parse(raw);
  assert.equal(meta.url,rail.serviceURL({date,number:n},true));
  assert.equal(events.length,meta.records);
  assert.equal(createHash("sha256").update(raw).digest("hex"),meta.sha256);
  for (const e of events) {
    assert.equal(e.id.trainNumber,n);
    assert.equal(e.id.departureDate,date);
  }
  events.sort((a,b)=>when(a.id.fetchDate)-when(b.id.fetchDate)||a.version-b.version);
  const {url,served,sha256,records}=meta;
  return {events,source:{url,served,sha256,records}};
}
function example(folder) {
  const b=read("e1-board"), r=b.races.find(x=>x.id==="e1-040");
  const pair=[r.left,r.right].map(id=>b.offers.find(t=>t.id===id));
  const streams=pair.map(t=>loadStream(folder,t.number).events);
  const start=when(b.feeds.HKI.served);
  const log=timeline(pair,streams,start);
  assert.deepEqual(log[0].versions,pair.map(t=>t.version));
  return log;
}
function compute(folder, index) {
  const checks={},sources={};
  for (const [number,entries] of index.byTrain) {
    const {events,source}=loadStream(folder,number);
    sources[number]=source;
    for (const {id,ride,served} of entries) {
      checks[id]={version:ride.version,...history.verify(events,ride,served)};
    }
  }
  const credit=read("w1-board").credit;
  return {credit,summary:summarize(checks,index.pairs),timeline:example(folder),checks,sources};
}
function check(record, index) {
  assert.equal(record.credit,read("w1-board").credit);
  assert.equal(Object.keys(record.sources).length,index.byTrain.size);
  let total=0;
  for (const [number,entries] of index.byTrain) {
    const source=record.sources[number];
    assert.equal(source.url,rail.serviceURL(entries[0].ride,true));
    assert.ok(source.records>0 && Number.isInteger(when(source.served)));
    assert.match(source.sha256,/^[a-f0-9]{64}$/);
    for(const {id,ride,served} of entries) {
      total++;
      const c=record.checks[id];
      assert.equal(c.version,ride.version);
      assert.ok(["matched","later","absent","duplicate","different"].includes(c.status));
      if (["matched","later"].includes(c.status)) {
        assert.ok(Number.isInteger(c.at) && c.at<=when(source.served));
        assert.equal(c.at<=served,c.status==="matched");
      }
    }
  }
  assert.equal(total,Object.keys(record.checks).length);
  assert.deepEqual(record.summary,summarize(record.checks,index.pairs));
  const b=read("e1-board"), race=b.races.find(x=>x.id==="e1-040");
  const pair=[race.left,race.right].map(id=>b.offers.find(t=>t.id===id));
  const log=record.timeline, first=log[0], end=log.at(-1);
  assert.equal(first.at,when(b.feeds.HKI.served));
  assert.deepEqual(first.versions,pair.map(t=>t.version));
  assert.deepEqual(first.due,pair.map(t=>t.eta??t.arr));
  for (const [i,t] of log.entries()) {
    assert.ok(t.due.length===2 && t.due.every(Number.isInteger));
    assert.ok(t.versions.length===2 && t.versions.every(Number.isSafeInteger));
    if(i) assert.ok(t.at>log[i-1].at && t.due.some((v,j)=>v!==log[i-1].due[j]));
    assert.equal(t.due[0]<t.due[1],t===end);
  }
  const left=read("e1-results").facts[race.left].left;
  assert.equal(end.at-left,1012);
  console.log(index.byTrain.size,"services,",total,"station legs,",index.pairs.length,
    "pairs. History checks:",record.summary,"First K lead",end.at-left,"s after departure.");
}
function recheckDay(file, windows=waves) {
  const official=JSON.parse(fs.readFileSync(file));
  let n=0, revised=0;
  for(const w of windows) {
    const board=read(w+"-board");
    const byId=new Map(board.offers.map(r=>[r.id,r]));
    for(const [key,fact] of Object.entries(read(w+"-results").facts)) {
      const ride=byId.get(key);
      const trains=official.filter(t=>t.trainNumber===ride.number && t.departureDate===ride.date);
      assert.equal(trains.length,1,key);
      const {version,...endpoints}=fact;
      const current=rail.actual(trains,ride);
      assert.deepEqual(current,endpoints,w+"/"+key);
      if(trains[0].version!==version)revised++;
      n++;
    }
  }
  console.log(n,"journeys matched including departure, arrival and status.",revised,"version counters differed.");
}
if (require.main===module && process.argv[2]==="--day") recheckDay(process.argv[3]);
else if (require.main===module) {
  const [folder,option]=process.argv.slice(2);
  assert.ok(!option || option==="--write");
  const index=inventory();
  const record=folder?compute(folder,index):read("history");
  check(record,index);
  if (option==="--write") fs.writeFileSync(versionFile,JSON.stringify(record)+"\n",{flag:"wx"});
  else if (folder) assert.deepEqual(record,read("history"));
}
module.exports={example,inventory,summarize,loadStream,recheckDay};
