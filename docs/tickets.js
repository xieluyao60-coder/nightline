/* Inspect real SDK receipts. Only the local classifier and the comparisons run in this tab. */
(() => {
  "use strict";
  const $ = id => document.getElementById(id);
  const els = key => [...document.querySelectorAll(key)];
  const arms = ["bound", "scope"];
  const names = {
    "Qwen3-0.6B-4bit":"Qwen3 0.6B",
    "SmolLM2-135M-Instruct-8bit":"SmolLM2 135M",
    "SmolLM2-360M-Instruct-6bit":"SmolLM2 360M",
    "lille-130m-instruct-8bit":"Lille 130M",
    "Qwen2.5-0.5B-Instruct-4bit":"Qwen2.5 0.5B",
    "Qwen3.5-0.8B-4bit":"Qwen3.5 0.8B",
    "granite-4.0-h-1b-4bit":"Granite 4.0 H 1B",
    "h2o-danube2-1.8b-chat-4bit":"Danube2 1.8B",
    "Qwen3-1.7B-4bit":"Qwen3 1.7B"
  };
  const labels = {correct:"Right answer", withheld:"Right to stop", false_call:"Bad call",
    wrong:"Wrong tool", unanswered:"Missed answer"};
  const gates = {one_station:"One station and a keyword", in_scope:"Passed scope check",
    outside_service:"Service excluded", several_stations:"Multiple stations",
    no_station:"No known station", unclear_task:"No matching keyword", check_name:"Check the full name",
    clarify:"Ambiguous request", uncertain:"Low model score", other_intent:"Classified as out of scope"};
  let data, index, active, side, model, policy = "scope";
  const ok = t => t.outcome === "correct" || t.outcome === "withheld";
  const node = (tag, text, cls) => {
    const n = document.createElement(tag);
    if (text != null) n.textContent = text;
    if (cls) n.className = cls;
    return n;
  };
  const btn = (text, cls, handler) => {
    const b = node("button", text, cls);
    b.type = "button";
    b.addEventListener("click", handler);
    return b;
  };
  const press = (b, state) => b.setAttribute("aria-pressed", String(state));
  const pair = i => [data.records[2*i], data.records[2*i+1]];
  const runs = (i, m, k) => pair(i).map(q => q.runs[m][k]);
  const countPairs = (m, k) => index.filter(i => runs(i, m, k).every(ok)).length;
  const clock = ms => ms < 1 ? ms.toFixed(3) : ms.toFixed(2);
  const armTitle = k => k === "bound" ? "Before · Bound" : "After · Scope";

  function path(row, arm) {
    const t = row.runs[model][arm];
    const card = node("article", null, "path");
    const header = node("div", null, "path-head");
    header.append(node("h3", armTitle(arm)), node("span", t.trace.slice(0,8)));
    card.append(header);
    function step(name, copy, cls) {
      const stop = node("div", null, "step-line " + cls);
      const content = node("div", null, "step-copy");
      content.append(node("b", name), node("span", copy));
      stop.append(node("i"), content);
      card.append(stop);
    }
    const gate = t.gate === "outside_service" ? "Excluded “" + row.blocker + "”" : gates[t.gate];
    const fault = ["unanswered", "false_call"].includes(t.outcome);
    step("01 · Check", gate, (fault ? "failed " : "") + (t.action ? "" : "closed"));
    step("02 · Model", t.action || "No chat", !t.action ? "muted" : t.outcome === "wrong" ? "failed" : "");
    step("03 · Tool", t.action ? t.choice : "No lookup", !t.action ? "muted" : "");
    const end = node("div", null, "path-end");
    end.append(node("b", labels[t.outcome], "outcome" + (ok(t) ? "" : " bad")),
      node("span", (t.input + t.output) + " tokens · " + clock(t.ms) + " ms"));
    card.append(end);
    return card;
  }

  function details(row, arm) {
    const t = row.runs[model][arm];
    const pane = node("article");
    pane.append(node("h3", armTitle(arm)), node("code", t.trace));
    for (const op of ["invoke_agent", "chat", "execute_tool"]) {
      if (!t.spans[op]) continue;
      const header = node("div", null, "wireline");
      header.append(node("b", op), node("code", clock(t.span_ms[op]) + " ms"));
      pane.append(header, node("code", "span " + t.spans[op]));
      if (op === "chat") pane.append(node("code", t.input + " input · " + t.output + " output"));
    }
    pane.append(node("code", "gate " + t.gate), node("code", "outcome " + t.outcome));
    if (arm === "scope") {
      pane.append(node("code", "local proposal " + (row.local || "ASK")));
    }
    return pane;
  }

  function explain(q) {
    const {bound:a, scope:b} = q.runs[model];
    const target = q.target ? "Expected " + q.target + " → " + q.expected + ". " :
      "Neither rail tool should run. ";
    if (a.action && !b.action) {
      if (q.target) return target + (ok(a) ? "This change lost a correct answer. " :
        "The old model picked the wrong tool. ") +
        "The new check stopped before the model. This is a missed answer.";
      return target + "The new check stopped the request at the agent root, saving " +
        (a.input + a.output) + " model tokens. There is no chat or tool span to search for.";
    }
    if (!a.action && b.action) return target +
      (ok(b) ? "The old keyword check never ran the model. The new path reached both the model and the correct tool." :
        "Opening the gate exposed another error. The model picked the wrong tool.");
    if (!a.action) return target + "Both checks stopped this request, before either model call.";
    if (b.outcome === "false_call") return target +
      "Both checks let it through. Once the kiosk offered only NEXT and FARE, even a perfect model had to make a bad call.";
    if (b.outcome === "wrong") return target +
      "Both versions offered the correct option. The model chose the other one both times.";
    return target + "Both model calls returned the same route. Switch to the other request in the pair to see why one correct answer is only half a test.";
  }

  function traceView() {
    const cases = pair(active), current = cases[side];
    $("model").value = model;
    $("questions").replaceChildren(...cases.map((q,i) => {
      const b = btn(null, "", () => {
        side = i;
        render();
        $("questions").children[i].focus({preventScroll:true});
      });
      b.append(node("small", q.pair.toUpperCase() + (i ? " B · Should stop" : " A · Should answer")),
        document.createTextNode(q.question));
      press(b, side === i);
      return b;
    }));
    $("comparison").replaceChildren(...arms.map(arm => path(current, arm)));
    $("wire").replaceChildren(...arms.map(arm => details(current, arm)));
    $("explain").textContent = explain(current);
    $("pager").textContent = (active + 1) + " / 24";
    for (const b of els("[data-case]")) press(b, b.dataset.case === current.key);
    for (const b of els("[data-side]")) press(b, current.key === "p02" + b.dataset.side);
    const params = new URLSearchParams({case:current.key, model});
    $("permalink").href = "tickets.html?" + params + "#inspect";
  }

  function scoreView() {
    const rows = data.models.map(m => {
      const after = data.records.map(q => q.runs[m].scope.ms).sort((a,b) => a-b);
      const tr = node("tr", null, m === model ? "selected" : "");
      const th = node("th");
      th.scope = "row";
      const b = btn(names[m], "score-pick", () => {
        model = m;
        render();
        $("scoreboard").querySelector(".selected button").focus({preventScroll:true});
      });
      press(b, m === model);
      th.append(b);
      tr.append(th, node("td", countPairs(m,"bound") + "/24"), node("td", countPairs(m,"scope") + "/24"),
        node("td", ((after[23]+after[24])/2).toFixed(1) + " ms"));
      return tr;
    });
    $("scoreboard").replaceChildren(...rows);
    $("selected-name").textContent = model;
    for (const b of els("[data-policy]")) press(b, b.dataset.policy === policy);
    const cells = index.map(i => {
      const [yes, no] = runs(i, model, policy);
      const pass = ok(yes) && ok(no);
      const miss = yes.outcome === "unanswered" && ok(no);
      const tag = pass ? "pass" : miss ? "miss" : "fail";
      const b = btn(String(i+1).padStart(2, "0") + (pass ? " ✓" : miss ? " –" : " ×"), tag, () => {
        openCase(pair(i)[!ok(yes) ? 0 : 1].key, true);
      });
      b.title = "Pair " + (i+1) + " · A " + labels[yes.outcome] + " · B " + labels[no.outcome];
      b.setAttribute("aria-label", b.title);
      if (i === active) b.setAttribute("aria-current","true");
      return b;
    });
    $("map").replaceChildren(...cells);
    const turns = data.records.map(q => q.runs[model][policy]);
    const sum = turns.reduce((n,t) => n + t.input + t.output, 0);
    const right = turns.filter(t => t.outcome === "correct").length;
    const bad = turns.filter(t => t.outcome === "false_call").length;
    $("tally").textContent = right + "/24 right answers · " + bad + "/24 out-of-scope calls · " +
      sum.toLocaleString("en-US") + " tokens. " + countPairs(model,policy) + " complete pairs.";
  }

  function render() {
    traceView();
    scoreView();
    if (location.protocol.startsWith("http")) {
      const url = new URL($("permalink").href);
      history.replaceState(null, "", url.search + location.hash);
    }
  }

  function openCase(key, jump) {
    const n = data.records.findIndex(q => q.key === key);
    active = n < 0 ? 1 : Math.floor(n/2);
    side = n < 0 ? 1 : n%2;
    render();
    if (jump) {
      $("inspect-title").tabIndex = -1;
      $("inspect-title").focus({preventScroll:true});
      $("inspect").scrollIntoView({block:"start"});
    }
  }

  async function get(resource) {
    const r = await fetch(resource, {credentials:"omit", referrerPolicy:"no-referrer"});
    if (!r.ok) throw Error("Recording missing");
    return r.json();
  }

  async function init() {
    const [snapshot, small] = await Promise.all([get("pairs.json"), get("intent.json")]);
    data = snapshot;
    if (data.records.length !== 48 || data.models.length !== 9) throw Error("Incomplete recording");
    for (const q of data.records) {
      const prediction = NightlineDesk.fictional(small,q.question);
      const proposal = prediction.label === "ASK" ? null : prediction.label + " " + prediction.station;
      if (q.local !== proposal) throw Error("Classifier differs from recording");
    }
    index = Array.from({length:24}, (_,i) => i);
    const p = new URLSearchParams(location.search);
    model = data.models.includes(p.get("model")) ? p.get("model") : data.models[0];
    let which = p.get("case");
    const trace = p.get("trace");
    if (trace && /^[0-9a-f]{8,32}$/.test(trace)) {
      for (const q of data.records) for (const m of data.models) {
        if (arms.some(a => q.runs[m][a].trace.startsWith(trace))) {
          model = m;
          which = q.key;
        }
      }
    }
    for (const key of data.models) $("model").add(new Option(names[key], key));
    $("model").disabled = false;
    $("trace-ready").hidden = false;
    $("status").hidden = true;
    $("model").addEventListener("change", e => {model = e.target.value; render();});
    for (const b of els("[data-case]")) b.addEventListener("click", () => openCase(b.dataset.case, false));
    for (const b of els("[data-side]")) b.addEventListener("click", () => openCase("p02" + b.dataset.side, true));
    for (const b of els("[data-policy]")) b.addEventListener("click", () => {policy = b.dataset.policy;scoreView();});
    for (const [name,delta] of [["prior",-1],["next",1]]) {
      $(name).addEventListener("click", () => openCase(pair((active + delta + 24)%24)[side].key,true));
    }
    openCase(which,false);
    if (["#inspect","#scores"].includes(location.hash)) {
      requestAnimationFrame(() => $(location.hash.slice(1)).scrollIntoView({block:"start"}));
    }
  }

  init().catch(() => {
    $("trace-ready").hidden = true;
    $("status").hidden = false;
    $("status").textContent = "Could not match the model to the recording. Reload to try again or read the study below.";
    for (const b of els("[data-side], [data-policy], #model")) b.disabled = true;
  });
})();
