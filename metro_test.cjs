// Exercise the exact JavaScript lookup distributed to visitors. No browser or network.
"use strict";
const crypto = require("node:crypto");
const assert = require("node:assert/strict");
const {next, auditDay} = require("./docs/dispatch.js");
const data = require("./docs/metro.json");
const hash = crypto.createHash("sha256");
let comparisons = 0, empty = 0, later = 0, missing = 0;
const buffer = Buffer.alloc(8);
for (const board of data.platforms) {
  let boardMisses = 0;
  for (let day = 0; day < 7; day++) {
    const {ranges, counts} = auditDay(data, board, day);
    assert.equal(ranges[0].start, 0);
    assert.equal(ranges.at(-1).end, 1440);
    let selected = 0;
    for (let m = 0; m < 1440; m++) {
      const a = next(data, board, day, m), b = next(data, board, day, m, true);
      if (m === ranges[selected].end) {
        selected++;
        assert.equal(ranges[selected].start, m);
        assert.notEqual(ranges[selected].state, ranges[selected-1].state);
      }
      const outcome = !b && a ? "missing" : b && a && b.at > a.at ? "later" : "agree";
      assert.equal(ranges[selected].state, outcome);
      counts[outcome]--;
      if (outcome !== "agree") boardMisses++;
      if (!a) empty++;
      else if (!b) missing++;
      else if (b.at > a.at) later++;
      buffer.writeInt32LE(a?.at ?? -1, 0);
      buffer.writeInt32LE(b?.at ?? -1, 4);
      hash.update(buffer);
      comparisons++;
    }
    assert.deepEqual(counts, {agree:0, later:0, missing:0});
  }
  assert(boardMisses > 0, "A matching and a missed train must be reachable for " + board.id);
  assert(boardMisses < 10080);
}
console.log(JSON.stringify({comparisons, empty, later, missing, sha256: hash.digest("hex")}));
