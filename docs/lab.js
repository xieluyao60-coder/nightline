"use strict";

// Every replayed value comes from a fixed synthetic receipt. Only the kiosk calls the local tools.
(() => {
  const el = id => document.getElementById(id);
  const all = selector => [...document.querySelectorAll(selector)];
  const tag = (name, text, cls) => {
    const node = document.createElement(name);
    if (text !== null) node.textContent = text;
    if (cls) node.className = cls;
    return node;
  };
  const labels = {free: "Free", menu: "Menu", bound: "Bound", rules: "Rules"};
  const variants = {free: "Accept an exact reply", menu: "Force a legal lookup", bound: "Check the station first"};
  const grades = {correct: "Correct", wrong: "Wrong answer", unanswered: "Missed answer",
                  withheld: "Right to ask", false_call: "Wrong call"};
  const reasons = {open_text: "Free text", six_calls: "Six choices", one_station: "Two choices",
                   several_stations: "Several stops", no_station: "No known stop", unclear_task: "No cue"};
  const splits = {pilot: "Pilot", fresh: "Fresh", unknown: "Unknown stop", either: "Two stops",
                  absent: "No stop", limit: "Off topic"};
  const {policies, controls, result, summarize, balance} = routeStudy;
  const fmt = n => n.toLocaleString("en-US");
  const calculate = (action, q) => result(action, q.when, nightline, railClock);
  const link = key => "?case=" + encodeURIComponent(key) + "#inspect";
  const pressed = (node, yes) => node.setAttribute("aria-pressed", String(yes));
  const box = el("pick");
  let records, byKey, current;

  function pilotMap() {
    const pilot = records.filter(q => q.split === "pilot");
    const hit = pilot.filter(q => q.turns.free.outcome === "correct").length;
    const tools = pilot.filter(q => q.turns.free.spans.execute_tool);
    const firstMiss = pilot.find(q => !q.turns.free.action);
    function describeSeat(q) {
      el("seat-note").textContent = q.question;
      el("seat-link").textContent = q.turns.free.trace.slice(0, 8) + " ↓";
      el("seat-link").href = link(q.key);
    }
    function draw(everything) {
      const n = everything ? pilot.length : tools.length;
      pressed(el("tools-only"), !everything);
      pressed(el("all-turns"), everything);
      el("rate").textContent = (hit / n * 100).toFixed(hit === n ? 0 : 1) + "%";
      el("fraction").textContent = hit + " / " + n;
      el("count-label").textContent = everything ? "Questions answered correctly" : "Correct lookups";
      el("unseen").textContent = everything ? (pilot.length - tools.length) + " unanswered" : "Outside this view";
      el("lens-detail").textContent = everything ?
        "The other 14 traces ended before a tool ran. Ten were fare questions at Pier." :
        "Switch to All requests to count the turns that stopped early.";
      el("seats").replaceChildren(...pilot.map((q, i) => {
        const missing = !q.turns.free.spans.execute_tool;
        if (missing && !everything) {
          const blank = tag("span", null, "seat hidden-seat");
          blank.setAttribute("aria-hidden", "true");
          return blank;
        }
        const seat = tag("a", missing ? "?" : "", "seat" + (missing ? " missing" : ""));
        seat.href = link(q.key);
        seat.title = (i+1) + " · " + q.question + " — " + grades[q.turns.free.outcome];
        seat.setAttribute("aria-label", seat.title);
        seat.addEventListener("focus", () => describeSeat(q));
        seat.addEventListener("mouseenter", () => describeSeat(q));
        return seat;
      }));
      el("seat-note").textContent = everything ? "Try a question mark." : "One seat per question.";
      el("seat-link").textContent = "Open a missed fare ↓";
      el("seat-link").href = link(firstMiss.key);
    }
    el("tools-only").onclick = () => draw(false);
    el("all-turns").onclick = () => draw(true);
    draw(false);
  }

  function ticket(q, policy) {
    const r = q.turns[policy];
    const good = r.outcome === "correct" || r.outcome === "withheld";
    const card = tag("article", null, "ticket " + (good ? "pass" : "fail"));
    card.append(tag("h3", labels[policy]), tag("p", variants[policy], "subtitle"));
    const stage = tag("dl", null);
    const pair = (k, v) => stage.append(tag("dt",k), tag("dd",v));
    pair("Check", reasons[r.gate]);
    pair("Model", r.reply === null ? "Skipped" : r.reply || "(empty)");
    pair("Lookup", r.action || "None");
    const verdict = tag("div", null, "ticket-verdict");
    verdict.append(tag("strong", (good ? "✓ " : "× ") + grades[r.outcome]),
                   tag("p", r.action ? calculate(r.action, q).text : "Ask for clarification"));
    const details = tag("details", null);
    const summary = tag("summary", "Trace " + r.trace.slice(0,8));
    const lines = ["Trace  " + r.trace, "", "invoke_agent  " + r.spans.invoke_agent,
      ...["chat", "execute_tool"].map(k => k + "  " + (r.spans[k] || "—")), "",
      "Input  " + r.input + " tokens", "Output  " + r.output + " tokens", "Grade  " + r.outcome,
      "", "python3 verify.py --trace " + r.trace.slice(0,8)];
    if (r.spans.chat) lines.push("", "System", nightline.prompts.route, "", "Examples",
                                 ...nightline.prompts.examples, "", "Question", q.question);
    details.append(summary, tag("pre", lines.join("\n")));
    card.dataset.policy = policy;
    card.append(stage, verdict, tag("p", (r.input + r.output) + " tokens  ·  " +
      r.ms.toFixed(2) + " ms", "timing"), details);
    return card;
  }

  function diagnosis(q) {
    const {free, menu, bound} = q.turns;
    if (q.key === "pilot-F01-pier") return "“PIER” names a station but leaves out the verb. The validator declined to guess. The missing tool call disappears if we only count lookups. Try the same fare at Mill.";
    if (q.key === "unknown-N01") return "Quay is outside our network. The forced menu had no way to decline. It chose a real train from a different station. Bound stopped before inference and still left a trace.";
    if (q.split === "limit") return bound.action ?
      "A familiar station and a price or time word got past the check. A valid answer to a different question is still a failure. Try cancelling below." :
      "This question is outside both services. A forced menu must still dispatch a tool.";
    if (q.split === "either") return "The rider offered two stations. A lookup would commit to a choice the passenger has not made.";
    if (controls.has(q.split)) return "The request names no supported station. Every lookup would substitute a stop. Only an explicit choice can resolve it.";
    if (!bound.action) return "The passenger did ask for a supported service. The word list missed this phrasing, so Bound never gave the model a chance.";
    if (menu.outcome === "wrong") return "A station check cannot fix the wrong verb. Compare the question with the requested service, then choose the intended lookup below.";
    if (!free.action) return "The first reply failed the exact-match check. A constrained decoder can keep a valid station and verb together.";
    if (free.outcome === "wrong") return "Free made a valid lookup for the wrong task. The reference checks both the route and the resulting answer.";
    return "All three policies returned the expected route and answer on this turn. Look at the input and output token counts in each receipt.";
  }

  function reviewHint() {
    const proposal = current.turns.bound.action;
    el("manual").textContent = proposal ? "Bound suggested " + proposal + ". No lookup yet." :
                                          "Bound made no suggestion. Nothing has run.";
  }

  function show(key, update = true) {
    const q = byKey.get(key);
    if (!q) return;
    current = q;
    box.value = q.key;
    el("find-status").textContent = "";
    all("[data-key]").forEach(b => pressed(b, b.dataset.key === q.key));
    el("case-id").textContent = splits[q.split] + " · " + q.key + " · " + q.when;
    el("permanent").href = link(q.key);
    el("passenger").textContent = "“" + q.question + "”";
    el("answer-key").textContent = "Expected  ·  " + (q.target ? q.target + " → " + q.expected : "ask first, no tool call");
    el("tickets").replaceChildren(...policies.map(p => ticket(q, p)));
    const caption = el("diagnosis");
    caption.textContent = diagnosis(q);
    if (/^(pilot|fresh)-/.test(q.key)) {
      const same = records.filter(r => r.split === q.split && r.phrase === q.phrase);
      const options = tag("span", null, "same");
      options.append(tag("strong", "Same words, different stop"));
      for (const item of same) {
        const stop = item.target.split(" ")[1];
        const b = tag("button", stop.slice(0,1) + stop.slice(1).toLowerCase());
        b.onclick = () => show(item.key);
        pressed(b, item.key === q.key);
        options.append(b);
      }
      caption.append(options);
    }
    el("station").value = q.turns.bound.action?.split(" ")[1] || "";
    reviewHint();
    if (update) history.replaceState(null, "", link(q.key));
  }

  function inspector() {
    const groups = {};
    for (const [id, title] of Object.entries(splits)) {
      const group = document.createElement("optgroup");
      group.label = title;
      groups[id] = group;
      box.append(group);
    }
    records.forEach((q,i) => groups[q.split].append(new Option((i+1) + " · " + q.question, q.key)));
    box.onchange = () => show(box.value);
    all("[data-key]").forEach(b => b.onclick = () => show(b.dataset.key));
    el("find").onsubmit = event => {
      event.preventDefault();
      const term = el("trace-input").value.trim().toLowerCase();
      const matches = [];
      for (const q of records) {
        if (q.key.toLowerCase() === term) matches.push([q, null]);
        for (const p of policies) {
          if (q.turns[p].trace.startsWith(term)) matches.push([q,p]);
        }
      }
      if (matches.length !== 1) {
        el("find-status").textContent = matches.length ? "Enter a longer trace ID." :
          "No match in this routing batch. Try b37a951f or unknown-N01.";
        return;
      }
      const [q,p] = matches[0];
      show(q.key);
      if (p) el("tickets").querySelector('[data-policy="'+p+'"] details').open = true;
      el("find-status").textContent = p ? labels[p] + " receipt opened below." : "Case found.";
    };
    el("station").onchange = () => { el("manual").textContent = "Choose the service you want."; };
    all("[data-verb]").forEach(b => b.onclick = () => {
      const station = el("station").value;
      if (!station) {
        el("manual").textContent = "Choose a station first or cancel the request.";
        el("station").focus();
        return;
      }
      const route = b.dataset.verb + " " + station;
      el("manual").textContent = route + " → " + calculate(route, current).text;
    });
    el("cancel").onclick = () => {
      el("station").value = "";
      el("manual").textContent = "Cancelled. No new lookup was made.";
    };
    const selected = new URLSearchParams(location.search).get("case");
    show(byKey.has(selected) ? selected : "unknown-N01", false);
    if (selected && !byKey.has(selected)) el("find-status").textContent = "Unknown case. Showing the Quay example.";
    // A same-document link can change the hash without reloading the case.
    window.addEventListener("popstate", () => {
      const key = new URLSearchParams(location.search).get("case");
      if (byKey.has(key) && key !== current.key) show(key, false);
    });
  }

  function compare() {
    const groups = {Pilot: "pilot", Fresh: "fresh", Stops: "controls", Limits: "limit"};
    for (const policy of [...policies, "rules"]) {
      const row = tag("tr", null);
      const name = tag("th", labels[policy]);
      name.scope = "row";
      row.append(name);
      for (const [title, split] of Object.entries(groups)) {
        const subset = records.filter(q => split === "controls" ? controls.has(q.split) : q.split === split);
        const counts = summarize(subset, policy);
        const value = split === "pilot" || split === "fresh" ? counts.correct : counts.false_call;
        row.append(tag("td", value + " / " + counts.total));
        if (policy !== "rules") {
          const detail = tag("tr", null);
          const label = tag("th", title + " · " + labels[policy]);
          label.scope = "row";
          detail.append(label, tag("td",counts.chats), tag("td",counts.tools),
                        tag("td",fmt(counts.tokens)), tag("td",counts.median.toFixed(2) + " ms"));
          el("metricRows").append(detail);
        }
      }
      el("scoreRows").append(row);
    }
    const slider = el("weight");
    const change = () => {
      const weight = Number(slider.value);
      const units = weight.toFixed(1) + (weight === 1 ? " point" : " points");
      el("weight-label").textContent = units;
      slider.setAttribute("aria-valuetext", units + " per wrong lookup");
      slider.style.setProperty("--filled", (weight/Number(slider.max)*100) + "%");
      const scores = balance(records, weight);
      const max = Math.max(...scores.map(r => r.penalty));
      const min = Math.min(...scores.map(r => r.penalty));
      const best = scores.filter(r => Math.abs(r.penalty - min) < 1e-8);
      el("bars").replaceChildren(...scores.map(row => {
        const item = tag("div", null, "cost-row" + (best.includes(row) ? " best" : ""));
        const meter = tag("div", null, "meter");
        const fill = tag("div", null);
        fill.style.width = (row.penalty/max*100) + "%";
        meter.append(fill);
        item.append(tag("b",labels[row.policy]), meter, tag("strong",row.penalty.toFixed(1)),
          tag("small",row.missed + " missed + " + row.wrongCalls + " wrong × " + weight.toFixed(1)));
        return item;
      }));
      el("winner").textContent = (best.length > 1 ? "Tie · " : "Lowest cost · ") +
        best.map(r => labels[r.policy]).join(" and ") + " at " + min.toFixed(1) + " points";
    };
    slider.oninput = change;
    change();
  }

  function variantsOffline(data) {
    const select = el("example");
    for (const name of Object.keys(data)) select.append(new Option(name, name));
    const draw = () => {
      const name = select.value;
      all("[data-example]").forEach(b => pressed(b,b.dataset.example === name));
      const demo = nightline.prompts.examples;
      const fare = name === "reverse menu" ? "Park" : name;
      const exchange = name === "no examples" ? [] : name === "no fare example" ? demo.slice(2) :
        [demo[0].replace("Park", fare), demo[1].replace("PARK",fare.toUpperCase()), ...demo.slice(2)];
      el("dialogue").replaceChildren(...exchange.map((text,i) => tag("p",text,i%2 ? "sample-answer" : "")));
      if (!exchange.length) el("dialogue").append(tag("p","Only the system prompt and passenger question remain."));
      if (name === "reverse menu") el("dialogue").append(tag("p","Same examples, reversed menu order."));
      const counts = {PIER:0, HILL:0, MILL:0};
      el("dest-grid").replaceChildren(...Object.entries(data[name]).map(([key, route]) => {
        const stop = route.split(" ")[1];
        counts[stop]++;
        const a = tag("a",stop[0],stop);
        a.href = link(key);
        a.title = byKey.get(key).question + " → " + route + " · Open the original case";
        a.setAttribute("aria-label",a.title);
        return a;
      }));
      el("dest-text").textContent = counts.PIER + " Pier  ·  " + counts.HILL + " Hill  ·  " +
        counts.MILL + " Mill";
    };
    select.onchange = draw;
    all("[data-example]").forEach(b => b.onclick = () => { select.value = b.dataset.example; draw(); });
    draw();
  }

  async function load(file) {
    const res = await fetch(file);
    if (!res.ok) throw new Error("Cannot load " + file);
    return res.json();
  }
  async function init() {
    const data = await load("receipts.json");
    records = data.records;
    byKey = new Map(records.map(q => [q.key,q]));
    if (byKey.size !== 216) throw new Error("Incomplete request bank");
    for (const q of records) {
      for (const r of Object.values(q.turns)) {
        if (calculate(r.action, q).code !== r.choice) throw new Error("Timetable and receipts differ");
      }
    }
    pilotMap();
    inspector();
    compare();
    el("load-status").hidden = true;
    try {
      variantsOffline(await load("examples.json"));
    } catch {
      el("dialogue").textContent = "Could not load the offline comparison. Reload to retry.";
    }
    // Account for late layout changes above deep-linked sections.
    const target = document.getElementById(location.hash.slice(1));
    if (target && ["inspect","tradeoffs","examples","review"].includes(target.id)) {
      target.scrollIntoView({behavior:"instant"});
    }
  }
  init().catch(() => {
    el("load-status").textContent = "The recording could not be loaded. Reload the hosted demo or download the receipts below.";
  });
})();
