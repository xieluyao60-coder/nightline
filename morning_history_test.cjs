// No remote reads. Missing or late evidence cannot be credited to a forecast.
"use strict";
const {reason}=require("./morning_history.cjs"), assert=require("node:assert/strict");
const rides=[{id:"a",arr:500,eta:null},{id:"b",arr:600,eta:null}];
const item={w:"m1",rides,at:100,facts:[{left:160},{left:170}],result:{loss:[12,0]}};
const checks={"m1/a":{status:"matched"},"m1/b":{status:"matched"}};
const at=(eta,t=90)=>({at:t,eta,unknown:false,left:null,reached:null});
const states=[at(720),at(619)];
assert.equal(reason(item,checks,states),"changed_to_win");
assert.equal(reason({...item,result:{loss:[0,12]}},checks,states),"changed_to_loss");
assert.equal(reason({...item,result:{loss:[0,0]}},checks,states),"changed_tie");
assert.equal(reason(item,checks,[at(null),at(null)]),"held_loss");
assert.equal(reason({...item,result:{loss:[0,12]}},checks,[at(null),at(null)]),"held_win");
assert.equal(reason(item,checks,[at(720,101),at(619)]),"no_snapshot");
assert.equal(reason(item,checks,[at(720,100),at(619)]),"changed_to_win");
assert.equal(reason({...item,result:{loss:null}},checks,states),"unresolved");
assert.equal(reason({...item,facts:[{left:100},{left:170}]},checks,states),"already_left");
assert.equal(reason(item,{...checks,"m1/a":{status:"later"}},states),"unconfirmed");
for (const s of [null,{...at(619),unknown:true},{...at(619),left:80},{...at(619),reached:99}]) {
  assert.equal(reason(item,checks,[at(720),s]),"no_snapshot");
}
console.log("Checked changes, ties, fallback, missing versions and the exact one-minute boundary.");
