// Nectar goals: levels and planters now, the goals in order, and a checklist of owned planters.
import { act, app, loadConfig } from "../api.js";
import { ask, button, card, el } from "../components/dom.js";
import { timeline } from "../components/timeline.js";

const HOTBAR = ["1", "2", "3", "4", "5", "6", "7"];
const span = (h) => `${Math.floor(h)} h` + (Math.round(h % 1 * 60) ? ` ${Math.round(h % 1 * 60)} min` : "");
const quickest = (p) => (p.best.length ? `Fastest in ${p.best.join(", ")}: ${span(p.in[p.best[0]])}` : "Same speed everywhere");
const open = new Set();      // planters whose field list is unfolded, kept across redraws
const hours = (s) => `${Math.floor(s / 3600)}h ${Math.floor((s % 3600) / 60)}m`;
const pick = (values, value, change, label) => el("select", { class: "input", "aria-label": label,
  onchange: (e) => change(e.target.value) },
values.map((v) => el("option", { value: v, selected: v === value }, v)));
const tick = (on, change, label) => el("input", { type: "checkbox", class: "toggle", role: "switch",
  checked: on, "aria-label": label, onchange: (e) => change(e.target.checked) });
const line = (label, input, help) => el("div", { class: "field switch" },
  el("div", {}, el("span", {}, label), help && el("p", { class: "muted small note" }, help)), input);

export const nectar = (part) => (page) => {
  const plan = () => app.config.cfg.planner;
  const facts = app.config.planters;
  const problem = el("p", { class: "error-text", role: "alert", hidden: true });
  const levels = el("div");
  const cycles = el("ul", { class: "trips" });
  const next = el("p", { class: "muted small" });

  const attempt = async (work) => {
    problem.hidden = true;
    try {
      await work();
    } catch (error) {
      problem.textContent = error.message;
      problem.hidden = false;
      problem.scrollIntoView({ block: "nearest" });
    }
  };
  const set = (key, value) => attempt(async () => {
    try {
      await act("plan", { key, value });
      await loadConfig();
    } finally {
      draw();       // also puts a refused value back to what is saved
    }
  });
  const number = (key, label, help) => line(label, el("input", { class: "input number", inputMode: "decimal",
    value: String(plan()[key]), "aria-label": label, onchange: (e) => set(key, Number(e.target.value)) }), help);

  const chips = (off, change) => el("div", { class: "row wrap" }, Object.entries(facts.fields).map(([field, kind]) =>
    button(field, () => change(off.includes(field) ? off.filter((f) => f !== field)
      : Object.keys(facts.fields).filter((f) => f === field || off.includes(f))),
    off.includes(field) ? "off" : "", { "aria-pressed": String(!off.includes(field)), title: kind })));

  function goals() {
    const rows = plan().goals;
    const move = (i, by) => {
      const list = rows.map((r) => [...r]);
      list.splice(i + by, 0, ...list.splice(i, 1));
      set("goals", list);
    };
    return el("div", {}, rows.map(([name, target], i) => {
      const shown = el("span", { class: "muted" }, target ? target + "%" : "Off");
      return el("div", { class: "goal" }, el("span", { class: "name" }, name),
        el("input", { type: "range", class: "range", min: 0, max: 100, step: 5, value: target,
          "aria-label": name + " goal",
          oninput: (e) => { shown.textContent = Number(e.target.value) ? e.target.value + "%" : "Off"; },
          onchange: (e) => set("goals", rows.map((r) => (r[0] === name ? [name, Number(e.target.value)] : r))) }),
        shown,
        button("↑", () => move(i, -1), "", { disabled: i === 0, "aria-label": `Raise ${name}` }),
        button("↓", () => move(i, 1), "", { disabled: i === rows.length - 1, "aria-label": `Lower ${name}` }));
    }));
  }

  function checklist() {
    const owned = plan().owned;
    const change = (name, row) => {
      const all = { ...owned };
      if (row) all[name] = row;
      else delete all[name];
      set("owned", all);
    };
    return facts.planters.map((p) => {
      const mine = owned[p.name];
      const total = Object.keys(facts.fields).length;
      return el("div", { class: "planter" },
        line(p.name, tick(Boolean(mine), (on) => change(p.name, on ? { slot: "7", fields_off: [] } : null),
          `I own ${p.name}`), [quickest(p), p.best.length ? `${p.hours} h elsewhere at most` : `${p.hours} h`, ...p.bonus, p.once && "single use"].filter(Boolean).join(" · ")),
        mine && el("div", { class: "row" }, el("span", { class: "muted small" }, "Hotbar slot"),
          pick(HOTBAR, mine.slot, (slot) => change(p.name, { ...mine, slot }), `${p.name} hotbar slot`)),
        mine && el("details", { open: open.has(p.name),
          ontoggle: (e) => (e.target.open ? open.add(p.name) : open.delete(p.name)) },
        el("summary", {}, `Fields: ${total - mine.fields_off.length} of ${total} allowed`),
        chips(mine.fields_off, (off) => change(p.name, { ...mine, fields_off: off }))));
    });
  }

  function draw() {
    const p = plan();
    page.replaceChildren(el("div", { class: "stack" }, problem, ...{
      goals: () => [card("Goals", "Highest first. 100% is 24 hours of that nectar.",
        line("Use nectar goals", tick(p.auto, (v) => set("auto", v), "Use nectar goals")),
        line("Grow each planter in its fastest field", tick(p.fastest, (v) => set("fastest", v), "Grow each planter in its fastest field"),
          "The goals choose between those fields. Turn this off to put the goals first."), goals()),
      card("Now", null, levels, cycles, next)],
      timeline: () => [card("Timeline", "Choose every planter yourself instead of using the goals. Each row repeats.",
        line("Use the timeline", tick(p.manual, (v) => set("manual", v), "Use the timeline"),
          "Use nectar goals, on the Goals page, must be on as well."),
        timeline(p.tracks, facts, Object.keys(p.owned), (tracks) => set("tracks", tracks)))],
      owned: () => [card("My planters", "Tick the ones you own, and choose the hotbar slot each one is in.", checklist())],
      timing: () => [card("Fields it may use", "Crossed-out fields are never planted in.",
        chips(p.fields_off, (off) => set("fields_off", off))),
      card("Timing", null,
        line("Harvest", pick(facts.modes, p.mode, (v) => set("mode", v), "Harvest"),
          "Automatic stops growing once the goal is met. Between uses the times you set."),
        p.mode === "Between" && number("min_hours", "Shortest (hours)"),
        p.mode === "Between" && number("max_hours", "Longest (hours)"),
        number("build", "Goals to build at once", "Nectars below target that get planters first, 1 to 3."),
        number("maintain", "Goals to top up", "Nectars already above target. With the number above, 3 at most."),
        number("loot", "Pick-up time (s)"),
        line("Leave gathering to harvest", tick(p.interrupt, (v) => set("interrupt", v), "Leave gathering to harvest")),
        line("Monthly wax", tick(p.wax, (v) => set("wax", v), "Monthly wax"),
          "Fits in the planter and field pairs that give a Caustic or Swirled Wax once a month."))],
    }[part]()));
  }
  draw();

  const mark = async (i) => {
    const text = await ask({ title: "What is planted there?", text: "Type the planter, a comma, then the field. For example: Tacky, Bamboo", input: "Planter, field", yes: "Save" });
    if (!text) return;
    const [planter, field = "?"] = text.split(",").map((t) => t.trim());
    attempt(() => act("cycle", { i, planter, field }));
  };
  let shown = "";
  return (state) => {
    const g = state.garden;
    const now = JSON.stringify([g, state.busy]);
    if (now === shown) return;
    shown = now;
    levels.replaceChildren(...g.nectars.map((n) => el("div", { class: "level" },
      el("span", { class: "name" }, n.name),
      el("div", { class: "bar", role: "img", "aria-label": `${n.name} ${Math.round(n.now)}%, goal ${n.target}%` },
        el("i", { class: "soon", style: `width:${Math.min(100, n.now + n.coming)}%` }),
        el("i", { style: `width:${n.now}%` }),
        n.target > 0 && el("b", { style: `left:${Math.min(99, n.target)}%` })),
      el("span", { class: "muted small" }, `${Math.round(n.now)}%` + (n.coming ? ` +${Math.round(n.coming)}` : "")))));
    const free = g.cycles.indexOf(null);       // one button is enough: the first empty place
    cycles.replaceChildren(...g.cycles.map((c, i) => el("li", {},
      el("span", {}, c ? `${c.planter} in ${c.field} (${c.nectar})` : `Place ${i + 1}: empty`),
      el("span", { class: "row" }, c && el("span", { class: "muted" }, `${c.percent}%, ${hours(c.left)} left`),
        (c || i === free) && button(c ? "Clear" : "Already planted", () => (c ? attempt(() => act("cycle", { i })) : mark(i)), "small",
          { disabled: state.busy })))));
    next.textContent = g.next ? "Next: " + g.next : "";
  };
};
