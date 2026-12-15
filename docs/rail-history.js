/* Version checks on demand. Source © Fintraffic / https://www.digitraffic.fi/ • CC BY 4.0
 * https://creativecommons.org/licenses/by/4.0/ • Compare selected calls and convert clocks.
 * Provided as is, no warranty. https://www.digitraffic.fi/en/terms-of-service/
 */
(function(host){
  "use strict";
  const rail = host ? host.NightlineRail : require("./arrivals.js");
  const instant = s => typeof s==="string" && /(Z|[+-]\d\d:\d\d)$/.test(s) ? Date.parse(s)/1000 : NaN;
  const optional = s => s == null ? null : instant(s);
  // Match both stops on the requested service. No future estimate can replace an old one.
  function project(entry, ride) {
    const t=entry?.json, id=entry?.id, at=instant(id?.fetchDate);
    if (!t || !Number.isInteger(at) || !Number.isSafeInteger(entry.version) ||
        entry.version!==t.version || t.trainNumber!==ride.number || t.departureDate!==ride.date ||
        id.trainNumber!==ride.number || id.departureDate!==ride.date || t.commuterLineID!==ride.line ||
        t.trainCategory!=="Commuter" || t.cancelled!==false) return null;
    const dep=t.timeTableRows?.[ride.leave], arr=t.timeTableRows?.[ride.reach];
    if (![dep,arr].every(r=>r?.cancelled===false && r.trainStopping===true && r.commercialStop===true) ||
        dep.type!=="DEPARTURE" || arr.type!=="ARRIVAL" || dep.stationShortCode!==ride.origin ||
        arr.stationShortCode!==ride.stop || instant(dep.scheduledTime)!==ride.dep ||
        instant(arr.scheduledTime)!==ride.arr) return null;
    return {at,version:entry.version,etd:optional(dep.liveEstimateTime),eta:optional(arr.liveEstimateTime),
      left:optional(dep.actualTime),reached:optional(arr.actualTime),unknown:!!(dep.unknownDelay||arr.unknownDelay)};
  }
  function verify(events, ride, served) {
    if (!Array.isArray(events)) throw new Error("Invalid history");
    const matching=events.filter(e=>e?.version===ride.version);
    if (matching.length!==1) return {status:matching.length?"duplicate":"absent"};
    const p=project(matching[0],ride);
    if (!p || p.unknown || p.left!==null || p.reached!==null ||
        p.etd!==ride.etd || p.eta!==ride.eta) return {status:"different"};
    if (!Number.isInteger(served) || p.at>served) return {status:"later",at:p.at};
    return {status:"matched",at:p.at};
  }
  function client(network, now=()=>Date.now()) {
    // Cache verdicts rather than keeping entire histories for hundreds of trains.
    const cache=new Map();
    let last=-Infinity;
    return async(rides,served)=>{
      if (rides.length!==2) throw new Error("Choose two services.");
      const keys=rides.map(r=>JSON.stringify([r,served]));
      if (keys.every(k=>cache.has(k))) return keys.map(k=>cache.get(k));
      if (now()-last<6000) throw new Error("Wait six seconds between new history checks.");
      last=now();
      return Promise.all(rides.map(async (ride,i)=>{
        if (cache.has(keys[i])) return cache.get(keys[i]);
        const controller=new AbortController(), timer=setTimeout(()=>controller.abort(),25000);
        try {
          const response=await network(rail.serviceURL(ride,true),{
            method:"GET",mode:"cors",credentials:"omit",referrerPolicy:"no-referrer",
            redirect:"error",signal:controller.signal,headers:{"Digitraffic-User":"LanternDelta/Nightline 1.0"}
          });
          if (!response.ok) throw new Error("History unavailable.");
          const result=verify(await response.json(),ride,served);
          if (result.status==="matched") cache.set(keys[i],result);
          return result;
        } finally {
          clearTimeout(timer);
        }
      }));
    };
  }
  const api={verify,client,project};
  if (host) host.NightlineHistory=api;
  else module.exports=api;
})(typeof window==="undefined"?null:window);
