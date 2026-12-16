/* Second endpoint cross-checks. The one-minute comparison is retrospective.
 * Source © Fintraffic / https://www.digitraffic.fi/ under CC BY 4.0.
 * Selected versions and stop times. https://www.digitraffic.fi/en/terms-of-service/
 */
"use strict";
const assert=require("node:assert/strict"), path=require("node:path"), fs=require("node:fs");
const archive=require("./audit_history.cjs");
const history=require("./docs/rail-history.js"), rail=require("./docs/arrivals.js");
const dir=path.join(__dirname,"evidence","rail"), day="2026-12-16";
const read=name=>JSON.parse(fs.readFileSync(path.join(dir,name+".json"),"utf8"));
const waves=["m1","m2","m3","m4","m5","m6"];
const when=iso=>Date.parse(iso)/1000;
const freq=list=>list.reduce((o,key)=>{o[key]=(o[key]||0)+1;return o;},{});
function inputs(){
  return waves.flatMap(w=>{
    const b=read(w+"-board"), offers=new Map(b.offers.map(r=>[r.id,r]));
    const results=read(w+"-results");
    return b.races.map(({id,left,right})=>{
      const rides=[offers.get(left),offers.get(right)];
      const at=Math.min(...rides.map(r=>r.dep))-60;
      return {id,w,rides,at,result:results.scores[id],facts:[results.facts[left],results.facts[right]]};
    });
  });
}
// Only compare pairs where the archive can corroborate both original projections.
function reason(item,checks,states) {
  const {w,rides,at,facts,result}=item;
  if (!result.loss) return "unresolved";
  if (!rides.every(r=>checks[w+"/"+r.id].status==="matched")) return "unconfirmed";
  if (facts.some(f=>f.left<=at)) return "already_left";
  if (!states.every(s=>s && !s.unknown && s.at<=at && s.left===null && s.reached===null &&
      (s.eta===null || Number.isInteger(s.eta)))) return "no_snapshot";
  const before=rail.pick(rides).winner;
  const after=rail.pick(rides.map((r,i)=>({...r,eta:states[i].eta}))).winner;
  if (before===after) return result.loss[before]===0?"held_win":"held_loss";
  if (result.loss[before]===result.loss[after]) return "changed_tie";
  return result.loss[before]===0?"changed_to_loss":"changed_to_win";
}
function rebuild(folder,index,pairs){
  const checks={},sources={},byNumber=new Map();
  for (const item of pairs) item.rides.forEach((r,i)=>{
    if (!byNumber.has(r.number)) byNumber.set(r.number,[]);
    byNumber.get(r.number).push({item,i});
  });
  const snapshots={};
  for (const [number,rides] of index.byTrain){
    const {events,source}=archive.loadStream(folder,number,day);
    sources[number]=source;
    for (const {id,ride,served} of rides) {
      checks[id]={version:ride.version,...history.verify(events,ride,served)};
    }
    for (const {item,i} of byNumber.get(number)){
      assert.ok(when(source.served)>item.at);
      const entry=events.filter(x=>when(x.id.fetchDate)<=item.at).at(-1);
      const state=history.project(entry,item.rides[i]);
      const record=snapshots[item.id]??={at:item.at,states:[null,null]};
      if (state) {
        const {at,version,eta,left,reached,unknown}=state;
        record.states[i]={at,version,eta,left,reached,unknown};
      }
    }
  }
  const outcomes=freq(pairs.map(p=>reason(p,checks,snapshots[p.id].states)));
  return {credit:read("m1-board").credit,summary:archive.summarize(checks,index.pairs),
          outcomes,checks,sources,snapshots};
}
function inspect(record,index,pairs){
  assert.equal(record.credit,read("m1-board").credit);
  assert.equal(Object.keys(record.sources).length,index.byTrain.size);
  let calls=0;
  for (const [n,entries] of index.byTrain) {
    const source=record.sources[n];
    assert.equal(source.url,rail.serviceURL(entries[0].ride,true));
    assert.match(source.sha256,/^[a-f0-9]{64}$/);
    assert.ok(source.records>0 && Number.isInteger(when(source.served)));
    for (const {id,ride,served} of entries){
      const check=record.checks[id]; calls++;
      assert.equal(ride.version,check.version);
      assert.ok(["matched","later","absent","duplicate","different"].includes(check.status));
      if(["matched","later"].includes(check.status)){
        assert.ok(Number.isInteger(check.at) && check.at<=when(source.served));
        assert.equal(check.at<=served,check.status==="matched");
      }
    }
  }
  assert.equal(calls,Object.keys(record.checks).length);
  assert.deepEqual(record.summary,archive.summarize(record.checks,index.pairs));
  assert.equal(pairs.length,Object.keys(record.snapshots).length);
  const outcomes=pairs.map(item=>{
    const {at,states}=record.snapshots[item.id];
    assert.equal(at,item.at);
    assert.equal(states.length,2);
    for (let i=0;i<2;i++){
      const s=states[i];
      assert.ok(at<when(record.sources[item.rides[i].number].served));
      if (!s) continue;
      assert.ok(Number.isInteger(s.at) && s.at<=at && Number.isSafeInteger(s.version));
      for(const k of ["eta","left","reached"]) assert.ok(s[k]===null||Number.isInteger(s[k]));
    }
    return reason(item,record.checks,states);
  });
  assert.deepEqual(record.outcomes,freq(outcomes));
  console.log(index.byTrain.size,"services,",calls,"calls,",pairs.length,"pairs.",record.summary);
  console.log("Retrospective, one minute before the first planned departure.",record.outcomes);
}
if(require.main===module){
  const [folder,option]=process.argv.slice(2);
  if (folder==="--day") archive.recheckDay(option,waves);
  else {
    assert.ok(!option || option==="--write");
    const index=archive.inventory(waves,day),pairs=inputs();
    const record=folder?rebuild(folder,index,pairs):read("morning-history");
    inspect(record,index,pairs);
    if (option==="--write") fs.writeFileSync(path.join(dir,"morning-history.json"),JSON.stringify(record)+"\n",{flag:"wx"});
    else if(folder) assert.deepEqual(record,read("morning-history"));
  }
}
module.exports={reason};
