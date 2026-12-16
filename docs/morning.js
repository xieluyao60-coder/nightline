/* Show the recorded outcomes and a distinct delay-only replay of the public timestamps. */
(() => {
  "use strict";
  const get = name => document.getElementById("morning-" + name);
  const api = window.NightlineReplay;
  const pct = (a,b) => (100*a/b).toFixed(2) + "%";
  const time = iso => new Date(iso).toLocaleTimeString("en-GB", {
    timeZone:"Europe/Helsinki",hour:"2-digit",minute:"2-digit",second:"2-digit"
  });
  const element = (type,cls,text="") => {
    const node = document.createElement(type);
    node.className = cls;
    node.textContent = text;
    return node;
  };
  function count(rows,seconds) {
    let won=0, lost=0;
    for (const row of rows) {
      if (row.slack===null || row.slack<=seconds) continue;
      if (row.win) won++;
      else lost++;
    }
    return {all:rows.length,won,lost,unresolved:rows.length-won-lost};
  }
  function validate({stats,batches,kiosk}) {
    const names = Object.keys(batches);
    if (names.join()!=="m1,m2,m3,m4,m5,m6") throw new Error("Missing windows");
    let total=0,wins=0,fast=0;
    for (const name of names) {
      const b=batches[name];
      for (const k of ["kiosk","full"]) {
        const proof=b[k];
        if (!Number.isSafeInteger(proof.databaseId) || proof.conclusion!=="success" ||
            proof.url!==api.github+"/actions/runs/"+proof.databaseId) throw new Error("Invalid public URL");
      }
      const rows=b.rows;
      if (!rows.length || rows.some((r,i)=>r.key!==name+"-"+String(i+1).padStart(3,"0") ||
          (r.slack!==null && !Number.isSafeInteger(r.slack)) || typeof r.win!=="boolean")) {
        throw new Error("Invalid deadline");
      }
      const q=count(rows,0);
      if (q.all!==b.strict.all || q.won!==b.strict.correct || q.all-q.unresolved!==b.strict.observed) {
        throw new Error("Recorded score differs");
      }
      total+=q.all;
      wins+=q.won;
      fast+=b.immediate.correct;
    }
    if (total!==stats.n || wins!==stats.policies.clock.correct || fast!==kiosk.correct) {
      throw new Error("Incorrect totals");
    }
    return names;
  }
  function swapLab(data) {
    const sw=name=>document.getElementById("swap-"+name);
    const {windows,total,example}=data.swap;
    const names=["Original","Rows swapped","Letters swapped","Both swapped"];
    const sign=example.forecast, arrived=example.actuals.map(r=>time(new Date(r.reached*1000)));
    const rides=example.rides;
    const format=seconds=>time(new Date(seconds*1000));
    const first=windows.m1;
    if (first.n!==63 || first.by_view[0]!==63 || first.by_view[2]!==0 || first.same_letter!==63 ||
        !example.forecast.trace.startsWith("810d2553") || example.loss.join()!=="219,0" ||
        example.prompts[0].answer!=="B" || example.prompts[2].answer!=="B" ||
        data.swap.model!==example.checkpoint || total.n!==data.stats.n) throw Error("Unexpected example");
    function show(view) {
      const call=example.prompts[view];
      const cards=rides.map((ride,index)=>{
        const label=(view===0?"AB":"BA")[index], selected=ride.number===call.train;
        const node=element("div","swap-option");
        node.classList.toggle("picked",selected);
        node.append(
          element("span","swap-label",label),
          element("span","swap-service",ride.line+" "+ride.number),
          element("span","swap-times",format(ride.etd??ride.dep)+" → "+format(ride.eta??ride.arr)),
          element("span","swap-actual","Arrived "+arrived[index]),
          element("span","swap-pick",selected?"Model pick":"")
        );
        return node;
      });
      sw("normal").setAttribute("aria-pressed",String(view===0));
      sw("letters").setAttribute("aria-pressed",String(view===2));
      sw("options").replaceChildren(...cards);
      const message=view===0?
        "B is R 9625. It left four minutes later on the timetable and reached Tikkurila first.":
        "B is now I 8812. The model still said B. That train arrived 3 min 39 s later.";
      sw("result").textContent=message;
      sw("aggregate").textContent="First half hour · "+first.by_view[view]+"/63 correct. "+
        "For each pair the model repeated its original letter, which now pointed to the other train.";
    }
    sw("normal").addEventListener("click",()=>show(0));
    sw("letters").addEventListener("click",()=>show(2));
    const menu=sw("window");
    for (const w of ["all",...Object.keys(windows)]) {
      const title=w==="all"?"All six windows":w.toUpperCase()+" · "+time(data.batches[w].start).slice(0,5);
      const option=element("option","",title);
      option.value=w;
      menu.append(option);
    }
    function describe() {
      const section=menu.value==="all"?total:windows[menu.value];
      sw("counts").replaceChildren(...names.map((name,index)=>{
        const item=element("div",index===2?"changed":"");
        item.append(element("span","",name),element("strong","",section.by_view[index]+"/"+section.n));
        return item;
      }));
      sw("note").textContent="Swapping letters lost "+section.lost+" correct choices and gained "+
        section.gained+". All four layouts were correct on "+section.all_four+"/"+section.n+
        " pairs. Every late or unresolved prediction stays in the denominator.";
    }
    menu.addEventListener("change",describe);
    sw("trace").textContent="After seeing the first window, I chose "+example.pair.toUpperCase()+
      " to illustrate the failure. Forecast "+sign.trace+" · linked result "+example.linked[0]+
      ". Only the original layout counts as the normal proposal.";
    sw("inputs").textContent=[0,2].map(v=>{
      const call=example.prompts[v], span=sign.spans[call.view], usage=sign.usage[v];
      return names[v]+" · chat "+span[0]+" · "+span[1]+" ms\n"+call.prompt+
        "\nReply "+call.answer+" · "+usage[0]+" input tokens · "+usage[1]+" output tokens";
    }).join("\n\n");
    show(0);
    describe();
    sw("lab").hidden=false;
  }

  function misses(rows) {
    if (!rows?.length) return;
    const rail=window.NightlineRail, menu=get("miss");
    const service=r=>r.line+" "+r.number;
    const posted=(eta,r)=>rail.when(eta??r.arr)+(eta===null?"*":"");
    for (const [index,row] of rows.entries()) {
      const [r]=row.rides;
      const option=element("option","",row.key.toUpperCase()+" · "+rail.title(r.origin+"-"+r.stop)+" · +"+row.penalty+" s");
      option.value=String(index);
      menu.append(option);
    }
    function choose() {
      const m=rows[Number(menu.value)], grid=element("div","miss-grid");
      const {rides,picked,proposed,reached}=m;
      if (rail.pick(rides).winner!==picked || reached[picked]-reached[1-picked]!==m.penalty ||
          m.penalty<=0 || (m.effect==="hurt")!==(proposed!==picked)) throw Error("Inconsistent arrival");
      const cards=rides.map((r,i)=>{
        const item=element("div",picked===i?"miss-pick":"miss-winner");
        const train=element("a","",service(r)+" ↗");
        train.href=rail.serviceURL(r);
        const versions=element("a","","Forecast history ↗");
        versions.href=rail.serviceURL(r,true);
        item.append(element("strong","",i===picked?"Clock pick":"Arrived first"),train,
          element("span","","Due out "+rail.when(r.dep)),
          element("span","","Left "+rail.when(m.left[i])),
          element("span","","Due in "+posted(r.eta,r)),
          element("span","","Arrived "+rail.when(reached[i])),versions);
        return item;
      });
      grid.append(...cards);
      const name=service(rides[proposed]), pickedName=service(rides[picked]);
      const verdict=element("p","",m.effect==="hurt"?
        "Qwen3 0.6B picked "+name+". VERIFY switched to "+pickedName+" and lost "+m.penalty+" seconds.":
        "Qwen3 0.6B and VERIFY both picked "+name+". That cost "+m.penalty+" seconds.");
      const detail=element("p","miss-links","Sentry · "+m.effect+" · Forecast "+m.forecast+" · Result "+m.settled);
      let message=m.archived.every(status=>status==="matched")?
        "The archive could not establish that both rides were still available with valid calls at the one-minute mark.":
        "The archive could not confirm both original forecasts by the board timestamp ("+
        m.archived.join(", ")+"). This pair stays out of the one-minute comparison.";
      if (m.refresh!==null) {
        const later=rides.map((r,i)=>({...r,eta:m.refresh[i]}));
        const next=rail.pick(later).winner;
        message="One minute before the first scheduled departure ("+rail.when(m.at)+"), the archive showed "+
          later.map(r=>service(r)+" at "+posted(r.eta,r)).join(" and ")+". "+
          (picked===next?"A refresh would still have picked "+pickedName+".":
            "A refresh would have picked "+service(rides[next])+" instead.");
      }
      const copy=element("a","miss-page","Link to "+m.key.toUpperCase());
      copy.href="rail.html?miss="+encodeURIComponent(m.key)+"#morning-misses";
      get("miss-view").replaceChildren(grid,verdict,detail,element("p","",message),copy);
    }
    get("miss-title").textContent="What fooled the clock check? Inspect all "+rows.length+" misses";
    const target=new URLSearchParams(location.search).get("miss");
    const index=rows.findIndex(r=>r.key===target);
    if (index>=0) menu.value=String(index);
    menu.addEventListener("change",choose);
    choose();
    get("misses").hidden=false;
    if (location.hash==="#morning-misses") {
      get("misses").open=true;
      get("misses").scrollIntoView({block:"start"});
    }
  }

  function mount(data) {
    const names=validate(data), groups=data.batches;
    if (data.swap) swapLab(data);
    misses(data.misses);
    const slider=get("delay"), menu=get("wave"), verify=get("verify");
    const bars=new Map();
    for (const w of names) {
      const label=time(groups[w].start).slice(0,5);
      const row=element("div","morning-row");
      const track=element("div","morning-track"), win=element("span","morning-win"),
        loss=element("span","morning-loss"), score=element("span","morning-score"),
        description=element("span","sr");
      track.setAttribute("aria-hidden","true");
      track.append(win,loss);
      row.append(element("span","",label),track,description,score);
      get("bars").append(row);
      bars.set(w,{win,loss,score,description});
      const option=element("option","",w.toUpperCase()+" · "+label);
      option.value=w;
      menu.append(option);
    }
    function update() {
      const minutes=Number(slider.value), seconds=minutes*60;
      slider.setAttribute("aria-valuetext",minutes===0?"As recorded":minutes+" extra minutes");
      get("extra").textContent=minutes===0?"As recorded":"+"+minutes+" min";
      let all=0,wins=0,misses=0;
      for (const w of names) {
        const r=count(groups[w].rows,seconds), bar=bars.get(w);
        bar.win.style.width=pct(r.won,r.all);
        bar.loss.style.width=pct(r.lost,r.all);
        bar.score.textContent=r.won+"/"+r.all;
        bar.description.textContent=r.lost+" later arrivals, "+r.unresolved+" unresolved. Wins ";
        all+=r.all;
        wins+=r.won;
        misses+=r.unresolved;
      }
      const which=minutes?"Simulation":"Recorded";
      const changed=data.stats.policies.clock.correct-wins;
      get("explain").textContent=which+" · "+wins+"/"+all+" wins ("+pct(wins,all)+"). "+
        misses+" late or unresolved."+(minutes?" "+changed+" wins lost to the extra delay.":"");
    }
    let version=0;
    function select() {
      version++;
      const b=groups[menu.value];
      get("fast").href=b.kiosk.url;
      get("models").href=b.full.url;
      get("timing").textContent="Recorded in Helsinki · Kiosk "+time(b.kiosk.createdAt)+
        " · Full batch "+time(b.full.createdAt)+" · Window starts "+time(b.start)+
        ". Both timestamps come from GitHub.";
      get("verified").textContent="";
      verify.disabled=false;
    }
    async function check(w,proof,hashes) {
      return api.verify(w,{proof:{...proof,wave:w},hashes},
        (url,opts)=>fetch(url,opts),window.crypto);
    }
    verify.addEventListener("click",async()=>{
      const key=menu.value, id=++version, status=get("verified");
      const b=groups[key], {board,kiosk,picks}=b.digests;
      verify.disabled=true;
      status.textContent="Checking both GitHub timestamps and four file hashes…";
      try {
        await Promise.all([check(key,b.kiosk,{board,kiosk}),check(key,b.full,{board,picks})]);
        if (id===version) status.textContent="Verified "+key.toUpperCase()+
          ". Both timestamps, both commits and all four file hashes match.";
      } catch (error) {
        if (id===version) status.textContent=error.limit?
          error.message+" You can open both workflow links above.":
          "Verification incomplete. The two workflow links above are available for inspection.";
      } finally {
        if (id===version) verify.disabled=false;
      }
    });
    slider.addEventListener("input",update);
    get("reset").addEventListener("click",()=>{slider.value="0"; update();});
    menu.addEventListener("change",select);
    select();
    update();
    get("sim").hidden=false;
  }
  fetch("morning.json",{credentials:"omit",referrerPolicy:"no-referrer"})
    .then(response=>{if (!response.ok) throw new Error("Archive unavailable"); return response.json();})
    .then(mount)
    .catch(()=>{get("error").textContent="The delay replay could not be loaded. The recorded results and source links are still available.";});
})();
