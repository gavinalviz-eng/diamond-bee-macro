// The frame: the tabs on top, a small menu at the side, and the run bar along the bottom.
import { act, app, loadConfig, loadState } from "./api.js";
import { ask, button, card, el, guard } from "./components/dom.js";
import { brief } from "./components/form.js";
import { icon } from "./components/icons.js";
import { detection, DOTS } from "./pages/detection.js";
import { amulets, bee, hop, robo, roller } from "./pages/extras.js";
import { check, discord, presets, routes } from "./pages/more.js";
import { nectar } from "./pages/nectar.js";
import { overview } from "./pages/overview.js";
import { doQuests, questLog } from "./pages/quests.js";
import { rows } from "./pages/rows.js";
import { hive, materials, plan, quests as goals, sources } from "./pages/progress.js";

const list = (kind) => (page) => rows(kind, page);

// Which of the general settings are on which page: [title, shown first, under More options].
const PARTS = {
  gather: [["Gathering", ["tool", "sprinkler_slot", "go_boosted"], ["use_tool", "view_studs"]],
    ["Converting", ["balloon"], ["convert_max"]]],
  game: [["Your hive", ["hive", "hive_slot", "bees"], []],
    ["Movement", ["move_speed", "no_cannon", "haste"], ["trips_by", "camera", "landmarks", "reset_wait"]],
    ["Running", ["run_limit"], ["scan_every", "respawn_bonus"]]],
  joining: [["Joining", ["private_server", "auto_join", "auto_claim", "rejoin"], []]],
};
const settings = (part) => (page) => {
  const { schema, cfg } = app.config;
  const placed = new Set(Object.values(PARTS).flat().flatMap(([, a, b]) => [...a, ...b]));
  // A setting that nobody placed still shows, so none can get lost.
  const loose = part === "game" ? schema.settings.map((f) => f.key).filter((k) => !placed.has(k)) : [];
  page.append(el("div", { class: "stack" }, PARTS[part].map(([title, first, more], i, all) => {
    const keys = [...first, ...more, ...(i === all.length - 1 ? loose : [])];
    return card(title, null, brief(schema.settings.filter((f) => keys.includes(f.key)), cfg.settings,
      { group: "settings" }, first));
  })));
};

function joining(page) {
  settings("joining")(page);
  const go = button("Join and claim a hive", () => act("join"), "go");
  page.querySelector(".card").append(el("div", { class: "row gap-top" }, go));
  return (state) => { go.disabled = state.busy; };
}

// tab: { page: [what draws it, group of settings to search, a small icon for the Gather tab] }
const TABS = {
  Gather: { Fields: [list("fields"), "fields", "planters"], Boosts: [list("boosts"), "boosts", "boosts"],
    Settings: [settings("gather"), "gather", "settings"], Tokens: [list("tokens"), "tokens", "gather"],
    "AI detection": [detection, "detect", "eye"] },
  Collect: { Dispensers: [list("collect"), "collect"], Beesmas: [list("beesmas"), "collect"], "Bug run": [list("bugs"), "bugs"], Quests: [doQuests, "quests"],
    "Memory Match": [list("memory"), "collect"], Machines: [list("crafts"), "crafts"], Bosses: [list("bosses"), "bosses"] },
  Planters: { Goals: [nectar("goals")], "My planters": [nectar("owned")], Timeline: [nectar("timeline")],
    Settings: [nectar("timing")], "Fixed trips": [list("planters"), "planters"] },
  "Auto Progression": { Plan: [plan, "progress"], Materials: [materials], Hive: [hive], Quests: [goals], Guides: [sources] },
  Status: { Overview: [overview], "Quests and items": [questLog] },
  Tools: { "Roll bees": [roller, "roller"], Amulets: [amulets, "amulet"], "Robo Bear": [robo, "robo"],
    "Server hop": [hop, "hop"], "Read a bee": [bee] },
  Settings: { Game: [settings("game"), "game"], Joining: [joining, "joining"], Discord: [discord, "reports"],
    "What it sees": [check], Routes: [routes], Presets: [presets] },
};
const RUN_DOTS = { idle: "", running: "good", paused: "busy", waiting: "busy" };

const last = {};            // the page last open on each tab
let tab = "Gather", sub, update, noticed = 0;
const ui = {};

function frame() {
  ui.tabs = Object.fromEntries(Object.keys(TABS).map((name) => [name,
    el("button", { type: "button", onclick: () => show(name) }, icon(name.toLowerCase()), el("span", {}, name))]));
  ui.start = button([icon("start"), "Start", el("kbd", {}, "F1")], () => act("start"), "go");
  ui.pauseText = el("span", {}, "Pause");
  ui.pause = button([icon("pause"), ui.pauseText, el("kbd", {}, "F2")], () => act("pause"), "go");
  ui.stop = button([icon("stop"), "Stop", el("kbd", {}, "F3")], () => act("stop"), "go");
  ui.side = el("nav", { class: "side", "aria-label": "Pages" });
  ui.page = el("div");
  ui.dot = el("span", { class: "dot" });
  ui.status = el("span");
  ui.bag = el("span");
  ui.detectDot = el("span", { class: "dot" });
  ui.detect = el("span");
  document.querySelector("#app").replaceChildren(
    el("nav", { class: "tabs", "aria-label": "Sections" }, el("img", { src: "icon.svg", alt: "Diamond Bee" }),
      Object.values(ui.tabs),
      el("button", { type: "button", class: "round find", "aria-label": "Find a setting", onclick: find }, icon("search"))),
    ui.side, el("main", { class: "main" }, ui.page),
    el("footer", { class: "bar-run" },
      el("div", { class: "cell wide", role: "status" }, el("b", {}, "Status"), el("span", { class: "value" }, ui.dot, ui.status)),
      el("div", { class: "cell" }, el("b", {}, "Backpack"), ui.bag),
      ui.start, ui.pause, ui.stop,
      el("div", { class: "cell" }, el("b", {}, "AI detection"), el("span", { class: "value" }, ui.detectDot, ui.detect))));
}

function show(name, page = last[name] ?? Object.keys(TABS[name])[0]) {
  update?.close?.();
  [tab, sub] = [name, page];
  last[tab] = sub;
  for (const [n, b] of Object.entries(ui.tabs)) mark(b, n === tab);
  const [draw] = TABS[tab][sub];
  const fresh = el("div", { class: "page" }), old = ui.page;
  old.replaceWith(fresh);
  ui.page = fresh;
  update = draw(fresh);
  const icons = tab === "Gather";
  ui.side.className = "side" + (icons ? " icons" : "");
  ui.side.replaceChildren(...Object.entries(TABS[tab]).map(([n, [, , shape]]) => {
    const b = el("button", { type: "button", title: icons ? n : null, onclick: () => show(tab, n) },
      icons && icon(shape), el("span", {}, n));
    mark(b, n === sub);
    return b;
  }), ...(fresh.add ? [el("button", { type: "button", class: "round plus", "aria-label": "Add", title: "Add",
    onclick: guard(fresh.add) }, icon("plus"))] : []));
  if (typeof update !== "function") update = null;
  update?.(app.state);
}

const mark = (b, on) => (on ? b.setAttribute("aria-current", "page") : b.removeAttribute("aria-current"));

/** Find a page or a setting by name. */
function find() {
  const all = [];
  for (const [t, pages] of Object.entries(TABS)) {
    for (const [p, [, group]] of Object.entries(pages)) {
      all.push([p, t, p]);
      const keys = PARTS[group]?.flatMap(([, a, b]) => [...a, ...b]);
      for (const f of app.config.schema[keys ? "settings" : group] ?? []) {
        if (!keys || keys.includes(f.key)) all.push([f.label, t, p]);
      }
    }
  }
  const found = el("div", { class: "choices" });
  const box = el("dialog", { "aria-label": "Find a setting", class: "choose" });
  const fill = (text) => {
    const words = text.toLowerCase().split(/\s+/).filter(Boolean);
    const hits = words.length ? all.filter(([label, t, p]) => words.every((w) => `${label} ${t} ${p}`.toLowerCase().includes(w))) : [];
    found.replaceChildren(...hits.slice(0, 12).map(([label, t, p]) => el("button", { type: "button", class: "btn",
      onclick: () => { box.close(); show(t, p); } }, label, el("span", { class: "muted small" }, `${t} › ${p}`))));
    if (words.length && !hits.length) found.append(el("p", { class: "muted" }, "Nothing has that name."));
  };
  box.append(el("input", { class: "input", type: "search", placeholder: "Find a setting", "aria-label": "Find a setting",
    autocomplete: "off", oninput: (e) => fill(e.target.value) }), found);
  box.addEventListener("click", (e) => e.target === box && box.close());
  box.addEventListener("close", () => box.remove());
  document.body.append(box);
  box.showModal();
}

function refresh() {
  const s = app.state;
  ui.dot.className = "dot " + RUN_DOTS[s.kind];
  ui.status.textContent = s.status;
  ui.bag.textContent = s.seen?.bag == null ? "Not read" : s.seen.bag + "%";
  ui.detectDot.className = "dot " + DOTS[s.detect.state];
  ui.detect.textContent = s.detect.on ? (s.detect.state === "error" ? "Problem" : "On") : "Off";
  ui.start.disabled = s.busy && !s.paused;
  ui.pause.disabled = !s.busy;
  ui.stop.disabled = !s.busy && s.kind !== "waiting";
  ui.pauseText.textContent = s.paused ? "Resume" : "Pause";
  update?.(s);
  if (s.notice && s.notice.id > noticed) {
    noticed = s.notice.id;
    ask({ title: s.notice.title, lines: s.notice.lines, no: null });
  }
}

async function loop() {
  for (;;) {
    try {
      await loadState();
      if (!app.pending && app.state.rev > app.config.rev) {
        // Changed by a hotkey, such as a finished recording.
        await loadConfig();
        show(tab, sub);
      }
      refresh();
    } catch (error) {
      ui.dot.className = "dot bad";
      ui.status.textContent = error.message;
      for (const b of [ui.start, ui.pause, ui.stop]) b.disabled = true;
    }
    await new Promise((r) => setTimeout(r, sub === "AI detection" ? 150 : 300));
  }
}

frame();
try {
  await Promise.all([loadConfig(), loadState()]);
  noticed = app.state.notice?.id ?? 0;
  show("Gather");
  refresh();
  loop();
} catch (error) {
  ui.status.textContent = error.message;
}
