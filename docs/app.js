"use strict";

const el = id => document.getElementById(id);
const modes = ["calendar", "merged", "direct"];
const titles = {calendar: "Calendar", merged: "Merged", direct: "Direct"};
const text = (tag, value, className) => {
  const node = document.createElement(tag);
  if (className) node.className = className;
  node.textContent = value;
  return node;
};

// This control only recomputes the timetable. It never changes the measured rows.
function showTrain(id, row, now) {
  const card = el(id);
  const wait = (row.at - now) / railClock.minute;
  card.querySelector("b").textContent = railClock.time(row.at);
  card.querySelector("strong").textContent = row.train;
  card.querySelector(".wait").textContent = wait === 0 ? "Due now" : wait + " min";
  card.querySelector("p").textContent = railClock.shortDay(row.origin) + " · " + row.clock + " in the file";
}
function refreshBoard() {
  const offset = Number(el("slider").value);
  const now = Date.UTC(2026, 11, 18) + offset * railClock.minute;
  const [old] = railClock.search(nightline.calls, "PIER", now, true);
  const [fixed] = railClock.search(nightline.calls, "PIER", now, false);
  const delta = (old.at - fixed.at) / railClock.minute;
  el("clocktime").textContent = railClock.time(now);
  el("day").textContent = railClock.shortDay(now);
  el("slider").setAttribute("aria-valuetext", railClock.shortDay(now) + " at " + railClock.time(now));
  el("slider").style.setProperty("--filled", (offset + 20) + "%");
  document.querySelectorAll("[data-minute]").forEach(button => {
    button.setAttribute("aria-pressed", String(Number(button.dataset.minute) === offset));
  });
  showTrain("old", old, now);
  showTrain("fixed", fixed, now);
  const match = nightline.cases.find(c => c.session === "pier" &&
    c.when === railClock.dateKey(now) + " " + railClock.time(now));
  el("follow").dataset.case = match ? match.key : "after-midnight";
  el("follow").textContent = "Inspect the " + (match ? railClock.time(now) : "00:04") + " run ↓";
  el("gap").textContent = delta ? delta + " min later" : "Same train";
  if (delta) {
    el("reason").textContent = "The " + railClock.time(fixed.at) +
      " departure belongs to the previous service day. That file calls it " + fixed.clock + ".";
  } else {
    el("reason").textContent = offset < 0
      ? "Both searches can still see the 17th. Advance to midnight and the calendar version drops that file."
      : "Both late services from the 17th have left. Now LARK really is the next departure.";
  }
}
el("slider").addEventListener("input", refreshBoard);
document.querySelectorAll("[data-minute]").forEach(button => {
  button.addEventListener("click", () => {
    el("slider").value = button.dataset.minute;
    refreshBoard();
  });
});
refreshBoard();

const labels = {
  "after-midnight": "Pier after midnight",
  "exact-match": "At departure time",
  "missed-it": "One minute late",
  "morning": "After both late trains",
  "two-dates": "Two service days",
  "overlap": "Overlapping files",
  "new-year": "New Year at Hill",
  "tomorrow": "Tomorrow’s first train",
  "closed": "An empty window",
  "ticket": "Ticket price"
};
const picker = el("case");
nightline.cases.forEach((c, i) => {
  picker.add(new Option(String(i + 1).padStart(2, "0") + " · " + labels[c.key], c.key));
});
const params = new URLSearchParams(location.search);
if (nightline.cases.some(c => c.key === params.get("case"))) picker.value = params.get("case");
let active = modes.includes(params.get("mode")) ? params.get("mode") : "calendar";

function detailText(c, row, event) {
  const tools = row.events[1];
  if (event.stage === "route") {
    const examples = nightline.prompts.examples.map((s, i) =>
      (i % 2 ? "Assistant  " : "User       ") + s).join("\n");
    return [nightline.prompts.route, "", examples, "User       " + c.question,
      "Assistant  " + event.text].join("\n");
  }
  if (event.stage === "select") {
    const input = tools.departures.map(r => r.train + " at " + r.at.slice(11)).join("\n") || "NONE";
    return [nightline.prompts.select, "", input, "", "Model returned  " + event.text,
      "Validated as    " + row.choice].join("\n");
  }
  if ("cents" in tools) return event.stage + "\nTicket price  " + tools.cents + " cents";
  const lines = tools.departures.map(r => r.train + "  " + r.service + " " +
    r.clock + "  →  " + r.at.replace("T", " "));
  return ["Station time  " + c.when, "Files opened  " + tools.service_days.join(", "),
    "", lines.join("\n") || "No departures in the window"].join("\n");
}

function interpret(c, row) {
  const tool = row.events[1];
  if ("cents" in tool) return "The fare uses one lookup in all three versions. There is no train to select.";
  const complete = railClock.search(nightline.calls, tool.station,
    Date.parse(c.when.replace(" ", "T") + "Z"), false);
  if (!complete.length) return "No departure falls inside six hours. NONE is a valid answer for this empty window.";
  if (tool.departures[0]?.train !== complete[0].train) {
    const first = complete[0];
    return "The first error is in NEXT. It never opened " + first.service + ", the file with " +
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

function renderEvent(c, row, event) {
  const li = document.createElement("li");
  const details = document.createElement("details");
  const summary = document.createElement("summary");
  const tool = "station" in event;
  const step = tool ? event.stage : event.stage === "route" ? "Qwen · route" : "Qwen · select";
  if (tool) li.className = "tool";
  details.open = row.choice === "INVALID" && c.key === "new-year" ? event.stage === "select" : tool;
  const track = text("span", "", "track");
  const bar = document.createElement("i");
  bar.style.left = (100 * event.offset / row.ms) + "%";
  bar.style.width = (100 * event.ms / row.ms) + "%";
  track.append(bar);
  summary.append(text("span", step), track,
    text("span", tool ? "tool" : (event.input + event.output) + " tok", "tokens"),
    text("span", event.ms.toFixed(2) + " ms", "elapsed"));
  const body = detailText(c, row, event) + (tool ? "" :
    "\n\nTokens  " + event.input + " in + " + event.output + " out");
  details.append(summary, text("pre", body));
  li.append(details);
  return li;
}

const buttons = modes.map(mode => {
  const button = document.createElement("button");
  button.addEventListener("click", () => {active = mode; render();});
  el("variants").append(button);
  return button;
});
function render() {
  const c = nightline.cases.find(c => c.key === picker.value);
  const rows = nightline.rows.filter(r => r.case === c.key);
  el("question").textContent = "“" + c.question + "”";
  el("expected").textContent = c.when + " · Expected " + c.expected;
  for (const [i, mode] of modes.entries()) {
    const row = rows.find(r => r.mode === mode);
    const ok = row.choice === c.expected;
    const button = buttons[i];
    button.setAttribute("aria-pressed", String(mode === active));
    const label = text("span", row.choice, "code " + (ok ? "hit" : "miss"));
    label.append(text("span", ok ? "✓ Correct" : "× Miss"));
    const meta = text("small", row.tokens + " tok ");
    meta.append(text("span", row.ms.toFixed(2) + " ms"));
    button.replaceChildren(text("strong", titles[mode]), label, meta);
  }
  const row = rows.find(r => r.mode === active);
  const tool = row.events[1];
  const train = tool.departures?.find(r => r.train === row.choice);
  const answer = train ? train.train + " departs " + train.at.replace("T", " ") :
    row.choice === "INVALID" ? "Could not validate a train code" :
    row.choice === "NONE" ? "No service in the next six hours" : row.choice;
  el("outcome").textContent = answer;
  el("identifier").textContent = "Trace " + row.id;
  el("events").replaceChildren(...row.events.map(e => renderEvent(c, row, e)));
  el("explanation").textContent = interpret(c, row);
}
picker.addEventListener("change", () => {
  active = picker.value === "new-year" ? "merged" : "calendar";
  render();
});
el("follow").addEventListener("click", () => {
  picker.value = el("follow").dataset.case;
  active = "calendar";
  render();
});
el("hill").addEventListener("click", () => {
  picker.value = "new-year";
  active = "merged";
  render();
  el("variants").scrollIntoView({block:"nearest"});
});
render();
