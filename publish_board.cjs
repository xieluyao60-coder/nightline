// Reproduce the kiosk's pick independently of inference and hash the exact input.
"use strict";
const fs = require("node:fs"), path = require("node:path");
const crypto = require("node:crypto");
const rail = require("./docs/arrivals.js");
function decide(file) {
  const bytes = fs.readFileSync(file);
  const board = JSON.parse(bytes.toString("utf8"));
  const offers = new Map(board.offers.map(r=>[r.id,r]));
  const picks = {};
  for (const {id,left,right} of board.races) {
    if (Object.hasOwn(picks,id)) throw Error("Duplicate question");
    const rides = [left,right].map(key=>offers.get(key));
    picks[id] = rail.pick(rides);
  }
  return {
    wave:board.wave, credit:board.credit, source:crypto.createHash("sha256").update(bytes).digest("hex"),
    picks
  };
}
if (require.main === module) {
  const w=process.argv[2];
  if (!/^[wm][1-6]$/.test(w)) throw Error("Pass the window identifier");
  const base=path.join(__dirname,"evidence","rail",w);
  const body=JSON.stringify(decide(base+"-board.json"))+"\n";
  if (process.argv[3]==="--write") fs.writeFileSync(base+"-kiosk.json",body,{flag:"wx"});
  else process.stdout.write(body);
}
module.exports = {decide};
