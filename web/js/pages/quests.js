// What was read from the Quest and Inventory tabs.
import { act, app } from "../api.js";
import { button, card, el } from "../components/dom.js";
import { brief } from "../components/form.js";

const objective = (o) => el("div", { class: "level" },
  el("span", {}, o.text),
  el("div", { class: "bar", role: "img", "aria-label": o.done === null ? "Progress not read" : `${o.done}% done` },
    el("i", { style: `width:${o.done ?? 0}%` })),
  el("span", { class: "muted small" }, o.done === null ? "Not read" : `${Math.floor(o.done)}%`));

const quest = (q) => el("div", { class: "quest" },
  el("strong", {}, q.name), " ",
  el("span", { class: "muted small" }, q.known ? q.giver : "Not in the quest list"),
  q.objectives.map(objective),
  q.missing > 0 && el("p", { class: "muted small" },
    `The quest list has ${q.missing} more objective${q.missing > 1 ? "s" : ""} that could not be read.`));

const item = (i) => el("div", { class: "item" },
  el("div", {}, i.name, !i.known && el("span", { class: "muted small" }, " (not in the item list)"),
    i.about && el("p", { class: "muted small note" }, i.about)),
  el("b", {}, i.count === null ? "Not read" : i.count.toLocaleString()));

export function questLog(page) {
  const { scan } = app.config;
  const start = button("Scan now", () => act("scan"), "go");
  page.append(el("div", { class: "stack" },
    card("Scan", scan.at ? `Last read ${new Date(scan.at * 1000).toLocaleString()}` : "Nothing read yet.",
      el("p", { class: "muted small" }, "Stand still in a safe place. It opens each tab, scrolls to the end, and closes it."),
      el("div", { class: "row gap-top" }, start),
      scan.notes.map((t) => el("p", { class: "error-text" }, t))),
    card(`Quests (${scan.quests.length})`, null, scan.quests.length ? scan.quests.map(quest)
      : el("p", { class: "muted small" }, "None yet.")),
    card(`Items (${scan.items.length})`, null, scan.items.length ? scan.items.map(item)
      : el("p", { class: "muted small" }, "None yet.")),
    scan.stray.length > 0 && card("Text it could not place", "Read from the lists, but not matched to a quest or item.",
      scan.stray.map((t) => el("p", { class: "small" }, t)))));
  return (state) => { start.disabled = state.busy; };
}

export const doQuests = (page) => page.append(card("Quests", "Gathers, hunts and hands in what your quests ask for.",
  brief(app.config.schema.quests, app.config.cfg.quests, { group: "quests" }, ["enabled", "turn_in"])));
