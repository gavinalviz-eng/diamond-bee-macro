// Small building blocks. Text always goes in as text, never as HTML.

export function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (value === undefined || value === null || value === false) continue;
    if (key === "class") node.className = value;
    else if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else if (key in node && key !== "list") node[key] = value;
    else node.setAttribute(key, value === true ? "" : value);
  }
  node.append(...children.flat().filter((c) => c !== null && c !== undefined && c !== false));
  return node;
}

export const button = (text, onclick, kind = "", props = {}) =>
  el("button", { type: "button", class: "btn " + kind, onclick: guard(onclick), ...props }, text);

export const card = (title, intro, ...children) =>
  el("section", { class: "card" }, title && el("h2", {}, title),
    intro && el("p", { class: "muted small" }, intro), ...children);

/** Run something that may fail, and say why if it does. */
export const guard = (work) => async (...args) => {
  try {
    return await work(...args);
  } catch (error) {
    toast(error.message);
  }
};

/** Rows of a name and an answer. */
export const facts = (rows) => el("dl", { class: "facts" }, rows.map(([name, value]) =>
  el("div", {}, el("dt", { class: "muted" }, name), el("dd", {}, value))));

let timer;
export function toast(text) {
  document.querySelector(".toast")?.remove();
  const box = el("div", { class: "toast", role: "status" }, text);
  document.body.append(box);
  clearTimeout(timer);
  timer = setTimeout(() => box.remove(), 5000);
}

/** Resolves to true, false, or the typed text when `input` is set. */
export function ask({ title, text, lines, yes = "OK", no = "Cancel", input }) {
  return new Promise((resolve) => {
    const field = input && el("input", { class: "input", "aria-label": input, maxLength: 80 });
    const box = el("dialog", { "aria-label": title },
      el("form", { method: "dialog", onsubmit: () => { box.returnValue = "yes"; } },
        el("h2", {}, title), text && el("p", {}, text),
        lines && el("ul", {}, lines.map((line) => el("li", {}, line))),
        field && el("p", {}, field),
        el("div", { class: "row" },
          no && el("button", { type: "button", class: "btn", onclick: () => box.close("no") }, no),
          el("button", { class: "btn go", value: "yes" }, yes))));
    box.addEventListener("close", () => {
      const agreed = box.returnValue === "yes";
      box.remove();
      resolve(agreed && field ? field.value.trim() : agreed);
    });
    document.body.append(box);
    box.showModal();
  });
}

/** A box of choices. options: [[text, value]]. Resolves to the value, or undefined when closed. */
export function choose({ title, options }) {
  return new Promise((resolve) => {
    let picked;
    const box = el("dialog", { "aria-label": title, class: "choose" }, el("h2", {}, title),
      el("div", { class: "choices" }, options.map(([text, value]) =>
        el("button", { type: "button", class: "btn", onclick: () => { picked = value; box.close(); } }, text))),
      el("div", { class: "row" }, el("button", { type: "button", class: "btn", onclick: () => box.close() }, "Cancel")));
    box.addEventListener("close", () => { box.remove(); resolve(picked); });
    document.body.append(box);
    box.showModal();
  });
}
