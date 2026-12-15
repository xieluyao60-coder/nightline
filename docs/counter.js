/* Local kiosk. The same pure module is exercised by the CLI comparison. */
(function expose(root) {
  "use strict";
  function create(data, model, desk) {
    const sets = Object.fromEntries(Object.entries(data.sets).map(([k,v]) => [k,new Set(v)]));
    const rx = Object.fromEntries(Object.entries(data.patterns).map(([k,v]) => [k,new RegExp(v)]));
    const all = key => new RegExp(data.patterns[key],"g");
    const tokens = s => desk.normalize(s).split(" ").filter(Boolean);
    const stop = gate => ({gate,action:null,choice:"ASK"});
    function normalize(q) {
      let s = q.normalize("NFKD").toLowerCase().trim().replace(/\b[a-z]+\b/g,
        word => Object.hasOwn(data.aliases,word) ? data.aliases[word] : word);
      s = s.replace(all("ALONE"),"for me").replace(all("HERE"),"at $1");
      for (;;) {
        const next = s.replace(all("SOCIAL")," ").trim();
        if (s === next) return s;
        s = next;
      }
    }
    function station(line) {
      const hits = [...new Set(tokens(line).filter(w => sets.STOPS.has(w)))];
      if (hits.length !== 1) return stop(hits.length ? "several_stations" : "no_station");
      const name = hits[0];
      const compound = new RegExp("(?:(?<![a-z0-9])"+name+"_|_"+name+"(?![a-z0-9]))");
      for (const chunk of line.replace(all("JOINED"),"_").split(rx.BOUNDARY)) {
        if (compound.test(chunk)) return stop("check_name");
        const words = tokens(chunk);
        for (let i=0;i<words.length;i++) {
          if (words[i] !== name) continue;
          const l=words[i-1], r=words[i+1];
          if ((l && !sets.LEFT.has(l) && !sets.TERMS.has(l)) ||
              (r && !sets.RIGHT.has(r) && !sets.TERMS.has(r))) return stop("check_name");
        }
      }
      return {name};
    }
    function focus(line) {
      const parts = line.split(rx.BREAK).map(s => s.trim()).filter(Boolean);
      const last=parts.at(-1);
      if (parts.length>1 && parts.slice(0,-1).every(p => !p.includes("?") && !rx.ASK_START.test(p))
          && !/^(?:and|also|or|plus)\b/.test(last) && (rx.TIME.test(last) || rx.MONEY.test(last))) return last;
      return line;
    }
    function unsupported(text) {
      const words=text ? text.split(" ") : [];
      const has=key=>words.some(w=>sets[key].has(w));
      const count=text.replace(/\b1\b(?= (?:way|adult|person|rider|ticket|ride|passenger)\b)/g,"");
      if (has("PRODUCT") || rx.NUMBER.test(count)) return "product";
      if (words.includes("back") && !/\bset (?:me|us|you) back\b/.test(text)) return "product";
      if (has("MODE")) return "other_service";
      if (has("LIMITS") || rx.RANGE.test(text) || rx.NO_TIMETABLE.test(text) || words.includes("where")) return "tool_limit";
      if (has("OTHER")) return "outside_service";
      if (words.some((w,i)=>w==="to" && !sets.INFINITIVE.has(words[i+1]))) return "destination";
      for (const [,w] of text.matchAll(all("UNKNOWN_PLACE"))) if (!sets.HEAD.has(w)) return "destination";
      if (rx.EXTRAS.test(text)) return "tool_limit";
      if ([...text.matchAll(all("SLOT"))].some(([,w])=>!sets.HEAD.has(w) && !["me","you","now"].includes(w))) {
        for (const [,w] of text.matchAll(all("OBJECT"))) if (!sets.KNOWN_HEAD.has(w)) return "unknown_product";
      }
      return null;
    }
    function context(prefix,name) {
      const prior=prefix.replace(new RegExp("\\bon my way to "+name+"\\b","g"),"")
        .replace(/\b(?:i|we|you|he|she|ve|already|just) (?:checked|read|looked up|saw)\b/g,"")
        .replace(/\b(?:a|my|our) (?:friend|companion|partner|colleague) (?:has )?(?:paid|bought|checked|told|gave|showed|sent|confirmed)\b/g,"");
      const blocked=unsupported(prior);
      if (["product","other_service","destination"].includes(blocked)) return blocked;
      if (rx.RANGE.test(prior) || rx.RESTRICTIONS.test(prior) || rx.EXTRAS.test(prior)) return "tool_limit";
      return null;
    }
    function evidence(words) {
      const text=words.join(" "), [n,f]=desk.distribution(model,words), weak=n-f;
      let score=weak;
      if (rx.MONEY.test(text)) score=-.88+.12*weak;
      else if (rx.TIME.test(text)) score=.78+.22*weak;
      else if (words.includes("ticket") || words.includes("single")) score=-.42+.45*weak;
      return +score.toFixed(6);
    }
    function route(input) {
      if (!input.trim() || input.length>300) return stop("unclear");
      const line=normalize(input);
      if (/\p{L}/u.test(line.replace(/[a-z]/g,""))) return stop("unsupported_script");
      const slot=station(line);
      if (!slot.name) return slot;
      const clause=focus(line);
      if (clause!==line) {
        const blocked=context(desk.normalize(line.slice(0,line.lastIndexOf(clause))),slot.name);
        if (blocked) return stop(blocked);
      }
      const task=clause.replace(/\?\s+(?=(?:give|tell|show) me the (?:amount|price|time)\b)/g," ");
      if (rx.MIXED.test(task.replace(/[ \t?!.,]+$/,"")) || /\b(?:or|either|between|as well as)\b/.test(line))
        return stop("clarify");
      const words=tokens(task.replace(all("POLITE")," ")), text=words.join(" ");
      const blocked=unsupported(text);
      if (blocked) return stop(blocked);
      if (!(rx.MONEY.test(text) || rx.TIME.test(text) || words.includes("ticket") || words.includes("single") ||
            (rx.TRIP.test(text) && rx.RAIL.test(text)))) return stop("unclear");
      if (rx.CONDITION.test(desk.normalize(line))) return stop("conditional");
      for (const [,w] of line.matchAll(all("TICKET"))) if (!sets.QUALIFIERS.has(w)) return stop("ticket_type");
      const score=evidence(words.filter(w=>w!==slot.name));
      if (!score) return stop("unclear");
      return {gate:"admit",action:(score>0 ? "NEXT " : "FARE ")+slot.name.toUpperCase(),score};
    }
    // Use UTC solely for fixed-offset arithmetic on the fictional clock.
    const instant=when=>Date.parse(when.replace(" ","T")+"Z")/60000;
    function ask(question,when) {
      const r=route(question);
      if (!r.action) return r;
      const [verb,station]=r.action.split(" ");
      if (verb==="FARE") return {...r,choice:data.prices[station]+" cents"};
      const now=instant(when);
      if (!Number.isFinite(now)) throw Error("Invalid station clock");
      const row=data.calls.filter(c=>c.station===station && instant(c.at)>=now && instant(c.at)<=now+data.window)
        .sort((a,b)=>instant(a.at)-instant(b.at) || a.train.localeCompare(b.train))[0];
      return {...r,choice:row ? row.train : "NONE",at:row?.at,service:row?.service,clock:row?.clock};
    }
    return {route,ask};
  }
  if (typeof module !== "undefined" && module.exports) module.exports={create};
  else root.NightlineCounter={create};
})(globalThis);
