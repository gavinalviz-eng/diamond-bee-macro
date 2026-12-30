import { act } from "../api.js";
import { card, el, facts } from "../components/dom.js";

const NS = "http://www.w3.org/2000/svg";
const short = (v) => Intl.NumberFormat("en", { notation: "compact", maximumFractionDigits: 2 }).format(v);

/** Honey over the last day: one line, with the lowest and highest value beside it. */
function graph(readings) {
  const [w, h] = [600, 160];
  const t = readings.map((p) => p[0]);
  const v = readings.map((p) => p[1]);
  const [t0, t1, low, high] = [t[0], t.at(-1), Math.min(...v), Math.max(...v)];
  const path = readings.map(([a, b], i) => `${i ? "L" : "M"}${((a - t0) / Math.max(1, t1 - t0) * w).toFixed(1)} `
    + `${(h - 4 - (b - low) / Math.max(1, high - low) * (h - 8)).toFixed(1)}`).join("");
  const svg = document.createElementNS(NS, "svg");
  svg.setAttribute("viewBox", `0 0 ${w} ${h}`);
  svg.setAttribute("preserveAspectRatio", "none");
  svg.setAttribute("role", "img");
  svg.setAttribute("aria-label", `Honey from ${short(v[0])} to ${short(v.at(-1))}`);
  const line = document.createElementNS(NS, "path");
  line.setAttribute("d", path);
  svg.append(line);
  const time = (s) => new Date(s * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  return el("div", { class: "graph" }, svg,
    el("div", { class: "muted small ends" }, el("span", {}, time(t0)), el("span", {}, `${short(low)} to ${short(high)}`),
      el("span", {}, time(t1))));
}

export function overview(page) {
  const numbers = el("div", { class: "numbers" });
  const trips = el("ul", { class: "trips" });
  const log = el("div", { class: "log", tabIndex: 0, "aria-label": "Activity" });
  const honey = el("div");
  const now = el("div");
  let shown = null;
  let asked = 0;
  const redraw = async () => {
    asked = Date.now();
    const readings = await act("honey").catch(() => []);
    honey.replaceChildren(readings.length > 1 ? graph(readings)
      : el("p", { class: "muted small" }, "No readings yet. They come once a minute while the macro runs."));
  };
  page.append(el("div", { class: "stack" },
    card(null, null, numbers),
    card("Right now", null, now),
    card("Honey", null, honey),
    card("Next trips", null, trips),
    card("Activity", null, log)));

  return (state) => {
    if (Date.now() - asked > 60000) redraw();
    numbers.replaceChildren(...state.numbers.map(([label, value]) =>
      el("div", {}, el("span", { class: "muted small" }, label), el("strong", {}, value))));
    const s = state.seen;
    now.replaceChildren(!s ? el("p", { class: "muted small" }, "Shows your backpack, buffs and speed while the macro runs.")
      : facts([["Backpack", s.bag === null ? "Not read" : `${s.bag}%`], ["Walk speed", s.speed.toFixed(1)],
        ["Hive slot", s.slot ?? "Not found yet"],
        ["Buffs", s.buffs.map(([n, v]) => (v === 1 ? n : `${n} x${v}`)).join(", ") || "None seen"],
        ["Boosted fields", s.boosted.join(", ") || "None seen"]]));
    trips.replaceChildren(...(state.trips.length
      ? state.trips.map(([name, when]) => el("li", {}, name, el("span", { class: "muted" }, when)))
      : [el("li", { class: "muted" }, "No trips are turned on.")]));
    const text = state.log.join("\n") || "Nothing yet. Press Start or F1.";
    if (text !== shown) {
      // Follow new lines, unless you have scrolled up to read.
      const follow = shown === null || log.scrollHeight - log.scrollTop - log.clientHeight < 40;
      log.textContent = shown = text;
      if (follow) log.scrollTop = log.scrollHeight;
    }
  };
}
