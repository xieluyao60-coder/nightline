/* The same four displays and scoring rule, independently evaluated in this tab. */
(function(host){
  "use strict";
  const titles = ["Normal","Rows","Letters","Both"];
  const stages = ["board","rows","letters","both"];
  const question = "I can take either train. Which one gets me to Hill first?";
  const instruction = "Pick the train with the earliest arrival at Hill. All times are on the same day. If arrival times tie, either train is fine. Reply with A or B only.";
  const project = "xieluyao60-coder/nightline";
  const github = "https://github.com/" + project;
  const raw = "https://raw.githubusercontent.com/" + project;
  const action = "https://api.github.com/repos/" + project + "/actions/runs/";
  const validWave = s => /^w[1-6]$/.test(s);
  const two = a => String(a).padStart(2, "0");
  const frequency = num => num.toLocaleString("en-US");
  const code = ride => ride.line + " " + ride.number;
  const moment = s => Date.parse(s) / 1000;
  const initial = x => x.slice(0,8);
  function expectation(value, message) {
    if (!value) throw new Error(message);
  }
  function seconds(s) {
    if (s === null) return "unverified";
    if (s < 60) return s + "s";
    return Math.floor(s / 60) + "m " + two(s % 60) + "s";
  }
  function clock(s) {
    expectation(Number.isInteger(s) && s >= 0 && s < 86400, "Unexpected time");
    return [Math.floor(s/3600), Math.floor(s/60)%60, s%60].map(two).join(":");
  }
  function viewOrder(v) { return (v & 1) ? [1,0] : [0,1]; }
  function alias(v, index) { return "AB"[index ^ (v >> 1)]; }
  function decode(labels, v) {
    expectation(/^[AB]{4}$/.test(labels) && Number.isInteger(v) && v>=0 && v<4, "Unknown display");
    return (labels[v] === "A" ? 0 : 1) ^ (v >> 1);
  }
  function pattern(labels) {
    const idx = titles.map((s,v) => decode(labels,v));
    if (new Set(idx).size === 1) return "train";
    if (new Set(labels).size === 1) return "letter";
    if (new Set(idx.map((x,v) => x ^ (v & 1))).size === 1) return "row";
    return "mixed";
  }
  function shifted(rides, base) {
    return rides.map(r => ({
      leave: clock(30600 + (r.etd ?? r.dep) - base),
      arrive: clock(30600 + (r.eta ?? r.arr) - base)
    }));
  }
  function prompt(table, v) {
    const lines = viewOrder(v).map(i => alias(v, i) + " leaves Pier at " + table[i].leave +
      " and arrives at Hill at " + table[i].arrive + ".");
    return [question,...lines].join("\n");
  }
  function winner(times) { return Number(times[1] < times[0]); }
  const status = (old, changed, loss) => {
    if (!loss) return "unresolved";
    if (old === changed) return "unchanged";
    if (loss[old] > loss[changed]) return "helped";
    if (loss[old] < loss[changed]) return "hurt";
    return "tie";
  };
  function inspect(payload, key, model) {
    const {board,picks,results,links} = payload;
    const race = board.races.find(r => r.id === key);
    const record = picks.runs.find(r => r.key === key && r.model === model);
    expectation(race && record && links.batch === picks.batch, "Missing recorded pair");
    const rides = [race.left,race.right].map(id => board.offers.find(r => r.id === id));
    const facts = [race.left,race.right].map(id => results.facts[id]);
    const table = shifted(rides,moment(board.start));
    const scores = results.scores[key], loss = scores.loss;
    const linked = links.links[record.trace];
    const controls = picks.controls[key];
    const proposal = decode(record.labels,0), pick = winner(table.map(t=>t.arrive));
    expectation(record.root === linked[2] && record.root === record.spans.agent[0], "Broken span link");
    expectation(record.choice === pick && controls.clock === pick &&
      pattern(record.labels) === record.pattern && record.proposed === proposal &&
      record.revised === (pick !== proposal), "Board decision mismatch");
    const sealed = moment(results.seal.createdAt);
    const check = lossesAt(rides, facts, sealed);
    const observed = check !== null;
    expectation(observed === (scores.status === "observed"), "Unverified timing");
    if (observed) expectation(check.every((cost,i) => cost === loss[i]), "Arrival mismatch");
    else expectation(loss === null, "Expected an unresolved pair");
    const effect = status(proposal, pick, loss);
    const arrivals = rides.map(r=>r.eta ?? r.arr);
    const gap = Math.abs(arrivals[0]-arrivals[1]);
    const study = answerStudy(payload,key,table,loss);
    return {key,board,picks,results,links,race,rides,record,facts,table,scores,loss,linked,study,
            controls,proposal,pick,sealed,observed,effect,gap};
  }
  // Use each public timestamp independently. A punctual kiosk never rescues a late model.
  function lossesAt(rides, facts, sealed) {
    if (!Number.isFinite(sealed) || !facts.every((f,i) => f?.status === "observed" &&
        f.left < f.reached && Math.min(rides[i].dep,f.left) > sealed)) return null;
    const earliest = Math.min(...facts.map(f=>f.reached));
    return facts.map(f=>f.reached-earliest);
  }
  const arms = ["letter","time","free"];
  function answerPrompt(table,v,arm) {
    const verb = arm === "letter" ? "train" : "time";
    const instruction = arm === "letter" ?
      "Write the letter of the earlier of the two arrivals, nothing else." :
      "Write the earlier of the two times, nothing else.";
    const lines = viewOrder(v).map(i=>alias(v,i)+" arrives at "+table[i].arrive+".");
    return instruction+"\n\n"+lines.join("\n")+"\nThe earlier "+verb+" is";
  }
  function match(table, v, arm, r) {
    if (r.finish !== "stop") return null;
    let value = r.text;
    if (arm === "free") {
      const times = value.match(/(?<!\d)(?:[01]\d|2[0-3]):[0-5]\d:[0-5]\d(?!\d)/g);
      if (times?.length !== 1) return null;
      value=times[0];
    } else if (!r.margin) return null;
    const hits = viewOrder(v).filter(i=>(arm==="letter" ? alias(v,i) : table[i].arrive) === value);
    return hits.length===1 ? hits[0] : null;
  }
  function answerStudy(payload,key,table,loss) {
    if (!payload.answers) return null;
    const rows=payload.answers.runs.filter(r=>r.key===key);
    expectation(rows.length===3,"Wrong trial count");
    return Object.fromEntries(arms.map(arm=>{
      const record=rows.find(r=>r.arm===arm);
      expectation(record && record.replies.length===4,"Missing trial");
      const choices=record.replies.map((r,v)=>match(table,v,arm,r));
      expectation(choices.every((c,v)=>c===record.picks[v]),"Incorrect time match");
      const hits=choices.map(i=>i!==null && loss?.[i]===0);
      return [arm,{record,choices,hits}];
    }));
  }
  function filtered(entry, index, route, kind) {
    if (route && entry.route !== route) return false;
    if (!kind) return true;
    if (kind === "unconfirmed") return !entry.cost;
    if (kind === "wrong") return !!(entry.cost && entry.cost[entry.pick]);
    if ("+-".includes(kind)) return entry.e[index] === kind;
    return entry.p[index] === kind;
  }
  function search(map, query) {
    const key = query.trim().toLowerCase();
    expectation(/^[0-9a-f]{6,32}$/.test(key),"Use at least six hexadecimal characters.");
    const hits = Object.keys(map).filter(t => t.startsWith(key));
    if (hits.length > 1) throw new Error("More than one match. Add another character.");
    expectation(hits.length === 1,"No forecast or settlement trace starts with that ID.");
    return map[hits[0]];
  }
  async function bytes(url, network, limit = 20000) {
    const controller = new AbortController();
    const timeout = setTimeout(()=>controller.abort(),limit);
    try {
      const result = await network(url, {credentials:"omit", referrerPolicy:"no-referrer",
        redirect:"error", signal:controller.signal});
      if (!result.ok) {
        if ((result.status===403 || result.status===429) && url.startsWith(action) &&
            result.headers?.get("x-ratelimit-remaining")==="0") {
          const reset=Number(result.headers.get("x-ratelimit-reset"))*1000;
          const error=new Error("GitHub request limit reached.");
          error.limit=true;
          if (reset>Date.now() && Number.isFinite(new Date(reset).getTime())) error.reset=reset;
          throw error;
        }
        throw new Error("HTTP " + result.status);
      }
      return await result.arrayBuffer();
    } finally {
      clearTimeout(timeout);
    }
  }
  async function sha256(buffer, crypto) {
    const hash = await crypto.subtle.digest("SHA-256", buffer);
    return Array.from(new Uint8Array(hash),x=>x.toString(16).padStart(2,"0")).join("");
  }
  function parse(buf) { return JSON.parse(new TextDecoder().decode(buf)); }
  async function load(s, entry, network, crypto) {
    const evening = /^e[12]$/.test(s);
    expectation(validWave(s) || evening, "Unknown window");
    const payload = {};
    const canHash = !!crypto?.subtle;
    const files = evening ? ["board","picks","results"] : ["board","picks","results","links"];
    if (entry.hashes.answers) files.push("answers");
    await Promise.all(files.map(async name=>{
      const buf = await bytes("rail/"+s+"-"+name+".json",network);
      if (canHash) expectation(await sha256(buf,crypto) === entry.hashes[name], "Receipt hash mismatch");
      payload[name] = parse(buf);
      expectation(payload[name].wave === s, "Wrong window");
    }));
    expectation(payload.picks.source === entry.hashes.board && payload.results.picks === entry.hashes.picks &&
      payload.results.seal.headSha === entry.proof.headSha &&
      payload.results.seal.createdAt === entry.proof.createdAt, "Inconsistent seal");
    if (payload.answers) expectation(payload.answers.source === entry.hashes.board,"Different trial board");
    return payload;
  }
  async function verify(s, entry, network, crypto) {
    const proof = entry.proof;
    expectation((validWave(s) || /^e[12]$/.test(s) || /^m[1-6]$/.test(s)) && proof.wave === s && /^[0-9a-f]{40}$/.test(proof.headSha)
      && Number.isSafeInteger(proof.databaseId), "Invalid receipt");
    expectation(crypto?.subtle, "Use a secure connection for SHA-256 checks.");
    const files = entry.hashes.kiosk ? ["board","kiosk"] : (entry.hashes.answers ? ["board","picks","answers"] : ["board","picks"]);
    const remote = parse(await bytes(action + proof.databaseId,network));
    expectation(remote.id === proof.databaseId && remote.head_sha === proof.headSha &&
      remote.created_at === proof.createdAt && remote.repository?.full_name === project &&
      remote.html_url === proof.url && remote.conclusion === "success", "GitHub receipt differs");
    const [boardHash,picksHash,answersHash] = await Promise.all(files.map(async name =>
      sha256(await bytes(raw + "/" + proof.headSha + "/evidence/rail/" + s + "-" + name + ".json",network),crypto)));
    expectation(boardHash === entry.hashes.board && picksHash === (entry.hashes.kiosk ?? entry.hashes.picks),
      "Committed file hash differs");
    expectation(answersHash === entry.hashes.answers, "Answer file hash differs");
    return {at:remote.created_at,commit:remote.head_sha,boardHash,picksHash,answersHash};
  }
  // Reconstruct the evening comparison from the actual menu replies and branch scores.
  function opposite({board,picks,results}, key) {
    const run=picks.runs.find(r=>r.key===key), race=board.races.find(r=>r.id===key);
    expectation(run && race && /^e[12]-\d{3}$/.test(key), "Missing evening board");
    const rides=[race.left,race.right].map(id=>board.offers.find(r=>r.id===id));
    const facts=rides.map(r=>results.facts[r.id]);
    const table=shifted(rides,moment(board.start));
    const loss=lossesAt(rides,facts,moment(results.seal.createdAt));
    expectation(JSON.stringify(loss)===JSON.stringify(results.scores[key].loss),"Timed outcome mismatch");
    const presentations=titles.map((_,v)=>{
      const byTask={};
      for (const name of ["original","earlier","later"]) {
        const reply=run.replies[name+"."+stages[v]];
        const answers=viewOrder(v).map(i=>table[i].arrive);
        let id=null;
        if (name==="original") {
          expectation(/^[AB]$/.test(reply.text),"Invalid letter reply");
          id="AB".indexOf(reply.text)^(v>>1);
        } else {
          expectation(answers.includes(reply.text) &&
            (reply.margin===null)===(answers[0]===answers[1]),"Unmatched time");
          if(reply.margin && reply.finish==="stop"){
            const row=Number(reply.margin<0);
            expectation(answers[row]===reply.text,"Contradictory time");
            id=viewOrder(v)[row];
          }
        }
        expectation(run.picks[name][v]===id,"Different train in the receipt");
        byTask[name]={reply,id};
      }
      const a=byTask.earlier,b=byTask.later;
      const net=a.id===null||b.id===null ? null : a.reply.margin-b.reply.margin;
      const contrast=net ? viewOrder(v)[Number(net<0)] : null;
      expectation(contrast===run.picks.contrast[v],"Different contrast answer");
      return {...byTask,net,contrast};
    });
    return {rides,table,facts,loss,run,presentations};
  }
  const api = {opposite,lossesAt,arms,answerPrompt,match,answerStudy,titles,stages,question,instruction,github,validWave,frequency,code,moment,initial,seconds,clock,
    viewOrder,alias,decode,pattern,shifted,prompt,inspect,filtered,search,load,verify,sha256};
  if (typeof module !== "undefined" && module.exports) module.exports=api;
  else host.NightlineReplay=api;
})(typeof window === "undefined" ? null : window);
