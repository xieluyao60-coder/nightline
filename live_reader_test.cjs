// Check the integrated live reader against actual records and all available independent receipts.
"use strict";
const fs = require("node:fs"), path = require("node:path"), assert = require("node:assert/strict");
const rail = require("./docs/arrivals.js");
const data = require("./evidence/rail/live-reader.json");
const rides = require("./docs/ride.json");
assert.deepEqual(rides.map(r=>r.route),data.rides.map(r=>r.route));
const official = process.argv[2] ? JSON.parse(fs.readFileSync(process.argv[2],"utf8")) : null;
assert.deepEqual(data.rides.map(x=>x.route).sort(),[...rail.routes].sort());
for(const [phase,requests] of Object.entries(data.requests)) {
  assert.equal(requests.length,Object.keys(rail.names).length);
  assert.equal(new Set(requests.map(x=>x.url)).size,requests.length);
  const ms=requests.map(x=>x.ms).sort((x,y)=>x-y);
  for(const r of requests) {
    assert.ok(r.ms>0 && Date.parse(r.served)<=Date.parse(r.received)+1500);
    assert.ok(r.url.startsWith("https://rata.digitraffic.fi/api/v1/live-trains/station/"));
    assert.match(r.sha256,/^[0-9a-f]{64}$/);
  }
  console.log(phase,requests.length,"GETs, median",ms[3],"ms, range",ms[0],"to",ms[6],data.client);
}
const late=[];
for(const item of data.rides) {
  const {route,pair,forecast,facts,at,checked,excess}=item;
  assert.ok(checked>at && item.eligible>=2);
  assert.deepEqual(rail.pick(pair),forecast);
  const shown=rides.find(r=>r.route===route);
  assert.equal(shown.at,at);
  assert.equal(shown.checked,checked);
  assert.equal(shown.rides.length,3);
  assert.deepEqual(shown.rides.slice(0,2),pair);
  assert.deepEqual(shown.facts.slice(0,2),facts);
  const third=shown.rides[2],extra=shown.facts[2];
  assert.equal(third.origin+"-"+third.stop,route);
  assert.ok(extra.status==="observed" && extra.left*1000>at && extra.left<extra.reached && extra.reached*1000<=checked);
  assert.ok((third.etd??third.dep)>=(pair[1].etd??pair[1].dep));
  if (official) assert.deepEqual(rail.actual(official,third),extra);
  assert.equal(new Set(shown.rides.map(x=>x.id)).size,3);
  for(const [i,row] of pair.entries()){
    assert.equal(row.origin+"-"+row.stop,route);
    assert.equal(facts[i].status,"observed");
    assert.ok(facts[i].left*1000>at && facts[i].left<facts[i].reached && facts[i].reached*1000<=checked);
    if (official) assert.deepEqual(rail.actual(official,row),facts[i]);
  }
  assert.equal(excess,facts[forecast.winner].reached-Math.min(...facts.map(r=>r.reached)));
  if(excess) late.push([route,forecast.gap,excess]);
}
assert.deepEqual(late,[["HKI-KE",150,55],["HPL-LPV",26,31]]);
console.log(data.rides.length-late.length,"earliest arrivals in",data.rides.length,"diagnostic pairs",late);
for(const w of ["w3","w4","w5","w6"]) {
  const file=part=>path.join(__dirname,"evidence","rail",w+"-"+part+".json");
  if(!fs.existsSync(file("kiosk")))continue;
  const archive=require("./publish_board.cjs").decide(file("board"));
  assert.equal(JSON.stringify(archive)+"\n",fs.readFileSync(file("kiosk"),"utf8"));
  console.log(w,Object.keys(archive.picks).length,"kiosk picks reproduced byte for byte");
}
