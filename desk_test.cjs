// Check the exact local browser classifier and the two schedule implementations.
"use strict";
const assert = require("node:assert/strict");
const desk = require("./docs/dispatch.js");
const small = require("./docs/intent.json");
const data = require("./docs/metro.json");
const aliases = desk.stations(data);
const names = new Set(data.platforms.map(p => p.name));
assert.equal(names.size, 60);
assert.equal(data.platforms.length, 120);
const examples = [
  ["When is the next train from $?", "NEXT"],
  ["How much is a ticket at $?", "FARE"],
  ["Prochain métro à $ ?", "NEXT"],
  ["Quel est le prix du ticket à $ ?", "FARE"],
  ["What would a parking ticket cost me at $?", "ASK"],
  ["When is the last train at $?", "ASK"],
  ["Quand passe le prochain métro à $ ?", "NEXT"],
  ["How much for a ticket from $ to Paris?", "ASK"],
  ["When does the next train leave $?", "NEXT"],
  ["Next train from $ or Quay?", "ASK"],
  ["What is the next metro from $?", "NEXT"],
  ["At what time is the next train from $?", "NEXT"],
  ["What is the next train at $?", "NEXT"],
  ["Quel est le prix d’un ticket à $ ?", "FARE"],
  ["Quel est le prix d'un billet à $ ?", "FARE"],
  ["Je voudrais connaître l’heure du prochain métro à $ ?", "NEXT"],
  ["Quand est-ce que le prochain métro passe à $ ?", "NEXT"],
  ["Pouvez-vous me donner le prix d'un ticket à $ ?", "FARE"],
  ["What is the next metro from $ to Paris?", "ASK"],
  ["Quel est le prix d'un ticket de bus à $ ?", "ASK"]
];
for (const name of names) for (const [template, label] of examples) {
  const question = template.replace("$", name);
  const r = desk.metro(small, aliases, question, "Rihour");
  assert.equal(r.label, label, question);
  if (label !== "ASK") assert.equal(r.station, name, question);
}
for (const request of ["Next train from Tokyo?", "Next train to Wazemmes?", "Train from Rihour to Lille Flandres?",
  "Next train from Lille to Paris?", "When is the next train from Rihour at 11:45?",
  "What does a train ticket for two cost?", "Next train at 4 Cantons Gardens?", "Next train from Quay?",
  "What is the next metro from London?", "Quel est le prix d'un ticket à Paris ?",
  "At what time is the last train?", "What is the next metro at Rihour Gardens?",
  "Where is the next bus?", "Is there a refund at Rihour?", "", "Rihour", "<script>Next train</script>"]) {
  assert.equal(desk.metro(small, aliases, request, "Rihour").label, "ASK", request);
}
for (const q of require("./docs/pairs.json").records) {
  const reply = desk.fictional(small, q.question);
  assert.equal(reply.label === "ASK" ? null : reply.label+" "+reply.station, q.local);
}
const board = data.platforms.find(p => p.id === "4CA099");
assert.equal(desk.next(data, board, 0, 0).at, 240);
assert.equal(desk.next(data, board, 0, 0, true).at, 18000);
assert.equal(desk.next(data, board, 0, 4).wait, 0);
assert(desk.next(data, board, 0, 5).at > 240);
assert.equal(desk.next(data, board, 0, 0).service, -1);
assert.throws(() => desk.next(data, board, 7, 1));
assert.throws(() => desk.next(data, board, 1, 1440));
console.log(names.size * examples.length, "station checks, 48 classifier comparisons and schedule edges passed.");
