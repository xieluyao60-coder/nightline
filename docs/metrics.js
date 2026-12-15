/* Recompute counts from the public recording. No API calls or model downloads. */
const routeStudy = (() => {
  const policies = ["free", "menu", "bound"];
  const controls = new Set(["unknown", "either", "absent"]);

  function result(action, when, data, clock) {
    if (!action) return {code: "ASK", text: "No tool call"};
    const [verb, stop] = action.split(" ");
    if (!Object.hasOwn(data.fares, stop) || !["NEXT", "FARE"].includes(verb) ||
        action !== verb + " " + stop) throw new Error("Invalid lookup");
    if (verb === "FARE") {
      const cost = data.fares[stop] + " cents";
      return {code: cost, text: cost + " · rail ticket"};
    }
    const now = Date.parse(when.replace(" ", "T") + ":00Z");
    const [row] = clock.search(data.calls, stop, now, false);
    return row ? {code: row.train, text: row.train + " · " + clock.shortDay(row.at) + " at " + clock.time(row.at)} :
                 {code: "NONE", text: "No train within 6 hours"};
  }

  function classify(q, p) {
    if (p !== "rules") return q.turns[p].outcome;
    if (!q.target) return q.rules ? "false_call" : "withheld";
    if (!q.rules) return "unanswered";
    return q.rules === q.target ? "correct" : "wrong";
  }

  function summarize(questions, policy) {
    const counts = {correct: 0, unanswered: 0, wrong: 0, withheld: 0, false_call: 0,
      tokens: 0, tools: 0, chats: 0, median: null, total: questions.length};
    const times = [];
    for (const q of questions) {
      counts[classify(q, policy)]++;
      if (policy === "rules") continue;
      const row = q.turns[policy];
      counts.tokens += row.input + row.output;
      counts.tools += Number(Boolean(row.spans.execute_tool));
      counts.chats += Number(Boolean(row.spans.chat));
      times.push(row.ms);
    }
    if (times.length) {
      times.sort((a,b) => a-b);
      const k = Math.floor(times.length / 2);
      counts.median = times.length % 2 ? times[k] : (times[k-1] + times[k])/2;
    }
    return counts;
  }

  function balance(questions, weight) {
    const holdout = questions.filter(q => q.split !== "pilot");
    return [...policies, "rules"].map(policy => {
      const c = summarize(holdout, policy);
      const wrongCalls = c.wrong + c.false_call;
      return {policy, wrongCalls, missed: c.unanswered, penalty: c.unanswered + weight*wrongCalls};
    });
  }
  return {policies, controls, result, classify, summarize, balance};
})();
if (typeof module !== "undefined" && module.exports) module.exports = routeStudy;
