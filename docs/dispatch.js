/* Portable intent model and the Lille metro schedule. No network calls or storage. */
(function (root) {
  "use strict";
  const DAY = 86400, WINDOW = 21600;
  const words = text => text.normalize("NFKD").replace(/[\u0300-\u036f]/g, "")
    .toLowerCase().match(/[a-z0-9]+/g) || [];
  const normalize = text => words(text).join(" ");

  function classify(model, text) {
    const tokens = words(text);
    const blocker = tokens.find(w => model.exclusions.includes(w));
    if (blocker) return {label: "ASK", reason: "outside_service", blocker};
    if (new RegExp(model.conflict).test(tokens.join(" "))) {
      return {label: "ASK", reason: "clarify"};
    }
    const scores = distribution(model, tokens);
    const [a, b] = [0, 1, 2].sort((i, j) => scores[j] - scores[i]);
    if (a === 2) return {label: "ASK", reason: "other_intent", scores};
    if (scores[a] < model.minimum || scores[a] - scores[b] < model.gap) {
      return {label: "ASK", reason: "uncertain", scores};
    }
    return {label: model.labels[a], reason: "in_scope", scores};
  }

  function distribution(model, tokens) {
    const features = new Map();
    tokens.forEach((w, i) => {
      features.set("w:" + w, 2.5);
      if (i) features.set("b:" + tokens[i-1] + " " + w, 1.5);
      const s = "^" + w + "$";
      for (const n of [3, 4]) {
        for (let j = 0; j <= s.length - n; j++) features.set("c:" + s.slice(j, j+n), 0.6);
      }
    });
    const norm = Math.sqrt([...features.values()].reduce((a, v) => a + v*v, 0)) || 1;
    const logits = [...model.bias];
    for (const [term, v] of features) {
      const weight = model.weights[term];
      if (weight) weight.forEach((w, i) => { logits[i] += w * (v / norm); });
    }
    const exp = logits.map(x => Math.exp(x - Math.max(...logits)));
    const total = exp.reduce((a, b) => a + b, 0);
    return exp.map(x => x / total);
  }

  function focus(model, question) {
    const m = question.trim().match(new RegExp(model.focus, "i"));
    return m ? m[1] : question;
  }

  function fictional(model, question) {
    const tokens = words(question);
    const stops = ["mill", "hill", "pier"].filter(s => tokens.includes(s));
    if (stops.length !== 1) {
      return {label: "ASK", reason: stops.length ? "several_stations" : "no_station"};
    }
    if (new RegExp(model.extended).test(tokens.join(" "))) return {label: "ASK", reason: "check_name"};
    const text = words(focus(model, question)).filter(w => w !== stops[0]).join(" ");
    return {...classify(model, text), station: stops[0].toUpperCase()};
  }

  // Decode a single time from a service-date bucket without unpacking the entire timetable.
  function next(data, board, day, minute, calendarOnly = false) {
    if (!Number.isInteger(day) || day < 0 || day >= 7 || !Number.isInteger(minute) ||
        minute < 0 || minute >= 1440) throw new RangeError("Outside the timetable week");
    const now = day * DAY + minute * 60;
    const n = data.heads.length;
    const end = calendarOnly ? day : Math.floor((now + WINDOW) / DAY);
    let best = null;
    for (let d = calendarOnly ? day : day - 1; d <= end; d++) {
      const times = data.patterns[board.days[d]];
      if (!times) continue;
      const key = (now - d * DAY) * n;
      let lo = 0, hi = times.length;
      while (lo < hi) {
        const mid = (lo + hi) >>> 1;
        if (times[mid] < key) lo = mid + 1;
        else hi = mid;
      }
      if (lo === times.length) continue;
      const sec = Math.floor(times[lo] / n), head = times[lo] % n;
      const at = d * DAY + sec;
      if (at <= now + WINDOW && (!best || at < best.at || (at === best.at && head < best.head))) {
        best = {at, head, service: d, sec, wait: at - now, to: data.heads[head]};
      }
    }
    return best;
  }

  function stations(data) {
    const aliases = {
      "4 Cantons Stade Pierre Mauroy": ["4 cantons", "quatre cantons", "stade pierre mauroy"],
      "Gare Lille Flandres": ["lille flandres", "gare de lille flandres"],
      "Gare Lille Europe": ["lille europe", "gare de lille europe"],
      "Chu - Eurasanté": ["chu eurasante", "eurasante"],
      "République Beaux-Arts": ["republique", "beaux arts"],
      "C.H. Dron": ["ch dron", "dron"],
      "Cité Scientifique Pr. Gabillard": ["cite scientifique"]
    };
    const result = new Map();
    for (const {name} of data.platforms) {
      for (const alias of [normalize(name), ...(aliases[name] || [])]) {
        if (result.has(alias) && result.get(alias) !== name) throw Error("Ambiguous metro alias");
        result.set(alias, name);
      }
    }
    return [...result.entries()].sort(([a], [b]) => b.length - a.length);
  }

  function stationMatch(aliases, text) {
    let remaining = " " + normalize(text) + " ";
    const matches = new Set();
    for (const [alias, name] of aliases) {
      const needle = " " + alias + " ";
      if (remaining.includes(needle)) {
        matches.add(name);
        remaining = remaining.split(needle).join(" ");
      }
    }
    return {matches: [...matches], text: remaining.trim()};
  }

  // Real schedule queries are narrower than the fictional benchmark. Refuse unfamiliar
  // modifiers instead of silently discarding a destination, product or ticket condition.
  const fillers = new Set(("thanks thank hi hey kindly around here after just like away current " +
    "actuellement waiting currently today closest lets tell really only minute bonsoir svp merci " +
    "salut au aux moi pouvez indique metropole aujourd hui et ma te titre prochainement").split(" "));

  // Kiosk-only spelling and courtesy forms. The frozen fictional study uses
  // classify() unchanged. Never remove place names, services or time limits.
  function phrasing(text) {
    return text.replace(/^at what time\b/, "what time")
      .replace(/^what is the (?=next (?:metro|train|departure)(?: from| at)?$)/, "")
      .replace(/^quand est ce que\b/, "quand")
      .replace(/^je (?:voudrais|veux|souhaite) (?:connaitre|savoir) /, "")
      .replace(/^pouvez vous me (?:dire|donner) /, "")
      .replace(/\bd un (?=ticket\b|billet\b)/g, "du ");
  }

  function metro(model, aliases, question, selected) {
    const parsed = stationMatch(aliases, question);
    const matches = parsed.matches, text = phrasing(parsed.text);
    if (matches.length > 1) return {label: "ASK", reason: "several_stations"};
    // Never infer a named station from a failed match. A selected station is a context
    // for station-less requests only. Respect an explicit station in the question.
    const station = matches[0] || selected || "";
    if (!question.trim()) return {label: "ASK", reason: "empty", station};
    if (/\d{1,2}[:h]\d{2}|\b(?:am|pm|noon|o'clock|midi|minuit)\b/i.test(question)) {
      return {label: "ASK", reason: "set_clock", station};
    }
    const focused = phrasing(stationMatch(aliases, focus(model, question)).text);
    const answer = classify(model, focused);
    if (answer.label === "ASK") return {...answer, station};
    const namesPlace = /\b(?:from|at|near|via|towards?|depuis|vers|entre|de la gare|a la gare)\b/;
    const otherTrip = /\b(?:or|ou|between|via|vers|towards?|next week|all day|reach|two|day|return|trip to|train to|metro to|ride to|service to|to the|as far as|for the airport|how far|deux|plusieurs|retour)\b/;
    if ((!matches.length && namesPlace.test(text)) || otherTrip.test(text) || /\bto$/.test(text) ||
        /\bto\s+(?!ride\b|travel\b|leave\b|take\b|board\b|go\b|pay\b|catch\b|get\b|know\b|the next\b|a train\b)\w+/.test(text)) {
      return {label: "ASK", reason: "unknown", station: ""};
    }
    const unknown = words(text).some(w => !fillers.has(w) &&
      !Object.hasOwn(model.weights, "w:" + w));
    if (unknown || /\b(?:where|buy|ticket office|running|stop at|schedule for)\b/.test(text)) {
      return {label: "ASK", reason: "product", station};
    }
    if (!station) return {label: "ASK", reason: "no_station", pending: answer.label};
    return {...answer, station};
  }

  // Compare both lookups at the same station, direction and minute. An
  // empty window on both sides is agreement, not a recovered departure.
  function compareMinute(data, board, day, minute) {
    const old = next(data, board, day, minute, true);
    const best = next(data, board, day, minute);
    const state = old?.at === best?.at ? "agree" : old ? "later" : "missing";
    return {board, best, old, state};
  }

  function auditDay(data, board, day) {
    const counts = {agree: 0, later: 0, missing: 0};
    const ranges = [];
    for (let minute = 0; minute < 1440; minute++) {
      const {state} = compareMinute(data, board, day, minute);
      counts[state]++;
      const last = ranges[ranges.length - 1];
      if (last?.state === state) last.end++;
      else ranges.push({start: minute, end: minute + 1, state});
    }
    return {day, counts, ranges};
  }

  const api = {classify, distribution, fictional, normalize, next, stations, metro, stationMatch, compareMinute, auditDay};
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.NightlineDesk = api;
})(globalThis);
