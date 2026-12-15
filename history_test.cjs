"use strict";
const assert=require("node:assert/strict");
const history=require("./docs/rail-history.js"),rail=require("./docs/arrivals.js");
const b=require("./evidence/rail/w1-board.json");
const example=b.races.find(r=>r.id==="w1-040");
const pair=[example.left,example.right].map(id=>structuredClone(b.offers.find(r=>r.id===id)));
const served=Date.parse(b.feeds.HKI.served)/1000;
const iso=s=>new Date(s*1000).toISOString();
function event(ride, at=served) {
  const {number:trainNumber,date:departureDate,line:commuterLineID,version}=ride;
  const id={trainNumber,departureDate,fetchDate:iso(at)};
  const rows=[];
  const props={cancelled:false,commercialStop:true,trainStopping:true};
  rows[ride.leave]={...props,type:"DEPARTURE",stationShortCode:ride.origin,scheduledTime:iso(ride.dep)};
  rows[ride.reach]={...props,type:"ARRIVAL",stationShortCode:ride.stop,scheduledTime:iso(ride.arr)};
  if(ride.etd!==null)rows[ride.leave].liveEstimateTime=iso(ride.etd);
  if(ride.eta!==null)rows[ride.reach].liveEstimateTime=iso(ride.eta);
  return {id,version,json:{version,trainNumber,departureDate,commuterLineID,
    trainCategory:"Commuter",cancelled:false,timeTableRows:rows}};
}
const r=pair[0], stamp=event(r);
const check=rows=>history.verify(rows,r,served).status;
assert.equal(check([stamp]),"matched");
assert.equal(check([event(r,served+1)]),"later");
assert.equal(check([stamp,stamp]),"duplicate");
assert.equal(check([event({...r,version:r.version+1})]),"absent");
assert.equal(check([event({...r,line:"Z"})]),"different");
assert.equal(check([event({...r,eta:r.arr})]),"different");
assert.equal(check([event({...r,etd:r.dep})]),"different");
assert.equal(check([event({...r,arr:r.arr+1})]),"different");
assert.equal(check([event({...r,origin:r.stop})]),"different");
assert.equal(check([event({...r,date:"2026-12-14"})]),"different");
for (const index of [r.leave,r.reach]) {
  for (const props of [{commercialStop:false},{trainStopping:false},{unknownDelay:true},{actualTime:iso(r.dep)},
    {type:"OTHER"},{cancelled:true},{liveEstimateTime:"not a time"}]) {
    const changed=event(r);
    Object.assign(changed.json.timeTableRows[index],props);
    assert.equal(check([changed]),"different");
  }
}
const estimated={...r,etd:r.dep+12,eta:r.arr+67};
assert.equal(history.verify([event(estimated)],estimated,served).status,"matched");
assert.equal(check([event(estimated)]),"different");
(async()=>{
  let calls=0, clock=0;
  const get=history.client(async(url,opts)=>{
    calls++;
    assert.equal(opts.credentials,"omit");
    assert.equal(opts.referrerPolicy,"no-referrer");
    assert.equal(opts.mode,"cors");
    assert.ok(opts.headers["Digitraffic-User"]);
    const ride=pair.find(t=>url===rail.serviceURL(t,true));
    assert.ok(ride);
    return {ok:true,json:async()=>[event(ride,served-1)]};
  },()=>clock);
  assert.deepEqual((await get(pair,served)).map(v=>v.status),["matched","matched"]);
  await get(pair,served);
  assert.equal(calls,2);
  await assert.rejects(get(pair,served-2),/six seconds/);
  clock=6000;
  assert.deepEqual((await get(pair,served-2)).map(v=>v.status),["later","later"]);
  assert.equal(calls,4);
  console.log("Historical estimates, service identity, delayed records, cache and rate checks verified.");
})().catch(e=>{console.error(e);process.exitCode=1;});
