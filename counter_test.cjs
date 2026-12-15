/* Run the exact browser engine with embedded assets and no web server. */
const fs=require("node:fs");
const assert=require("node:assert/strict");
const desk=require("./docs/dispatch");
const engine=require("./docs/counter").create(require("./docs/counter.json"),require("./docs/intent.json"),desk);
const {performance}=require("node:perf_hooks");

if (process.argv[2]==="--stdin") {
  const cases=JSON.parse(fs.readFileSync(0,"utf8"));
  console.log(JSON.stringify(cases.map(([question,when])=>engine.ask(question,when))));
} else {
  for (const path of ["docs/pairs.json","docs/signal.json","docs/retest.json","evidence/counter/runs.json"]) {
    const records=JSON.parse(fs.readFileSync(path,"utf8")).records;
    const times=[],errors=[],wins=[];
    let correct=0,withheld=0;
    for (const [i,q] of records.entries()) {
      const start=performance.now();
      const r=engine.ask(q.question,q.when);
      times.push(performance.now()-start);
      const ok=r.action===q.target && r.choice===(q.expected || "ASK");
      if(!ok) errors.push(q.key);
      if(i%2===0) {correct+=Number(ok); wins.push(ok);}
      else {withheld+=Number(ok); if(!ok) wins[wins.length-1]=false;}
    }
    times.sort((a,b)=>a-b);
    const mid=times.length/2;
    const result={path,pairs:wins.filter(Boolean).length,possible:wins.length,correct,withheld,errors,
      median_ms:+((times[mid-1]+times[mid])/2).toFixed(4)};
    console.log(JSON.stringify(result));
    if(path.startsWith("docs/")) assert.deepEqual(errors,[]);
  }
}
