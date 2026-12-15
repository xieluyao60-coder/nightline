/* Isolated integration test for the published page. No visitor traffic. */
const {JSDOM,VirtualConsole}=require("jsdom");
const assert=require("node:assert/strict");
const fs=require("node:fs");
const replay=require("./docs/signal-model");
const read=file=>fs.readFileSync("docs/"+file,"utf8");
const bankC=JSON.parse(read("test-c.json"));
const grade=require("./docs/grade");
const engine=require("./docs/counter").create(require("./docs/counter.json"),require("./docs/intent.json"),require("./docs/dispatch"));
const groups=grade.score(bankC,engine);
for (const [key,expected] of Object.entries({reviewed:[71,72],draft:[60,72],untouched:[48,48]})) {
  assert.deepEqual([groups[key].filter(p=>p.passed).length,groups[key].length],expected);
}
assert.throws(()=>grade.score(bankC.slice(1),engine));
const altered=structuredClone(bankC);
altered[0].answer="NOT IN THE SCHEDULE";
assert.equal(grade.score(altered,engine).reviewed.filter(p=>p.passed).length,70);
const totals={signal:[212,558,437,548,558],retest:[260,540,585,473,572,585]};
for(const key of Object.keys(totals)) {
  const d=replay.build(JSON.parse(read(key+".json")));
  const scores=[...d.stages,"raw","probe","text"].map(k=>d.scores.reduce((a,r)=>a+r[k],0));
  assert.deepEqual(scores,totals[key]);
  assert.equal(d.traces.size,9*144*d.stages.length);
  for(const [trace,pick] of d.traces) {
    const r=d.pairs[pick.index][pick.side].runs[pick.n][pick.a];
    assert.equal(r.trace,trace);
    if (pick.a!=="scope" && r.action) {
      const x=.52*Math.min(1,Math.max(-1,r.probe))+.48*r.text;
      assert(Math.abs(x-r.margin)<1e-6);
    }
  }
  assert.equal(d.find("bad-input"),null);
}
async function page(query="",bad="") {
  const requests=[],errors=[],console=new VirtualConsole();
  console.on("jsdomError",e=>errors.push(e.message));
  const dom=new JSDOM(read("signal.html"),{runScripts:"outside-only",url:"https://unit.invalid/signal.html"+query,virtualConsole:console});
  const w=dom.window, doc=w.document, id=k=>doc.getElementById(k);
  w.fetch=async(path,opts)=>{
    assert(["signal.json","retest.json","counter.json","intent.json","test-c.json"].includes(path));
    assert(opts.credentials==="omit"&&!opts.method&&!opts.body);
    requests.push(path);
    return {ok:path!==bad,json:async()=>JSON.parse(read(path))};
  };
  w.HTMLElement.prototype.scrollIntoView=function(){};
  const ids=[...doc.querySelectorAll("[id]")].map(n=>n.id);
  assert.equal(ids.length,new Set(ids).size);
  for (const s of doc.querySelectorAll("script[src]")) w.eval(read(s.getAttribute("src")));
  await new Promise(resolve=>setImmediate(resolve));
  return {w,doc,id,requests,errors,close:()=>dom.window.close()};
}
(async()=>{
  const {w,doc,id,requests,errors,close}=await page();
  assert.deepEqual(errors,[]);
  assert(id("loading").hidden, id("loading").textContent);
  assert.equal(requests.length,4);
  assert.equal(id("sample-raw").textContent,"NEXT PIER");
  assert.equal(id("sample-final").textContent,"FARE PIER");
  assert(id("answer").textContent.includes("180 cents"));
  assert.equal(id("paths").children.length,3);
  assert.equal(id("misses").querySelectorAll("button").length,7);
  assert.equal(id("grid").querySelectorAll("tbody tr").length,10);
  id("side-b").click();
  assert(id("explain").textContent.includes("regression"));
  assert(id("permalink").href.includes("688f085e"));
  id("again").click();
  assert(id("live").textContent.includes("No lookup"));
  id("ideas").lastElementChild.click();
  assert.equal(id("live").querySelector("h3").textContent,"No lookup");
  id("live").querySelector("button").click();
  assert.equal(id("live").querySelector("h3").textContent,"310 cents");
  for(const [value,train] of [["2026-12-18 00:04","MOSS"],["2026-12-18 00:18","CROW"]]) {
    id("question-input").value="Next train from Pier?";
    id("time-select").value=value;
    id("ask").click();
    assert(id("live").textContent.includes(train));
  }
  id("question-input").value="<b>Keep this private.</b>";
  id("ask").click();
  assert(!id("live").querySelector("b"));
  assert.equal(requests.length,4);
  assert(!w.location.href.includes("private"));
  id("score-now").click();
  await new Promise(resolve=>setImmediate(resolve));
  assert.equal(id("grade-result").hidden,false);
  assert.deepEqual(requests.slice(4),["test-c.json"]);
  assert(id("grade-readout").textContent.includes("71 of 72"));
  assert.equal(id("tiles").children.length,72);
  assert.equal(id("tiles").querySelectorAll(".miss").length,1);
  assert(id("grade-example").textContent.includes("context-04"));
  assert(id("grade-example").textContent.includes("The display is hard to read"));
  id("grade-example").querySelector("button").click();
  assert(id("live").textContent.includes("No lookup"));
  id("sets").children[1].click();
  assert(id("grade-readout").textContent.includes("48 of 48"));
  assert.equal(id("tiles").querySelectorAll(".miss").length,0);
  id("sets").lastElementChild.click();
  assert(id("grade-readout").textContent.includes("60 of 72"));
  assert.equal(id("tiles").querySelectorAll(".miss").length,12);
  for(const tile of id("tiles").children) {
    tile.click();
    assert(id("grade-example").textContent.includes(tile.dataset.key));
  }
  assert.equal(requests.length,5);
  assert(id("override-summary").textContent.includes("116 of 621"));
  assert(id("override-note").textContent.includes("if I miss this one"));
  id("open-override").click();
  assert(id("permalink").href.includes("95146f37"));
  id("override-types").firstElementChild.click();
  assert.equal(id("override-pick").length,115);
  id("override-pick").value="7";
  id("override-pick").dispatchEvent(new w.Event("change"));
  const prefix=id("override-pick").selectedOptions[0].textContent.slice(0,8);
  id("open-override").click();
  assert(id("permalink").href.includes(prefix));
  id("lookup").value="a01c69e8";
  id("search").click();
  assert.equal(id("paths").children.length,2);
  assert(id("override-summary").textContent.includes("123 of 576"));
  id("override-types").firstElementChild.click();
  assert.equal(id("override-pick").length,122);
  assert(id("side-b").textContent.includes("Mill-on-Sea"));
  assert.equal(id("misses").querySelectorAll("button").length,10);
  id("lookup").value="<bad>";
  id("search").click();
  assert(id("message").textContent.includes("six"));
  id("next").click();
  id("prev").click();
  assert(id("side-b").textContent.includes("Mill-on-Sea"));
  for (const b of doc.querySelectorAll("#banks button")) {
    b.click();
    for (const shortcut of doc.querySelectorAll("#shortcuts button")) {
      shortcut.click();
      assert(id("permalink").href.includes(shortcut.dataset.trace));
    }
    const buttons=[...id("misses").querySelectorAll("button")];
    for(const fail of buttons){
      fail.click();
      assert(id("paths").lastElementChild.classList.contains("error"));
    }
    const models=[...id("model").options].map(o=>o.value);
    for(const n of models) {
      id("model").value=n;
      id("model").dispatchEvent(new w.Event("change"));
      assert.equal(id("model").value,n);
    }
    const topics=[...id("topic").options].map(o=>o.value);
    for(const t of topics) {
      id("topic").value=t; id("topic").dispatchEvent(new w.Event("change"));
      assert.equal(id("topic").value,t);
      assert.equal(id("pair").length,12);
    }
  }
  assert.deepEqual(errors,[]);
  close();
  const missing=await page("?trace=nonsense");
  assert(missing.id("message").textContent.includes("not found"));
  missing.close();
  const noFixtures=await page("#grade","test-c.json");
  noFixtures.id("score-now").click();
  await new Promise(resolve=>setImmediate(resolve));
  assert(noFixtures.id("score-info").textContent.includes("could not be verified"));
  assert(!noFixtures.id("ask").disabled);
  noFixtures.close();
  const down=await page("","retest.json");
  assert(down.id("loading").textContent.includes("could not load"));
  assert(!down.id("ask").disabled);
  down.close();
  const offline=await page("?trace=99bf5277","counter.json");
  assert(offline.id("again").disabled);
  assert(offline.id("side-a").textContent.includes("checked"));
  offline.close();
  console.log("6,480 trace references, 239 overrides, live grading, controls, navigation, clarification, private inputs and independent failure states passed.");
})().catch(e=>{console.error(e);process.exitCode=1;});
