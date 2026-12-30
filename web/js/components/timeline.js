// Three rows of planters. Drag one to change the order or row, drag its right end to change the hours.
import { button, el } from "./dom.js";

const STEP = 0.25;          // hours
let chosen = null;          // [row, place], kept across redraws

export function timeline(tracks, facts, owned, save) {
  const copy = () => tracks.map((row) => row.map((t) => ({ ...t })));
  // The scale fits the longest row, and at least 12 hours.
  const span = Math.max(12, ...tracks.map((row) => row.reduce((sum, t) => sum + t.hours, 0)));
  const lanes = [];
  const known = (name) => facts.planters.find((p) => p.name === name);
  // Rounded up, so it is fully grown.
  const full = (name, field) => Math.min(24, Math.ceil(known(name).in[field] / STEP) * STEP);
  const best = (name) => known(name).best[0] ?? Object.keys(facts.fields)[0];

  const clip = (t, r, i, start) => {
    const label = `${t.planter}, ${t.field}, ${t.hours} hours`;
    const node = el("button", { type: "button", class: "clip", title: label, "aria-label": label,
      style: `left:${100 * start / span}%;width:${100 * t.hours / span}%` },
    el("span", {}, t.planter), el("span", { class: "muted" }, `${t.field} · ${t.hours} h`), el("i"));
    if (chosen && chosen[0] === r && chosen[1] === i) node.classList.add("chosen");
    // Only for the keyboard: a click also follows every drag, and would save the old order again.
    node.addEventListener("click", (e) => { if (!e.detail) { chosen = [r, i]; save(copy()); } });
    node.addEventListener("pointerdown", (e) => drag(e, node, t, r, i));
    return node;
  };

  function drag(e, node, t, r, i) {
    const width = lanes[r].clientWidth;
    const resize = e.target.tagName === "I";
    const from = [e.clientX, e.clientY];
    let hours = t.hours;
    node.setPointerCapture(e.pointerId);
    const move = (m) => {
      const dx = m.clientX - from[0];
      if (resize) {
        hours = Math.min(24, Math.max(STEP, Math.round((t.hours + dx / width * span) / STEP) * STEP));
        node.style.width = `${100 * hours / span}%`;
      } else {
        node.style.transform = `translate(${dx}px, ${m.clientY - from[1]}px)`;
        node.style.zIndex = 1;
      }
    };
    const end = (m) => {
      node.removeEventListener("pointermove", move);
      node.removeEventListener("pointerup", end);
      node.removeEventListener("pointercancel", end);
      node.style.transform = "";
      if (m.type === "pointercancel") return;
      const next = copy();
      if (Math.hypot(m.clientX - from[0], m.clientY - from[1]) < 4) {
        chosen = [r, i];
      } else if (resize) {
        next[r][i].hours = hours;
        chosen = [r, i];
      } else {
        const to = lanes.findIndex((l) => { const b = l.getBoundingClientRect(); return m.clientY >= b.top && m.clientY <= b.bottom; });
        if (to < 0) return;
        const [moved] = next[r].splice(i, 1);
        const at = (m.clientX - lanes[to].getBoundingClientRect().left) / width * span;
        let place = 0;
        for (let sum = 0; place < next[to].length && sum + next[to][place].hours / 2 < at; place++) sum += next[to][place].hours;
        next[to].splice(place, 0, moved);
        chosen = [to, place];
      }
      save(next);
    };
    node.addEventListener("pointermove", move);
    node.addEventListener("pointerup", end);
    node.addEventListener("pointercancel", end);
  }

  const rows = tracks.map((row, r) => {
    let start = 0;
    const lane = el("div", { class: "lane" });
    lanes.push(lane);
    row.forEach((t, i) => { lane.append(clip(t, r, i, start)); start += t.hours; });
    return el("div", { class: "track" }, el("span", { class: "muted small" }, `Cycle ${r + 1}`), lane,
      button("Add", () => {
        const next = copy();
        const planter = owned[0];
        next[r].push({ planter, field: best(planter), hours: full(planter, best(planter)) });
        chosen = [r, next[r].length - 1];
        save(next);
      }, "", { disabled: !owned.length, title: owned.length ? "" : "Tick a planter you own first" }));
  });

  const now = chosen && tracks[chosen[0]]?.[chosen[1]];
  const change = (key, value) => {
    const next = copy();
    const t = next[chosen[0]][chosen[1]];
    t[key] = value;
    if (key === "planter") t.field = best(value);           // its fastest field, which you can still change
    if (key !== "hours") t.hours = full(t.planter, t.field);
    save(next);
  };
  const pick = (values, key, label) => el("select", { class: "input", "aria-label": label,
    onchange: (e) => change(key, e.target.value) },
  [...new Set([now[key], ...values])].map((v) => el("option", { value: v, selected: v === now[key] }, v)));
  return el("div", {}, rows, now && el("div", { class: "row gap-top planter" },
    pick(owned, "planter", "Planter"), pick(Object.keys(facts.fields), "field", "Field"),
    el("input", { class: "input number", inputMode: "decimal", value: String(now.hours), "aria-label": "Hours",
      onchange: (e) => change("hours", Number(e.target.value)) }), "hours",
    button("Remove", () => {
      const next = copy();
      next[chosen[0]].splice(chosen[1], 1);
      chosen = null;
      save(next);
    })));
}
