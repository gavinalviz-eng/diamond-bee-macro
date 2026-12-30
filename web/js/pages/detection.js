// Live view with boxes, the on/off switch, and every detection and walking setting.
import { act, app, loadConfig, loadPicture } from "../api.js";
import { button, card, el } from "../components/dom.js";
import { form } from "../components/form.js";

export const DOTS = { off: "", starting: "busy", waiting: "busy", stalled: "bad", error: "bad",
  looking: "good", seeing: "good", locked: "good" };
const AIM = { Center: 0, Top: -0.5, Bottom: 0.5 };
const css = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();

function paint(canvas, picture, look, tune, walkingTo) {
  const scale = 2;            // drawn at twice the size so labels stay sharp
  canvas.width = picture.width * scale;
  canvas.height = picture.height * scale;
  const g = canvas.getContext("2d");
  g.imageSmoothingEnabled = true;
  g.drawImage(picture, 0, 0, canvas.width, canvas.height);
  g.font = "600 24px " + css("--font");
  g.textBaseline = "middle";
  for (const [label, sure, x, y, w, h] of look.found) {
    if (sure < tune.confidence) continue;
    const wanted = tune.target === "Any" || tune.target === label;
    const colour = css(wanted ? "--accent" : "--diamond");
    const [bw, bh] = [w * canvas.width, h * canvas.height];
    const [left, top] = [x * canvas.width - bw / 2, y * canvas.height - bh / 2];
    g.strokeStyle = g.fillStyle = colour;
    g.lineWidth = label === walkingTo ? 7 : 4;
    g.strokeRect(left, top, bw, bh);
    const text = `${label} ${Math.round(sure * 100)}%`;
    const wide = g.measureText(text).width + 16;
    const lx = Math.max(0, Math.min(left - 2, canvas.width - wide));
    const ly = top > 36 ? top - 34 : top + bh + 2;
    g.fillRect(lx, ly, wide, 32);
    if (wanted) {
      g.beginPath();
      g.arc(x * canvas.width, y * canvas.height + AIM[tune.point] * bh, 6, 0, 7);
      g.fill();
    }
    g.fillStyle = css("--on-accent");
    g.fillText(text, lx + 8, ly + 17);
  }
}

export function detection(page) {
  const { cfg, schema } = app.config;
  const tune = cfg.detect;
  const canvas = el("canvas", { role: "img", "aria-label": "Live view of the game with detected targets" });
  const empty = el("p", { class: "empty" });
  const dot = el("span", { class: "dot" });
  const status = el("strong", {});
  const meter = el("div", { class: "meter muted small" });
  const covered = el("p", { class: "small muted", hidden: true },
    "Roblox is not in front, so another window may cover it. Put this window beside it.");
  const retry = button("Try again", () => act("retry_detection"), "", { hidden: true });
  const pick = (...keys) => keys.map((k) => schema.detect.find((f) => f.key === k));
  const where = { group: "detect" };
  let seen = "";      // labels the menus were built with

  const film = button("Record", () => act("film"), "go");
  const filmed = el("p", { class: "muted", role: "status" });

  const settings = el("div", { class: "stack" });
  const draw = () => {
    settings.replaceChildren(
      card("Target", null, form(pick("target", "confidence"), tune, where, { sliders: true })),
      card("Model", null, form(pick("model"), tune, where, { sliders: true }),
        el("div", { class: "row gap-top" },
          button("Open models folder", () => act("open_models")),
          button("Refresh list", async () => { await loadConfig(); Object.assign(tune, app.config.cfg.detect); draw(); }))),
      card(null, null, el("details", {}, el("summary", {}, "Fine tuning"),
        el("p", { class: "muted small" }, "These work as they are. Change them only if it walks badly."),
        form(pick("fps", "point", "device", "overlap", "speed", "smoothing", "confirm", "patience"), tune, where, { sliders: true }))));
  };
  draw();

  page.append(el("div", { class: "detect" },
    el("div", { class: "stack" },
      card(null, null,
        form(pick("enabled"), tune, where),
        el("div", { class: "row gap-top", role: "status" }, dot, status, retry),
        el("div", { class: "live gap-top" }, canvas, empty), meter, covered),
      card("Training pictures", "For teaching a YOLO model the tokens. No model is needed for this. It saves the Roblox window about "
          + "every 2 seconds in data/training on this computer, while the macro runs or while you play. Names and chat on screen are in the pictures too.",
        el("div", { class: "row gap-top" }, film, button("Save one picture", () => act("save_example")),
          button("Open folder", () => act("open_training"))), filmed)),
    settings));

  let live = true;
  (async () => {
    // One picture at a time: a slow computer gets fewer pictures, not a queue of them.
    while (live) {
      const d = app.state?.detect;
      if (d?.on && d.state !== "error" && !document.hidden) {
        try {
          const reply = await loadPicture();
          if (reply.status === 200) {
            const look = JSON.parse(reply.headers.get("X-Look"));
            const picture = await createImageBitmap(await reply.blob());
            if (!live) break;
            paint(canvas, picture, look, tune, app.state.detect.target);
            picture.close();
            covered.hidden = look.front;
          }
        } catch { /* the status line already says what is wrong */ }
      }
      await new Promise((r) => setTimeout(r, 80));
    }
  })();

  const update = (state) => {
    const d = state.detect;
    film.textContent = state.film.on ? "Stop recording" : "Record";
    filmed.textContent = state.film.on || state.film.saved ? `${state.film.saved} pictures saved${state.film.on ? " so far. Keep Roblox in front." : ""}` : "";
    dot.className = "dot " + DOTS[d.state];
    status.textContent = d.text;
    retry.hidden = d.state !== "error";
    const showing = ["looking", "seeing", "locked"].includes(d.state);
    canvas.style.visibility = showing ? "" : "hidden";
    empty.hidden = showing;
    empty.textContent = d.on ? d.text : "Turn on AI detection to see what it recognises.";
    if (!showing) covered.hidden = true;
    meter.replaceChildren(...(showing ? [`${d.fps.toFixed(0)} frames per second`, `${d.ms.toFixed(0)} ms per look`,
      `${d.count} to walk to`, d.device && `Running on ${d.device}`] : [])
      .filter(Boolean).map((t) => el("span", {}, t)));
    if (d.labels.join() !== seen) {
      seen = d.labels.join();
      if (!settings.contains(document.activeElement)) draw();
    }
  };
  update.close = () => { live = false; };
  return update;
}
