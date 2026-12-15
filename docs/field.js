"use strict";

(() => {
  const get = id => document.getElementById(id);
  const range = get("minute-slider");
  const pad = n => String(n).padStart(2, "0");
  const fmt = n => n.toLocaleString("en-US");
  const plot = get("plot");
  const buttons = [...document.querySelectorAll("button[data-hour]")];
  let hour = "0", data;
  const time = i => pad(hour) + ":" + pad(i);

  function select() {
    const index = Number(range.value);
    const slot = data.minutes[hour][index];
    const lost = slot.later + slot.missing;
    [...plot.children].forEach((col, i) => col.classList.toggle("selected", i === index));
    range.style.setProperty("--filled", (index/59 * 100) + "%");
    range.setAttribute("aria-valuetext", time(index) + ", " + lost + " misses out of " + slot.total);
    get("chosen-time").textContent = time(index);
    get("same-time").textContent = slot.right;
    get("too-late").textContent = slot.later;
    get("no-result").textContent = slot.missing;
    let note = lost ? lost + " of " + slot.total + " checks missed the next train." :
                      "Both lookups found the same departure on all " + slot.total + " checks.";
    if (slot.later) {
      const extra = slot.median_seconds;
      const h = Math.floor(extra/3600);
      const min = Math.floor((extra%3600)/60);
      const sec = extra%60;
      note += " Among later answers, the median gap was " + (h ? h + "h " : "") + min + "m " + sec + "s.";
    }
    get("field-note").textContent = note;
  }
  function draw() {
    for (const b of buttons) b.setAttribute("aria-pressed", String(b.dataset.hour === hour));
    const sample = data.totals[hour];
    const misses = sample.missing + sample.later;
    get("hour-result").textContent = time(0) + "–" + time(59) + "  ·  " + fmt(misses) + " misses in " +
      fmt(sample.total) + " checks (" + (misses/sample.total*100).toFixed(2) + "%)";
    plot.replaceChildren(...data.minutes[hour].map((slot,i) => {
      const col = document.createElement("div");
      col.title = time(i) + "  ·  " + (slot.later + slot.missing) + " misses";
      for (const k of ["missing","later","right"]) {
        const segment = document.createElement("i");
        segment.className = k;
        segment.style.height = (100*slot[k]/slot.total) + "%";
        col.append(segment);
      }
      col.onclick = () => {range.value = i; select();};
      return col;
    }));
    get("minutes").replaceChildren(...[0,15,30,45,59].map(i => {
      const label = document.createElement("span");
      label.textContent = time(i);
      return label;
    }));
    select();
  }
  fetch("lille.json").then(resp => resp.json()).then(payload => {
    data = payload;
    for (const b of buttons) b.onclick = () => {
      hour = b.dataset.hour;
      range.value = hour === "23" ? 59 : 0;
      draw();
    };
    range.oninput = select;
    draw();
    get("field-status").hidden = true;
    get("field-results").hidden = false;
  }).catch(() => {
    get("field-status").textContent = "Could not load the minute counts. Try the published data link below.";
  });
})();
