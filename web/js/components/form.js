// Inputs for a list of settings. Good values save at once; bad ones say why.
import { loadTokens, act, app, post } from "../api.js";
import { button, el } from "./dom.js";

let count = 0;

function options(field, value) {
  const c = app.config;
  const found = {
    choice: field.choices, pattern: c.patterns,
    model: ["", ...c.models],
    label: ["Any", ...(app.state?.detect.labels.length ? app.state.detect.labels : c.tokens)],
  }[field.kind];
  // Keep a saved value visible even if its file or label is missing right now.
  return found && !found.includes(value) ? [...found, value] : found;
}

/**
 * @param fields  schema entries to show
 * @param values  the settings object they belong to
 * @param where   {group, id} sent back with each change
 * @param opts    sliders: add a slider to bounded numbers; changed: called after a save
 */
export function form(fields, values, where, { sliders = false, changed = () => {} } = {}) {
  return el("div", { class: "form" }, fields.map((f) => row(f, values, where, sliders, changed)));
}

/** The settings people change, with the others folded away under "More options". */
export function brief(fields, values, where, basic, opts) {
  const first = basic.map((key) => fields.find((f) => f.key === key)).filter(Boolean);
  const rest = fields.filter((f) => !basic.includes(f.key));
  return el("div", { class: "brief" }, first.length > 0 && form(first, values, where, opts),
    rest.length > 0 && el("details", {}, el("summary", {}, "More options"), form(rest, values, where, opts)));
}

function row(field, values, where, sliders, changed) {
  const id = "f" + ++count;
  const value = values[field.key];
  const error = el("p", { class: "error-text", role: "alert", hidden: true });
  const help = field.help && el("p", { class: "muted small note", id: id + "h" }, field.help);
  let input, wait;

  const save = async (next) => {
    try {
      values[field.key] = await post("/api/set", { ...where, key: field.key, value: next });
      error.hidden = true;
      input.classList.remove("bad");
      if (where.group === "settings" && field.key === "hive") await loadTokens();
      changed(field.key);
    } catch (problem) {
      error.textContent = problem.message;
      error.hidden = false;
      input.classList.add("bad");
    }
  };
  // Typing saves after a short pause. Leaving the box saves straight away.
  const soon = () => { clearTimeout(wait); wait = setTimeout(() => save(input.value), 350); };
  const now = () => { clearTimeout(wait); save(input.value); };
  const base = { id, "aria-describedby": help ? id + "h" : null };

  if (field.kind === "bool") {
    input = el("input", { ...base, type: "checkbox", class: "toggle", role: "switch", checked: value,
      onchange: () => save(input.checked) });
    return el("div", { class: "field switch" },
      el("div", {}, el("label", { htmlFor: id }, field.label), help, error), input);
  }

  const extras = [];
  const choices = options(field, value);
  if (choices) {
    input = el("select", { ...base, class: "input", onchange: now },
      choices.map((c) => el("option", { value: c, selected: c === value }, c || "None chosen")));
  } else {
    const number = field.kind === "int" || field.kind === "float";
    input = el("input", { ...base, class: "input" + (number ? " number" : ""), value: String(value),
      type: field.kind === "secret" ? "password" : "text", autocomplete: "off", spellcheck: false,
      inputMode: number ? "decimal" : "text", oninput: soon, onchange: now });
    if (number && sliders) {
      const slider = el("input", { type: "range", class: "range", min: field.lo, max: field.hi,
        step: field.kind === "int" ? 1 : 0.01, value, "aria-label": field.label,
        oninput: () => { input.value = slider.value; soon(); } });
      input.addEventListener("input", () => { slider.value = input.value; });
      extras.push(slider);
    }
    if (field.kind === "route") {
      const list = el("datalist", { id: id + "l" },
        app.config.routes.filter((r) => !/ \(Glider\)$| > Hive$/.test(r.name)).map((r) => el("option", { value: r.name })));
      input.setAttribute("list", id + "l");
      extras.push(list);
    }
  }
  const parts = extras[0]?.type === "range" ? [...extras, input] : [input, ...extras];
  return el("div", { class: "field" }, el("label", { htmlFor: id }, field.label),
    el("div", {}, el("div", { class: "control" }, parts), help, error));
}
