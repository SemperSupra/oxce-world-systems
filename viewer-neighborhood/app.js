"use strict";
/* Real Neighborhood viewer — playback over the 48 precomputed R18 cells run
   on the R34 real-catalog fixture. No interpolation between cells: a knob
   change loads that exact cell. */

const START = 2400, END = 2470;
let bundle = null;
let cellsById = new Map();
let cell = null;
let year = START;
let playing = false;
let yaw = -0.6, pitch = 0.45; // radians
let zoom = 1, panX = 0, panY = 0; // PTZ view state: zoom factor, pan in px
let lastFeedKey = "", lastStatusKey = "";

const $ = (s) => document.querySelector(s);
const canvas = $("#map"), ctx = canvas.getContext("2d");

function fmtYear(y) { return y.toFixed(1); }

function cellIdFromKnobs() {
  const v = (n) => document.querySelector(`input[name="${n}"]:checked`).value;
  return `b${v("branching")}-r${v("range")}-s${v("speed")}-m${v("maturation")}-i${v("interval")}`;
}

function describeParams(p) {
  return `${p.branching ? "Branching" : "Central"} · range ${p.max_leg_ly} ly · ` +
    `${p.speed_c}c · maturation ${p.maturation_years} yr · launch interval ${p.launch_interval_years} yr`;
}

/* ---------- projection ---------- */
function project(xyz) {
  const mode = $("#projection").value;
  let [x, y, z] = xyz;
  if (mode === "xy") return [x, -y, 0];
  if (mode === "xz") return [x, -z, 0];
  // rotate around Z (yaw), then around X (pitch)
  const cy = Math.cos(yaw), sy = Math.sin(yaw);
  [x, y] = [x * cy - y * sy, x * sy + y * cy];
  const cp = Math.cos(pitch), sp = Math.sin(pitch);
  [y, z] = [y * cp - z * sp, y * sp + z * cp];
  const f = 140, persp = f / (f + z);
  return [x * persp, -y * persp, z];
}

function toScreen(xyz) {
  const [px, py, depth] = project(xyz);
  const scale = Math.min(canvas.width, canvas.height) / 2 / 40;
  return [canvas.width / 2 + px * scale * zoom + panX, canvas.height / 2 + py * scale * zoom + panY, depth];
}

/* ---------- colony state ---------- */
function colonyAt(id) { return cell.colonies.find((c) => c.id === id); }
function starState(id) {
  if (id === bundle.origin) return "mature";
  const c = colonyAt(id);
  if (!c || year < c.arrived) return "unreached";
  if (year >= c.mature) return "mature";
  return "arrived";
}

/* ---------- drawing ---------- */
function draw() {
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  if (!cell) return;
  const pos = {};
  for (const s of bundle.stars) pos[s.id] = toScreen(s.xyz);

  // routes
  for (const e of cell.events) {
    const [x1, y1] = pos[e.from], [x2, y2] = pos[e.to];
    if (year >= e.arrive) {
      ctx.strokeStyle = "rgba(127,212,255,0.35)";
      ctx.lineWidth = 1.5;
      ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke();
    } else if (year >= e.depart) {
      const t = (year - e.depart) / (e.arrive - e.depart);
      const sx = x1 + (x2 - x1) * t, syy = y1 + (y2 - y1) * t;
      ctx.strokeStyle = "rgba(127,212,255,0.25)";
      ctx.setLineDash([4, 4]);
      ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke();
      ctx.setLineDash([]);
      ctx.fillStyle = "#7fd4ff";
      ctx.beginPath(); ctx.arc(sx, syy, 4, 0, Math.PI * 2); ctx.fill();
      ctx.strokeStyle = "#05080f"; ctx.lineWidth = 1; ctx.stroke();
    }
  }

  // stars, far to near for a simple depth cue
  const stars = [...bundle.stars].sort((a, b) => pos[b.id][2] - pos[a.id][2]);
  ctx.font = "12px system-ui, sans-serif";
  ctx.textBaseline = "middle";
  for (const s of stars) {
    const [x, y] = pos[s.id];
    const state = starState(s.id);
    if (s.id === bundle.origin) {
      ctx.fillStyle = "#ffd97a";
      ctx.font = "20px system-ui, sans-serif";
      ctx.fillText("✦", x - 10, y + 1);
      ctx.font = "12px system-ui, sans-serif";
    } else if (state === "mature") {
      ctx.save();
      ctx.translate(x, y); ctx.rotate(Math.PI / 4);
      ctx.fillStyle = "#1d4d2a"; ctx.fillRect(-6, -6, 12, 12);
      ctx.strokeStyle = "#9dffb0"; ctx.lineWidth = 2.5;
      ctx.strokeRect(-6, -6, 12, 12);
      ctx.restore();
    } else if (state === "arrived") {
      ctx.fillStyle = "#4db8e8";
      ctx.beginPath(); ctx.arc(x, y, 6, 0, Math.PI * 2); ctx.fill();
    } else {
      ctx.strokeStyle = "#93a7cc"; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.arc(x, y, 4.5, 0, Math.PI * 2); ctx.stroke();
    }
    ctx.fillStyle = state === "unreached" ? "#93a7cc" : "#dfe8ff";
    ctx.fillText(s.id, x + 11, y);
  }
  updateFeedAndStatus();
}

/* ---------- event feed + status (the text surface) ---------- */
function feedItems() {
  const items = [];
  for (const e of cell.events) {
    items.push({ y: e.depart, cls: "", text: `Ship departs ${e.from} for ${e.to}.` });
    items.push({ y: e.arrive, cls: "founding", text: `Colony founded at ${e.to} (from ${e.from}).` });
    if (e.mature > e.arrive) {
      items.push({ y: e.mature, cls: "maturity", text: `${e.to} matures and can launch its own ships.` });
    } else {
      items.push({ y: e.mature, cls: "maturity", text: `${e.to} is mature on arrival (0-year maturation).` });
    }
  }
  return items.sort((a, b) => a.y - b.y);
}

function updateFeedAndStatus() {
  const items = feedItems();
  const shown = items.filter((i) => i.y <= year);
  const key = cell.id + "|" + shown.length;
  if (key !== lastFeedKey) {
    lastFeedKey = key;
    const list = $("#feed-list");
    list.innerHTML = "";
    for (const i of shown) {
      const li = document.createElement("li");
      if (i.cls) li.className = i.cls;
      const yr = document.createElement("span");
      yr.className = "yr"; yr.textContent = fmtYear(i.y) + " — ";
      li.append(yr, document.createTextNode(i.text));
      list.append(li);
    }
    list.scrollTop = list.scrollHeight;
  }
  const next = items.find((i) => i.y > year);
  const skey = cell.id + "|" + Math.round(year * 2) + "|" + (next ? next.y : "end");
  if (skey !== lastStatusKey) {
    lastStatusKey = skey;
    const founded = cell.colonies.filter((c) => c.id !== bundle.origin && c.arrived <= year).length;
    const mature = cell.colonies.filter((c) => c.id !== bundle.origin && c.mature <= year).length;
    $("#feed-summary").textContent =
      `At year ${fmtYear(year)}: ${founded} of ${cell.settled} colonies founded, ${mature} mature.`;
    $("#status").textContent = next
      ? `Year ${fmtYear(year)}. Next event: ${fmtYear(next.y)} — ${next.text}`
      : `Year ${fmtYear(year)}. Scenario complete: ${cell.settled} colonies founded, ${cell.matured} mature by ${END}.`;
  }
}

/* ---------- playback ---------- */
let lastTs = null;
function tick(ts) {
  if (!playing) return;
  if (lastTs === null) lastTs = ts;
  const dt = (ts - lastTs) / 1000;
  lastTs = ts;
  year = Math.min(END, year + dt * parseFloat($("#rate").value));
  $("#year").value = year;
  $("#year-out").textContent = fmtYear(Math.round(year * 2) / 2);
  draw();
  if (year >= END) { setPlaying(false); return; }
  requestAnimationFrame(tick);
}
function setPlaying(on) {
  playing = on;
  lastTs = null;
  const b = $("#play");
  b.textContent = on ? "⏸ Pause" : "▶ Play";
  b.setAttribute("aria-pressed", String(on));
  if (on) requestAnimationFrame(tick);
}
$("#play").addEventListener("click", () => {
  if (!playing && year >= END) { year = START; $("#year").value = START; }
  setPlaying(!playing);
});
$("#year").addEventListener("input", (e) => {
  year = parseFloat(e.target.value);
  $("#year-out").textContent = fmtYear(year);
  draw();
});
$("#rate").addEventListener("change", () => { if (playing) lastTs = null; });
$("#projection").addEventListener("change", draw);
$("#reset-view").addEventListener("click", resetView);
/* ---------- layout: collapsible + resizable panels, About ---------- */
const mainEl = document.querySelector("main");
function wireToggle(btnId, cls) {
  const btn = $(btnId);
  if (!btn) return;
  btn.addEventListener("click", () => {
    const off = mainEl.classList.toggle(cls);
    btn.setAttribute("aria-pressed", String(!off));
  });
}
wireToggle("#toggle-knobs", "no-knobs");
wireToggle("#toggle-feed", "no-feed");
wireToggle("#toggle-systems", "no-systems");
const aboutPop = $("#about-pop"), aboutBtn = $("#about-btn");
function setAbout(open) {
  aboutPop.hidden = !open;
  aboutBtn.setAttribute("aria-expanded", String(open));
}
aboutBtn.addEventListener("click", () => setAbout(aboutPop.hidden));
$("#about-close").addEventListener("click", () => setAbout(false));
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && !aboutPop.hidden) setAbout(false);
});
function wireResize(handleId, varName, sign, fallback) {
  const h = $(handleId);
  if (!h) return;
  const current = () => parseFloat(getComputedStyle(mainEl).getPropertyValue(varName)) || fallback;
  let startX = 0, startW = 0;
  h.addEventListener("pointerdown", (e) => {
    startX = e.clientX; startW = current();
    h.setPointerCapture(e.pointerId);
    const move = (ev) => {
      const w = Math.min(460, Math.max(200, startW + sign * (ev.clientX - startX)));
      mainEl.style.setProperty(varName, w + "px");
    };
    const up = () => { h.removeEventListener("pointermove", move); h.removeEventListener("pointerup", up); };
    h.addEventListener("pointermove", move);
    h.addEventListener("pointerup", up);
  });
  h.addEventListener("dblclick", () => mainEl.style.removeProperty(varName));
  h.addEventListener("keydown", (e) => {
    const cur = current();
    if (e.key === "ArrowRight") { mainEl.style.setProperty(varName, Math.min(460, Math.max(200, cur + sign * 16)) + "px"); e.preventDefault(); }
    if (e.key === "ArrowLeft") { mainEl.style.setProperty(varName, Math.min(460, Math.max(200, cur - sign * 16)) + "px"); e.preventDefault(); }
  });
}
wireResize("#resize-knobs", "--kw", 1, 280);
wireResize("#resize-feed", "--fw", -1, 300);

$("#zoom-in").addEventListener("click", () => zoomCenter(1.3));
$("#zoom-out").addEventListener("click", () => zoomCenter(1 / 1.3));

/* ---------- PTZ: pan / tilt / zoom — mouse, touch, keyboard ---------- */
const ZOOM_MIN = 0.35, ZOOM_MAX = 8;
function clampView() {
  zoom = Math.min(ZOOM_MAX, Math.max(ZOOM_MIN, zoom));
  panX = Math.min(canvas.width, Math.max(-canvas.width, panX));
  panY = Math.min(canvas.height, Math.max(-canvas.height, panY));
}
function zoomAt(cx, cy, factor) {
  // keep the world point under (cx, cy) fixed on screen while zooming
  const r = canvas.getBoundingClientRect();
  const mx = (cx - r.left) * (canvas.width / r.width), my = (cy - r.top) * (canvas.height / r.height);
  const before = zoom;
  zoom = Math.min(ZOOM_MAX, Math.max(ZOOM_MIN, zoom * factor));
  const k = zoom / before;
  panX = mx - canvas.width / 2 - (mx - canvas.width / 2 - panX) * k;
  panY = my - canvas.height / 2 - (my - canvas.height / 2 - panY) * k;
  clampView();
  draw();
}
function zoomCenter(factor) {
  const r = canvas.getBoundingClientRect();
  zoomAt(r.left + r.width / 2, r.top + r.height / 2, factor);
}
function resetView() { yaw = -0.6; pitch = 0.45; zoom = 1; panX = 0; panY = 0; draw(); }

const pointers = new Map();
let panGesture = false, pinchDist = 0, pinchMid = null, spaceHeld = false;
canvas.addEventListener("contextmenu", (e) => e.preventDefault());
canvas.addEventListener("pointerdown", (e) => {
  canvas.setPointerCapture(e.pointerId);
  pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
  panGesture = e.button === 2 || e.ctrlKey || e.metaKey || e.altKey || spaceHeld;
  if (pointers.size === 2) {
    const [p, q] = [...pointers.values()];
    pinchDist = Math.hypot(p.x - q.x, p.y - q.y);
    pinchMid = { x: (p.x + q.x) / 2, y: (p.y + q.y) / 2 };
  }
});
canvas.addEventListener("pointermove", (e) => {
  if (!pointers.has(e.pointerId)) return;
  const prev = pointers.get(e.pointerId);
  const dx = e.clientX - prev.x, dy = e.clientY - prev.y;
  pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
  if (pointers.size === 2) {
    const [p, q] = [...pointers.values()];
    const d = Math.hypot(p.x - q.x, p.y - q.y);
    const mid = { x: (p.x + q.x) / 2, y: (p.y + q.y) / 2 };
    if (pinchDist > 0 && d > 0) zoomAt(mid.x, mid.y, d / pinchDist);
    if (pinchMid) { panX += mid.x - pinchMid.x; panY += mid.y - pinchMid.y; clampView(); draw(); }
    pinchDist = d; pinchMid = mid;
    return;
  }
  if (panGesture || spaceHeld) { panX += dx; panY += dy; clampView(); draw(); return; }
  if ($("#projection").value !== "3d") return;
  yaw += dx * 0.008;
  pitch += dy * 0.008;
  pitch = Math.max(-1.4, Math.min(1.4, pitch));
  draw();
});
function endPointer(e) {
  pointers.delete(e.pointerId);
  if (pointers.size < 2) { pinchDist = 0; pinchMid = null; }
  if (pointers.size === 0) panGesture = false;
}
canvas.addEventListener("pointerup", endPointer);
canvas.addEventListener("pointercancel", endPointer);
canvas.addEventListener("wheel", (e) => {
  e.preventDefault();
  zoomAt(e.clientX, e.clientY, Math.exp(-e.deltaY * 0.0015));
}, { passive: false });
/* Keyboard PTZ is document-level so it also works right after clicking a
   transport button (focus sits on the button, not the canvas). Form
   controls keep their native keys: the year slider, the radio knobs and
   the selects are never hijacked, and Space still activates a focused
   button — Space-pan applies only when the canvas itself is the target. */
document.addEventListener("keydown", (e) => {
  const t = e.target;
  if (t && (t.tagName === "INPUT" || t.tagName === "SELECT" || t.tagName === "TEXTAREA" || (t.classList && t.classList.contains("resize-handle")))) return;
  const step = 0.12, panStep = 28;
  if (e.key === " ") {
    if (t === canvas) { spaceHeld = true; e.preventDefault(); }
    return;
  }
  if (e.key === "ArrowLeft") { yaw -= step; draw(); e.preventDefault(); }
  else if (e.key === "ArrowRight") { yaw += step; draw(); e.preventDefault(); }
  else if (e.key === "ArrowUp") { pitch -= step; draw(); e.preventDefault(); }
  else if (e.key === "ArrowDown") { pitch += step; draw(); e.preventDefault(); }
  else if (e.key === "+" || e.key === "=") { zoomCenter(1.25); e.preventDefault(); }
  else if (e.key === "-" || e.key === "_") { zoomCenter(1 / 1.25); e.preventDefault(); }
  else if (e.key === "0") { resetView(); e.preventDefault(); }
  else if (e.key === "w" || e.key === "W") { panY -= panStep; clampView(); draw(); e.preventDefault(); }
  else if (e.key === "s" || e.key === "S") { panY += panStep; clampView(); draw(); e.preventDefault(); }
  else if (e.key === "a" || e.key === "A") { panX -= panStep; clampView(); draw(); e.preventDefault(); }
  else if (e.key === "d" || e.key === "D") { panX += panStep; clampView(); draw(); e.preventDefault(); }
});
document.addEventListener("keyup", (e) => { if (e.key === " ") spaceHeld = false; });


/* ---------- knobs ---------- */
function selectCell() {
  cell = cellsById.get(cellIdFromKnobs());
  lastFeedKey = ""; lastStatusKey = "";
  $("#cell-id").textContent = cell.id;
  $("#cell-summary").textContent =
    `By ${END} (end state): ${cell.settled} colonies founded, ${cell.matured} mature — ${describeParams(cell.params)}.`;
  $("#verify-line").textContent =
    `Ledger SHA-256 ${cell.event_sha256.slice(0, 12)}… · verified ${cell.verified}.`;
  draw();
}
for (const input of document.querySelectorAll(".knobs input[type=radio]")) {
  input.addEventListener("change", selectCell);
}

/* ---------- the systems (real catalog annotations) ---------- */
function renderSystems(b) {
  const list = $("#systems-list");
  if (!list) return;
  const stars = [...b.stars].sort((x, y) => x.distance_ly - y.distance_ly);
  for (const s of stars) {
    const li = document.createElement("li");
    let text = `${s.name || s.id} — ${s.distance_ly.toFixed(2)} ly`;
    if (s.spectral) text += ` · ${s.spectral}`;
    if (s.note) text += ` · ${s.note}`;
    if (s.planets && s.planets.length) {
      text += ` · ${s.planets.length} known planet${s.planets.length > 1 ? "s" : ""}: ` +
        s.planets.map((p) => (p.year ? `${p.name} (${p.year})` : p.name)).join(", ");
    }
    li.textContent = text;
    list.appendChild(li);
  }
}

/* ---------- load ---------- */
fetch("data/bundle.json")
  .then((r) => { if (!r.ok) throw new Error("bundle fetch failed: " + r.status); return r.json(); })
  .then((b) => {
    bundle = b;
    cellsById = new Map(b.cells.map((c) => [c.id, c]));
    renderSystems(b);
    selectCell();
  })
  .catch((err) => {
    $("#cell-summary").textContent =
      "Could not load data/bundle.json (" + err.message + "). Serve this folder over HTTP; " +
      "browsers block data fetches from file:// pages.";
  });
