/* Optional, user-initiated current board. No cookies, SDK, model or background polling. */
(() => {
  "use strict";
  const rail = window.NightlineRail;
  const $ = id => document.getElementById(id);
  const btn = $("fetch"), direction = $("direction"), panel = $("live-board");
  const info = $("live-status"), result = $("live-score");
  const later = $("later"), miss = $("miss"), actions = $("live-actions");
  const query = rail.client((...args) => window.fetch(...args));
  const recorded = $("recorded");
  const code = r => r.line + " " + r.number;
  function text(tag, value, cls = "") {
    const el = document.createElement(tag);
    el.textContent = value;
    el.className = cls;
    return el;
  }
  function duration(s) {
    return Math.floor(s / 60) + "m " + String(s % 60).padStart(2, "0") + "s";
  }
  const current = () => Math.ceil(Date.now() / 1000);
  const receipt = t => rail.day(t) + " at " + rail.when(t);
  let active = null;
  for (const s of rail.routes) {
    direction.add(new Option(rail.title(s), s));
  }
  direction.value = "HKI-KE";

  function reset() {
    active = null;
    btn.textContent = "Read current board";
    delete info.dataset.source;
    miss.hidden = false;
    later.textContent = "Check actual arrivals";
    actions.hidden = true;
    info.textContent = "";
    panel.replaceChildren();
    result.replaceChildren();
  }
  function busy(value) {
    btn.disabled = recorded.disabled = value;
    direction.disabled = value;
    panel.setAttribute("aria-busy", String(value));
    miss.disabled = value;
    later.disabled = value;
  }
  function link(ride) {
    const a = text("a", "Official train record ↗");
    a.href = rail.serviceURL(ride);
    a.rel = "noopener noreferrer";
    a.target = "_blank";
    return a;
  }
  function describe(s, at) {
    return (rail.day(s) === rail.day(at) ? "" : rail.day(s) + " ") + rail.when(s);
  }
  function offer(r, at) {
    const article = text("article", "");
    article.append(text("h4", code(r)));
    const dep = r.etd ?? r.dep, arr = r.eta ?? r.arr;
    article.append(text("p", "Leaves " + describe(dep, at) + (r.etd ? " · estimate" : " · timetable")));
    article.append(text("p", "Arrives " + describe(arr, at) + (r.eta ? " · estimate" : " · timetable")));
    article.append(link(r));
    return article;
  }
  const departure = r => r.etd ?? r.dep;
  // Use the service identity even if Fintraffic corrects a stop index.
  const service = r => r.date + "/" + r.number;
  function changes(previous, remaining, at) {
    if (!previous) return "";
    const cached = previous.received === at;
    const header = cached ? "Same saved board. New lookups are available after one minute. " : "";
    const old = previous.pair;
    if (!old || remaining.length < 2) return header;
    const pair = remaining.slice(0, 2);
    if (!old.every(t => pair.some(r => service(r) === service(t)))) {
      return header + "The next eligible departures have changed. Check both services again. ";
    }
    if (cached) return header;
    const label = (pair, forecast) => forecast.gap ? code(pair[forecast.winner]) : "a tie";
    const before = label(old, previous.forecast), after = label(pair, rail.pick(pair));
    return before === after ? "Same two trains. The board still shows " + after + (after === "a tie" ? ". " : " first. ") :
      "First arrival changed from " + before + " to " + after + ". ";
  }
  function show(message = "") {
    const {route, received, remaining, sample} = active;
    panel.replaceChildren();
    result.replaceChildren();
    if (!sample) btn.textContent = "Check for changes";
    info.dataset.source = sample ? "recorded" : "current";
    info.textContent = (sample ? "Recorded trip · " : "") + message + "Board received " + receipt(received) + " Helsinki time.";
    actions.hidden = true;
    if (remaining.length < 2) {
      active.pair = active.forecast = null;
      panel.append(text("p", "Fewer than two eligible direct departures in the next hour. Try a different direction or the recorded boards."));
      if (remaining.length === 1) {
        const list = text("div", "", "train-list");
        list.append(offer(remaining[0], received));
        panel.append(list);
      }
      return;
    }
    const pair = active.pair = remaining.slice(0, 2);
    const forecast = active.forecast = rail.pick(pair);
    const prediction = forecast.gap === 0 ? "The posted arrivals tie." :
      code(pair[forecast.winner]) + " is due first by " + duration(forecast.gap) + ".";
    panel.append(text("h3", rail.title(route)), text("p", prediction));
    const [first, next] = pair;
    if (forecast.winner === 1 && departure(next) > departure(first)) {
      const source = next.eta == null ? "There is no live arrival estimate for " + code(next) + "." :
        "The arrival estimate can change.";
      panel.append(text("p", "Waiting for " + code(next) + " means letting " + code(first) + " go. " +
        source + " Recheck the station board before " + describe(departure(first), received) + ".", "wait-warning"));
    } else if (forecast.close) {
      panel.append(text("p", "Within two minutes. Either train could arrive first. Recheck the official board.", "note"));
    }
    const list = text("div", "", "train-list");
    list.append(...pair.map(ride => offer(ride, received)));
    panel.append(list);
    const end = Math.max(...pair.map(r => r.eta ?? r.arr));
    if (sample) {
      miss.hidden = remaining.length < 3;
      later.textContent = "Reveal recorded arrivals";
      panel.append(text("p", miss.hidden ?
        "After the missed train, these are the next two options from the same saved board. This extra comparison is for practice." :
        "A real board from 15 Dec 2026. See what happened immediately or skip the first service to compare the next two.", "note"));
    } else {
      panel.append(text("p", "Keep this tab open. After " + describe(end, received) +
        ", check both observed arrivals. The previous four hours of departures are available here.", "note"));
    }
    miss.textContent = "I missed " + code(pair[0]);
    actions.hidden = false;
  }

  let archive;
  async function replay() {
    reset();
    busy(true);
    info.textContent = "Opening the recorded trip…";
    try {
      if (!archive) {
        const response = await window.fetch("ride.json", {credentials:"omit"});
        if (!response.ok) throw new Error("Archive unavailable");
        archive = await response.json();
      }
      const route = direction.value;
      const sample = archive.find(r => r.route === route);
      const received = Math.floor(sample.at / 1000);
      if (sample.rides.length !== 3 || sample.facts.length !== 3 ||
          sample.rides.some(r => r.origin + "-" + r.stop !== route) ||
          sample.facts.some(r => r.status !== "observed" || !(r.left > received &&
            r.reached > r.left && r.reached * 1000 <= sample.checked)))
        throw new Error("Unexpected trip record");
      active = {remaining:sample.rides.slice(), received, route, sample};
      show();
    } catch {
      archive = null;
      reset();
      info.textContent = "The saved trip could not be opened. Try reloading it or use the main replay above.";
    } finally {
      busy(false);
    }
  }
  recorded.addEventListener("click", replay);
  direction.addEventListener("change", reset);
  btn.addEventListener("click", async () => {
    const route = direction.value;
    const previous = active?.route === route && !active.sample ? active : null;
    if (!previous) reset();
    busy(true);
    info.textContent = "Reading the public " + rail.names[route.split("-")[0]] + " board…";
    try {
      const response = await query(route);
      const now = current();
      const missed = previous?.missed ?? new Set();
      const remaining = rail.legs(response.rows, route, now + 120, now + 3600)
        .filter(r => !missed.has(service(r)));
      const received = Math.floor(response.at / 1000);
      const message = changes(previous, remaining, received);
      active = {remaining, received, route, missed};
      show(message);
    } catch (err) {
      const status = /Wait a few seconds/.test(err.message) ? err.message :
        "The live board is unavailable. Try again in a minute.";
      if (previous) {
        info.textContent = status + " Showing the old board from " + receipt(previous.received) +
          " Helsinki time. Check the official board before travelling.";
      } else {
        reset();
        info.textContent = status;
      }
    } finally {
      busy(false);
    }
  });
  miss.addEventListener("click", () => {
    if (!active?.pair) return;
    if (active.sample && active.remaining.length < 3) return;
    const now = active.sample ? Math.ceil(active.sample.at / 1000) : current();
    if (now - active.received > 60) {
      info.textContent = "This board is over a minute old. Read the current board again before comparing another pair.";
      return;
    }
    const dropped = active.pair[0];
    active.missed?.add(service(dropped));
    active.remaining = active.remaining.filter(r => r.id !== dropped.id && (r.etd ?? r.dep) >= now + 120);
    show("Removed " + code(dropped) + ". ");
  });
  later.addEventListener("click", async () => {
    if (!active?.pair) return;
    const {pair, forecast, route, received, sample} = active;
    const now = current();
    if (!sample && now - received >= 4 * 3600) {
      result.textContent = "This board has expired. Use the official train records above for the observed times.";
      return;
    }
    busy(true);
    result.textContent = "Checking both trains against the original board…";
    try {
      const response = sample ? null : await query(route, true);
      const facts = pair.map(r => sample ? sample.facts[sample.rides.indexOf(r)] : rail.actual(response.rows, r));
      const stamp = (sample ? "Recorded check " : "Checked ") +
        receipt(Math.floor((sample ? sample.checked : response.at) / 1000)) + ". ";
      if (facts.some(r => r.status !== "observed")) {
        const state = facts.map((x, i) => code(pair[i]) + " · " + x.status).join(" / ");
        result.textContent = stamp + state + ". No score until there are two verified arrivals. Check later or inspect the official records.";
      } else if (facts.some(r => r.left <= received)) {
        result.textContent = stamp + "At least one option had already left. This pair cannot be scored.";
      } else {
        const times = facts.map(r => r.reached);
        const gap = times[forecast.winner] - Math.min(...times);
        const detail = facts.map((r, i) => code(pair[i]) + " arrived " + describe(r.reached, received)).join(" · ");
        const verdict = times[0] === times[1] ? "Both trains arrived together." :
          "The clock check picked " + code(pair[forecast.winner]) +
          (gap ? ", which arrived " + duration(gap) + " later." : ", which arrived first.");
        result.textContent = stamp + detail + ". " + verdict;
      }
    } catch (err) {
      result.textContent = /Wait a few seconds/.test(err.message) ? err.message :
        "Cannot verify these arrivals yet. The recorded choices are unchanged.";
    } finally {
      busy(false);
    }
  });
  const route = new URLSearchParams(location.search).get("ride");
  if (rail.routes.includes(route)) {
    direction.value = route;
    replay();
  }
})();
