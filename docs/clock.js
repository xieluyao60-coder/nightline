/* Fixed-offset fixture. Use UTC arithmetic to keep the visitor's timezone out of the clock. */
const railClock = (() => {
  const minute = 60_000;
  const day = 1440 * minute;
  const dateKey = ms => new Date(ms).toISOString().slice(0, 10);
  const time = ms => new Date(ms).toISOString().slice(11, 16);
  const shortDay = ms => new Date(ms).toLocaleDateString("en-GB", {
    timeZone: "UTC", day: "numeric", month: "short"
  });

  function departure(call) {
    const [hours, minutes] = call.clock.split(":").map(Number);
    if (hours < 0 || hours >= 48 || minutes < 0 || minutes >= 60) {
      throw new RangeError("Clock outside the demo's service-day bound");
    }
    const origin = Date.parse(call.service_day + "T00:00Z");
    return {...call, at: origin + (60 * hours + minutes) * minute, origin};
  }

  function search(calls, station, now, calendarOnly) {
    const end = now + 360 * minute;
    const firstDay = dateKey(calendarOnly ? now : now - day);
    const lastDay = dateKey(calendarOnly ? now : end);
    return calls.filter(row => row.station === station &&
      firstDay <= row.service_day && row.service_day <= lastDay)
      .map(departure)
      .filter(row => now <= row.at && row.at <= end)
      .sort((a, b) => (a.at - b.at) || a.train.localeCompare(b.train, "en"));
  }
  return {dateKey, time, shortDay, minute, search};
})();

if (typeof module !== "undefined" && module.exports) module.exports = railClock;
