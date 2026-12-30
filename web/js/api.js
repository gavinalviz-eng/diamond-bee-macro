// Talks to the app, and holds the settings and live state the pages draw from.

export const app = {
  config: null,   // settings, schema, routes: from /api/config
  state: null,    // status, numbers, log, detection: from /api/state
  pending: 0,     // changes on their way, so our own edits do not redraw the page
};

async function request(path, options) {
  let reply;
  try {
    reply = await fetch(path, options);
  } catch {
    throw new Error("Diamond Bee is not running. Close this window and start it again.");
  }
  if (path === "/api/picture") return reply;
  const body = await reply.json().catch(() => ({}));
  if (!reply.ok) throw new Error(body.error || "Something went wrong");
  return body;
}

export async function post(path, body = {}) {
  app.pending++;
  try {
    const reply = await request(path, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-Diamond-Bee": "1" },
      body: JSON.stringify(body),
    });
    if (app.config) app.config.rev = reply.rev;
    return reply.result;
  } finally {
    app.pending--;
  }
}

export const act = (name, body) => post("/api/do/" + name, body);
export const loadConfig = async () => { app.config = await request("/api/config"); };
/** The hive's colour changed on the server, and the token lists with it. Open forms keep their values. */
export const loadTokens = async () => {
  const now = await request("/api/config");
  Object.assign(app.config.cfg, { tokens: now.cfg.tokens, duped: now.cfg.duped });
  Object.assign(app.config, { things: now.things, tokens: now.tokens });
};
export const loadState = async () => { app.state = await request("/api/state"); };
export const loadPreset = () => request("/api/preset");
export const loadPicture = () => request("/api/picture");
