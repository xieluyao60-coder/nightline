// Exercise the public board reader offline, including the station loop and overnight clocks.
"use strict";
const assert = require("node:assert/strict");
const rail = require("./docs/arrivals.js");
const base = Date.parse("2026-12-15T21:40:00Z") / 1000;
const iso = (s) => new Date((base + s) * 1000).toISOString();
function row(stationShortCode, type, t, extra = {}) {
  return {stationShortCode, type, scheduledTime:iso(t), cancelled:false,
    trainStopping:true, commercialStop:true, ...extra};
}
function train(trainNumber, line, rows) {
  return {trainNumber, trainCategory:"Commuter", commuterLineID:line,
    departureDate:"2026-12-15", cancelled:false, timeTableRows:rows};
}
const local = train(123, "K", [row("HKI", "DEPARTURE", 200), row("TKL", "ARRIVAL", 1250)]);
const faster = train(124, "R", [row("HKI", "DEPARTURE", 440),
  row("TKL", "ARRIVAL", 1190, {liveEstimateTime:iso(1180)})]);
const loop = train(125, "P", [
  row("HKI", "DEPARTURE", 200), row("PSL", "ARRIVAL", 380), row("PSL", "DEPARTURE", 400),
  row("LEN", "ARRIVAL", 2160), row("LEN", "DEPARTURE", 2200), row("TKL", "ARRIVAL", 2690),
  row("TKL", "DEPARTURE", 2720), row("PSL", "ARRIVAL", 3500), row("PSL", "DEPARTURE", 3520),
  row("HKI", "ARRIVAL", 3800)
]);
const data = [faster, loop, local];
const list = (d, s = "HKI-TKL") => rail.legs(d, s, base + 120, base + 3600);
const choices = list(data);
assert.deepEqual(choices.map(x=>x.number), [123,124]);
assert.deepEqual(rail.pick(choices), {winner:1,gap:70,close:true});
assert.equal(rail.when(choices[0].arr), "00:00:50");
assert.equal(rail.day(choices[0].arr), "16 Dec 2026");
assert.equal(rail.day(choices[0].dep), "15 Dec 2026");
assert.equal(list(data,"LEN-HKI")[0].reach,9);
assert.equal(list(data,"TKL-HKI")[0].leave,6);
assert.equal(list(data,"HKI-LEN")[0].reach,3);
assert.equal(list(data,"TKL-KE").length,0);
assert.deepEqual(rail.legs(data,"HKI-TKL",base+260,base+441).map(x=>x.number),[124]);
assert.deepEqual(rail.legs(data,"HKI-TKL",base+260,base+440),[]);
assert.throws(()=>list([local,local]));
assert.throws(()=>rail.pick([choices[0],choices[0]]));
assert.throws(()=>rail.boardURL("../elsewhere"));
assert.throws(()=>rail.serviceURL({date:"xyz",number:0}));
for (const patch of [{actualTime:iso(1196)},{cancelled:true},{trainStopping:false},{commercialStop:false},
                     {unknownDelay:true},{liveEstimateTime:"earlier"},{scheduledTime:""}]) {
  const changed = structuredClone(local);
  Object.assign(changed.timeTableRows[1],patch);
  assert.equal(list([changed]).length,0);
}
const departed = structuredClone(local);
departed.timeTableRows[0].actualTime = iso(205);
assert.equal(list([departed]).length,0);
assert.equal(rail.actual([departed],choices[0]).status,"pending");
departed.timeTableRows[1].actualTime = iso(1190);
assert.deepEqual(rail.actual([departed],choices[0]),{status:"observed",left:base+205,reached:base+1190});
departed.timeTableRows[1].scheduledTime = iso(1210);
assert.equal(rail.actual([departed],choices[0]).status,"changed");
departed.cancelled=true;
assert.equal(rail.actual([departed],choices[0]).status,"cancelled");
assert.equal(rail.actual([],choices[0]).status,"unavailable");
assert.equal(rail.routes.length,16);
assert.equal(new Set(rail.routes.map(s=>rail.boardURL(s))).size,7);
(async()=>{
  let now=0, calls=0;
  const client = rail.client(async(url,options)=>{
    calls++;
    assert.ok(url.startsWith("https://rata.digitraffic.fi/api/v1/live-trains/station/"));
    assert.equal(options.credentials,"omit");
    assert.equal(options.referrerPolicy,"no-referrer");
    assert.equal(options.headers["Digitraffic-User"],"LanternDelta/Nightline 1.0");
    return {ok:true,json:async()=>data};
  },()=>now);
  const a=await client("HKI-TKL");
  assert.equal(await client("HKI-KE"),a);
  await assert.rejects(()=>client("TKL-HKI"),/seconds/);
  now=5500;
  assert.notEqual(await client("HKI-KE", true),a);
  now=60001;
  assert.notEqual(await client("HKI-LEN"),a);
  assert.equal(calls,3);
  let links=0;
  const dated=rail.dated(async(url,options)=>{
    assert.ok(url.endsWith("2026-12-15/123") || url.endsWith("2026-12-15/124"));
    assert.equal(options.credentials,"omit");
    const record=structuredClone(url.endsWith("/123")?local:faster);
    record.timeTableRows[0].actualTime=iso(510);
    record.timeTableRows[1].actualTime=iso(1234);
    links++;
    return {ok:true,json:async()=>[record]};
  });
  assert.ok((await dated(choices)).every(x=>x.status==="observed"));
  await dated(choices);
  assert.equal(links,2);
  assert.deepEqual(rail.pick([{id:0,arr:604},{id:1,arr:604}]),{winner:0,gap:0,close:true});
  const unavailable=rail.client(async()=>({ok:false,status:429}));
  await assert.rejects(()=>unavailable("HKI-LEN"),/429/);
  console.log("Board reader verified across clock rollover, ties, rings, missing stops, errors and caching.");
})().catch(err=>{console.error(err);process.exitCode=1;});
