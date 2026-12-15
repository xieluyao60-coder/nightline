// Build the no-wait example from the two real board reads. The third train is only
// for the interactive missed-train path. It never enters the original diagnostic.
"use strict";
const fs=require("node:fs"),path=require("node:path"),assert=require("node:assert/strict");
const crypto=require("node:crypto"),rail=require("./docs/arrivals.js");
const source=require("./evidence/rail/live-reader.json");
function from(folder) {
  const responses=new Map();
  for (const [phase,requests] of Object.entries(source.requests)){
    assert.ok(["locked","actual"].includes(phase));
    for (const receipt of requests){
      const station=new URL(receipt.url).pathname.split("/").at(-1);
      assert.ok(Object.hasOwn(rail.names,station));
      const bytes=fs.readFileSync(path.join(folder,station+"-"+phase+".json"));
      assert.equal(crypto.createHash("sha256").update(bytes).digest("hex"),receipt.sha256);
      responses.set(receipt.url,JSON.parse(bytes.toString()));
    }
  }
  assert.equal(responses.size,Object.keys(rail.names).length*2);
  return source.rides.map(({route,at,checked,eligible,pair,facts})=>{
    const now=Math.ceil(at/1000);
    const listed=rail.legs(responses.get(rail.boardURL(route)),route,now+120,now+3600);
    assert.ok(listed.length===eligible && listed.length>=3);
    const rides=listed.slice(0,3);
    assert.deepEqual(rides.slice(0,2),pair);
    const endpoints=rides.map(r=>rail.actual(responses.get(rail.boardURL(route,true)),r));
    assert.deepEqual(endpoints.slice(0,2),facts);
    assert.ok(endpoints.every(x=>x.status==="observed" && x.left*1000>at && x.reached*1000<=checked));
    return {route,at,checked,rides,facts:endpoints};
  });
}
if (require.main===module) {
  const [folder,output]=process.argv.slice(2);
  if (!folder || !output) throw Error("Expected a source folder and a new JSON output file.");
  const rows=from(folder);
  fs.writeFileSync(output,JSON.stringify(rows)+"\n",{flag:"wx"});
  console.log("Verified 14 response hashes and reconstructed",rows.length,"three-service boards.");
}
module.exports=from;
