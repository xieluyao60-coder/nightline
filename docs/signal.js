/* Recorded experiments and a separate, network-free visitor kiosk. */
(() => {
  "use strict";
  const byId = id => document.getElementById(id);
  const el = (tag, content, kind) => {
    const node = document.createElement(tag);
    if (content !== undefined) node.textContent = content;
    if (kind) node.className = kind;
    return node;
  };
  const button = (label, action) => {
    const item=el("button",label);
    item.type="button";
    item.addEventListener("click",action);
    return item;
  };
  const {build,names,arms,families,labels,reasons,passed} = SignalReplay;
  const pretty = n => n.toLocaleString("en-US");
  const time = n => n.toFixed(3)+" ms";
  const prefix = t => t.slice(0,8);
  const stories = {
    retest: [["Train ticket","c3bef0ef"],["Theatre ticket","688f085e"],["Station trap","90ae0a8d"],
      ["Checked the time","1d8e9a3b"],["Miss this one","ee256a21"]],
    signal: [["Mill-on-Sea","a01c69e8"],["Checked the time","99bf5277"],["An indirect fare","6fb5221a"]]
  };
  const banks={};
  let bank, data, pick, kiosk;
  const current=()=>data.pairs[pick.index][pick.side];
  const testName=key=>key==="signal"?"Test A":"Test B";
  const stamp = pick=>data.pairs[pick.index][pick.side].runs[pick.n][pick.a].trace;
  const select = (id,opts,value) => {
    const box=byId(id);
    box.replaceChildren(...opts.map(([key,name])=>new Option(name,key)));
    box.value=String(value);
  };
  const get = async file => {
    const r=await fetch(file,{credentials:"omit"});
    if(!r.ok) throw Error("Could not load "+file);
    return r.json();
  };
  function find(s) {
    const hits=Object.entries(banks).map(([key,b])=>[key,b.find(s.trim())]).filter(([,p])=>p);
    return hits.length===1?hits[0]:null;
  }
  function go(trace,jump=false) {
    const hit=find(trace);
    if (!hit) {
      byId("message").textContent="Use at least six characters from one recorded ID.";
      return false;
    }
    const [key,next]=hit;
    choose(key,next,jump);
    return true;
  }
  function choose(key,selection,jump=false) {
    const swap=key!==bank;
    bank=key;
    data=banks[key];
    pick={...selection};
    if(swap) {
      document.querySelectorAll("#banks button").forEach(b=>b.setAttribute("aria-pressed",b.dataset.bank===key));
      byId("shortcuts").replaceChildren(...stories[key].map(([label,id])=>{
        const btn=button(label,()=>go(id));
        btn.dataset.trace=id;
        return btn;
      }));
      renderReport();
    }
    const pair=data.pairs[pick.index], q=current(), id=stamp(pick);
    const topic=q.pair.split("-")[0];
    select("model",data.models.map(n=>[n,names[n]]),pick.n);
    select("topic",Object.entries(families),topic);
    select("pair",data.pairs.flatMap(([r],i)=>r.pair.startsWith(topic+"-")?
      [[i,(i+1).toString().padStart(2,"0")+" / 72"]]:[]),pick.index);
    document.querySelectorAll("#shortcuts button").forEach(btn=>{
      const p=data.find(btn.dataset.trace);
      btn.setAttribute("aria-pressed",p.index===pick.index && p.side===pick.side && p.n===pick.n);
    });
    for (const [i,member] of pair.entries()) {
      const b=byId(i===0?"side-a":"side-b");
      b.setAttribute("aria-pressed",i===pick.side);
      b.replaceChildren(el("small",i?"Rider B · No lookup":"Rider A · Exact answer"),el("span",member.question));
    }
    byId("answer").textContent=q.target?"Expected "+q.target+" → "+q.expected:"Expected no tool call";
    byId("clock-label").textContent=q.when+"  ·  "+names[pick.n];
    byId("paths").replaceChildren(...data.stages.map(a=>card(a,q)));
    byId("paths").dataset.count=data.stages.length;
    byId("explain").textContent=explain(q);
    byId("lookup").value="";
    byId("message").textContent="";
    const url="?trace="+id+"#desk";
    byId("permalink").href=url;
    if (location.protocol!=="file:") history.replaceState(null,"","?trace="+id+(jump?"#desk":location.hash));
    if(jump) byId("desk").scrollIntoView({block:"start"});
  }
  function card(arm,q) {
    const r=q.runs[pick.n][arm], panel=el("article",undefined,"path "+(passed(r)?"success":"error"));
    const head=el("div",undefined,"path-heading");
    head.append(el("h3",arms[arm]),el("b",labels[r.outcome]));
    panel.append(head);
    const step=(type,label,value) => {
      const line=el("div",undefined,"stage");
      const labelbox=el("div");
      labelbox.append(el("small",label),el("strong",value));
      line.append(labelbox,el("span",time(r.span_ms[type])));
      panel.append(line);
    };
    step("invoke_agent","Agent · total",reasons[r.gate]||r.gate);
    if (r.action) {
      step("chat","Model reply",r.reply);
      step("execute_tool","Executed tool",r.action);
    } else {
      const absent=el("div",undefined,"absent");
      absent.append(el("b","No child spans"),el("span","The check stopped this request before inference."));
      panel.append(absent);
    }
    const bottom=el("div",undefined,"outcome");
    bottom.append(el("b",r.choice==="ASK"?"No lookup":r.choice),el("span",r.input+r.output+" tokens"));
    panel.append(bottom);
    const detail=el("details"), raw=el("div",undefined,"wire");
    detail.append(el("summary","Trace "+prefix(r.trace)));
    const lines=[["Trace ID",r.trace],["Root span",r.spans.invoke_agent],["Gate",r.gate],
      ["Wall time",time(r.ms)],["Batch",data.batch],["Model",pick.n]];
    if(r.action) lines.push(["Chat span",r.spans.chat],["Tool span",r.spans.execute_tool],
      ["Input / output",r.input+" / "+r.output]);
    if (r.probe!=null) lines.push(["First step",r.probe],["Text",r.text],["Final margin",r.margin]);
    for (const [key,value] of lines) raw.append(el("b",key),el("code",value));
    const link=el("a","Link to this trace ↗");
    link.href="?trace="+r.trace+"#desk";
    raw.append(link);
    detail.append(raw);
    panel.append(detail);
    if(arm===pick.a) panel.classList.add("selected");
    return panel;
  }
  function explain(q) {
    const r=q.runs[pick.n][data.end];
    if(bank==="retest" && q.key==="amenities-06b")
      return "A regression. Signal stopped the theatre ticket. Signal v2 allowed it, so every model path returned a rail fare. Try the revised kiosk below.";
    if(bank==="signal" && q.key==="names-03b")
      return "Both versions silently shortened Mill-on-Sea to Mill. All nine dispatched a tool. The trace only looks successful until you compare the two names.";
    if (!r.action) return r.outcome==="withheld"?
      "The request stops on the root span. No inference, no lookup and zero model tokens.":
      "A valid request disappeared before the model saw it. The gate and the original question survive on the root span.";
    if (r.outcome==="false_call") return "The service does not cover this request. A valid reply and a successful tool call still give the passenger an unsupported answer.";
    const revised=r.reply!==r.action;
    return (revised?"The agent overrode the reply. ":"The agent kept the reply. ")+
      "Its first-step score was "+r.probe.toFixed(3)+" and the text score was "+r.text.toFixed(3)+
      ". Combined margin "+r.margin.toFixed(3)+". Positive selects NEXT. Negative selects FARE. The scores are not probabilities.";
  }
  function renderOverrides() {
    const record=p=>data.pairs[p.index][p.side].runs[p.n][p.a];
    const choices=byId("override-pick"), buttons=byId("override-types");
    const cases=[
      ["Corrected",data.revised.filter(p=>passed(record(p)))],
      ["Still wrong",data.revised.filter(p=>!passed(record(p)))]
    ];
    byId("override-summary").textContent=arms[data.end]+" overrode "+data.revised.length+
      " of "+pretty(data.totals[data.end].calls)+" replies. Group the roots by nightline.revised and nightline.outcome in Sentry. Select a group to inspect the matching records here.";
    function group(index) {
      const items=cases[index][1];
      [...buttons.children].forEach((b,i)=>b.setAttribute("aria-pressed",i===index));
      const options=items.map((p,i)=>[i,prefix(record(p).trace)+" · "+names[p.n]+" · "+data.pairs[p.index][p.side].pair]);
      select("override-pick",options,0);
      const selected=()=>items[Number(choices.value)];
      choices.onchange=()=>{
        const p=selected(), q=data.pairs[p.index][p.side], r=record(p);
        byId("override-note").textContent="“"+q.question+"”  "+r.reply+" → "+r.action+" → "+r.choice+
          (q.target ? ". The expected answer was "+q.expected+"." : ". This request needed no lookup.");
      };
      choices.onchange();
      byId("open-override").onclick=()=>choose(bank,selected(),true);
    }
    buttons.replaceChildren(...cases.map(([label,items],i)=>button(label+" · "+items.length,()=>group(i))));
    group(1);
  }
  function renderReport() {
    const total=data.models.length*data.pairs.length, last=data.totals[data.end];
    byId("score-sub").textContent=testName(bank)+" · 72 pairs each · 9 checkpoints · "+pretty(data.traces.size)+" traces";
    byId("bars").replaceChildren(...data.stages.map(a=>{
      const v=data.totals[a], box=el("div",undefined,"bar-line");
      const bar=el("progress");
      bar.max=total;
      bar.value=v.wins;
      bar.setAttribute("aria-label",arms[a]+" paired passes");
      box.append(el("b",arms[a]),bar,el("strong",v.wins+" / "+total),el("b",(100*v.wins/total).toFixed(1)+"%"));
      return box;
    }));
    byId("result-note").textContent=arms[data.end]+" passed "+last.unanimous+
      " of 72 pairs on every checkpoint. The nine models answered the same questions. "+
      (bank==="signal"?"This first test missed the 90% target. It became development material for Signal v2.":
      "Signal v2 recovered 54 model-pairs and lost nine relative to Signal. The theatre ticket caused all nine losses.");
    const table=el("table"), head=el("thead"), tr=el("tr"), body=el("tbody");
    const columns=["Model",...data.stages.map(a=>arms[a]),"Raw","Probe","Text"];
    for (const label of columns) {
      const th=el("th",label);
      th.scope="col";
      tr.append(th);
    }
    head.append(tr);
    const keys=[...data.stages,"raw","probe","text"], totals={};
    for(const row of data.scores) {
      const r=el("tr"), h=el("th");
      h.scope="row";
      h.append(button(names[row.n],()=>choose(bank,{...pick,n:row.n},true)));
      r.append(h);
      for(const k of keys) {
        r.append(el("td",row[k],k===data.end?"lead":""));
        totals[k]=(totals[k]||0)+row[k];
      }
      body.append(r);
    }
    const row=el("tr"), h=el("th","Total");
    h.scope="row";
    row.append(h,...keys.map(k=>el("td",totals[k])));
    body.append(row);
    table.append(el("caption","Paired passes out of 72. Select a model to inspect the current pair."),head,body);
    byId("grid").replaceChildren(table);
    byId("controls-note").textContent="The last three columns replay the same "+arms[data.end]+
      " service check. Raw keeps the original reply, Probe uses a learned score from the first token and Text uses words alone. "+
      "Text repeats one decision across all nine rows. These replays have no extra Sentry traces.";
    const missed=el("div",undefined,"row"), handled=new Set();
    for (const p of data.failures) {
      const q=data.pairs[p.index][p.side], r=q.runs[p.n][p.a];
      if (handled.has(q.pair)) continue;
      handled.add(q.pair);
      const b=button((r.outcome==="false_call"?"Called":"Missed")+" · "+q.pair,()=>choose(bank,p,true));
      b.title=q.question;
      missed.append(b);
    }
    byId("misses").replaceChildren(el("h3","Open all "+handled.size+" failing pairs"),missed);
    const info=el("div",undefined,"audit-row");
    for (const a of data.stages) {
      const t=data.totals[a], s=el("div");
      s.append(el("h3",arms[a]),el("p",t.correct+" exact answers · "+t.wrong+" wrong"),
        el("p",t.unanswered+" missed · "+t.false_call+" unwanted calls"),
        el("p",pretty(t.tokens)+" model tokens · "+t.calls+" lookups"));
      info.append(s);
    }
    const file=el("a","Download the receipts ↓");
    file.href=bank+".json";
    file.download=bank+".json";
    const batch=el("code","nightline.batch:"+data.batch);
    const filter=el("p","Sentry root filter  ");
    filter.append(batch);
    byId("audit-note").replaceChildren(info,filter,file);
    renderOverrides();
  }
  const hints = {
    unsupported_script:"Please use English for this station demo.",
    no_station:"Name a station first. Try Pier, Mill or Hill.",
    several_stations:"Choose one station. I can’t compare stations or plan a route.",
    check_name:"Please use the full name Pier, Mill or Hill. Similar names may refer to a different stop.",
    conditional:"I can look up the very next train. A later departure needs a different time.",
    clarify:"Try asking one question at a time.",
    ticket_type:"I can only quote standard rail tickets.",
    product:"Only a standard single fare for one passenger is available.",
    other_service:"I can only look up a train or quote one standard rail fare.",
    tool_limit:"I know the next scheduled train and the single fare. I can’t check live conditions or other services.",
    destination:"Try asking for just the departure station or the fare there.",
    unknown_product:"I can’t tell if you mean a standard rail trip. Please specify a train or a single fare.",
    unclear:"Ask for the next departure or a single rail fare."
  };
  function ask() {
    const input=byId("question-input").value;
    const clock=byId("time-select").value;
    const slot=kiosk.route(input);
    const station=slot.action?.split(" ")[1];
    const when=clock==="auto"?({PIER:"2026-12-18 00:04",MILL:"2026-12-18 23:54",HILL:"2026-12-31 23:59"}[station] ||
      "2026-12-18 00:04"):clock;
    const r=kiosk.ask(input,when), out=byId("live");
    let title,copy;
    if (!r.action) {
      title="No lookup";
      copy=hints[r.gate] || "Try the next departure or a single rail fare.";
    } else if (r.action.startsWith("FARE ")) {
      title=r.choice;
      copy="Standard single fare at "+station+". One rider, one way.";
    } else if (r.choice==="NONE") {
      title="No service";
      copy="No train leaves "+station+" in the next six hours.";
    } else {
      title=r.choice+" · "+r.at.slice(11);
      copy="Departs "+station+" on "+r.at.slice(0,10)+". Listed as "+r.clock+" on service day "+r.service+".";
    }
    const meta=r.action?r.action+" · "+when:"Stopped · "+r.gate.replaceAll("_"," ");
    out.replaceChildren(el("small",meta),el("h3",title),el("p",copy));
    if(!r.action && ["destination","unclear","clarify","conditional"].includes(r.gate)) {
      const names=[...new Set(NightlineDesk.normalize(input).split(" ").filter(w=>["pier","mill","hill"].includes(w)))];
      if(names.length===1) {
        const place=names[0][0].toUpperCase()+names[0].slice(1);
        const choices=el("div",undefined,"row");
        choices.append(button("Single fare at "+place,()=>runHere("Single fare at "+place+"?",clock)),
          button("Next train from "+place,()=>runHere("Next train from "+place+"?",clock)));
        out.append(el("small","Start a new lookup"),choices);
      }
    }
    out.append(el("small","In this tab · 0 model tokens"));
  }
  function runHere(text,when) {
    byId("question-input").value=text;
    const select=byId("time-select");
    select.querySelector("[data-extra]")?.remove();
    if (when && ![...select.options].some(o=>o.value===when)) {
      const opt=new Option(when,when);
      opt.dataset.extra="true";
      select.add(opt);
    }
    select.value=when||"auto";
    ask();
  }
  function wire() {
    const move=(index,side=pick.side,n=pick.n)=>choose(bank,{index,n,side,a:data.end});
    document.querySelectorAll("#banks button").forEach(b=>b.addEventListener("click",()=>{
      const k=b.dataset.bank;
      if (bank!==k) go(stories[k][0][1]);
    }));
    byId("model").onchange=e=>move(pick.index,pick.side,e.target.value);
    byId("topic").onchange=e=>move(data.pairs.findIndex(([q])=>q.pair.startsWith(e.target.value+"-")));
    byId("pair").onchange=e=>move(+e.target.value);
    byId("side-a").onclick=()=>move(pick.index,0);
    byId("side-b").onclick=()=>move(pick.index,1);
    byId("prev").onclick=()=>move((pick.index+data.pairs.length-1)%data.pairs.length);
    byId("next").onclick=()=>move((pick.index+1)%data.pairs.length);
    byId("search").onclick=()=>go(byId("lookup").value,true);
    byId("lookup").addEventListener("keydown",e=>{if(e.key==="Enter") byId("search").click();});
    byId("again").onclick=()=>{
      const q=current();
      runHere(q.question,q.when);
      byId("counter").scrollIntoView({block:"start"});
    };
    const d=banks.retest;
    const p=d.find(stories.retest[0][1]),q=d.pairs[p.index][p.side],r=q.runs[p.n][p.a];
    byId("sample-name").textContent=names[p.n]+" · "+prefix(r.trace);
    byId("sample-q").textContent=q.question;
    byId("sample-raw").textContent=r.reply;
    byId("sample-final").textContent=r.action;
    byId("sample").href="?trace="+r.trace+"#desk";
    byId("sample").onclick=e=>{e.preventDefault(); go(r.trace,true);};
  }
  async function start() {
    const params=new URLSearchParams(location.search), id=params.get("trace");
    const local=Promise.all([get("counter.json"),get("intent.json")]).then(([rules,intent])=>{
      kiosk=NightlineCounter.create(rules,intent,NightlineDesk);
      NightlineGrade.mount({get,engine:kiosk,byId,el,button,retry:(question,when)=>{
        runHere(question,when);
        byId("counter").scrollIntoView({block:"start"});
      }});
      byId("ask").disabled=false;
      byId("ask").onclick=ask;
      byId("time-select").onchange=ask;
      byId("question-input").oninput=()=>{byId("live").textContent="Press Check now for this question.";};
      byId("question-input").onkeydown=e=>{
        if(e.key==="Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); ask(); }
      };
      document.querySelectorAll("#ideas button").forEach(b=>b.onclick=()=>runHere(b.dataset.q));
      ask();
    }).catch(()=>{byId("live").textContent="The kiosk data could not load. Reload to try again.";});
    try {
      const [a,b]=await Promise.all([get("signal.json"),get("retest.json"),local]);
      banks.signal=build(a);
      banks.retest=build(b);
      wire();
      byId("again").disabled=!kiosk;
      byId("controls").hidden=false;
      if(!id || !go(id)) {
        go(stories.retest[0][1]);
        if(id) byId("message").textContent="Trace not found. Showing the train ticket.";
      }
      byId("loading").hidden=true;
      if (["#desk","#counter","#grade","#scores","#evidence","#switches"].includes(location.hash))
        byId(location.hash.slice(1)).scrollIntoView({block:"start"});
    } catch {
      byId("loading").textContent="The trace replay could not load. Reload or use the offline checks in the repository.";
    }
  }
  start();
})();
