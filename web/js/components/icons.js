// Small line icons drawn for Diamond Bee, and a picture character for each field.
const NS = "http://www.w3.org/2000/svg";
const SHAPES = {
  gather: "M4 20c0-8 5-13 16-15 0 9-5 14-13 13M4 20l7-8",
  collect: "M4 9l8-5 8 5v9l-8 4-8-4zM4 9l8 4 8-4M12 13v9",
  planters: "M6 14h12l-2 7H8zM12 14V8M12 9C8 9 6 7 6 3c4 0 6 2 6 6zM12 8c0-3 2-5 6-5 0 4-2 6-6 6",
  "auto progression": "M4 20V15h5v-5h5V5h6M16 2l4 3-4 3",
  status: "M3 13h4l3-8 4 14 3-6h4",
  tools: "M14 6a4 4 0 0 1 5-3l-2 3 1 2 3-1a4 4 0 0 1-5 4l-9 9-3-3z",
  settings: "M4 7h9M17 7h3M4 17h3M11 17h9M13 7a2 2 0 1 0 4 0 2 2 0 1 0-4 0M7 17a2 2 0 1 0 4 0 2 2 0 1 0-4 0",
  search: "M4 10a6 6 0 1 0 12 0 6 6 0 1 0-12 0M15 15l5 5",
  boosts: "M12 21V9M6 12l6-7 6 7",
  eye: "M2 12c5-8 15-8 20 0-5 8-15 8-20 0zM9 12a3 3 0 1 0 6 0 3 3 0 1 0-6 0",
  move: "M12 3v18M3 12h18M9 6l3-3 3 3M9 18l3 3 3-3M6 9l-3 3 3 3M18 9l3 3-3 3",
  rotate: "M19 8a8 8 0 1 0 1 6M20 3v5h-5",
  tilt: "M5 19C5 11 10 6 18 6M14 2l4 4-4 4M5 19h9",
  arrow: "M12 20V4M6 10l6-6 6 6",
  up: "M7 14l5-5 5 5",
  down: "M7 10l5 5 5-5",
  check: "M5 13l5 5 9-11",
  forever: "M12 12c-3-5-9-5-9 0s6 5 9 0 9-5 9 0-6 5-9 0",
  walk: "M11 4a1.500 1.500 0 1 0 3 0 1.500 1.500 0 1 0-3 0M12 9l-1 6 3 3v4M11 15l-3 6M12 9l-4 2v3M12 9l3 3h3",
  skull: "M6 16a8 8 0 1 1 12 0v3H6zM9 11h.01M15 11h.01M10 19v2M14 19v2",
  grip: "M9 6h.01M15 6h.01M9 12h.01M15 12h.01M9 18h.01M15 18h.01",
  plus: "M12 5v14M5 12h14",
  edit: "M4 20l1-5L16 4l4 4L9 19z",
  start: "M7 4l13 8-13 8z",
  pause: "M8 5v14M16 5v14",
  stop: "M6 6h12v12H6z",
};

export function icon(name) {
  const svg = document.createElementNS(NS, "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  svg.setAttribute("class", "icon " + name);
  const path = document.createElementNS(NS, "path");
  path.setAttribute("d", SHAPES[name]);
  svg.append(path);
  return svg;
}

export const FIELD_ICONS = { Bamboo: "🎋", "Blue Flower": "🪻", Cactus: "🌵", Clover: "🍀", Coconut: "🥥",
  Dandelion: "🌼", "Mountain Top": "⛰️", Mushroom: "🍄", "Pepper Patch": "🌶️", "Pine Tree": "🌲",
  "Pineapple Patch": "🍍", Pumpkin: "🎃", Rose: "🌹", Spider: "🕷️", Strawberry: "🍓", Stump: "🪵", Sunflower: "🌻" };
