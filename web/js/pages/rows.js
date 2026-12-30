// One line per field, item, bug or trip: a switch, a short summary, and a pencil for its settings.
import { app, loadConfig, post } from "../api.js";
import { ask, button, choose, el, guard } from "../components/dom.js";
import { brief } from "../components/form.js";
import { fieldPanel } from "../components/fieldpanel.js";
import { FIELD_ICONS, icon } from "../components/icons.js";
import { grip } from "../components/reorder.js";

const opened = {};          // the unfolded row on each page, kept while you look around
const mins = (m) => (m >= 60 && m % 60 === 0 ? `${m / 60} h` : `${m} min`);
const secs = (s) => (s >= 60 && s % 60 === 0 ? mins(s / 60) : `${s} s`);
const often = (r) => (r.minute >= 0 ? `${r.minute} min past the hour` : `every ${mins(r.every)}`);
const place = (r) => (r.route && r.route !== r.name ? ` · ${r.route}` : "");
const places = () => app.config.routes.map((r) => r.name).filter((n) => !/[(>]/.test(n));
const fields = () => app.config.schema.fields.find((f) => f.key === "name").choices;
const isMatch = (r) => r.board === "Yes" || /memory match/i.test(r.name);
const isBeesmas = (r) => app.config.beesmas.includes(r.route) || app.config.beesmas.includes(r.name);
const isDuped = (r) => /^duped?( token)?$/i.test(r.name);
const ITEMS = ["Blue Extract", "Red Extract", "Oil", "Glitter", "Field Dice", "Smooth Dice", "Loaded Dice",
  "Super Smoothie", "Tropical Drink", "Enzymes", "Glue", "Purple Potion", "Stinger", "Jelly Beans", "Magic Bean"];
const BUGS = { Ladybug: [5, "Strawberry", "Mushroom", "Clover"], "Rhino Beetle": [5, "Blue Flower", "Clover", "Bamboo",
  "Pineapple Patch"], Mantis: [20, "Pine Tree", "Pineapple Patch"], Spider: [30, "Spider"], Scorpion: [20, "Rose"],
Werewolf: [60, "Pumpkin", "Cactus", "Pine Tree"] };
const BOSSES = { "Mondo Chick": "Mountain Top", "Tunnel Bear": "Tunnel Bear", "King Beetle": "King Beetle",
  "Coconut Crab": "Coconut", "Commando Chick": "Commando", "Stump Snail": "Stump Snail" };
const trip = (name, more) => ({ name, route: name, ...more });

// basic: settings shown first. summary: the text on the line. add: what the + button offers.
const KINDS = {
  fields: { panel: fieldPanel, drag: true, icon: (r) => FIELD_ICONS[r.name],
    summary: (r) => `${r.minutes ? mins(r.minutes) : "Until full"} · ${r.pattern}`, empty: "Press + to choose a field to gather in.",
    add: () => ["Gather in which field?", fields().map((n) => [`${FIELD_ICONS[n] ?? ""} ${n}`, { name: n }])] },
  boosts: { basic: ["slot", "every", "limit"], empty: "Press + to add an item from your hotbar.",
    summary: (r) => `slot ${r.slot} · every ${secs(r.every)}`,
    add: () => ["Use which item?", [...ITEMS.map((n) => [n, { name: n }]), ["Something else", {}]]] },
  tokens: { basic: ["dwell"], order: () => `The list for a ${app.config.cfg.settings.hive.toLowerCase()} hive. Change the colour in Settings, Game. ` + "Drag the most important token to the top. It is fetched first."
      + (app.config.cfg.detect.enabled && app.config.cfg.detect.model ? "" : " None are fetched until AI detection is on with a model."),
    empty: "Press + to add a token.",
    summary: (r) => (isDuped(r) ? `${app.config.cfg.duped.filter((d) => d.enabled).length} inside` : ""),
    inside: (r) => isDuped(r) && dupedList(),
    add: () => ["Walk to what?", [...app.config.things.filter((n) => !app.config.cfg.tokens.some((r) => r.name.toLowerCase() === n.toLowerCase()))
      .map((n) => [n, n]), ["Something else", {}]]] },
  duped: { order: "The most important duped token goes at the top.", bare: true, summary: () => "", empty: "No duped tokens." },
  collect: { basic: ["every"], show: (r) => !isMatch(r) && !isBeesmas(r), summary: (r) => often(r) + place(r),
    empty: "Press + to add a dispenser.",
    add: () => ["Collect from where?", places().filter((n) => !fields().includes(n) && !app.config.beesmas.includes(n) && !/memory match|bear\b/i.test(n))
      .map((n) => [n, trip(n)])] },
  memory: { list: "collect", basic: ["every", "avoid"], show: isMatch, summary: (r) => often(r) + place(r),
    empty: "Press + to add a Memory Match game.",
    add: () => ["Play which game?", [...places().filter((n) => /memory match/i.test(n))
      .map((n) => [n, trip(n, { board: "Yes" })]), ["Another one", { name: "Memory Match", board: "Yes" }]]] },
  beesmas: { list: "collect", basic: ["every", "hold", "interrupt"], show: isBeesmas, summary: often,
    empty: "Press + to add a Beesmas stop.", intro: "These only work while Beesmas is on. Some need the bear's quest done first.",
    note: (r) => (r.route === "Snowbear Summoner" ? "No path has been published. It walks around Spider Field until the button says Snowbear, then fights it there."
      : ""),
    add: () => ["Add which stop?", app.config.beesmas.map((n) => [n, trip(n, /match/i.test(n) ? { board: "Yes" } : {})])] },
  bugs: { basic: ["every"], summary: (r) => often(r) + place(r), empty: "Press + to add a bug.",
    add: () => ["Fight which bug?", Object.entries(BUGS).flatMap(([name, [every, ...where]]) =>
      where.map((route) => [`${name} · ${route}`, { name, route, every }]))] },
  bosses: { basic: ["every", "amulet"], summary: (r) => often(r) + place(r), empty: "Press + to add a boss.",
    add: () => ["Fight which boss?", [...Object.entries(BOSSES).map(([name, route]) => [name, { name, boss: name, route }]),
      ["Something else", {}]]] },
  crafts: { basic: ["machine", "item", "amount", "limit"], empty: "Press + to use a machine. It spends items, up to your limit.",
    summary: (r) => `${r.amount} ${r.item || "(no item)"} · ${often(r)} · at most ${r.limit}`,
    add: () => ["Use which machine?", app.config.schema.crafts.find((f) => f.key === "machine").choices
      .map((n) => [n, { name: n, machine: n, ...(places().includes(n) ? { route: n } : {}) }])] },
  planters: { basic: ["route", "slot", "every"], summary: (r) => (r.route || "no place yet") + ` · slot ${r.slot} · ${often(r)}`,
    empty: "Press + to add a fixed planter.",
    add: () => ["Plant in which field?", fields().map((n) => [`${FIELD_ICONS[n] ?? ""} ${n}`,
      { name: n, route: places().includes(n + " (Planter)") ? n + " (Planter)" : n }])] },
};

/** Add a row by choosing from a list instead of typing. */
async function addRow(kind, extra = {}) {
  const k = KINDS[kind], list = k.list ?? kind;
  const [title, options] = k.add();
  const picked = await choose({ title, options });
  if (picked === undefined) return false;
  const thing = typeof picked === "string";       // a ready-made row, such as a falling coconut
  const id = await post("/api/list", { list, op: thing ? "add " + picked : "add" });
  const values = { ...(thing ? {} : picked), ...extra };
  for (const [key, value] of Object.entries(values)) await post("/api/set", { group: list, id, key, value });
  await loadConfig();
  opened[kind] = id;
  return true;
}

/** The order of duped tokens, shown inside the "Duped token" row. */
function dupedList() {
  const box = el("div", { class: "nested" });
  rows("duped", box);
  return box;
}

export function rows(kind, page) {
  const k = KINDS[kind], list = k.list ?? kind;
  const draw = () => {
    const all = app.config.cfg[list];
    const shown = all.filter((r) => !k.show || k.show(r));
    const change = async (op, r) => {
      if (op === "delete" && !await ask({ title: `Delete "${r.name}"?`, yes: "Delete" })) return;
      const id = await post("/api/list", { list, op, id: r.id });
      opened[kind] = op === "delete" ? null : id;
      await loadConfig();
      draw();
    };
    const line = (r, i) => {
      const open = opened[kind] === r.id;
      const flip = () => { opened[kind] = open ? null : r.id; draw(); };
      const text = el("span", { class: "muted small" }, k.summary(r));
      const name = el("span", { class: "name" }, r.name);
      const box = el("div", { class: "line" + (r.enabled ? "" : " off") + (open ? " open" : "") });
      const handle = (k.order || k.drag) && grip(r.name, () => box, (to) => drop(to));
      const changed = () => {
        name.textContent = r.name;
        text.textContent = k.summary(r);
      };
      const drop = guard(async (to) => {
        try {
          await post("/api/list", { list, op: "to " + to, id: r.id });
          await loadConfig();
        } finally {
          draw();
        }
        page.querySelectorAll(":scope > .lines > .line > .head > button.grip")[to]?.focus({ preventScroll: true });
      });
      const tail = () => el("div", { class: "row tail" },
        !handle && button("Up", () => change("up", r), "small", { disabled: i === 0 }),
        !handle && button("Down", () => change("down", r), "small", { disabled: i === shown.length - 1 }),
        button("Copy", () => change("copy", r), "small"),
        button("Delete", () => change("delete", r), "small"));
      if (open && k.panel) {
        box.append(k.panel(r, { done: flip, handle, changed, redraw: draw, tail: tail() }));
        return box;
      }
      box.append(el("div", { class: "head" },
        k.order && handle, k.order && el("b", { class: "rank" }, String(i + 1)),
        el("input", { type: "checkbox", class: "toggle", role: "switch", checked: r.enabled, "aria-label": r.name,
          onchange: guard(async (e) => {
            r.enabled = await post("/api/set", { group: list, id: r.id, key: "enabled", value: e.target.checked });
            box.classList.toggle("off", !r.enabled);
          }) }),
        k.bare ? el("span", { class: "what" }, name) : el("button", { type: "button", class: "what", "aria-expanded": String(open), onclick: flip },
          k.icon?.(r) && el("span", { class: "pic", "aria-hidden": "true" }, k.icon(r)),
          name, text),
        !k.bare && el("button", { type: "button", class: "round" + (open ? " on" : ""), "aria-label": `Settings for ${r.name}`, onclick: flip }, icon("edit")), k.drag && handle));
      if (open) {
        box.append(el("div", { class: "inside" }, k.note?.(r) && el("p", { class: "muted small order" }, k.note(r)),
          brief(app.config.schema[list].filter((f) => f.key !== "enabled"), r, { group: list, id: r.id }, k.basic, { changed }),
          k.inside?.(r), tail()));
      }
      return box;
    };
    const lines = el("div", { class: "lines" }, kind === "boosts" && hotbar(all, draw),
      shown.length ? shown.map(line) : el("p", { class: "muted none" }, k.empty));
    const hint = typeof k.order === "function" ? k.order() : k.order ?? k.intro;
    page.replaceChildren(...[hint && el("p", { class: "muted small order" }, hint),
      lines].filter(Boolean));
  };
  draw();
  page.add = async () => { if (await addRow(kind)) draw(); };
}

/** The seven hotbar slots. Pressing one opens its item, or adds one there. */
function hotbar(all, draw) {
  const sprinkler = app.config.cfg.settings.sprinkler_slot;
  return el("div", { class: "hotbar" }, ["1", "2", "3", "4", "5", "6", "7"].map((slot) => {
    const r = all.find((b) => b.slot === slot && b.enabled) ?? all.find((b) => b.slot === slot);
    const name = slot === sprinkler ? "Sprinkler" : r?.name;
    return el("button", { type: "button", class: "slot" + (slot === sprinkler || r?.enabled ? " used" : ""),
      disabled: slot === sprinkler,
      onclick: guard(async () => {
        if (r) opened.boosts = r.id;
        else if (!await addRow("boosts", { slot })) return;
        draw();
      }) }, el("b", {}, slot), el("span", {}, name ?? "Empty"));
  }));
}
