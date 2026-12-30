// A handle that moves its row up and down by dragging, or with the arrow keys.
import { el } from "./dom.js";
import { icon } from "./icons.js";

/** drop(place) saves the new place of the row and draws the list again. */
export function grip(name, row, drop) {
  const node = el("button", { type: "button", class: "grip", "aria-label": `Move ${name}. Use the up and down arrow keys.`,
    title: "Drag to change the order" }, icon("grip"));
  const place = () => [...row().parentNode.children].indexOf(row());

  node.addEventListener("keydown", (e) => {
    const to = place() + { ArrowUp: -1, ArrowDown: 1 }[e.key];
    if (Number.isNaN(to)) return;
    e.preventDefault();
    if (to >= 0 && to < row().parentNode.children.length) drop(to);
  });

  node.addEventListener("pointerdown", (e) => {
    if (e.button) return;
    e.preventDefault();
    const box = row(), list = box.parentNode, first = place(), before = [...list.children];
    let from = e.clientY + scroller(box).scrollTop, last = e.clientY;
    node.setPointerCapture(e.pointerId);
    box.classList.add("dragging");

    const follow = () => {
      const view = scroller(box), edge = view.getBoundingClientRect();
      if (last < edge.top + 40) view.scrollTop -= 8;
      if (last > edge.bottom - 40) view.scrollTop += 8;
      const shift = () => { box.style.transform = `translateY(${last + view.scrollTop - from}px)`; };
      shift();
      // The neighbours move out of the way. Moving the held row itself would drop it.
      const step = (other, put) => {
        const top = box.offsetTop;
        put(other);
        from += box.offsetTop - top;
        shift();
      };
      const middle = () => { const b = box.getBoundingClientRect(); return b.top + b.height / 2; };
      const centre = (n) => { const b = n.getBoundingClientRect(); return b.top + b.height / 2; };
      while (box.previousElementSibling && middle() < centre(box.previousElementSibling)) step(box.previousElementSibling, (n) => box.after(n));
      while (box.nextElementSibling && middle() > centre(box.nextElementSibling)) step(box.nextElementSibling, (n) => box.before(n));
    };
    const timer = setInterval(follow, 16);        // keeps scrolling while held at an edge
    const move = (m) => { last = m.clientY; };
    const end = (m) => {
      clearInterval(timer);
      if (m.type === "pointerup") { last = m.clientY; follow(); }
      node.removeEventListener("pointermove", move);
      node.removeEventListener("pointerup", end);
      node.removeEventListener("pointercancel", end);
      box.classList.remove("dragging");
      box.style.transform = "";
      if (m.type === "pointercancel") list.replaceChildren(...before);
      else if (place() !== first) drop(place());
    };
    node.addEventListener("pointermove", move);
    node.addEventListener("pointerup", end);
    node.addEventListener("pointercancel", end);
  });
  return node;
}

const scroller = (node) => node.closest(".page");
