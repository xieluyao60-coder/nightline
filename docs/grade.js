/* Live grading has no access to recorded model decisions or the visitor's text box. */
(function expose(root) {
  "use strict";
  function score(bank, engine) {
    if (bank.length !== 72 || new Set(bank.map(p=>p.key)).size !== 72)
      throw Error("Missing test pairs");
    function evaluate(row,questions) {
      if (questions.length !== 2 || !row.action || !row.answer) throw Error("Incomplete pair");
      const sides=questions.map((question,i)=>{
        const result=engine.ask(question,row.when);
        const action=i ? null : row.action, answer=i ? "ASK" : row.answer;
        const ok=result.action===action && result.choice===answer;
        return {question,action,answer,result,ok};
      });
      return {key:row.key,reason:row.reason,when:row.when,sides,passed:sides.every(x=>x.ok)};
    }
    const reviewed=bank.map(p=>evaluate(p,p.questions));
    const untouched=reviewed.filter(p=>!p.reason);
    const draft=bank.map((p,i)=>p.draft ? evaluate(p,p.draft) : reviewed[i]);
    return {reviewed,untouched,draft};
  }
  function mount({get,engine,byId,el,button,retry}) {
    const run=byId("score-now"), info=byId("score-info");
    const labels={reviewed:"Reviewed",untouched:"Untouched",draft:"Raw drafts"};
    const print=(action,answer)=>action ? action+" → "+answer : "No lookup";
    const cards=byId("grade-example"), tiles=byId("tiles");
    function inspect(pair) {
      for (const b of tiles.children) b.setAttribute("aria-pressed",b.dataset.key===pair.key);
      const top=el("div",undefined,"topline");
      top.append(el("strong",pair.key+" · "+(pair.passed?"Both passed":"Pair failed")),el("small",pair.when));
      cards.replaceChildren(top);
      if (pair.reason) cards.append(el("p","Pre-score review · "+pair.reason,"footnote"));
      const pairBox=el("div",undefined,"two-slips");
      for (const side of pair.sides) {
        const box=el("div",undefined,side.ok?"pass":"miss");
        const r=side.result;
        box.append(el("p",side.question),el("small","Expected · "+print(side.action,side.answer)),
          el("strong",(side.ok?"✓ ":"× ")+print(r.action,r.choice)),
          button("Try at the kiosk ↑",()=>retry(side.question,pair.when)));
        pairBox.append(box);
      }
      cards.append(pairBox);
    }
    function show(groups,key,keep) {
      const rows=groups[key];
      const count=i=>rows.filter(x=>x.sides[i].ok).length;
      for (const b of byId("sets").children) b.setAttribute("aria-pressed",b.dataset.set===key);
      byId("grade-readout").textContent=count(0)+" exact answers · "+count(1)+" correct stops · "+
        rows.filter(x=>x.passed).length+" of "+rows.length+" pairs passed. "+
        (key==="draft"?"These use the intended labels even when the draft asks for something else. ":"")+
        "Select a number to read both questions. × marks a failure.";
      tiles.replaceChildren(...rows.map(row=>{
        const number=groups.reviewed.findIndex(p=>p.key===row.key)+1;
        const b=button((row.passed?"":"×")+number,()=>inspect(row));
        b.setAttribute("aria-label","Pair "+number+", "+row.key+(row.passed?", passed":", failed"));
        b.dataset.key=row.key;
        b.className=row.passed?"pass":"miss";
        return b;
      }));
      inspect(rows.find(p=>p.key===keep)||rows.find(p=>!p.passed)||rows[0]);
    }
    run.disabled=false;
    run.onclick=async()=>{
      run.disabled=true;
      info.textContent="Checking both passengers in each pair…";
      try {
        const groups=score(await get("test-c.json"),engine);
        info.textContent="Computed here from questions and keys. Switch the wording to audit the review.";
        byId("sets").replaceChildren(...Object.entries(groups).map(([name,rows])=>{
          const b=button(labels[name]+" · "+rows.filter(x=>x.passed).length+"/"+rows.length,
            ()=>show(groups,name,tiles.querySelector('[aria-pressed="true"]')?.dataset.key));
          b.dataset.set=name;
          return b;
        }));
        byId("grade-result").hidden=false;
        show(groups,"reviewed");
        run.textContent="Run again ↻";
      } catch {
        info.textContent="The test could not be verified. Try again or run review_writer.py from the repository.";
        byId("grade-result").hidden=true;
      } finally {
        run.disabled=false;
      }
    };
  }
  if (typeof module !== "undefined" && module.exports) module.exports={score};
  else root.NightlineGrade={mount};
})(globalThis);
