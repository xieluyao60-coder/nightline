"use strict";

function explainTurn(c, row, calls, clock) {
  const tool = row.events[1];
  if ("cents" in tool) return "The fare uses one lookup in all three versions. There is no train to select.";
  const complete = clock.search(calls, tool.station,
    Date.parse(c.when.replace(" ", "T") + "Z"), false);
  if (!complete.length) return "No departure falls inside six hours. NONE is a valid answer for this empty window.";
  if (tool.departures[0]?.train !== complete[0].train) {
    const first = complete[0];
    return "The first error is in NEXT. It never opened " + first.service_day + ", the file with " +
      first.train + " at " + first.clock + "." +
      (row.choice === "INVALID" ? " The selector also returned “" + row.events[2].text + "”, which failed validation." : "");
  }
  if (row.choice === "INVALID") {
    return "NEXT got it right. The second model call copied “" + row.events[2].text +
      "” from the clock. That is not a valid train code. The direct version reads the first row.";
  }
  if (row.mode === "direct") {
    return "The rows are already sorted. Reading the first train code avoids the second prompt and a chance to misread the time.";
  }
  return "The right train is already first in the tool’s output. The selector spent " +
    (row.events[2].input + row.events[2].output) + " tokens repeating it.";
}

if (typeof module !== "undefined" && module.exports) module.exports = explainTurn;
