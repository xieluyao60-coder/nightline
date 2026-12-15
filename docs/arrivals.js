/* Nightline • Compare two direct trains. Source © Fintraffic / https://www.digitraffic.fi/
 * CC BY 4.0 https://creativecommons.org/licenses/by/4.0/
 * Calendar calls are filtered, ordered and compared in the browser. No warranty.
 */
(function (host) {
  "use strict";
  const names = Object.freeze({
    HKI: "Helsinki", LEN: "Airport", AVP: "Aviapolis", TKL: "Tikkurila", KE: "Kerava",
    LPV: "Leppävaara", HPL: "Huopalahti"
  });
  const corridors = ["HKI-LEN", "HKI-AVP", "HKI-TKL", "HKI-KE", "HKI-LPV", "HKI-HPL", "TKL-KE", "HPL-LPV"];
  const routes = corridors.flatMap(s => [s, s.split("-").reverse().join("-")]);
  const paper = "https://rata.digitraffic.fi/api/v1/";
  const locale = new Intl.DateTimeFormat("en-GB", {
    timeZone: "Europe/Helsinki", hour: "2-digit", minute: "2-digit", second: "2-digit", hourCycle: "h23"
  });
  const calendar = new Intl.DateTimeFormat("en-GB", {
    timeZone: "Europe/Helsinki", day: "2-digit", month: "short", year: "numeric"
  });
  function when(s) { return locale.format(s * 1000); }
  function day(s) { return calendar.format(s * 1000); }
  function route(s) {
    if (!routes.includes(s)) throw new Error("Choose a listed route.");
    return s.split("-");
  }
  function title(s) { return route(s).map(k => names[k]).join(" → "); }
  function boardURL(s, past = false) {
    const [station] = route(s);
    return paper + "live-trains/station/" + station +
      "?minutes_before_departure=" + (past ? 5 : 65) + "&minutes_after_departure=" + (past ? 240 : 5) +
      "&minutes_before_arrival=0&minutes_after_arrival=0&train_categories=Commuter";
  }
  function serviceURL(train, history = false) {
    const {date, number} = train;
    if (!/^\d{4}-\d{2}-\d{2}$/.test(date) || !Number.isInteger(number) || number < 1 || number > 99999)
      throw new Error("Invalid train reference.");
    return paper + "trains/" + (history ? "history/" : "") + date + "/" + number;
  }
  function seconds(value) {
    if (typeof value !== "string" || !/(Z|[+-]\d\d:\d\d)$/.test(value)) return NaN;
    return Date.parse(value) / 1000;
  }
  function commercial(row) { return row && row.commercialStop === true && row.trainStopping === true; }
  function destination(rows, origin, stop, from) {
    for (let j = from + 1; j < rows.length; j++) {
      const x = rows[j];
      if (!x || x.stationShortCode === origin) break;
      if (x.stationShortCode === "LEN" && ![origin, stop].some(k => k === "LEN" || k === "AVP")) break;
      if (x.stationShortCode === stop && x.type === "ARRIVAL" && commercial(x)) return j;
    }
    return -1;
  }
  function legs(data, s, ready, cutoff) {
    if (!Array.isArray(data) || !Number.isFinite(ready) || !Number.isFinite(cutoff) || ready >= cutoff)
      throw new Error("No usable departure board.");
    const [origin, stop] = route(s);
    const list = new Map();
    for (const t of data) {
      if (!t || t.trainCategory !== "Commuter" || t.cancelled !== false || !Array.isArray(t.timeTableRows))
        continue;
      const rows = t.timeTableRows;
      const number = t.trainNumber, date = t.departureDate, line = t.commuterLineID;
      if (!Number.isInteger(number) || number < 1 || number > 99999 || !/^[A-Z0-9]{1,4}$/.test(line) ||
          !/^\d{4}-\d{2}-\d{2}$/.test(date)) continue;
      for (let i = 0; i < rows.length; i++) {
        const x = rows[i];
        if (!commercial(x) || x.type !== "DEPARTURE" || x.stationShortCode !== origin) continue;
        const j = destination(rows, origin, stop, i);
        if (j < 0) continue;
        const y = rows[j];
        if ([x, y].some(r => r.actualTime || r.cancelled !== false || r.unknownDelay)) continue;
        const dep = seconds(x.scheduledTime), arr = seconds(y.scheduledTime);
        const etd = x.liveEstimateTime ? seconds(x.liveEstimateTime) : null;
        const eta = y.liveEstimateTime ? seconds(y.liveEstimateTime) : null;
        const leave = etd ?? dep, arrive = eta ?? arr;
        if (![dep, arr, leave, arrive].every(Number.isFinite) || dep >= arr || arrive <= leave ||
            leave < ready || leave >= cutoff) continue;
        const id = [origin, stop, date, number, i, j].join("-");
        if (list.has(id)) throw new Error("Duplicate service. Check the official board.");
        list.set(id, {id, number, date, line, origin, stop, dep, arr, etd, eta, leave: i, reach: j});
      }
    }
    return [...list.values()].sort((a, b) => (a.etd ?? a.dep) - (b.etd ?? b.dep) ||
      a.dep - b.dep || a.number - b.number);
  }
  function pick(pair) {
    if (pair.length !== 2 || pair[0].id === pair[1].id) throw new Error("Need two services.");
    const arrivals = pair.map(r => r.eta ?? r.arr);
    if (!arrivals.every(Number.isFinite)) throw new Error("Check the posted times.");
    const gap = Math.abs(arrivals[0] - arrivals[1]);
    return {winner: Number(arrivals[1] < arrivals[0]), gap, close: gap <= 120};
  }
  function actual(data, ride) {
    if (!Array.isArray(data)) return {status: "unavailable"};
    const trains = data.filter(t => t?.departureDate === ride.date && t?.trainNumber === ride.number);
    if (trains.length !== 1) return {status: "unavailable"};
    const t = trains[0], d = t.timeTableRows?.[ride.leave], a = t.timeTableRows?.[ride.reach];
    if (t.cancelled || d?.cancelled || a?.cancelled) return {status: "cancelled"};
    if (t.commuterLineID !== ride.line || !commercial(d) || !commercial(a) ||
        d.stationShortCode !== ride.origin || d.type !== "DEPARTURE" ||
        a.stationShortCode !== ride.stop || a.type !== "ARRIVAL" ||
        seconds(d.scheduledTime) !== ride.dep || seconds(a.scheduledTime) !== ride.arr) return {status: "changed"};
    if (!d.actualTime || !a.actualTime) return {status: "pending"};
    const left = seconds(d.actualTime), reached = seconds(a.actualTime);
    if (!Number.isFinite(left) || !Number.isFinite(reached) || reached <= left) return {status: "invalid"};
    return {status: "observed", left, reached};
  }

  // Browser requests are possible only after a click. Do not send destination, model or visitor input.
  function client(network, now = () => Date.now()) {
    const recent = new Map();
    let last = -Infinity;
    return async (s, past = false) => {
      const url = boardURL(s, past);
      const hit = recent.get(url);
      if (hit && now() - hit.at >= 0 && now() - hit.at < 60000) return hit;
      if (now() - last < 4000) throw new Error("Wait a few seconds between board requests.");
      last = now();
      const controller = new AbortController();
      const cancel = setTimeout(() => controller.abort(), 18000);
      try {
        const response = await network(url, {
          method: "GET", mode: "cors", credentials: "omit", referrerPolicy: "no-referrer",
          redirect: "error", signal: controller.signal, headers: {"Digitraffic-User": "LanternDelta/Nightline 1.0"}
        });
        if (!response.ok) throw new Error("The railway returned " + response.status + ".");
        const rows = await response.json();
        if (!Array.isArray(rows)) throw new Error("No usable live data.");
        const received = {at: now(), rows};
        recent.set(url, received);
        return received;
      } finally {
        clearTimeout(cancel);
      }
    };
  }
  function dated(network, now = () => Date.now()) {
    const cache = new Map();
    let gate = -Infinity;
    async function train(ride) {
      const url = serviceURL(ride);
      if (cache.has(url)) return actual(await cache.get(url),ride);
      const controller = new AbortController();
      const timer = setTimeout(()=>controller.abort(),18000);
      try {
        const response = await network(url, {
          method:"GET", mode:"cors", credentials:"omit", referrerPolicy:"no-referrer",
          signal:controller.signal, redirect:"error",
          headers:{"Digitraffic-User":"LanternDelta/Nightline 1.0"}
        });
        if (!response.ok) throw new Error("Rail record unavailable.");
        const records = await response.json();
        const result = actual(records,ride);
        if (result.status === "observed") cache.set(url,records);
        return result;
      } finally {
        clearTimeout(timer);
      }
    }
    return async pair => {
      if (pair.length!==2) throw new Error("Choose a recorded pair.");
      if (now()-gate < 5000 && !pair.every(r => cache.has(serviceURL(r))))
        throw new Error("Please wait five seconds between new checks.");
      gate=now();
      return Promise.all(pair.map(train));
    };
  }
  const api = {names, routes, title, boardURL, serviceURL, when, day, legs, pick, actual, client, dated};
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else host.NightlineRail = api;
})(typeof window === "undefined" ? null : window);
