// Routes, the reading check, presets and Discord.
import { act, app, loadConfig, loadPreset, post } from "../api.js";
import { ask, button, card, el, facts, toast } from "../components/dom.js";
import { brief, form } from "../components/form.js";

let route = null, wanted = "";

export function routes(page) {
  const draw = () => {
    const all = app.config.routes;
    const yours = (r) => r.seconds !== null, missing = (r) => !yours(r) && !r.built;
    if (!all.some((r) => r.name === route)) route = all[0]?.name ?? null;
    const now = all.find((r) => r.name === route);
    const reload = async () => { await loadConfig(); draw(); };
    const list = el("ul", { class: "items" });
    const fill = () => {
      const words = wanted.toLowerCase().split(/\s+/).filter(Boolean);
      const shown = all.filter((r) => words.every((w) => r.name.toLowerCase().includes(w)));
      const old = list.scrollTop;
      list.replaceChildren(...shown.map((r) => el("li", {},
        el("button", { type: "button", "aria-current": r.name === route ? "true" : null,
          onclick: () => { route = r.name; const top = list.scrollTop; draw();
            page.querySelector(".items").scrollTop = top; } },
        el("span", { class: "dot " + (missing(r) ? "" : "good") }),
        el("span", { class: "name" }, r.name,
          (yours(r) || missing(r)) && el("span", { class: "muted small" }, yours(r) ? " (yours)" : " (needed)"))))));
      if (!shown.length) list.append(el("li", { class: "muted small" }, "No route has that name."));
      list.scrollTop = old;
    };
    fill();
    const about = !now ? null : yours(now)
      ? `Yours: ${now.seconds.toFixed(1)} seconds at walk speed ${now.speed}` + (now.built ? ". It is used instead of the built-in path." : "")
      : now.built ? "Built in. Nothing to record. From Natro Macro." : "Not recorded yet";
    page.replaceChildren(el("div", { class: "split" },
      el("section", { class: "card list" },
        el("div", { class: "row find" }, el("input", { class: "input", type: "search", value: wanted,
          placeholder: "Find a route", "aria-label": "Find a route", autocomplete: "off",
          oninput: (e) => { wanted = e.target.value; fill(); } })),
        list,
        el("div", { class: "row" }, button("New route", async () => {
          const name = await ask({ title: "New route", input: "Name of the route", yes: "Add" });
          if (!name) return;
          await act("add_route", { name });
          route = name;
          await reload();
        }), button("Test all", async () => {
          if (await ask({ title: "Test every path?", yes: "Test all", text: "This walks each route you recorded, "
            + "then every pattern where it ends up. It resets your character first, so empty your backpack." })) await act("test_all");
        }))),
      el("div", { class: "stack" },
        card(now ? now.name : "No route chosen", about,
        now && now.known > 0 && el("p", { class: "muted small" },
          `Knows how ${now.known} ${now.known === 1 ? "checkpoint looks" : "checkpoints look"}.`),
        el("div", { class: "row gap-top" },
          button("Record", () => act("record", { name: route }), now?.built ? "" : "go", { disabled: !now }),
          button("Test", async () => {
            const home = route.endsWith(" > Hive");
            if (await ask({ title: home ? "Test this walk home?" : "Test this route?", yes: "Test", text: home
              ? "It starts from where you stand now, without a reset. Stand where the path to the field ends, with the camera "
                + "facing the way it does there. Testing the path to the field first leaves you just right."
              : "This resets your character first, so empty your backpack before you continue." })) await act("test", { name: route });
          }, now?.built ? "go" : "", { disabled: !now || missing(now) }),
          now && now.known > 0 && button("Learn checks again", async () => {
            if (!await ask({ title: "Forget these checkpoints?", yes: "Forget",
              text: "The macro learns them again over the next few trips." })) return;
            await act("forget_marks", { name: route });
            await reload();
          }),
          button("Delete", async () => {
            if (!await ask({ title: `Delete the route "${route}"?`, yes: "Delete",
              text: now.built ? "The built-in path is used again." : undefined })) return;
            await act("delete_route", { name: route });
            await reload();
          }, "", { disabled: !now || now.seconds === null }))),
        card("Built-in paths", null, el("p", { class: "muted" }, "Fields, walks home, dispensers, boosters, "
          + "planter spots, six quest givers and the usual bosses have a path already. Set your hive slot, walk speed and number of bees on "
          + "the Settings tab, then test one path and watch it."),
        el("p", { class: "muted small" }, "The macro checks the hive, the cannon, E buttons and the look of the ground "
          + "on the way, and steps back into line when it is off. It learns the ground from the first trips that work.")),
        card("To record your own instead", null, el("ol", { class: "steps" }, [
          "In Roblox, reset your character so you start at your hive.",
          "Choose a route here and press Record.",
          "Click on Roblox and press F6 to begin.",
          "Walk there with W A S D and Space. Turn the camera only with the comma and full stop keys, never the mouse.",
          "Stop in the middle of the field, or on the dispenser, and press F6.",
        ].map((t) => el("li", {}, t))),
        el("p", { class: "muted small" }, "For a route ending in \"> Hive\", start where the first route ended and "
          + "finish on your hive's pad. For \"Join > Hive\", start where you appear after joining and press E to "
          + "claim the hive. Record with no speed buffs, and set your walk speed on the Settings tab first.")))));
  };
  draw();
}

export function check(page) {
  const seen = el("div", { role: "status" });
  page.append(card("What it sees", "With Roblox open, press this to check that the game can be read. It only looks.",
    el("div", { class: "row gap-top" }, button("What it sees", async () => {
      seen.replaceChildren(el("p", { class: "muted small" }, "Looking..."));
      try {
        seen.replaceChildren(facts(await act("look")));
      } catch (error) {
        seen.replaceChildren(el("p", { class: "error-text" }, error.message));
      }
    }, "go")), seen,
    el("p", { class: "muted small note" }, "If the top bar is not found: set Windows display scale to 100%, and make the Roblox window larger.")));
}

export function presets(page) {
  const file = el("input", { type: "file", accept: ".json", hidden: true, onchange: async () => {
    const picked = file.files[0];
    file.value = "";
    if (!picked || !await ask({ title: "Import this preset?", yes: "Import", text: "This replaces your current "
      + "settings and routes. Export them first if you want to keep them." })) return;
    try {
      await post("/api/import", { preset: JSON.parse(await picked.text()) });
      await loadConfig();
      page.replaceChildren();
      presets(page);
      toast("Preset imported.");
    } catch (error) {
      toast(error instanceof SyntaxError ? "That file is not a Diamond Bee preset." : error.message);
    }
  } });
  page.append(card("Presets", "A preset holds your settings and routes. It leaves out your webhook and private server link.",
    el("div", { class: "row gap-top" },
      button("Export", async () => {
        const url = URL.createObjectURL(new Blob([JSON.stringify(await loadPreset(), null, 1)],
          { type: "application/json" }));
        el("a", { href: url, download: "diamond-bee-preset.json" }).click();
        setTimeout(() => URL.revokeObjectURL(url), 10000);
      }),
      button("Import", () => file.click()), file)));
}

export function discord(page) {
  const { schema, cfg } = app.config;
  const result = el("span", { role: "status" });
  page.append(el("div", { class: "stack" }, card("Discord reports", null,
    brief(schema.reports, cfg.reports, { group: "reports" }, ["enabled", "url", "every", "screenshot"]),
    el("div", { class: "row gap-top" }, button("Send a test", async () => {
      result.textContent = "Sending...";
      try {
        result.textContent = await act("test_report");
      } catch (error) {
        result.textContent = error.message;
      }
    }), result)),
  card("Linked accounts", "Run a copy on each computer. Alts follow the main account to its field.",
    form(schema.relay, cfg.relay, { group: "relay" }))));
}
