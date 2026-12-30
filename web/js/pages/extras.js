// One small page per tool: rolling, amulets, other servers, Robo Bear, reading a bee.
import { act, app } from "../api.js";
import { ask, button, card, el, facts } from "../components/dom.js";
import { brief } from "../components/form.js";

const settings = (group, basic) => brief(app.config.schema[group], app.config.cfg[group], { group }, basic);

export function roller(page) {
  const roll = button("Start rolling", async () => {
    const r = app.config.cfg.roller;
    if (await ask({ title: `Use up to ${r.limit} rolls?`, yes: "Start rolling",
      text: `It stops on: ${r.want || "any gifted bee"}. Used items and replaced bees cannot be brought back. Press F3 to stop.` })) {
      await act("roll");
    }
  }, "go");
  page.append(card("Royal Jelly and mutations", "In the game, use the item on the bee yourself, so the result box with its Yes "
    + "button is open. Then start here. It stops when a result cannot be read.",
  settings("roller", ["kind", "want", "gifted", "limit"]), el("div", { class: "row gap-top" }, roll)));
  return (state) => { roll.disabled = state.busy; };
}

export const amulets = (page) => page.append(card("Amulets", "Used by trips and bosses that have Choose the better amulet on.",
  settings("amulet", ["want"])));

export const hop = (page) => page.append(card("Server hop", "Joins public servers to look for one boss, then goes back to yours.",
  settings("hop", ["enabled", "target", "servers"])));

export const robo = (page) => page.append(card("Robo Bear Challenge", null, settings("robo", ["enabled", "prefer", "limit"])));

export function bee(page) {
  const found = el("div", { role: "status" });
  page.append(card("Read a bee", "Click a bee in your hive so its window is open, then press this. It reads the level, bond, "
    + "mutation and Beequips.",
  el("div", { class: "row gap-top" }, button("Read bee", async () => {
    found.replaceChildren(facts(Object.entries(await act("read_bee"))));
  }, "go")), found));
}
