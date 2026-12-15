// Optional, offline DOM tests. No browser, live site, network or Sentry account.
"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const {JSDOM, VirtualConsole} = require("jsdom");
const source = name => fs.readFileSync(path.join(__dirname, "docs", name), "utf8");
const recording = JSON.parse(source("pairs.json"));
const timetable = JSON.parse(source("metro.json"));

async function page(name, hash = "") {
  const errors = [];
  const vc = new VirtualConsole();
  vc.on("jsdomError", e => errors.push(e.message));
  const dom = new JSDOM(source(name + ".html"), {
    runScripts:"outside-only", url:"https://example.invalid/" + name + ".html" + hash, virtualConsole:vc
  });
  const w = dom.window, doc = w.document, requests = [];
  const id = key => doc.getElementById(key);
  w.matchMedia = () => ({matches:false});
  w.requestAnimationFrame = f => f();
  w.HTMLElement.prototype.scrollIntoView = () => {};
  w.fetch = async (file, options) => {
    requests.push(file);
    assert.equal(options.credentials, "omit");
    assert(!options.body && !options.method);
    assert(["pairs.json","intent.json","metro.json"].includes(file));
    return {ok:true, json:async () => JSON.parse(source(file))};
  };
  for (const tag of doc.querySelectorAll("script[src]")) {
    w.eval(source(tag.getAttribute("src")));
  }
  await new Promise(resolve => setImmediate(resolve));
  function change(key, value, event = "change") {
    const el = id(key);
    el.value = value;
    el.dispatchEvent(new w.Event(event, {bubbles:true}));
  }
  function finish() {
    assert.deepEqual(errors, []);
    assert.deepEqual(requests.sort(), ["intent.json", name === "metro" ? "metro.json" : "pairs.json"]);
    assert.equal(w.localStorage.length + w.sessionStorage.length, 0);
    w.close();
  }
  return {id, doc, w, change, finish};
}

async function groups() {
  const {id, doc, w, change, finish} = await page("tickets", "#roots");
  assert(!id("roots").hidden);
  const ids = new Set();
  for (const b of id("counts").querySelectorAll("button")) {
    const {arm, outcome} = b.dataset;
    const expected = recording.records.flatMap(q => recording.models
      .map(m => q.runs[m][arm]).filter(r => r.outcome === outcome).map(r => r.trace));
    assert.equal(+b.textContent, expected.length);
    b.click();
    assert(id("query").textContent.includes("nightline.variant:" + arm + " nightline.outcome:" + outcome));
    let i = 0;
    do {
      // Each entry should open the correct model and question in the comparison.
      for (const hit of id("hits").children) {
        const trace = expected[i++];
        assert(hit.textContent.includes(trace.slice(0,8)));
        hit.click();
        assert(id("wire").children[arm === "scope" ? 1 : 0].textContent.includes(trace));
        assert.equal(w.location.hash, "#inspect");
        assert(!ids.has(trace));
        ids.add(trace);
      }
      if (id("later").disabled) break;
      id("later").click();
    } while (i < expected.length);
    assert.equal(i, expected.length);
    if (!id("earlier").disabled) id("earlier").click();
  }
  assert.equal(ids.size, 864);
  for (const [choice, count] of [["yes",603],["no",261],["any",864]]) {
    doc.querySelector('[data-tool="' + choice + '"]').click();
    assert.equal(id("found").textContent, count + " traces");
    if (choice !== "any") {
      assert(id("query").textContent.includes("tags[nightline.called,boolean]:" + (choice === "yes")));
    }
  }
  for (const trace of ids) {
    change("find-trace", trace.slice(0,8).toUpperCase(), "input");
    assert.equal(id("found").textContent, "1 trace");
    assert(id("hits").textContent.includes(trace.slice(0,8)));
  }
  change("find-trace", "not-a-trace", "input");
  assert.equal(id("found").textContent, "0 traces");
  assert(!w.location.href.includes("not-a-trace"));
  id("clear-filter").click();
  assert.equal(id("found").textContent, "864 traces");
  finish();
  console.log(ids.size, "unique trace IDs in ten groups, all searchable by prefix.");
}

async function probe() {
  const {id, w, change, finish} = await page("metro");
  const input = value => change("question-box", value, "input");
  assert.equal(id("probe-old").textContent, "05:00");
  assert.equal(id("probe-fixed").textContent, "00:04");
  assert.equal(id("sum-later").textContent, "17 min");
  id("seek").click();
  assert.equal(id("probe-clock").textContent, "00:17");
  assert.equal(id("probe-old").className, "agree");
  assert.equal(id("local-clock").value, "00:00");
  id("return-probe").click();
  assert.equal(id("probe-clock").textContent, "00:00");
  change("local-clock", "12:00");
  let checked = 0, switchedDays = 0;
  for (const p of timetable.platforms) {
    change("station", p.name);
    change("probe-board", p.id);
    const receipt = id("ticket").textContent;
    for (let d = 0; d < 7; d++) {
      change("probe-day", d);
      change("probe-minute", 720, "input");
      assert.equal(id("probe-old").className, "agree");
      id("seek").click();
      if (+id("probe-day").value !== d) switchedDays++;
      assert.equal(id("probe-board").value, p.id);
      assert(["later","missing"].includes(id("probe-old").className));
      assert(id("probe-proof").textContent.includes("listed at"));
      const displayed = id("probe-board").selectedOptions[0].text.split(" → ")[1];
      assert(id("probe-proof").textContent.includes("to " + displayed + " is listed at"));
      id("seek").click();
      assert.equal(id("probe-old").className, "agree");
      assert.equal(id("ticket").textContent, receipt);
      checked++;
    }
  }
  assert.equal(checked, 840);
  assert.equal(switchedDays, 7);
  for (const [q, link] of [
    ["What is the next metro from Rihour?", "after-midnight"],
    ["Quel est le prix d’un ticket ?", "3b19c2d3"],
    ["How much is a parking ticket?", "f8af2868"],
    ["Next train from Rihour or Wazemmes?", "f662fd5b"]
  ]) {
    input(q);
    assert(!id("stale").hidden);
    id("ask").click();
    assert(id("stale").hidden);
    assert(id("fixture-link").href.includes(link));
    assert.equal(id("audit").hidden, link !== "after-midnight");
    assert(!w.location.search && !id("fixture-link").href.includes("Rihour"));
  }
  finish();
  console.log(checked, "boarding point and day choices. Seven needed a different date to show a miss.");
}

(async () => {await groups(); await probe();})().catch(e => {console.error(e); process.exitCode = 1;});
