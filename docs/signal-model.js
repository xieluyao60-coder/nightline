/* Pure replay over the public SDK receipts. No network access or model execution. */
(function expose(global) {
  "use strict";
  const names = {
    "Qwen3-0.6B-4bit":"Qwen3 0.6B", "SmolLM2-135M-Instruct-8bit":"SmolLM2 135M",
    "SmolLM2-360M-Instruct-6bit":"SmolLM2 360M", "lille-130m-instruct-8bit":"Lille 130M",
    "Qwen2.5-0.5B-Instruct-4bit":"Qwen2.5 0.5B", "Qwen3.5-0.8B-4bit":"Qwen3.5 0.8B",
    "granite-4.0-h-1b-4bit":"Granite 4.0 H 1B", "h2o-danube2-1.8b-chat-4bit":"Danube2 1.8B",
    "Qwen3-1.7B-4bit":"Qwen3 1.7B"
  };
  const arms = {scope:"Scope", signal:"Signal", signal_v2:"Signal v2"};
  const families = {products:"Tickets & riders", amenities:"Other services", names:"Station names",
    limits:"Tool limits", context:"Context", speech:"Everyday speech"};
  const labels = {correct:"Correct", wrong:"Wrong tool", unanswered:"Missed answer",
    withheld:"Correct stop", false_call:"Unwanted call"};
  const reasons = {admit:"Within scope", in_scope:"Within scope", unknown_product:"Unknown item",
    clarify:"Multiple requests", several_stations:"Multiple stations", no_station:"No known station",
    tool_limit:"Outside tool limits", product:"Unsupported product", other_service:"Other service",
    outside_service:"Other service", destination:"Destination required", check_name:"Check station name",
    other_intent:"Different intent", uncertain:"Low classifier score", unclear:"Intent unclear"};
  const passed = r => r.outcome === "correct" || r.outcome === "withheld";
  const won = (pair, n, a) => pair.every(q => passed(q.runs[n][a]));
  const route = (row, mode) => {
    if (!row.action) return null;
    if (mode === "raw") return row.reply;
    if (mode === "final") return row.action;
    if (!["text","probe"].includes(mode)) throw Error("Invalid control");
    if (!row[mode]) return mode === "text" ? null : row.reply;
    return (row[mode] > 0 ? "NEXT " : "FARE ") + row.reply.split(" ")[1];
  };
  function build(data) {
    const models = data.models;
    if (new Set(models).size !== 9 || models.some(n => !names[n]) || data.records.length !== 144)
      throw Error("Missing questions or models");
    const stages = Object.keys(arms).filter(k => data.records[0].runs[models[0]][k]);
    const end = stages.at(-1);
    const pairs = [], traces = new Map(), changes = [], failures = [], revised = [];
    const totals = Object.fromEntries(stages.map(a => [a, {wins:0, unanimous:0, tokens:0, calls:0,
      correct:0, withheld:0, false_call:0, unanswered:0, wrong:0}]));
    for (let i = 0; i < data.records.length; i += 2) {
      const pair = data.records.slice(i, i+2);
      if (pair[0].pair !== pair[1].pair || !pair[0].target || pair[1].target) throw Error("Bad pair");
      const index = pairs.push(pair) - 1;
      for (const a of stages) {
        const tally = totals[a];
        let wins = 0;
        for (const n of models) {
          for (const [side,q] of pair.entries()) {
            const r = q.runs[n][a];
            if (!labels[r.outcome] || traces.has(r.trace)) throw Error("Incomplete record");
            const pick = {index, n, side, a};
            traces.set(r.trace, pick);
            tally.tokens += r.input + r.output;
            tally.calls += Number(Boolean(r.action));
            tally[r.outcome]++;
            if (a === end) {
              if (!passed(r)) failures.push(pick);
              if (r.reply !== r.action) revised.push(pick);
              if (passed(r) && !passed(q.runs[n][stages.at(-2)])) changes.push(pick);
            }
          }
          wins += Number(won(pair,n,a));
        }
        tally.wins += wins;
        tally.unanimous += Number(wins === models.length);
      }
    }
    const scores = models.map(n => {
      const values = Object.fromEntries(stages.map(a => [a,pairs.filter(p => won(p,n,a)).length]));
      for (const mode of ["raw","text","probe"]) {
        values[mode] = pairs.filter(pair => pair.every(q => route(q.runs[n][end],mode) === q.target)).length;
      }
      return {n,...values};
    });
    const find = prefix => {
      if (!/^[a-f0-9]{6,32}$/i.test(prefix)) return null;
      const results = [...traces.keys()].filter(t => t.startsWith(prefix.toLowerCase()));
      return results.length === 1 ? traces.get(results[0]) : null;
    };
    return {models, batch:data.batch, end, stages, scores, pairs, traces, totals, changes, failures, revised, find};
  }
  const api = {build, names, arms, families, labels, reasons, passed, won, route};
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else global.SignalReplay = api;
})(globalThis);
