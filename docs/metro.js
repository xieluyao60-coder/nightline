(() => {
  "use strict";
  const $ = id => document.getElementById(id);
  const desk = globalThis.NightlineDesk;
  const question = $("question-box"), station = $("station"), clock = $("local-clock");
  const date = $("date"), output = $("output"), ticket = $("ticket");
  const presets = [...document.querySelectorAll("[data-example]")];
  const firstStop = "4 Cantons Stade Pierre Mauroy";
  const starters = {
    midnight: [firstStop, "When is the next train?", 0, "00:00"],
    fare: ["Gare Lille Flandres", "What would a train ticket cost me?", 0, "00:00"],
    parking: ["Gare Lille Flandres", "What would a parking ticket cost me?", 0, "00:00"],
    french: ["République Beaux-Arts", "Quand passe le prochain métro ?", 3, "23:58"],
    wrong: ["Rihour", "When is the next train from Rihour or Wazemmes?", 1, "12:00"]
  };
  const reasonText = {
    empty: "Write a question, or choose an example above.",
    unknown: "I need one boarding station. Choose it above and ask for a departure or fare without a destination.",
    product: "I can look up the next regular metro and the price of one standard ticket. Please check the service you need.",
    outside_service: "This request falls outside the two services on this kiosk.",
    other_intent: "I could not identify a request for a departure or a standard single ticket.",
    several_stations: "You named multiple stops. Choose one station to see its departure board.",
    clarify: "Choose one service at a time.",
    no_station: "Choose a station before running a lookup.",
    set_clock: "Use the date and time controls to set the moment you are asking from.",
    uncertain: "The intent model was unsure. Choose a service below or rephrase your question."
  };
  const pad = n => String(n).padStart(2, "0");
  const hm = seconds => pad(Math.floor(seconds / 3600)) + ":" + pad(Math.floor(seconds / 60) % 60)
    + (seconds % 60 ? ":" + pad(seconds % 60) : "");
  const dateTag = day => (15 + day) + " Dec";
  const time = hit => hm(hit.at % 86400);
  const longTime = hit => dateTag(Math.floor(hit.at / 86400)) + " · " + time(hit);
  const wait = seconds => {
    if (!seconds) return "Departing at the selected time";
    return "Wait " + (seconds >= 60 ? Math.floor(seconds / 60) + " min " : "") +
      (seconds % 60 ? seconds % 60 + " sec" : "");
  };
  const node = (tag, content, cls) => {
    const el = document.createElement(tag);
    if (cls) el.className = cls;
    if (content != null) el.textContent = content;
    return el;
  };
  const add = (tag, value, cls) => ticket.append(node(tag, value, cls));
  function button(content, cls, fn) {
    const b = node("button", content, cls);
    b.type = "button";
    b.addEventListener("click", fn);
    return b;
  }
  function step(title, text, detail) {
    const box = node("article");
    box.append(node("h3", title), node("p", text), node("b", detail));
    $("steps").append(box);
  }
  function direction(row) {
    const d = node("span", null, "direction");
    d.append(node("b", row.board.line, "route-code " + row.board.line.toLowerCase()),
      node("span", "→ " + row.best.to));
    return d;
  }
  let data, model, aliases;
  function compare(row, day) {
    const {old, best} = row;
    const box = node("div", null, "difference");
    const diff = old ? old.at - best.at : null;
    const saved = diff === null ? "Recovered a missing train" :
      diff === 0 ? "Both searches agree" : "The old lookup adds " +
        Math.floor(diff / 60) + " min" + (diff % 60 ? " " + diff % 60 + " sec" : "");
    const labels = node("div", null, "compare-time");
    for (const [key, hit] of [["One file", old], ["All dates", best]]) {
      const el = node("div");
      el.append(node("span", key, "diff-label"),
        node("b", hit ? time(hit) : "None", key === "One file" && diff !== 0 ? "old-time" : ""));
      if (hit && Math.floor(hit.at / 86400) !== day) el.append(node("span", dateTag(Math.floor(hit.at / 86400)), "diff-label"));
      labels.append(el);
    }
    const proof = "The timetable lists " + hm(best.sec) + " on " + dateTag(best.service) +
      ". That means " + longTime(best) + " on the station clock.";
    box.append(node("strong", saved), node("p", proof), labels);
    ticket.append(box);
  }

  function schedule(rows, boardID, day) {
    const selected = rows.find(r => r.board.id === boardID);
    if (!selected && rows.length !== 1) {
      add("p", "Each direction has its own next train. Select one to check its service date.");
      for (const row of rows) {
        const b = button(null, "ticket-row", () => run({board: row.board.id, jump: true}));
        b.append(direction(row), node("strong", time(row.best)));
        if (Math.floor(row.best.at / 86400) !== day) {
          b.querySelector("strong").append(node("small", " · " + dateTag(day+1)));
        }
        ticket.append(b);
      }
      return "Timetable · " + rows.length + " directions";
    }
    const row = selected || rows[0];
    add("strong", time(row.best), "bigtime");
    ticket.append(direction(row));
    add("p", wait(row.best.wait).trim() + " · " + dateTag(Math.floor(row.best.at / 86400)));
    compare(row, day);
    if (rows.length > 1) {
      ticket.append(button("← All directions", "change", () => run({jump:true})));
    }
    return row.board.line + " · GTFS " + row.board.id;
  }

  // A second clock explores the timetable without changing the passenger's
  // original question, selected time or receipt. No typed text enters a URL.
  const probeDay = $("probe-day"), probeBoard = $("probe-board"), minuteRange = $("probe-minute");
  let original, point, audit, boardingPoints;
  function resetProbe() {
    probeDay.value = original.day;
    probeBoard.value = original.board;
    minuteRange.value = original.minute;
    renderDay();
  }

  function setProbe(rows, boardID, day, minute) {
    $("audit").hidden = $("to-audit").hidden = !rows.length;
    $("stale").hidden = true;
    if (!rows.length) return;
    const row = rows.find(r => r.board.id === boardID) ||
      rows.find(r => r.state !== "agree") || rows[0];
    original = {day, minute, board: row.board.id};
    $("probe-stop").textContent = row.board.name +
      " · Drag the clock to test all 1,440 minutes. Your original answer stays above.";
    boardingPoints = rows.map(r => r.board);
    probeBoard.replaceChildren(...boardingPoints.map(p => new Option(p.id, p.id)));
    $("to-audit").textContent = row.state === "agree" ?
      "Find a missed departure here ↓" : "See when the two searches agree ↓";
    resetProbe();
  }

  function renderDay() {
    point = boardingPoints[probeBoard.selectedIndex];
    audit = desk.auditDay(data, point, Number(probeDay.value));
    $("bands").replaceChildren(...audit.ranges.map(({state, start, end}) => {
      const rect = document.createElementNS("http://www.w3.org/2000/svg", "rect");
      for (const [k,v] of Object.entries({x:start, width:end-start, height:1, class:state})) {
        rect.setAttribute(k, v);
      }
      return rect;
    }));
    for (const [k,v] of Object.entries(audit.counts)) $("sum-" + k).textContent = v + " min";
    renderMinute();
  }

  function renderMinute() {
    const minute = Number(minuteRange.value);
    const {best, old, state} = desk.compareMinute(data, point, audit.day, minute);
    const display = hit => !hit ? "None" : time(hit) +
      (hit.at >= (audit.day+1)*86400 ? " +1d" : "");
    // A train may turn back early. Its destination can change as the clock moves.
    boardingPoints.forEach((p, i) => {
      const hit = p === point ? best : desk.next(data, p, audit.day, minute);
      const caption = p.line + " · " + p.id + (hit ? " → " + hit.to : "");
      if (probeBoard.options[i].text !== caption) probeBoard.options[i].text = caption;
    });
    $("probe-clock").textContent = hm(minute * 60);
    $("probe-old").textContent = display(old);
    $("probe-old").className = state;
    $("probe-fixed").textContent = display(best);
    const delta = state === "agree" ? "The searches agree." :
      !old ? "The one-file lookup finds nothing." :
      "The one-file lookup adds " + ((old.at - best.at) / 60).toFixed(1).replace(/\.0$/, "") + " min.";
    const why = best ? " The train to " + best.to + " is listed at " + hm(best.sec) +
      " on " + dateTag(best.service) + ". It departs at " + time(best) + " on " +
      dateTag(Math.floor(best.at / 86400)) + "." : " No train in the next six hours.";
    const differentHead = old && best && old.head !== best.head ?
      " The later train goes to " + old.to + "." : "";
    $("probe-proof").textContent = delta + why + differentHead;
    minuteRange.setAttribute("aria-valuetext", dateTag(audit.day) + " " + hm(minute*60) + ". " + delta);
    $("return-probe").disabled = audit.day === original.day && minute === original.minute &&
      point.id === original.board;
    $("seek").textContent = state === "agree" ? "Find a missed train →" : "Find agreement →";
  }

  // Some entire days agree. Search the rest of the week as well, wrapping
  // the seven-day snapshot exactly once and testing only on deliberate clicks.
  $("seek").addEventListener("click", () => {
    const now = Number(minuteRange.value);
    const wantMiss = desk.compareMinute(data, point, audit.day, now).state === "agree";
    const target = r => (r.state !== "agree") === wantMiss;
    for (let offset = 0; offset < 7; offset++) {
      const sample = offset ? desk.auditDay(data, point, (audit.day+offset)%7) : audit;
      const range = sample.ranges.find(r => r.start > now && target(r)) || sample.ranges.find(target);
      if (!range) continue;
      probeDay.value = sample.day;
      minuteRange.value = range.start;
      renderDay();
      return;
    }
    $("probe-proof").textContent = "No contrasting minute found this week at this boarding point.";
  });
  $("return-probe").addEventListener("click", resetProbe);
  minuteRange.addEventListener("input", renderMinute);
  for (const field of [probeBoard, probeDay]) field.addEventListener("change", renderDay);

  function reference(decision) {
    const link = $("fixture-link");
    let id = "f8af2868", label = "Where an unsupported service stops";
    if (decision.label === "NEXT") {
      id = "3e90896a";
      label = "How the service date hid a train";
    } else if (decision.label === "FARE") {
      id = "3b19c2d3";
      label = "Why one ticket gets a fare";
    } else if (decision.reason === "several_stations") {
      id = "f662fd5b";
      label = "When two stations need clarification";
    } else if (decision.reason === "unknown") {
      id = "6120c7f7";
      label = "How an incomplete name fooled the agent";
    } else if (["uncertain","other_intent"].includes(decision.reason)) {
      id = "90a6f076";
      label = "How a check lost a correct answer";
    }
    link.href = id === "3e90896a" ? "./?case=after-midnight&mode=calendar#traces" :
      "tickets.html?trace=" + id + "#inspect";
    link.textContent = label + " · " + id + " →";
    $("fixture").hidden = false;
  }

  function run({jump = false, board, manual = false} = {}) {
    if (!data || !model || !clock.value) return;
    const started = performance.now();
    const day = Number(date.value), [hours, minutes] = clock.value.split(":").map(Number);
    const minute = hours * 60 + minutes;
    const q = question.value.trim();
    const decision = desk.metro(model, aliases, q, station.value);
    const stop = decision.station;
    if (stop) station.value = stop;
    const rows = decision.label === "NEXT" ? data.platforms.filter(p => p.name === stop)
      .map(p => desk.compareMinute(data, p, day, minute)).filter(r => r.best).sort((a, b) => a.best.at - b.best.at) : [];
    const localMs = performance.now() - started;
    ticket.replaceChildren();
    $("steps").replaceChildren();
    let final = "", detail = "", code = "NO TOOL";
    const prefix = manual ? "Manual rephrase · " : "";
    add("p", prefix + dateTag(day) + " 2026 · " + clock.value + " CET", "ticket-kicker");
    if (decision.label === "ASK") {
      add("h2", "Check the request");
      if (decision.blocker) add("p", "I stopped at “" + decision.blocker + "”.");
      add("p", reasonText[decision.reason]);
      add("p", "No lookup ran. Pick a supported question at the selected station to start over.");
      const manualBtns = node("div", null, "manual");
      for (const [label, text] of [["Next metro", "When is the next train?"], ["One ticket", "How much is a ticket?"]]) {
        manualBtns.append(button(label, "", () => {
          question.value = text;
          selectPreset();
          run({manual:true, jump:true});
        }));
      }
      ticket.append(manualBtns);
      detail = "No ticket price or departure was supplied.";
      final = "Ask first";
    } else if (decision.label === "FARE") {
      add("h2", stop);
      add("strong", "€" + data.single.price, "bigtime");
      add("strong", "One standard ticket", "direction");
      add("p", "This is the published single fare. It does not include other products, discounts or add-ons.");
      code = data.single.fare_id;
      final = "Single fare";
      detail = "Read the standard single ticket record in fare_attributes.txt. No price was generated.";
    } else {
      add("h2", stop);
      if (rows.length) {
        code = schedule(rows, board, day);
        final = "Next metro";
        detail = "Read regular boardings up to six hours ahead. Compare civil times across service dates.";
      } else {
        add("p", "No departure within six hours.");
        final = "No service";
        detail = "No regular boarding was available in this window.";
      }
    }
    $("stub").replaceChildren(node("span", code), node("span", "DEMO ONLY"));
    const named = desk.stationMatch(aliases, q).matches;
    step("01 · Station", stop || "No single boarding point was resolved.",
      named.length === 1 && stop ? "FROM TEXT" : stop ? "FROM SELECTOR" : "CHECK NAME");
    const score = decision.scores ? "Highest class score " + Math.round(Math.max(...decision.scores)*100) +
      "%. This score describes model preference. Accuracy can differ." :
      "An input check requested clarification.";
    step("02 · Intent", score, decision.label + " / " + decision.reason.replaceAll("_"," ").toUpperCase());
    step("03 · " + final, detail, "LOCAL DECISION + LOOKUP · " +
      (localMs < .01 ? "<0.01" : localMs.toFixed(2)) + " ms");
    setProbe(rows, board, day, minute);
    reference(decision);
    $("feedback").textContent = ticket.innerText;
    output.classList.remove("printed");
    requestAnimationFrame(() => output.classList.add("printed"));
    if (jump && matchMedia("(max-width: 810px)").matches) {
      output.focus({preventScroll:true});
      output.scrollIntoView({block:"start"});
    }
  }

  function selectPreset(name) {
    for (const b of presets) b.setAttribute("aria-pressed", String(b.dataset.example === name));
  }
  function example(name, jump) {
    const [where, text, day, hhmm] = starters[name];
    station.value = where;
    question.value = text;
    date.value = String(day);
    clock.value = hhmm;
    selectPreset(name);
    run({jump});
  }

  $("kiosk").addEventListener("submit", ev => {
    ev.preventDefault();
    run({jump: true});
  });
  question.addEventListener("keydown", e => {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
      e.preventDefault();
      $("kiosk").requestSubmit();
    }
  });
  question.addEventListener("input", () => {
    selectPreset();
    $("stale").hidden = false;
    $("feedback").textContent = "Press Ask to update the previous result.";
  });
  for (const el of [date, clock, station]) {
    el.addEventListener("change", () => {
      if (el === station && desk.stationMatch(aliases, question.value).matches.length) {
        const last = desk.metro(model, aliases, question.value, station.value).label;
        if (last !== "ASK") question.value = last === "FARE" ? "How much is a ticket?" : "When is the next train?";
      }
      selectPreset();
      run();
    });
  }
  for (const b of presets) b.addEventListener("click", () => example(b.dataset.example, true));

  async function get(name) {
    const response = await fetch(name, {credentials:"omit", referrerPolicy:"no-referrer"});
    if (!response.ok) throw Error("Could not read the timetable");
    return response.json();
  }
  async function start() {
    [data, model] = await Promise.all([get("metro.json"), get("intent.json")]);
    aliases = desk.stations(data);
    const names = [...new Set(data.platforms.map(p => p.name))].sort((a, b) => a.localeCompare(b, "fr"));
    for (const name of names) station.add(new Option(name, name));
    const days = ["Tue", "Wed", "Thu", "Fri", "Sat", "Sun", "Mon"];
    days.forEach((name, i) => date.add(new Option(name + " " + dateTag(i), String(i))));
    for (const opt of date.options) probeDay.add(new Option(opt.text, opt.value));
    $("fields").disabled = false;
    const which = new URLSearchParams(location.search).get("example");
    example(Object.hasOwn(starters, which) ? which : "midnight", false);
    if (location.hash === "#audit" && !$("audit").hidden) {
      requestAnimationFrame(() => $("audit").scrollIntoView({block:"start"}));
    }
  }
  start().catch(() => {
    $("fields").disabled = true;
    ticket.replaceChildren(node("h2", "Timetable unavailable"),
      node("p", "Reload while online to get the two local data files. For a local checkout, serve the docs directory over HTTP."));
    const a = node("a", "Read the schedule study →");
    a.href = "./#lille";
    ticket.append(a);
  });
})();
