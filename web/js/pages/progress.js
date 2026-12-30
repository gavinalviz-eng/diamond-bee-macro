// Auto progression: what comes next, what it takes, how the hive should look, and where the advice is from.
import { act, app, loadConfig } from "../api.js";
import { button, card, el, guard } from "../components/dom.js";
import { form } from "../components/form.js";

const UNITS = [[1e12, "T"], [1e9, "B"], [1e6, "M"]];
const honey = (n) => {
  const [size, unit] = UNITS.find(([s]) => n >= s) ?? [1, ""];
  return (n / size).toLocaleString("en", { maximumFractionDigits: 2 }) + unit;
};
const items = (s) => Object.entries(s.items).map(([n, c]) => `${c.toLocaleString("en")} ${n}`).join(", ");
const price = (s) => [s.honey ? honey(s.honey) + " honey" : "", items(s)].filter(Boolean).join(" + ");
const view = () => app.config.progress;

/** Draw a page again after every change. */
const live = (page, draw) => {
  const again = () => page.replaceChildren(el("div", { class: "stack" }, draw(again).filter(Boolean)));
  again();
};
const change = (again, work) => guard(async () => { await work(); await loadConfig(); again(); });

export function plan(page) {
  live(page, (again) => {
    const v = view(), next = v.steps.find((s) => s.id === v.next);
    const ticks = (step, done, before) => change(again, () => act("step", { step, done, before }))();
    const schema = app.config.schema;
    const refresh = { changed: change(again, async () => {}) };
    const auto = card(null, null,
      form(schema.progress.filter((f) => f.key === "auto"), app.config.cfg.progress, { group: "progress" }, refresh),
      app.config.cfg.progress.auto && form(["redeem", "tickets"].map((key) => schema.progress.find((f) => f.key === key)),
        app.config.cfg.progress, { group: "progress" }, refresh),
      app.config.cfg.progress.auto && el("ul", { class: "small" }, v.doing.map((text) => el("li", {}, text))),
      app.config.cfg.progress.auto && el("details", {}, el("summary", {}, "Promo codes"),
        form(schema.progress.filter((f) => f.key === "codes"), app.config.cfg.progress, { group: "progress" })));
    const gear = card("Your best gear", "Pick the best you own of each. Everything before it counts as had.",
      el("div", { class: "gear" }, v.gear.map((g) => el("label", {}, el("span", {}, g.kind),
        el("select", { class: "input", onchange: (e) => change(again, () => act("gear", { kind: g.kind, best: e.target.value }))() },
          [["", "None yet"], ...g.choices].map(([id, name]) => el("option", { value: id, selected: id === g.best }, name)))))));
    const head = card(null, null,
      form(schema.settings.filter((f) => f.key === "bees"), app.config.cfg.settings, { group: "settings" }, { changed: change(again, async () => {}) }),
      form(schema.progress.filter((f) => ["colour", "extras"].includes(f.key)), app.config.cfg.progress, { group: "progress" }, { changed: change(again, async () => {}) }));
    const now = next && card(null, null, el("p", { class: "muted small" }, "Next"), el("p", { class: "big" }, next.name),
      price(next) && el("p", {}, price(next)), el("p", { class: "muted" }, next.where), next.why && el("p", {}, next.why),
      el("div", { class: "row gap-top" }, !next.auto && button("I have it", () => ticks(next.id, true), "go")));
    now?.classList.add("next");
    const line = (s) => el("div", { class: "line" + (s.done ? " done" : "") + (s.id === v.next ? " now" : "") },
      el("input", { type: "checkbox", checked: s.done, disabled: s.auto, "aria-label": s.name,
        title: s.auto ? "Follows the number of bees above" : null, onchange: (e) => ticks(s.id, e.target.checked) }),
      el("span", {}, el("b", {}, s.name), s.optional && el("span", { class: "tag" }, "optional"),
        s.locked && !s.done && el("span", { class: "tag" }, `at ${s.bees} bees`)),
      el("span", { class: "cost" }, s.honey ? honey(s.honey) : ""),
      !s.done && el("span", { class: "why muted small" }, [s.where, items(s)].filter(Boolean).join(" · "), s.why && el("br"), s.why),
      !s.done && !s.auto && s.id !== v.next && el("span", { class: "why" },
        button("I have everything up to here", () => ticks(s.id, true, true), "small")));
    return [el("p", { class: "muted small order" }, "What to do next, in order. Hatching and feeding stay with you."),
      auto, now, gear, head, ...v.stages.flatMap((name, i) => {
        const here = v.steps.filter((s) => s.stage === i), done = here.filter((s) => s.done).length;
        const open = here.some((s) => s.id === v.next);
        return here.length ? [el("details", { class: "steps", open }, el("summary", { class: "stage" }, `${name} · ${done} of ${here.length}`),
          el("div", { class: "lines" }, here.map(line)))] : [];
      })];
  });
}

const table = (rows) => el("table", { class: "goods" },
  el("tr", {}, el("th", {}, "Material"), el("th", { class: "num" }, "Needed"), el("th", {}, "Where from")),
  rows.map((r) => el("tr", {}, el("td", {}, r.name), el("td", { class: "num" }, r.count.toLocaleString("en")), el("td", { class: "muted" }, r.where))));

export function materials(page) {
  live(page, (again) => {
    const v = view(), names = v.soon.map((id) => v.steps.find((s) => s.id === id).name);
    return [card("Next steps", null, form(app.config.schema.progress.filter((f) => f.key === "ahead"), app.config.cfg.progress,
      { group: "progress" }, { changed: change(again, async () => {}) }),
    el("p", {}, names.join(", ") || "Nothing left that you can reach. Add bees first."),
    el("p", { class: "muted" }, `${honey(v.honey)} honey in all`)),
    card("Let the macro collect it", null, form(app.config.schema.progress.filter((f) => ["farm", "craft", "craft_limit"].includes(f.key)),
      app.config.cfg.progress, { group: "progress" })),
    v.need.length > 0 && card("What it takes", null, table(v.need)),
    v.raw.length > 0 && card("If the Blender makes all of it", "Things from quests and bosses save most of this. Count what you have first.", table(v.raw))];
  });
}

export function hive(page) {
  const v = view();
  page.append(el("div", { class: "stack" }, ...v.hives.map((h) => {
    const box = card(h.title + (h.now ? " (now)" : ""), null,
      Object.keys(h.bees).length > 0 && el("p", {}, Object.entries(h.bees).map(([n, c]) => `${c} ${n}`).join(", ")),
      el("p", { class: "muted" }, h.rest),
      el("p", { class: "muted small" }, `Aim for level ${h.level}: ${honey(v.bond[h.level - 1] * 1000)} honey for each bee if it came from Treats alone. Gathering gives bond too.`));
    if (h.now) box.classList.add("next");
    return box;
  }), card("Bee by bee", "What to put in each slot of your hive.", el("table", { class: "goods" },
    el("tr", {}, el("th", {}, "Bee"), el("th", {}, "What"), el("th", {}, "How")),
    v.by_bee.map((b) => el("tr", {}, el("td", { class: "num" }, (b.first === b.last ? `${b.first}` : `${b.first} to ${b.last}`) + (b.now ? " (now)" : "")),
      el("td", {}, b.what), el("td", { class: "muted" }, b.how))))),
  card("Making bees gifted", null, el("ul", {}, v.gifting.map(([bee, how]) => el("li", {}, el("b", {}, bee), `: ${how}`)))),
  card("Mutations, once the hive has its colour", null, el("ul", {}, v.mutations.map(([bee, what]) => el("li", {}, `${bee}: ${what}`)))),
  card("Rules", null, el("ul", {}, v.rules.map((r) => el("li", {}, r))))));
}

export function quests(page) {
  page.append(el("div", { class: "stack" }, el("p", { class: "muted small order" }, "The quests worth aiming for, by their place in each bear's line."),
    ...view().quests.map((q) => card(q.bear, q.at ? `You are on quest ${q.at}` : q.opens, q.why && el("p", {}, q.why),
      q.goals.length > 0 && el("table", { class: "goods" }, q.goals.map(([n, name, gives]) =>
        el("tr", { class: n < q.at ? "muted" : null }, el("td", { class: "num" }, `${n}`), el("td", {}, name, n === q.at && " (now)"), el("td", {}, gives))))))));
}

export function sources(page) {
  const v = view(), name = { main: "Counted most: detailed and up to date", second: "Counted where they agree", low: "Counted least: many numbers do not match the game's wiki" };
  page.append(el("div", { class: "stack" }, card("Prices", null, el("p", {}, "Prices and materials are from bsswiki.org, read in December 2026. Where a step says so, they are from a guide.")),
    ...Object.entries(name).map(([kind, title]) => card(title, null, el("ul", {},
      v.guides.filter((g) => g[2] === kind).map(([n, href]) => el("li", {}, el("a", { href, target: "_blank", rel: "noreferrer" }, n))))))));
}
