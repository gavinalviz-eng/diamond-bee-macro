// The settings of one gather field: time, pattern and field on top, then the backpack,
// Size, Align and Misc, and a pad for position, rotation and tilt.
import { app, post } from "../api.js";
import { el, toast } from "./dom.js";
import { icon } from "./icons.js";

const tabs = {}, pads = {};         // what was open for each field, kept across redraws
const PLACES = ["Up left", "Up", "Up right", "Left", "Centre", "Right", "Down left", "Down", "Down right"];
const ANGLES = { Up: 0, "Up right": 45, Right: 90, "Down right": 135, Down: 180, "Down left": 225, Left: 270, "Up left": 315 };

const clock = (minutes) => {
  const s = Math.round(minutes * 60), two = (n) => String(n).padStart(2, "0");
  return `${two(Math.floor(s / 3600))}:${two(Math.floor(s / 60) % 60)}:${two(s % 60)}`;
};
/** "1:30:00", "10:00" or just minutes. */
const minutesOf = (text) => {
  const parts = text.trim().split(":").map(Number);
  if (!text.trim() || parts.length > 3 || parts.some((n) => !(n >= 0))) return NaN;
  if (parts.length === 1) return parts[0];
  return parts.reduce((sum, n) => sum * 60 + n, 0) / 60;
};

export function fieldPanel(r, { done, handle, changed, redraw, tail }) {
  const spec = (key) => app.config.schema.fields.find((f) => f.key === key);
  const save = async (key, value) => {
    try {
      r[key] = await post("/api/set", { group: "fields", id: r.id, key, value });
      changed();
      return true;
    } catch (error) {
      toast(error.message);
      return false;
    }
  };
  const help = (key, text = spec(key).help) => text && el("button", { type: "button", class: "help", title: text,
    "aria-label": `Help: ${spec(key).label}`, onclick: () => toast(text) }, "?");
  const select = (key, choices, after) => el("select", { class: "input", "aria-label": spec(key).label,
    onchange: async (e) => { if (await save(key, e.target.value)) after?.(); else e.target.value = r[key]; } },
  [...new Set([...choices, r[key]])].map((c) => el("option", { value: c, selected: c === r[key] }, c)));

  const stepper = (key, label) => {
    const f = spec(key);
    const input = el("input", { class: "count", inputMode: "decimal", value: String(r[key]), "aria-label": label, autocomplete: "off",
      onchange: () => set(input.value), onkeydown: (e) => {
        const by = { ArrowUp: 1, ArrowDown: -1 }[e.key];
        if (by) { e.preventDefault(); step(by); }
      } });
    const set = async (value) => { await save(key, value); input.value = String(r[key]); };
    const step = (by) => set(Math.min(f.hi, Math.max(f.lo, r[key] + by)));
    return el("div", { class: "prow" }, el("span", {}, label, help(key)), el("div", { class: "stepper" }, input,
      el("button", { type: "button", "aria-label": `More ${label.toLowerCase()}`, onclick: () => step(1) }, icon("up")),
      el("button", { type: "button", "aria-label": `Less ${label.toLowerCase()}`, onclick: () => step(-1) }, icon("down"))));
  };
  const flip = (key, label) => el("div", { class: "prow" }, el("span", {}, label, help(key)),
    el("input", { type: "checkbox", class: "toggle", role: "switch", checked: r[key], "aria-label": label,
      onchange: async (e) => { await save(key, e.target.checked); e.target.checked = r[key]; } }));
  const segment = (label, options, now, pick, kind = "") => el("div", { class: "segment " + kind, role: "group", "aria-label": label },
    options.map(([value, face, title]) => el("button", { type: "button", title, "aria-label": title,
      "aria-pressed": String(value === now()), onclick: async (e) => {
        const all = [...e.currentTarget.parentNode.children];
        await pick(value);
        for (const [i, b] of all.entries()) b.setAttribute("aria-pressed", String(options[i][0] === now()));
      } }, face)));

  // ---- time, pattern, field ----
  const time = el("input", { class: "time", value: clock(r.minutes), disabled: !r.minutes, "aria-label": "Longest trip",
    title: "Hours : minutes : seconds. A single number means minutes.", autocomplete: "off",
    onchange: async () => {
      const m = minutesOf(time.value);
      if (m > 0) await save("minutes", m);
      else toast("Type a time such as 10:00.");
      time.value = clock(r.minutes);
    } });
  const forever = el("button", { type: "button", class: "forever", title: "No time limit: stay until the bag is full",
    "aria-label": "No time limit", "aria-pressed": String(!r.minutes), onclick: async () => {
      if (r.minutes) forever.last = r.minutes;
      await save("minutes", r.minutes ? 0 : forever.last ?? 10);
      time.value = clock(r.minutes);
      time.disabled = !r.minutes;
      forever.setAttribute("aria-pressed", String(!r.minutes));
    } }, icon("forever"));
  const top = el("div", { class: "ptop" }, el("div", { class: "timebox" }, time, forever),
    select("pattern", app.config.patterns), select("name", spec("name").choices, redraw),
    el("button", { type: "button", class: "round", "aria-label": `Close settings for ${r.name}`, onclick: done }, icon("check")), handle);

  // ---- backpack, way back, tabs ----
  const percent = el("span", {}, r.bag + "%");
  const paint = (v) => { bag.style.setProperty("--full", (v - 10) / 90 * 100 + "%"); percent.textContent = v + "%"; };
  const bag = el("input", { type: "range", class: "bag", min: 10, max: 100, step: 1, value: r.bag, "aria-label": "Leave when the backpack reaches",
    oninput: () => paint(bag.value), onchange: async () => { await save("bag", Number(bag.value)); bag.value = r.bag; paint(r.bag); } });
  paint(r.bag);
  const middle = el("div", { class: "pmid" });
  const showTab = () => middle.replaceChildren(...{
    Size: () => [stepper("length", "Length"), stepper("width", "Width"), stepper("distance", "Distance")],
    Align: () => [stepper("align", "Push into edge"), stepper("align_every", "Every (laps)"),
      el("p", { class: "muted small" }, r.start === "Centre" ? "Choose an edge or corner on the pad to use this." : `Lines up on the ${r.start.toLowerCase()} wall.`)],
    Misc: () => [stepper("reps", "Lines or rings"), stepper("radius", "Stay within"), flip("chase", "Fetch tokens"), flip("sprinkler", "Sprinkler"),
      flip("lock", "Shift lock"), el("div", { class: "prow" }, el("span", {}, "Way there", help("way")), select("way", spec("way").choices))],
  }[tabs[r.id] ?? "Size"]());
  const left = el("div", { class: "pleft" },
    el("div", { class: "bagbox" }, el("div", {}, el("span", {}, "Max Backpack"), percent), bag),
    el("div", { class: "prow" }, el("span", {}, "Return Method", help("back")),
      segment("Return Method", [["Walk", icon("walk"), "Walk back"], ["Reset", icon("skull"), "Reset to the hive"],
        ["Smart", "Auto", "Walk when it can and the bag holds something, or else reset"]], () => r.back, (v) => save("back", v))),
    segment("Settings", ["Size", "Align", "Misc"].map((n) => [n, n, n]), () => tabs[r.id] ?? "Size", (v) => { tabs[r.id] = v; showTab(); }, "ptabs"));

  // ---- the pad ----
  const MODES = {
    start: ["move", "Position"], turns: ["rotate", "Rotation"], tilt: ["tilt", "Tilt"],
  };
  const mode = () => pads[r.id] ?? "start";
  const pad = el("div", { class: "pad", role: "group" });
  const side = el("div", { class: "pmodes", role: "group", "aria-label": "What the pad sets" });
  function showPad() {
    const key = mode();
    const cell = {
      start: (n) => ({ value: n, on: r.start === n, say: n }),
      // 0 is the usual way for the field, and 8 is exactly as on arrival.
      turns: (n) => { const v = n === "Centre" ? 0 : ANGLES[n] / 45 || 8; return { value: v, on: r.turns === v, say: v ? `Turn to ${n.toLowerCase()}` : "The usual way" }; },
      tilt: (n) => ({ Up: { value: Math.min(4, r.tilt + 1), say: "One step up" }, Down: { value: Math.max(-4, r.tilt - 1), say: "One step down" },
        Centre: { value: 0, on: true, say: "Level again", text: r.tilt > 0 ? "+" + r.tilt : String(r.tilt) } }[n]),
    }[key];
    pad.setAttribute("aria-label", MODES[key][1]);
    pad.replaceChildren(...PLACES.map((n) => {
      const c = cell(n);
      if (!c) return el("span");
      const face = n === "Centre" ? c.text ?? el("i") : icon("arrow");
      if (n !== "Centre") face.style.transform = `rotate(${ANGLES[n]}deg)`;
      return el("button", { type: "button", title: c.say, "aria-label": c.say, "aria-pressed": String(Boolean(c.on)), onclick: async () => {
        await save(key, c.value);
        showPad();
        if (key === "start" && tabs[r.id] === "Align") showTab();
        pad.querySelector(`[aria-label="${cell(n).say}"]`)?.focus();
      } }, face);
    }), help(key));
    side.replaceChildren(...Object.entries(MODES).map(([k, [picture, name]]) => el("button", { type: "button",
      class: "round" + (k === key ? " on" : ""), title: name, "aria-label": name, "aria-pressed": String(k === key),
      onclick: () => { pads[r.id] = k; showPad(); side.querySelector(`[aria-label="${name}"]`).focus(); } }, icon(picture))));
  }
  showTab();
  showPad();
  return el("div", { class: "panel" }, top, el("div", { class: "pbody" }, left, middle, el("div", { class: "pright" }, pad, side)), tail);
}
