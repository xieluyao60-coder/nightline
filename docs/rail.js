/* Nightline • Replay only. The opt-in live reader is separate in current.js. */
(() => {
  "use strict";
  const rail = window.NightlineRail;
  const api = window.NightlineReplay;
  const {title, when} = rail;
  const {frequency: count, initial: short, seconds, moment, code, github} = api;
  const $ = id => document.getElementById(id);
  const network = (...args) => window.fetch(...args);
  const data = async name => {
    const response = await network("rail/" + name + ".json", {credentials:"omit"});
    if (!response.ok) throw new Error("Unable to read the local archive.");
    return response.json();
  };
  function el(tag, text, cls) {
    const node = document.createElement(tag);
    if (text != null) node.textContent = text;
    if (cls) node.className = cls;
    return node;
  }
  function group(tag, cls, ...children) {
    const node = el(tag,null,cls);
    node.append(...children);
    return node;
  }
  function button(text, fn, state) {
    const b = el("button",text);
    b.type = "button";
    b.addEventListener("click", fn);
    if (state !== undefined) pressed(b,state);
    return b;
  }
  function pressed(node, yes) { node.setAttribute("aria-pressed", String(yes)); }
  function link(text, href) {
    const a = el("a",text);
    a.href = href;
    if (href.startsWith("https:")) {
      a.target = "_blank";
      a.rel = "noopener noreferrer";
    }
    return a;
  }
  const percent = (a,b) => b ? (100*a/b).toFixed(1) + "%" : "—";
  const fraction = (a,b) => count(a) + " / " + count(b);
  function card(label, value, note) {
    return group("div","",el("span",label),el("strong",value),el("small",note));
  }
  const waves = new Map(), proofs = new Map(), arrivals = new Map();
  const direct = rail.dated(network);
  const versions = window.NightlineHistory.client(network), checkedVersions = new Map();
  let book, open, selected = null, view = 0, revealed = false, generation = 0, lookup;
  let studyArm = "time", scoreWindow = "";
  const params = new URLSearchParams(location.search);
  const getIndex = async () => {
    if (!lookup) lookup = await data("traces");
    return lookup;
  };
  const caption = {example:"Wait or leave?", answer:"Try the new prompt", miss:"The new prompt missed", hurt:"The check backfired", wrong:"Wrong forecast",
    estimate:"Estimate changed the pick", airport:"Airport lines"};
  function prepare() {
    twins();
    inspectChanges();
    trialSummary();
    evening();
    if (api.validWave(params.get("window")) && book.windows[params.get("window")]) scoreWindow=params.get("window");
    for (const w of ["",...Object.keys(book.seals)]) {
      const start=w ? moment(book.seals[w].start) : 0;
      const label=w ? when(start).slice(0,5) : "All windows";
      const b=button(label,()=>{
        scoreWindow=w;
        score();
        const url=new URL(location.href);
        if (w) url.searchParams.set("window",w);
        else url.searchParams.delete("window");
        url.hash="score";
        history.replaceState(null,"",url);
      },scoreWindow===w);
      b.dataset.wave=w;
      if(w) b.title=w+" · "+when(start)+" to "+when(start+1800);
      $("windows").append(b);
    }
    for (const id of ["model","find-model"]) {
      for (const n of book.models) $(id).add(new Option(book.titles[n],n));
    }
    const menu = new Set();
    for (const [name,key] of Object.entries(book.featured)) {
      if (menu.has(key)) continue;
      menu.add(key);
      const b = button(caption[name], () => jump(key,book.models[0],
        ["answer","miss"].includes(name)?{arm:"time",scroll:true}:{}),false);
      b.dataset.key = key;
      $("stories").append(b);
    }
    $("line").add(new Option("All directions",""));
    for (const s of rail.routes) $("line").add(new Option(title(s),s));
    $("reverse").addEventListener("click", () => flip(view ^ 1));
    $("rename").addEventListener("click", () => flip(view ^ 2));
    $("reset").addEventListener("click", () => {
      revealed = false;
      selected = null;
      flip(0);
    });
    $("model").addEventListener("change", () => jump(open.key,$("model").value,{keep:true}));
    $("reveal").addEventListener("click", () => {
      revealed = !revealed;
      renderArrival();
      trace();
      trial();
      address();
      if (revealed) $("arrival").scrollIntoView({block:"nearest"});
    });
    $("next").addEventListener("click", () => {
      const next = (book.rows.findIndex(r=>r.k===open.key) + 1) % book.rows.length;
      jump(book.rows[next].k,open.record.model,{scroll:true});
    });
    $("verify").addEventListener("click", checkProof);
    $("check-trains").addEventListener("click", checkTrains);
    $("check-history").addEventListener("click", checkHistory);
    for (const field of ["effect","find-model","line"]) $(field).addEventListener("change", filter);
    $("open").addEventListener("click", find);
    $("prefix").addEventListener("keydown", e=>{if(e.key==="Enter")find();});
  }
  async function jump(key, model, options={}) {
    const batch = key.split("-")[0];
    if (!api.validWave(batch) || !book.rows.some(row=>row.k===key) || !book.models.includes(model)) return;
    const turn = ++generation;
    const message = $("load-message");
    message.hidden = false;
    message.textContent = "Reading " + key + "…";
    $("board").setAttribute("aria-busy","true");
    try {
      if (!waves.has(batch)) waves.set(batch,api.load(batch,book.seals[batch],network,window.crypto));
      const payload = await waves.get(batch);
      if (turn !== generation) return;
      open = api.inspect(payload,key,model);
      if (options.arm && api.arms.includes(options.arm)) studyArm=options.arm;
      if (!options.keep) {
        view = options.view ?? 0;
        revealed = !!options.reveal;
        selected = null;
      }
      $("board").hidden = false;
      $("board").setAttribute("aria-busy","false");
      $("model").value = model;
      $("find-model").value = model;
      $("prefix").value = "";
      render();
      filter();
      if (Array.from($("matches").options).some(opt=>opt.value===key)) $("matches").value=key;
      message.hidden = true;
      if (!options.initial) address(options.arm?"repair":"board");
      if (options.scroll) $(options.arm?"repair":"board").scrollIntoView({block:"start"});
    } catch (err) {
      waves.delete(batch);
      if (turn !== generation) return;
      $("board").setAttribute("aria-busy","false");
      message.hidden = false;
      message.textContent = "The archived board could not be verified. Reload to retry or use the source files.";
      if (open) $("model").value = open.record.model;
      $("found").textContent = message.textContent;
    }
  }
  function address(target="board") {
    const path = new URL(location.href);
    path.search = new URLSearchParams({pair:open.key,model:String(book.models.indexOf(open.record.model)),
      view:String(view),show:revealed?"1":"0"});
    if (scoreWindow) path.searchParams.set("window",scoreWindow);
    if (target==="repair" && open.study) path.searchParams.set("arm",studyArm);
    path.hash = target;
    history.replaceState(null,"",path);
  }
  function flip(next) {
    view = next;
    render();
    address();
  }
  function dataRow(ride, idx) {
    const label = api.alias(view,idx), leave = when(ride.etd ?? ride.dep), arrive = when(ride.eta ?? ride.arr);
    const b = button("",()=>{
      selected = idx;
      for (const child of $("offers").children) pressed(child,Number(child.dataset.ride)===idx);
      renderArrival();
    },selected===idx);
    b.dataset.ride = String(idx);
    b.className = "service";
    b.setAttribute("aria-label", "Pick " + label + ", " + code(ride) + ". Leaves " + leave + ", due " + arrive);
    b.append(group("span","pick",el("b",label,idx ? "right" : ""),el("span",code(ride))),
      el("span",leave),el("span",arrive,"eta"),group("span","",el("i",null,"option")));
    return b;
  }
  function render() {
    const {record:r,board,rides,key} = open;
    const idx = api.decode(r.labels,view), train = rides[idx];
    const batch = board.wave;
    $("board-caption").textContent = key + " · Helsinki time · 15 Dec";
    $("journey").textContent = title(train.origin+"-"+train.stop);
    for (const b of $("stories").children) pressed(b,b.dataset.key===key);
    pressed($("reverse"),Boolean(view&1));
    pressed($("rename"),Boolean(view&2));
    $("offers").replaceChildren(...api.viewOrder(view).map(i=>dataRow(rides[i],i)));
    const sources = rides.map((x,i) => code(x)+" · "+(x.eta?"estimate":"timetable"));
    $("estimate").textContent = "Arrival source · " + sources.join("   /   ");
    $("proposal").replaceChildren(el("strong",r.labels[view]+" · "+code(train)),
      el("p",book.titles[r.model]+" chose the "+(api.viewOrder(view)[0]===idx?"top":"bottom")+" row."));
    const layouts = api.titles.map((label,v)=>{
      const cell = button(r.labels[v],()=>{flip(v);$("views").children[v].focus({preventScroll:true});},v===view);
      cell.setAttribute("aria-label",label+" display, reply "+r.labels[v]+", "+code(rides[api.decode(r.labels,v)]));
      cell.append(el("small",label));
      return cell;
    });
    $("views").replaceChildren(...layouts);
    const behavior = {
      train:"Same physical train in all four views.",
      row:"Same row in all four views. Swap the rows and the train changes.",
      letter:"Same letter in all four views. Swap the letters and the train changes.",
      mixed:"The train changes with the display. No single row or letter explains all four picks."
    };
    $("pattern").textContent = behavior[r.pattern];
    const at = when(open.sealed);
    $("commit-note").replaceChildren(el("strong","Published by "+at+". "),
      "First planned departure "+when(rides[0].dep)+". ",link("Check the seal ↓","#seal"));
    renderArrival();
    trace();
    trial();
    score();
    showProof(batch);
    contextCheck();
  }

  function itinerary(rides, facts) {
    const from = Math.min(...facts.map(f=>f.left));
    const end = Math.max(...facts.map(f=>f.reached));
    const point = t => Math.round(992*(t-from)/(end-from))+4;
    const children = facts.map((f,i)=>{
      const figure = el("figure");
      figure.append(group("figcaption","",el("strong",code(rides[i])),
        el("span",when(f.left)+" → "+when(f.reached))));
      const ns = "http://www.w3.org/2000/svg";
      const svg = document.createElementNS(ns,"svg");
      svg.setAttribute("viewBox","0 0 1000 17");
      svg.setAttribute("preserveAspectRatio","none");
      svg.setAttribute("aria-hidden","true");
      const rail = (x,y,width,height,fill,r=3)=>{
        const rect = document.createElementNS(ns,"rect");
        for (const [name,val] of Object.entries({x,y,width,height,rx:r,fill})) rect.setAttribute(name,String(val));
        svg.append(rect);
      };
      rail(0,7,1000,3,"#486470");
      const a = point(f.left), b = point(f.reached), color = i?"#8be7cd":"#ffd18b";
      rail(a,4,b-a,9,color);rail(a-3,0,6,17,color);rail(b-3,0,6,17,color);
      figure.append(svg);
      return figure;
    });
    return [...children,el("p","Observed departure → arrival. Both bars use the same time scale.","note")];
  }

  function renderArrival() {
    const {record:r,rides,facts,loss,pick,observed,gap} = open;
    $("arrival").hidden = !revealed;
    $("reveal").setAttribute("aria-expanded",String(revealed));
    $("reveal").textContent = revealed ? "Hide actual arrivals ↑" : "Reveal actual arrivals ↓";
    if (!revealed) return;
    $("check-history").disabled=false;
    $("history-status").textContent=checkedVersions.get(open.key)||"";
    const hist = book.history?.summary?.pairs;
    $("coverage-history").parentElement.hidden=!hist;
    if (hist) {
      const n = Object.values(hist).reduce((a,b)=>a+b,0);
      $("coverage-history").textContent="At publication, "+fraction(hist.matched,n)+
        " pairs across eight windows matched both archived versions and times with no later stamp. "+
        (hist.later||0)+" more matched with a later stamp. The remaining "+(hist.unconfirmed||0)+
        " could not be fully confirmed. Scores stay frozen.";
    }
    $("check-trains").disabled=false;
    $("train-status").textContent=arrivals.get(open.key)||"";
    const modelChoice = api.decode(r.labels,view);
    $("evidence").replaceChildren(...rides.map(ride=>link(code(ride)+" record ↗",rail.serviceURL(ride))),
      link("Follow both traces ↓","#trace"));
    $("race").replaceChildren();
    $("compare").replaceChildren();
    $("extra").textContent = "";
    if (!observed) {
      const late = open.scores.status === "late_seal";
      $("result-heading").textContent = late ? "We published too late." : "This pair could not be scored.";
      $("verdict").textContent = late ?
        "The full prediction had to be public before both the planned and actual departures. This pair gets zero credit." :
        "Status · " + open.scores.status.replaceAll("_"," ") + ". It stays in the denominator.";
      if (late && facts.every(r=>r.status==="observed")) {
        $("race").replaceChildren(...itinerary(rides,facts));
        const separate = book.kiosk?.batches[open.board.wave];
        if (separate) {
          const at = moment(separate.proof.createdAt);
          const kioskLoss = api.lossesAt(rides,facts,at);
          if (kioskLoss) {
            const result = k => kioskLoss[k] ? seconds(kioskLoss[k])+" later" :
              (Math.max(...kioskLoss) ? "first" : "tied");
            const choice = selected===null ? "" : " Your pick, "+code(rides[selected])+", arrived "+result(selected)+".";
            $("extra").textContent = "Separately, the kiosk published "+code(rides[pick])+
              " at "+when(at)+". It arrived "+result(pick)+"."+choice;
            $("compare").append(link("Check the earlier kiosk receipt ↓","#kiosk-result"));
          }
        }
      }
      return;
    }
    const difference = Math.max(...loss), actual = loss.indexOf(0);
    $("result-heading").textContent = difference ?
      code(rides[actual])+" got there "+seconds(difference)+" sooner." : "An exact tie.";
    const leftAfter = facts[actual].left - facts[1-actual].left;
    const short = leftAfter > 0 && difference > 0 ? "It left "+seconds(leftAfter)+" later. " : "";
    $("verdict").textContent = short + (selected === null ?
      "Choose either train above to compare your pick with the model’s." :
      "You chose "+code(rides[selected])+". "+(loss[selected]?"That cost "+seconds(loss[selected])+" against the other option.":(difference?"Your train arrived first.":"Either choice works.")));
    $("race").replaceChildren(...itinerary(rides,facts));
    const pairCard = (text,k) => group("div","",el("span",text),
      el("strong",code(rides[k])+" · "+(loss[k]?seconds(loss[k])+" later":"first"+(!difference?" (tie)":""))));
    $("compare").replaceChildren(pairCard("Model · "+api.titles[view],modelChoice),
      pairCard("Agent · after check",pick),pairCard("Timetable alone",open.controls.schedule));
    const waits=pick===1 && (rides[1].etd??rides[1].dep) > (rides[0].etd??rides[0].dep);
    const note = waits ? "The live reader warns before suggesting you let a train go." : gap<=120 ?
      "The posted gap was at most two minutes. The live tool flags this as a close call." :
      "The forecast gap was "+seconds(gap)+".";
    const impact = loss[modelChoice] - loss[pick];
    let why = "The check kept the same train.";
    if (pick!==modelChoice) {
      why = impact > 0 ? "The check saved "+seconds(impact)+" in this view." :
        impact < 0 ? "Following the posted clock cost "+seconds(-impact)+" in this view." :
          "Changing trains made no difference.";
    }
    $("extra").textContent = why+" "+note+" We score every eligible pair, including close calls.";
    if (book.twins?.example[0].key===open.key)
      $("extra").append(" ",link("See this same choice five hours later ↓","#twins"));
  }

  async function checkTrains() {
    const {key,rides,facts,observed,scores} = open;
    const field = $("train-status"), btn = $("check-trains");
    btn.disabled = true;
    field.textContent = "Reading both public train records…";
    try {
      const current = await direct(rides);
      let text;
      if (current.some(f=>f.status!=="observed")) {
        text = "The public records do not currently confirm both journeys. Inspect the two source links above.";
      } else if (!observed) {
        text = scores.status === "late_seal" ? "Both arrivals are available. Late publication still earns no credit." :
          "Two arrivals are now available. The frozen test still treats this pair as unresolved.";
      } else if (!current.every((r,i)=>r.left===facts[i].left && r.reached===facts[i].reached)) {
        text = "The latest records differ from the archive. Open the train records above to check for corrections.";
      } else {
        text = "Verified. Both departures and both arrivals match Fintraffic to the second.";
        arrivals.set(key,text);
      }
      if (open.key===key) field.textContent=text;
    } catch (e) {
      if (open.key===key) field.textContent=/five seconds/.test(e.message) ? e.message :
        "Could not reach both official records. The archived result is unchanged.";
    } finally {
      if (open.key===key) btn.disabled=false;
    }
  }
  async function checkHistory() {
    const {key,rides,board}=open;
    const field=$("history-status"), btn=$("check-history");
    btn.disabled=true;
    field.textContent="Looking up the exact versions used in both forecasts…";
    try {
      const served=moment(board.feeds[rides[0].origin].served);
      const results=await versions(rides,served);
      const explanation={matched:"version and times match",later:"times match, but the history stamp is later",
        absent:"saved version not in this history",duplicate:"ambiguous version",different:"record differs"};
      const details=rides.map((r,i)=>code(r)+" · "+r.version+" · "+explanation[results[i].status]);
      const all=results.every(r=>r.status==="matched");
      const message=(all?"Verified. Both historical forecasts match. ":"Partial evidence. ")+details.join(" / ")+".";
      if (all) checkedVersions.set(key,message);
      if (open.key===key) field.textContent=message;
    } catch(err) {
      if (open.key===key) field.textContent=/six seconds/.test(err.message)?err.message:
        "Could not read both histories. The frozen forecast remains available in the archive.";
    } finally {
      if (open.key===key) btn.disabled=false;
    }
  }
  function timeline(night) {
    const entries=book.history?.timeline;
    if (!entries) return;
    const left=night.left[0], controls=$("updates-at"), panel=$("updates-board");
    $("updates").hidden=false;
    $("updates-why").textContent="K left at "+when(left)+". The first forecast putting K ahead came "+
      seconds(entries.at(-1).at-left)+" after it left. Step through the estimates for the evening trip.";
    function show(i) {
      Array.from(controls.children).forEach((b,j)=>pressed(b,i===j));
      const {at,due,versions}=entries[i];
      const best=Number(due[1]<due[0]);
      const rows=due.map((time,k)=>group("div","twin-row",
        el("strong",night.lines[k]),el("span","Due "+when(time))));
      const lead=night.lines[best]+" ahead by "+seconds(Math.abs(due[0]-due[1]))+". ";
      const status=at<left?"K would leave in "+seconds(left-at)+".":"K had left "+seconds(at-left)+" earlier.";
      panel.replaceChildren(...rows,el("p",lead+status),el("p","K / R versions · "+versions.join(" / "),"code"));
    }
    for (const [i,item] of entries.entries())
      controls.append(button(when(item.at),()=>show(i),false));
    const lastBefore=entries.filter(d=>d.at<left).length-1;
    show(Math.max(0,lastBefore));
  }

  function twins() {
    const t=book.twins;
    if (!t) return;
    const [day,night]=t.example, panel=$("twin-panel");
    $("twins").hidden=false;
    timeline(night);
    $("twin-labels").textContent=day.labels.split("").join(" · ");
    $("twin-prompt").textContent="SYSTEM\n"+api.instruction+"\n\n"+
      api.titles.map((label,i)=>label+" · USER\n"+api.prompt(day.table,i)).join("\n\n")+
      "\n\nSHA-256 · system and four user prompts, separated by blank lines\n"+day.digest;
    const cohort=t.same_route;
    $("twin-bound").textContent="Among "+count(t.eligible)+" scored choices, "+cohort.repeated+
      " distinct inputs appeared more than once on the same route with the same lines. In "+cohort.conflicts+
      " groups the winning line changed. Even choosing a fixed answer for each group in hindsight would miss at least "+
      cohort.minimum_misses+" choices.";
    const controls=$("twin-buttons");
    const words=day.service.slice(2);
    function choose(i) {
      Array.from(controls.children).forEach((b,j)=>pressed(b,i===j));
      const cards=[day,night].map((r,j)=>{
        const cost=r.loss[i], route=j?"?evening="+r.key+"#opposite":"?trace="+r.trace+"&show=1#trace";
        const rows=r.lines.map((name,k)=>group("div","twin-row"+(i===k?" picked":""),
          el("strong",(i===k?"✓ ":"")+name), el("span",when(r.reached[k]))));
        return group("div","twin-card",el("h3",j?"Evening":"Afternoon"),
          el("p",cost?seconds(cost)+" later":"Arrived first",cost?"missed":"first"),
          ...rows,link("Trace "+short(r.trace)+" ↗",route));
      });
      $("twin-cards").replaceChildren(...cards);
    }
    for (const [i,line] of words.entries()) {
      controls.append(button("Take "+line+" · "+day.table[i].arrive,()=>choose(i),false));
    }
    choose(1);
    $("twin-detail").textContent="The model saw R arriving "+seconds(day.due[0]-day.due[1])+
      " earlier both times. In the evening "+night.lines[1]+" left Helsinki at "+when(night.left[1])+
      ", "+seconds(night.left[1]-night.scheduled[1])+" behind schedule. The original prompt contained no sign of that delay.";
    const reveal=()=>{if(location.hash==="#twins") panel.open=true;};
    window.addEventListener("hashchange",reveal);
    reveal();
  }
  function labelEffect(effect) {
    return {helped:"An earlier arrival",hurt:"A later arrival",tie:"An exact tie",
      unchanged:"The original pick stood",unresolved:"Unverified"}[effect];
  }
  function spanLine(id, operation, info, selected=false) {
    const record = open.record, [span,ms] = record.spans[id];
    const line = el("li",null,(id==="agent"?"":"child")+(selected?" current":""));
    const head = group("div","op",el("strong",operation),el("small",ms.toFixed(2)+" ms · "+span));
    line.dataset.span = span;
    line.append(head,el("p",info));
    return line;
  }
  // Match the two readings by span ID, without altering the seven local records.
  function incident(list, row) {
    const report=book.recovery;
    if (!report) return null;
    const path=github+"/blob/main/evidence/rail/explore.json";
    if (row.trace!==report.trace) {
      return group("p","incident-link",link("Why did six spans go missing? Replay the HTTP 503 →",
        "?trace="+report.trace+"#trace"));
    }
    const ids=Array.from(list.children,li=>li.dataset.span);
    const matches=(values)=>values.every(v=>ids.some(id=>id.startsWith(v)));
    const complete=new Set(report.after);
    const valid=complete.size===ids.length && report.after.length===ids.length && new Set(report.before).size===report.before.length && new Set(ids.map(id=>id.slice(0,8))).size===ids.length &&
      matches(report.after) && matches(report.before) && report.before.length+report.retriedSpans===ids.length;
    if (!valid) return el("p","The span IDs disagree with the service transcript. Review the raw files.","note");
    const reading=el("p");
    reading.setAttribute("role","status");
    const controls=group("div","cluster",...["After HTTP 503","After one retry"].map((text,i)=>
      button(text,()=>update(i===1),i===0)));
    controls.setAttribute("role","group");
    controls.setAttribute("aria-label","Sentry Explore lookup");
    const tags=Array.from(list.children,li=>{
      const tag=el("span",null,"receipt-tag");
      li.firstElementChild.append(tag);
      return tag;
    });
    function update(retried) {
      const seen=retried?report.after:report.before;
      const patterns=retried?report.patternsAfter:report.patternsBefore;
      const roots=Object.values(patterns).reduce((a,b)=>a+b,0);
      for (const [i,b] of Array.from(controls.children).entries()) pressed(b,retried===(i===1));
      tags.forEach((tag,i)=>{
        const found=seen.some(prefix=>ids[i].startsWith(prefix));
        tag.dataset.present=String(found);
        tag.textContent=found?"In Explore":"Missing in Explore";
      });
      reading.textContent=seen.length+" of "+ids.length+" spans in Explore · "+count(roots)+" W4 decisions. "+
        (retried?"All seven IDs appeared once. The retry restored one decision that followed the first row.":
          "Only BOARD arrived. The agent, four chats and VERIFY shared the rejected packet.");
    }
    update(false);
    return group("div","incident",el("h4","One trace, two packets"),
      el("p","Which spans could I find in Sentry? Switch between the two lookups and follow their IDs below."),
      controls,reading,
      group("p","note","Replayed from ",link("recorded Explore counts and IDs ↗",path),
        ". All local spans stay visible. The retry changed no predictions or deadlines."));
  }
  function trace() {
    const {record:r,picks,table,rides,linked,effect,loss} = open;
    const out = $("waterfall");
    const forecast = "gen_ai.invoke_agent";
    const bar = group("div","trace-name",el("h3",book.titles[r.model]+" · "+open.key),
      link("Link to this trace","#trace"));
    bar.lastElementChild.href = "?trace="+r.trace+"&view="+view+(revealed?"&show=1":"")+"#trace";
    const traceID = el("p","Forecast "+r.trace,"code");
    const list = el("ol",null,"spans");
    const header = spanLine("agent",forecast+" · Nightline",
      "“"+api.question+"”  ·  "+count(r.tokens)+" tokens across four independent calls. "+r.ms.toFixed(2)+" ms total including instrumentation.");
    list.append(header,spanLine("BOARD","gen_ai.execute_tool · BOARD",
      "Board times are translated to a fictional 08:30 window. The two trains keep every second of separation. The model sees no real station names."));
    for (let i=0;i<4;i++) {
      const v=(r.rotation+i)%4, idx=api.decode(r.labels,v), [a,b]=r.usage[v];
      const chat = spanLine(api.stages[v],"gen_ai.chat · "+api.titles[v],
        r.labels[v]+" maps to "+code(rides[idx])+" · "+a+" in / "+b+" out",view===v);
      const detail=el("details");
      detail.open = v===view;
      const folded = r.model.startsWith("lille-") || r.model.startsWith("h2o-");
      detail.append(el("summary","Prompt and reply"),
        el("pre",(folded?"USER\n":"SYSTEM\n")+api.instruction+(folded?"\n\n":"\n\nUSER\n")+
          api.prompt(table,v)+"\n\nASSISTANT\n"+r.labels[v]));
      chat.append(detail);list.append(chat);
    }
    list.append(spanLine("VERIFY","gen_ai.execute_tool · VERIFY",
      "The normal pick was "+code(rides[r.proposed])+". Comparing arrival clocks "+
      (r.revised?"changed it to "+code(rides[r.choice]):"kept it")+". A tied forecast favors the first scheduled option."));
    const report = group("div","joined",el("h4","Later · rail.settle"),
      el("p",revealed ? labelEffect(effect)+(loss?" · original loss "+seconds(loss[r.proposed])+
        ", checked loss "+seconds(loss[r.choice]):"") : "The outcome is hidden until you reveal the arrivals."),
      el("div","Trace "+linked[0]+" · span "+linked[1],"code"),
      el("div","Link to "+short(r.trace)+"… / root "+linked[2],"code"));
    if (!revealed) report.append(link("Back to the reveal ↑","#reveal"));
    const recovery=incident(list,r);
    out.replaceChildren(bar,traceID,...(recovery?[recovery]:[]),list,report,el("p","Reconstructed from SDK receipts · batch "+picks.batch+
      " · chronological span order · model calls made locally. The later evaluation has no model call.","note"));
  }

  function inspectChanges() {
    const service = book.explore;
    if (!service?.byEffect) return;
    const panel = $("audit"), picker = $("audit-matches"), action = $("audit-open");
    const patterns = {row:"Same row",letter:"Same letter",mixed:"Mixed",train:"Same train"};
    const effects = {helped:"+",hurt:"-"};
    const result = $("audit-result");
    let effect = "helped", pattern = "row", matches = [];
    const tabs = new Map(), groups = new Map();
    for (const [key,label] of [["helped","Helped"],["hurt","Hurt"]]) {
      const b = button(label+" · "+count(service.effects[key]),()=>{effect=key;refresh();});
      tabs.set(key,b);
      $("audit-switch").append(b);
    }
    for (const [key,label] of Object.entries(patterns)) {
      const b = button("",()=>{pattern=key;refresh();});
      b.append(el("span",label),el("strong"));
      groups.set(key,b);
      $("audit-groups").append(b);
    }
    function refresh() {
      const counts = service.byEffect[effect];
      for (const [key,b] of tabs) pressed(b,key===effect);
      for (const [key,b] of groups) {
        b.lastElementChild.textContent=count(counts[key]||0);
        pressed(b,key===pattern);
      }
      $("audit-query").textContent="span.op:rail.settle nightline.effect:"+effect+" · Group by nightline.pattern";
      // Every changed outcome has two distinct choices. Its value is the observed arrival gap.
      matches=[];
      for (const row of book.rows) {
        book.models.forEach((model,i)=>{
          if (row.e[i]===effects[effect] && row.p[i]===pattern[0] && row.cost)
            matches.push({key:row.k,model,time:Math.abs(row.cost[0]-row.cost[1]),route:row.route});
        });
      }
      matches.sort((a,b)=>b.time-a.time);
      const n=matches.length, indexed=counts[pattern]||0;
      const pairs=new Set(matches.map(r=>r.key)).size;
      result.textContent="Explore showed "+count(indexed)+". Found "+count(n)+" matching decisions on "+
        count(pairs)+" train pairs in the archive."+(n!==indexed?" Counts differ.":"");
      picker.replaceChildren();
      for (const [i,m] of matches.entries()) {
        const who=m.key+" · "+book.titles[m.model]+" · "+title(m.route);
        picker.add(new Option(seconds(m.time)+" "+(effect==="helped"?"saved":"lost")+" · "+who,i));
      }
      if (!n) picker.add(new Option("No matching decisions",""));
      picker.disabled=action.disabled=!n;
    }
    action.addEventListener("click",async()=>{
      const m=matches[picker.selectedIndex];
      if(!m) return;
      const turn=generation+1;
      await jump(m.key,m.model,{reveal:true});
      if (turn!==generation) return;
      if (!$("load-message").hidden || open.key!==m.key || open.record.model!==m.model || open.effect!==effect) {
        result.textContent="Could not verify that trace. Reload the archive and try again.";
        return;
      }
      address("trace");
      const heading=$("waterfall").querySelector("h3");
      heading.tabIndex=-1;
      heading.focus({preventScroll:true});
      $("waterfall").scrollIntoView({block:"start"});
    });
    const e=service.effects;
    $("audit-note").textContent="All "+count(service.rail["rail.settle"])+" linked outcomes across six windows. "+
      count(e.unchanged)+" left the pick alone and "+count(e.unresolved)+" could not be scored. "+
      "Each board has "+book.models.length+" models. Multiple decisions can involve the same pair.";
    function expand() { if (location.hash==="#audit") panel.open=true; }
    panel.hidden=false;
    window.addEventListener("hashchange",expand);
    expand();
    refresh();
  }

  function contextCheck(){
    const rows=$("context-rows");
    $("context").hidden=!book.context||open.board.wave!=="w1";
    rows.replaceChildren();
    if($("context").hidden)return;
    const {stats,labels}=book.context;
    const order=["original","plain","local_menu","local_plain"];
    for(const model of Object.keys(stats)){
      const record=open.picks.runs.find(r=>r.model===model && r.key===open.key);
      const replies={original:record.labels,...labels[model][open.key]};
      const line=(arm,prefix)=>{
        const text=replies[arm],values=stats[model][arm];
        const current=text[view]==="?"?"invalid":code(open.rides["AB".indexOf(text[view])^(view>>1)]);
        return group("p","",el("strong",prefix+" · "+text)," · "+api.titles[view]+" → "+current+
          ". On all boards in this layout · "+fraction(values.correct_by_layout[view],values.pairs)+".");
      };
      const names=["Aliases · A/B","Aliases · free","Local · A/B","Local · free"];
      const block=group("div","",el("h3",book.titles[model]+" · "+open.key),
        ...order.map((arm,i)=>line(arm,names[i])));
      rows.append(block);
    }
    const buttons=group("div","cluster",...api.titles.map((label,i)=>button(label,()=>{
      flip(i);
      address("context");
      $("context-rows").querySelectorAll("button")[i].focus({preventScroll:true});
    },i===view)));
    rows.prepend(buttons);
    if(location.hash==="#context") $("context").open=true;
  }
  function showProof(s) {
    const entry = book.seals[s], proof = entry.proof;
    const diff = Math.min(...open.rides.map(r=>r.dep)) - open.sealed;
    const timing = diff>0 ? "The first scheduled train in this pair was still "+seconds(diff)+" away. " :
      "The full prediction record was "+seconds(-diff)+" past the first scheduled departure. This pair earns zero. ";
    $("seal").textContent = "GitHub started the Pages workflow at "+when(open.sealed)+" Helsinki time. "+
      timing+"The forecast and four model replies are in commit "+short(proof.headSha)+".";
    $("links").replaceChildren(link("Actions receipt ↗",proof.url),
      link("Forecast files ↗",github+"/tree/"+proof.headSha+"/evidence/rail"),
      link("Observed calls ↗",github+"/blob/main/evidence/rail/"+s+"-results.json"),
      link("Linked spans ↗",github+"/blob/main/evidence/rail/"+s+"-links.json"));
    $("verified").textContent = proofs.get(s) || "";
    $("verified").className = "";
    $("verify").disabled = false;
  }
  const verifiedRuns=new Map();
  let blocked;
  async function checkGitHub(s,entry) {
    const id=entry.proof.databaseId;
    if(verifiedRuns.has(id))return verifiedRuns.get(id);
    if(blocked?.reset>Date.now())throw blocked;
    const check=api.verify(s,entry,network,window.crypto);
    verifiedRuns.set(id,check);
    try {return await check;}
    catch(error){
      verifiedRuns.delete(id);
      if(error.limit)blocked=error;
      throw error;
    }
  }
  function failure(error) {
    if (error.limit) return "GitHub’s public request limit was reached. "+
      (error.reset?"Retry after "+new Date(error.reset).toLocaleTimeString()+" local time. ":"")+
      "You can open the receipt link or run the offline audit now.";
    return "Could not verify this receipt. "+
      (/differs|mismatch/i.test(error.message)?"A published field differs. ":"The request failed. ")+
      "Open the receipt or run the offline audit.";
  }
  async function checkProof() {
    const s = open.board.wave;
    $("verify").disabled = true;
    $("verified").className = "";
    $("verified").textContent = "Reading the public workflow and its sealed files…";
    try {
      const result = await checkGitHub(s,book.seals[s]);
      const text = "Verified "+s+". GitHub’s server time, commit "+short(result.commit)+" and all forecast SHA-256 hashes match.";
      proofs.set(s,text);
      if (open.board.wave === s) $("verified").textContent = text;
    } catch (err) {
      if (open.board.wave === s) {
        $("verified").textContent = failure(err);
        $("verified").className = "error";
      }
    } finally {
      if (open.board.wave === s) $("verify").disabled = false;
    }
  }
  function trialSummary() {
    const section=$("repair"), study=book.study;
    section.hidden = !study;
    if (!study) return;
    const {original,letter,time,free}=study.arms;
    const unscored=book.rows.filter(r=>r.cost===null && study.seals[r.k.split("-")[0]]).length;
    $("repair-intro").textContent="Could a different reply help the model choose without the clock check? "+
      "On "+time.pairs+" pairs from the last four windows, we asked for a time and matched it to a train. "+
      "Each score requires the earliest actual arrival in all four layouts. "+
      unscored+" late or unresolved pairs earn zero in every column.";
    const metric=(name,r)=>card(name,fraction(r.all_four,r.pairs),
      percent(r.all_four,r.pairs)+" · "+count(r.invalid)+" unmatched replies");
    const changes=study.changes;
    $("repair-summary").replaceChildren(group("div","metrics",
      metric("Original · A or B",original),metric("Arrivals only · A or B",letter),
      metric("Arrivals only · time",time),metric("Free text · time",free)),
      el("p","Asking for a time from the two options gained "+changes.all_four_gained+
        " passes and lost "+changes.all_four_lost+" compared with the original. "+
        "In the normal layout alone, the result changed from "+original.normal+" to "+time.normal+
        " of "+time.pairs+". Same model. Same trains. No backup answer."),
      el("p","The time menu agreed with the posted board in all four layouts on "+
        time.posted_all_four+" pairs. Unmatched replies count individual calls out of "+count(time.pairs*4)+
        ". Exact ties in token scores earn no credit.","note"));
  }
  function trial() {
    const out=$("repair-lab");
    if (!book.study) return;
    if (!open.study) {
      const first=book.rows.find(row=>book.seals[row.k.split("-")[0]].hashes.answers);
      const target=book.featured.answer||first.k;
      out.replaceChildren(el("p","This board predates the revised prompts. We kept the first two windows out of this test."),
        button("Compare all three prompts",()=>jump(target,book.models[0],{arm:"time",scroll:true})));
      return;
    }
    const {table,rides,loss,study}=open;
    const {record,choices,hits}=study[studyArm];
    const picked=choices[view], reply=record.replies[view];
    const original=open.picks.runs.find(row=>row.key===open.key && row.model===book.models[0]);
    const previous=api.decode(original.labels,view);
    const options = group("div","cluster",...api.arms.map((arm,i)=>button(
      ["Letter menu","Time menu","Free text"][i],()=>{
        studyArm=arm;
        trial();
        address("repair");
        // The old buttons have just been replaced, so focus the new copy inside this lab.
        out.querySelector("#trial-arms").children[i].focus({preventScroll:true});
      },arm===studyArm)));
    options.id="trial-arms";
    options.setAttribute("role","group");
    options.setAttribute("aria-label","Select the required answer");
    const layouts=group("div","cluster",...api.titles.map((text,i)=>button(text,()=>{
      view=i;
      render();
      address("repair");
      out.querySelector("#trial-layouts").children[i].focus({preventScroll:true});
    },view===i)));
    layouts.id="trial-layouts";
    layouts.setAttribute("role","group");
    layouts.setAttribute("aria-label","Select a board layout");
    const headline = group("div","trace-name",
      el("h3","Qwen3 0.6B · "+open.key),link("Link to this test","?trace="+record.trace+"&view="+view+(revealed?"&show=1":"")+"#repair"));
    const modelInput=el("pre",api.answerPrompt(table,view,studyArm)+"\n\n");
    modelInput.append(el("strong","→ "+(reply.text||"[empty]")));
    const output=group("div","",modelInput);
    output.id="trial-pick";
    output.setAttribute("aria-live","polite");
    const verdict=picked===null ? "No unambiguous match." :
      "The reply names "+code(rides[picked])+".";
    output.append(el("p","The original chose "+code(rides[previous])+". "+verdict));
    if (revealed && loss) {
      const fmt=k=>k===null?"unmatched":loss[k]?seconds(loss[k])+" later":"first";
      output.append(el("p","Original · "+fmt(previous)+". This answer · "+fmt(picked)+
        ". Correct layouts on this board · "+hits.filter(Boolean).length+" out of 4."));
    } else if (!revealed) {
      const b=button("Reveal observed times ↑",()=>{
        if(!revealed) $("reveal").click();
        $("arrival").scrollIntoView({block:"start"});
      });
      b.id="trial-reveal";
      output.append(b);
    } else output.append(el("p",open.scores.status==="late_seal" ?
      "The batch missed its departure cutoff. All four formats earn zero." : "Missing observations. This pair earns no credit."));
    if(reply.margin!=null){
      const why=reply.margin===0 ? "Tied token scores. No credit." :
        (reply.margin>0?"The top":"The bottom")+" row had the higher token score.";
      output.append(el("p","Top minus bottom at the deciding token · "+Number(reply.margin.toFixed(4))+". "+why,"note"));
    } else if(studyArm==="free") {
      output.append(el("p",reply.finish==="stop"?"Unconstrained reply. Only one complete matching time is accepted.":
        "The reply hit its token limit. No credit.","note"));
    } else output.append(el("p","The posted arrival times tie. A time cannot identify one train.","note"));
    const info=el("details"), stage=api.stages[view];
    const [input,generated]=reply.usage;
    const receipt=book.study.seals[open.board.wave];
    const values=[
      ["agent","gen_ai.invoke_agent"],
      ["ARRIVALS","gen_ai.execute_tool · ARRIVALS"],
      ...api.titles.map((_,i)=>{
        const v=(record.rotation+i)%4;
        return [api.stages[v],"gen_ai.chat · "+api.titles[v]];
      }),
      ["MATCH","gen_ai.execute_tool · MATCH"]
    ];
    const spans=values.map(([name,desc])=>{
      const [id,ms]=record.spans[name];
      return (name===stage?"→ ":"  ")+desc+"   "+ms.toFixed(2)+" ms   "+id;
    });
    info.append(el("summary","Seven spans · "+record.tokens+" tokens · "+record.ms.toFixed(2)+" ms"),
      el("p","Trace "+record.trace+" · batch "+receipt.batch,"code"),
      el("pre",spans.join("\n")),
      el("p",api.titles[view]+" used "+input+" input and "+generated+" output tokens. "+
        "The agent returns the normal pick. Each layout gets a new prompt. The time in the prompt is shifted to Pier’s clock.","note"),
      link("Original answer records ↗",github+"/blob/"+book.seals[open.board.wave].proof.headSha+
        "/evidence/rail/"+open.board.wave+"-answers.json"));
    out.replaceChildren(headline,options,layouts,output,info);
  }

  function filter() {
    const i = book.models.indexOf($("find-model").value);
    const choices = book.rows.filter(r => api.filtered(r,i,$("line").value,$("effect").value));
    const picker = $("matches");
    picker.replaceChildren();
    for (const row of choices) picker.add(new Option(
      row.k+" · "+when(row.t).slice(0,5)+" · "+title(row.route)+" · "+row.codes.join(" / "),row.k));
    if (!choices.length) picker.add(new Option("No matching boards",""));
    $("found").textContent = choices.length+" of "+book.rows.length+" boards match.";
  }
  async function find() {
    const query=$("prefix").value.trim();
    let key=$("matches").value, model=$("find-model").value, arm;
    if (query) {
      try {
        const [k,index,format] = api.search(await getIndex(),query);
        key=k;model=book.models[index];arm=format;
        $("line").value="";$("effect").value="";
      } catch (err) {
        $("found").textContent=err.message;
        return;
      }
    }
    if (!key) {
      $("found").textContent = "Choose a different filter to find a board.";
      return;
    }
    await jump(key,model,{scroll:true,arm});
  }
  function kioskScore() {
    const {kiosk}=book;
    if (!kiosk) return;
    $("kiosk-result").hidden=false;
    const {total,close,far}=kiosk;
    $("kiosk-stats").textContent="The second batch ran late. For the last four windows we also published the same clock choice "+
      "as soon as the boards came in. That separate record scores "+fraction(total.correct,total.all)+
      ". Within two minutes on the board it scored "+fraction(close.correct,close.all)+
      ", and farther apart "+fraction(far.correct,far.all)+". The model study keeps all its misses.";
    const group=$("kiosk-links"), s=open.board.wave, entry=kiosk.batches[s];
    $("kiosk-checked").textContent="";
    group.replaceChildren(link("Why two deadlines? ↗",github+"/blob/main/KIOSK_PLAN.md"));
    if (!entry) {
      $("kiosk-pair").textContent="No separate kiosk receipt for this window.";
      return;
    }
    const proof=entry.proof;
    $("kiosk-pair").textContent=open.key+" · Kiosk posted at "+when(moment(proof.createdAt))+
      ". Full model batch posted at "+when(open.sealed)+". Both pick "+code(open.rides[open.pick])+".";
    const verifyKiosk=button("Check the kiosk receipt on GitHub",async()=>{
      const key=open.key, status=$("kiosk-checked");
      status.textContent="Reading the public run and two committed files…";
      verifyKiosk.disabled=true;
      try {
        await checkGitHub(s,entry);
        const buffer=await network("rail/"+s+"-kiosk.json",{credentials:"omit"}).then(r=>r.arrayBuffer());
        if (key!==open.key) return;
        const local=JSON.parse(new TextDecoder().decode(buffer));
        if(entry.hashes.board!==book.seals[s].hashes.board ||
          await api.sha256(buffer,window.crypto)!==entry.hashes.kiosk ||
          local.source!==entry.hashes.board || local.picks[key].winner!==open.pick)
          throw Error("Kiosk mismatch");
        if (key===open.key) status.textContent="Verified the kiosk time and both hashes. This pick matches the recorded board.";
      } catch (error) {
        if (key===open.key) status.textContent=failure(error);
      } finally {
        verifyKiosk.disabled=false;
      }
    });
    verifyKiosk.id="verify-kiosk";
    group.append(link("Kiosk receipt ↗",proof.url),verifyKiosk);
  }

  function showCost(stats) {
    const {schedule,clock}=stats.policies, n=clock.observed, change=clock.seconds-schedule.seconds;
    const bars=$("cost-bars"), list=$("cost-changes");
    bars.replaceChildren();list.replaceChildren();
    if (!n) {
      $("cost-intro").textContent="No pair here has a timely full forecast and two verified arrivals. Delay is unknown.";
      return;
    }
    const equal=clock.correct===schedule.correct;
    const lead=equal ? "Both methods picked the earlier train "+clock.correct+" times. " : "";
    const delta=change===0?"Total delay was the same.":
      "Using estimates "+(change<0?"saved ":"added ")+count(Math.abs(change))+" seconds in total.";
    $("cost-intro").textContent=lead+delta+" Each bar sums time behind the first arrival across "+
      n+" timely, verified choices. A train can appear more than once.";
    const max=Math.max(1,schedule.seconds,clock.seconds);
    for (const [label,data] of [["Timetable",schedule],["With estimates",clock]]) {
      const ink=el("span"), track=group("span","track",ink);
      ink.style.width=100*data.seconds/max+"%";
      track.setAttribute("aria-hidden","true");
      bars.append(group("div","loss-row",el("span",label),track,el("strong",count(data.seconds)+" s")));
    }
    const changes=book.rows.filter(r=>(!scoreWindow || r.k.startsWith(scoreWindow+"-")) &&
      r.cost && r.scheduled!==r.pick).map(r=>({r,extra:r.cost[r.pick]-r.cost[r.scheduled]}))
      .sort((a,b)=>Math.abs(b.extra)-Math.abs(a.extra));
    if (!changes.length) {
      list.textContent="The two rules agreed on all these choices.";
      return;
    }
    const show=group("details","",el("summary","See every changed pick ("+changes.length+")"));
    show.open=changes.length<=3;
    for (const {r,extra} of changes) {
      const result=extra===0?"tie":count(Math.abs(extra))+" s "+(extra<0?"saved":"lost");
      const item=link(r.k+" · "+title(r.route)+" · "+r.codes[r.scheduled]+" → "+r.codes[r.pick],
        "?pair="+r.k+"&show=1&window="+r.k.split("-")[0]+"#board");
      show.append(group("p","change-item",item,el("strong",result,extra>0?"lost":"")));
    }
    list.append(show);
  }

  function score() {
    kioskScore();
    for (const b of $("windows").children) pressed(b,b.dataset.wave===scoreWindow);
    const stats=scoreWindow?book.windows[scoreWindow]:book.stats, policies=stats.policies;
    const timing=$("timing");
    if (scoreWindow) {
      const entry=book.seals[scoreWindow], first=moment(entry.start);
      const stamp=moment(entry.proof.createdAt);
      const begin=Math.min(...Object.values(entry.feeds).map(f=>moment(f.received)));
      const end=Math.max(...Object.values(entry.feeds).map(f=>moment(f.received)));
      const short=book.kiosk?.batches[scoreWindow];
      const separate=short ? " Separate kiosk posted at "+when(moment(short.proof.createdAt))+
        ", "+short.seconds_to_publish+"s after the last board." : "";
      timing.replaceChildren(scoreWindow+" · "+when(first)+"–"+when(first+1800)+
        ". Boards received "+when(begin)+"–"+when(end)+". Full batch ",
        link("published at "+when(stamp)+" ↗",entry.proof.url),". "+policies.clock.observed+
        " of "+stats.n+" pairs had verified outcomes and timely forecasts."+separate);
    } else {
      timing.textContent="All windows · "+policies.clock.observed+" of "+stats.n+
        " pairs had verified outcomes and timely full forecasts. A train can appear in several pairs.";
    }
    const normal=policies.first, clock=policies.clock, n=clock.all;
    showCost(stats);
    $("totals").textContent = count(stats.trains)+" trains appear in "+count(n)+" paired choices. "+
      "Each pair gets one vote. The same options were shown to all eleven models. "+
      "A recommendation wins if the recorded arrival is earliest, down to the second.";
    $("policies").replaceChildren(
      card("First scheduled departure",fraction(normal.correct,n),percent(normal.correct,n)+" earned credit"),
      card("Earliest scheduled arrival",fraction(policies.schedule.correct,n),percent(policies.schedule.correct,n)+" earned credit"),
      card("Arrival check with estimates",fraction(clock.correct,n),percent(clock.correct,n)+" earned credit")
    );
    $("caveat").textContent = "The last policy uses the timetable when a live estimate is missing. "+
      "It changes "+stats.totals.first_changed+" first-row picks. "+(stats.totals.first_helped||0)+
      " arrive sooner and "+(stats.totals.first_hurt||0)+" arrive later. "+(n-clock.observed)+
      " pairs are unverified or late and earn no credit, including "+(stats.totals.late_seal||0)+
      " late publications. An exact arrival tie counts for either train.";
    const root=el("table");
    const headers=["Model","Normal","All four","Same row","Same letter"];
    const head=group("tr","",...headers.map(text=>{
      const cell=el("th",text);cell.scope="col";return cell;
    }));
    const body=el("tbody");
    for (const name of book.models) {
      const item=stats.models[name];
      const btn=button(book.titles[name],()=>jump(open.key,name,{scroll:true,keep:true}));
      btn.title="Inspect this board with "+book.titles[name];
      const heading=group("th","",btn);
      heading.scope="row";
      const tr=group("tr",name===open.record.model?"selected":"",heading);
      [item.normal.correct,item.robust,item.pattern.row||0,item.pattern.letter||0].forEach((v,i)=>{
        const cell=el("td",count(v));
        cell.dataset.label=headers[i+1];tr.append(cell);
      });
      body.append(tr);
    }
    root.append(el("caption","Each count is out of "+n+". Select a model to inspect it."),
      group("thead","",head),body);
    $("scores").replaceChildren(root);
    const chosen = stats.models[open.record.model], effects=chosen.effects;
    $("overrides").textContent = "For "+book.titles[open.record.model]+", the clock check changed "+chosen.switches+
      " normal replies. It helped "+(effects.helped||0)+" times and hurt "+(effects.hurt||0)+
      " times. The check alone always makes the final decision. Removing all four model calls leaves that decision intact.";
    $("sample-time").textContent=book.titles[open.record.model]+" · "+count(chosen.tokens)+
      " tokens across "+count(n*4)+" local chats. Median agent run "+chosen.median_ms.toFixed(1)+
      " ms for four calls and two tools. No API inference fee. Device slowdowns and pauses affect timings.";
    const info = (rule,key) => el("p",rule+" · "+fraction(key.correct,key.all)+" exactly right, "+
      fraction(key.within60,key.all)+" within one minute.");
    $("margins").replaceChildren(info("Up to two minutes apart on the board",stats.close),
      info("More than two minutes apart",stats.far),
      el("p","All gaps are measured on posted arrivals before seeing the outcome. Repeated trains and overlapping routes make these observations dependent."));
  }

  function evening() {
    const study=book.evening;
    if (!study) return;
    const {stats,rows,seals}=study, n=stats.pairs, scores=stats.strategies;
    const panel=$("evening-lab"), choices=$("evening-select"), layout=$("evening-layout");
    const result=$("evening-compare"), status=$("evening-status"), history=new Map();
    $("opposite").hidden=false;
    $("evening-scores").replaceChildren(
      card("Choose a letter",fraction(scores.original.all_four,n),"Earliest in all four layouts"),
      card("Name a time",fraction(scores.earlier.all_four,n),"Earliest in all four layouts"),
      card("Follow both instructions",fraction(stats.totals.both_directions,n),"Earliest and latest · all eight picks"));
    $("evening-rules").textContent="On the normal layout alone, the letter got "+
      fraction(scores.original.normal,n)+" and the time got "+fraction(scores.earlier.normal,n)+
      ". The four-layout test exposes the difference. No verifier changed these answers. "+
      "The opposite request changed the train in "+fraction(stats.totals.reversed_calls,n*4)+" displays.";
    $("evening-baseline").textContent="Comparing the two prompts’ scores for each layout got "+
      fraction(scores.contrast.all_four,n)+" pairs right in all four, using two calls per layout. "+
      "Simply taking the earlier posted arrival got "+fraction(scores.clock.all_four,n)+
      ". A station clock can still miss a delay.";
    $("evening-totals").textContent="From the last board to public forecasts · "+
      Object.entries(seals).map(([s,entry])=>s+" "+seconds(entry.seconds_to_publish)).join(" · ")+
      ". "+(n-(stats.totals.observed||0))+" late or unresolved pairs count against every method.";
    let word="earlier",version=0;
    for (const row of rows) choices.add(new Option(row.k+" · "+short(row.trace),row.k));
    for (const [i,title] of api.titles.entries()) layout.add(new Option(title,String(i)));
    const samples=[["same","Same reply"],["both","Both directions right"],["gained","Contrast helped"],["lost","Contrast hurt"]];
    for (const [filter,label] of samples) {
      const row=rows.find(r=>r[filter]);
      if(row) $("evening-stories").append(button(label,()=>{
        choices.value=row.k;
        word="earlier";
        layout.value="0";
        show(filter);
      }));
    }
    function read(k) {
      const s=k.split("-")[0];
      if(!history.has(s)) history.set(s,api.load(s,seals[s],network,window.crypto).catch(error=>{
        history.delete(s);throw error;
      }));
      return history.get(s).then(data=>api.opposite(data,k));
    }
    async function show(example) {
      const id=++version;
      if(!panel.open)return;
      const key=choices.value, s=key.split("-")[0], entry=seals[s];
      let v=Number(layout.value);
      for(const b of $("evening-direction").children)pressed(b,b.dataset.word===word);
      result.replaceChildren();
      $("evening-links").replaceChildren();
      status.textContent="Reading the published replies…";
      try {
        const {rides,table,facts,loss,run,presentations}=await read(key);
        if(id!==version)return;
        // A gain or loss can occur on just one layout. Show the call that changed the score.
        if (["same","gained","lost"].includes(example)) {
          const correct=index=>index!==null && loss?.[index]===0;
          const changed=presentations.findIndex(p=>{
            if (example==="same") return p.earlier.id!==null && p.earlier.id===p.later.id;
            return example==="gained" ? !correct(p.earlier.id) && correct(p.contrast) :
              correct(p.earlier.id) && !correct(p.contrast);
          });
          if (changed>=0) {v=changed;layout.value=String(v);}
        }
        const focus=presentations[v], pick=focus[word].id;
        const line=api.answerPrompt(table,v,"time").replaceAll("earlier",word);
        const name=k=>k===null?"No match":code(rides[k]);
        const target=loss&&word==="later"?loss.map(x=>Math.max(...loss)-x):loss;
        const verdict=!target?"No credit. This record was late or incomplete.":
          pick===null?"No credit. The reply was ambiguous or unfinished.":
          target[pick]?"Missed the requested time by "+seconds(target[pick])+".":"Correct for this request.";
        const instructions=el("pre",line+"\n\n");
        instructions.append(el("strong","→ "+focus[word].reply.text+" · "+name(pick)));
        const prompt=group("div","",el("h3",rail.names[rides[0].origin]+" → "+rail.names[rides[0].stop]),
          instructions,el("p",verdict));
        const compared=group("div","",el("h3","Recorded arrivals"),
          ...rides.map((r,i)=>el("p",code(r)+" · "+(facts[i].reached?when(facts[i].reached):"unavailable"))),
          el("p","Earlier → "+name(focus.earlier.id)+". Later → "+name(focus.later.id)+"."),
          el("p","Original A/B → "+name(focus.original.id)+".","note"));
        const diagnostic=el("details");
        diagnostic.open=focus.earlier.id!==focus.contrast;
        diagnostic.append(el("summary","What if we subtract the two preferences?"));
        const diff=x=>x===null?"no score":x.toFixed(4);
        diagnostic.append(el("p","The branch score favors the top row when positive. Earlier · "+
          diff(focus.earlier.reply.margin)+". Later · "+diff(focus.later.reply.margin)+
          ". Difference · "+diff(focus.net)+". "+(focus.contrast===null?"No train qualifies.":
            "This would pick "+name(focus.contrast)+" as earlier.")),
          el("p","This two-call diagnostic passed all four layouts on "+fraction(scores.contrast.all_four,n)+
            " pairs. It gained "+stats.totals.contrast_gained+" passes and lost "+stats.totals.contrast_lost+
            " against asking for the earlier time alone. It cannot change the answer above."));
        const stage=word+"."+api.stages[v], span=run.spans[stage], [a,b]=focus[word].reply.usage;
        result.replaceChildren(group("div","duo",prompt,compared),diagnostic,
          el("p",stage+" · "+a+" in + "+b+" out · "+span[1]+" ms · span "+span[0],"code"),
          el("p","Trace "+run.trace+" · root "+run.root+" · 12 chats and two tools","code"));
        const goto=new URL(location.href);
        goto.search=new URLSearchParams({evening:key,side:word,layout:String(v)});
        goto.hash="opposite";
        const verify=button("Verify this forecast on GitHub",async()=>{
          verify.disabled=true;
          status.textContent="Reading the run and committed files…";
          try {
            const check=await checkGitHub(s,entry);
            if (id===version) status.textContent="Verified "+s+" · "+when(moment(check.at))+" · both hashes match.";
          } catch (error) {
            if (id===version) status.textContent=failure(error);
          } finally {verify.disabled=false;}
        });
        verify.id="evening-verify";
        $("evening-links").replaceChildren(verify,link("Share this layout",goto.search+goto.hash),
          link("GitHub receipt ↗",entry.proof.url),...rides.map(r=>link(code(r)+" ↗",rail.serviceURL(r))));
        status.textContent="Forecast committed by "+when(moment(entry.proof.createdAt))+" Helsinki time.";
      } catch {
        if (id===version) status.textContent="Could not replay this receipt. Select a different board or reload to retry.";
      }
    }
    if(rows.some(r=>r.k===params.get("evening"))) {
      choices.value=params.get("evening");
      if(params.get("side")==="later")word="later";
      if(/^[0-3]$/.test(params.get("layout")))layout.value=params.get("layout");
    }
    for(const b of $("evening-direction").children) b.addEventListener("click",()=>{word=b.dataset.word;show();});
    for(const item of [choices,layout]) item.addEventListener("change",show);
    panel.addEventListener("toggle",show);
    if(location.hash==="#opposite" || params.has("evening"))panel.open=true;
  }

  async function speech() {
    const records = await data("speech");
    const choice = rule=>{
      for (const b of $("rules").children) pressed(b,b.dataset.rule === rule);
      const item=records.arms[rule];
      const note = {
        direct:"Let every recognized “now” pass. That includes 97 cases with a “no” in the reference.",
        context:"Act only if the preceding clip in the same call was recognized as an affirmation. The rule stops 90 of the 97 conflicts. It also delays 780 matching commands.",
        confirm_now:"Ask for an explicit choice every time. All 1,217 matching commands now need an extra step."
      };
      $("voice-panel").replaceChildren(group("div","meters",
        card("“No” treated as “now”",count(item.no_as_now||0),"Out of 97 conflicts"),
        card("Correct lookups",count(item.now_match||0),"Out of 1,217 reference matches"),
        card("Confirmations",count(item.prompt||0),"Out of 1,331 turns")),
        el("p",note[rule]));
    };
    for (const b of $("rules").children) b.addEventListener("click",()=>choice(b.dataset.rule));
    choice("direct");
  }
  function openFilm(){
    if (location.hash==="#film") $("film").open=true;
  }
  openFilm();
  window.addEventListener("hashchange",openFilm);
  document.querySelector('a[href="#film"]').addEventListener("click",()=>{$("film").open=true;});
  async function start() {
    book=await data("overview");
    prepare();
    let initial=book.featured.example;
    if (location.hash==="#repair" && book.study)
      initial=book.featured.answer||book.rows.find(r=>book.study.seals[r.k.split("-")[0]])?.k||initial;
    if (location.hash==="#kiosk-result" && book.kiosk)
      initial=book.rows.find(r=>book.kiosk.batches[r.k.split("-")[0]])?.k||initial;
    let key=params.get("pair")||initial;
    let model=book.models[Number(params.get("model"))]||book.models[0];
    let arm=params.get("arm");
    const candidateView=Number(params.get("view"));
    if (params.has("trace")) {
      try {
        const [hit,i,format]=api.search(await getIndex(),params.get("trace"));
        key=hit;model=book.models[i];arm=format;
      } catch {
        $("found").textContent="That trace could not be found.";
        key=book.featured.example;
      }
    }
    if (!book.rows.some(item=>item.k===key)) key=book.featured.example;
    await jump(key,model,{initial:true,arm,view:[0,1,2,3].includes(candidateView)?candidateView:0,
      reveal:params.get("show")==="1"});
    if (["#audit","#twins","#cost","#film","#kiosk-result","#trace","#board","#score","#search","#voice","#live","#seal","#repair","#morning","#morning-misses","#opposite","#context"].includes(location.hash))
      $(location.hash.slice(1)).scrollIntoView({block:"start"});
  }
  speech().catch(()=>{$("voice-panel").textContent="The local speech summary could not be loaded. See Every denominator below.";});
  start().catch(()=>{$("load-message").textContent="Could not load the archive. Please reload or read the results on GitHub.";});
})();
