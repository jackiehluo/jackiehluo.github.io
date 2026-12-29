import { pieces } from "./writing-data.js";

const KINDS = {
  essay: { glyph: "☉︎", label: "essay" },
  travel: { glyph: "☽︎", label: "travel letter" },
  elsewhere: { glyph: "✶︎", label: "elsewhere" },
  talk: { glyph: "↑", label: "talk" },
};
const HOME_VENUE = "the dream machine";
const NARROW = 760;
const EDGE = 28;
const GAP = 10;
const SVG = "http://www.w3.org/2000/svg";

const body = document.body;
const sky = document.getElementById("sky");
const rings = document.getElementById("rings");
const orb = document.getElementById("orb-container");
const orbit = document.getElementById("orbit");
const card = document.getElementById("card");
const list = document.getElementById("list");
const legend = document.querySelector(".legend");
const toggle = document.getElementById("toggle");
const corners = [...document.querySelectorAll(".corner")];

const yearOf = (piece) => Number(piece.date.slice(0, 4));
const newest = Math.max(...pieces.map(yearOf));
const oldest = Math.min(...pieces.map(yearOf));
const years = [...new Set(pieces.map(yearOf))].sort((a, b) => b - a);
const byYear = new Map(years.map((year) => [year, pieces.filter((p) => yearOf(p) === year)]));

const formatDate = (date) =>
  new Date(`${date}T12:00:00`)
    .toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" })
    .toLowerCase();

const element = (tag, className, text) => {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
};

const linkTo = (piece, className) => {
  const link = element("a", className);
  link.href = piece.url;
  link.target = "_blank";
  link.rel = "noopener";
  link.append(element("span", "glyph", KINDS[piece.kind].glyph), piece.title);
  link.setAttribute("aria-label", `${piece.title}, ${KINDS[piece.kind].label}, ${piece.venue}, ${formatDate(piece.date)}`);
  return link;
};

for (const { glyph, label } of Object.values(KINDS)) {
  const item = element("li");
  item.append(element("span", "glyph", glyph), label);
  legend.append(item);
}

const labels = pieces.map((piece) => {
  const link = linkTo(piece, newest - yearOf(piece) >= 6 ? "piece faint" : "piece");
  link.addEventListener("mouseenter", () => show(piece, link));
  link.addEventListener("focus", () => show(piece, link));
  link.addEventListener("mouseleave", hide);
  link.addEventListener("blur", hide);
  orbit.append(link);
  return link;
});

for (const year of years) {
  list.append(element("h2", "", String(year)));
  const items = element("ul");
  for (const piece of byYear.get(year)) {
    const item = element("li");
    item.append(linkTo(piece));
    if (piece.venue !== HOME_VENUE) item.append(element("span", "venue", piece.venue));
    if (piece.subtitle) item.append(element("span", "subtitle", piece.subtitle));
    items.append(item);
  }
  list.append(items);
}

const placed = new Map();

function show(piece, link) {
  const box = placed.get(link);
  if (!box) return;
  card.replaceChildren(
    element("div", "meta", `${formatDate(piece.date)}, ${piece.venue}`),
    element("div", "", piece.title),
    ...(piece.subtitle ? [element("div", "subtitle", piece.subtitle)] : []),
    element("div", "read", piece.kind === "talk" ? "watch ↗" : "read ↗"),
  );
  const width = sky.clientWidth;
  const height = sky.clientHeight;
  const cardWidth = card.offsetWidth;
  const cardHeight = card.offsetHeight;
  const left = Math.min(Math.max(box.left, EDGE), width - cardWidth - EDGE);
  const below = box.bottom + 8;
  const top = below + cardHeight < height - EDGE ? below : box.top - cardHeight - 8;
  card.style.transform = `translate(${left}px, ${top}px)`;
  orbit.classList.add("hovering");
  link.classList.add("active");
  card.classList.add("visible");
}

function hide() {
  orbit.classList.remove("hovering");
  labels.forEach((label) => label.classList.remove("active"));
  card.classList.remove("visible");
}

const overlaps = (a, b) =>
  a.left < b.right + GAP && a.right > b.left - GAP && a.top < b.bottom + GAP / 2 && a.bottom > b.top - GAP / 2;

function layout() {
  const width = sky.clientWidth;
  const height = sky.clientHeight;
  const cx = width / 2;
  const cy = height / 2;
  const orbSize = Math.round(Math.min(240, height * 0.28));
  orb.style.setProperty("--orb-size", `${orbSize}px`);

  const inner = orbSize / 2 + 36;
  const outer = height / 2 - 40;
  const stretch = Math.min(1.75, (width / 2 - 60) / outer);
  const span = Math.max(newest - oldest, 1);
  const radiusFor = (year) => inner + (outer - inner) * Math.sqrt((newest - year) / span);

  const taken = corners.map((corner) => {
    const rect = corner.getBoundingClientRect();
    const origin = sky.getBoundingClientRect();
    return { left: rect.left - origin.left, right: rect.right - origin.left, top: rect.top - origin.top, bottom: rect.bottom - origin.top };
  });
  taken.push({ left: cx - orbSize / 2, right: cx + orbSize / 2, top: cy - orbSize / 2, bottom: cy + orbSize / 2 });

  rings.replaceChildren();
  sky.querySelectorAll(".ring-year").forEach((node) => node.remove());
  let lastLabelled = -Infinity;
  for (const year of years) {
    const ry = radiusFor(year);
    const ellipse = document.createElementNS(SVG, "ellipse");
    ellipse.setAttribute("cx", cx);
    ellipse.setAttribute("cy", cy);
    ellipse.setAttribute("rx", ry * stretch);
    ellipse.setAttribute("ry", ry);
    rings.append(ellipse);
    if (ry - lastLabelled >= 22) {
      lastLabelled = ry;
      const tag = element("span", "ring-year", String(year));
      tag.style.left = `${cx}px`;
      tag.style.top = `${cy - ry}px`;
      sky.insertBefore(tag, orbit);
      taken.push({ left: cx - 18, right: cx + 18, top: cy - ry - 7, bottom: cy - ry + 7 });
    }
  }

  placed.clear();
  const golden = Math.PI * (3 - Math.sqrt(5));
  const steps = 90;
  let ok = true;

  years.forEach((year, yearIndex) => {
    const ry = radiusFor(year);
    const group = byYear.get(year);
    group.forEach((piece, i) => {
      const link = labels[pieces.indexOf(piece)];
      const w = link.offsetWidth;
      const h = link.offsetHeight;
      const start = yearIndex * golden * 2 + (i / group.length) * Math.PI * 2 + 0.3;
      for (let attempt = 0; attempt < steps * 3; attempt++) {
        const ring = Math.floor(attempt / steps);
        const step = attempt % steps;
        const angle = start + (step % 2 ? 1 : -1) * Math.ceil(step / 2) * ((Math.PI * 2) / steps);
        const r = ry + [0, -12, 12][ring];
        const x = cx + Math.cos(angle) * r * stretch;
        const y = cy + Math.sin(angle) * r;
        const box = { left: x - w / 2, right: x + w / 2, top: y - h / 2, bottom: y + h / 2 };
        if (box.left < EDGE || box.right > width - EDGE || box.top < EDGE / 2 || box.bottom > height - EDGE / 2) continue;
        if (taken.some((other) => overlaps(box, other))) continue;
        taken.push(box);
        placed.set(link, box);
        link.style.transform = `translate(${box.left}px, ${box.top}px)`;
        return;
      }
      ok = false;
    });
  });

  return ok;
}

let preferList = false;

function render() {
  hide();
  body.classList.remove("as-list");
  const fits = window.innerWidth > NARROW && !preferList && layout();
  body.classList.toggle("as-list", !fits);
  labels.forEach((label) => label.classList.toggle("placed", fits && placed.has(label)));
  toggle.textContent = fits ? "view as list" : "view as orbit";
  window.dispatchEvent(new Event("resize"));
}

toggle.addEventListener("click", () => {
  preferList = !body.classList.contains("as-list");
  render();
});

let pending;
window.addEventListener("resize", (event) => {
  if (!event.isTrusted) return;
  cancelAnimationFrame(pending);
  pending = requestAnimationFrame(render);
});

render();
document.fonts.ready.then(render);
