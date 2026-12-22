"use strict";

const HOURS = 3;
const STEP_SECONDS = 30 * 60;
const MAX_AHEAD_SECONDS = 24 * 3600;
const REFRESH_MS = 60 * 1000;

const state = {
  guide: null,
  channels: [],
  settings: null,
  start: null,       // epoch seconds of the left edge; null = follow "now"
  row: 0,
  col: 0,
  overlay: null,     // "details" | "settings" | null
};

const $ = (id) => document.getElementById(id);

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

async function api(path, options) {
  const res = await fetch(path, options);
  const body = await res.json();
  if (!res.ok) throw new Error(body.error || res.statusText);
  return body;
}

function showBanner(message) {
  $("banner").textContent = message;
  $("banner").classList.toggle("hidden", !message);
}

// ---------- Data ----------

async function loadGuide() {
  const params = new URLSearchParams({ hours: HOURS });
  if (state.start !== null) params.set("start", state.start);
  const focusTime = focusedTime();
  try {
    state.guide = await api(`/api/guide?${params}`);
    showBanner("");
  } catch (err) {
    showBanner(`Could not load guide: ${err.message}`);
    return;
  }
  clampRow();
  state.col = colAtTime(state.row, focusTime);
  render();
}

async function loadSettings() {
  [state.settings, state.channels] = await Promise.all([api("/api/settings"), api("/api/channels")]);
}

async function saveSettings(patch) {
  state.settings = await api("/api/settings", {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(patch),
  });
}

// ---------- Focus ----------

function rows() {
  return state.guide ? state.guide.channels : [];
}

function focusedProgram() {
  const row = rows()[state.row];
  return row ? row.programs[state.col] : null;
}

function focusedTime() {
  const p = focusedProgram();
  if (!p || !state.guide) return state.guide ? state.guide.now : null;
  return Math.max(p.start, state.guide.start);
}

function clampRow() {
  state.row = Math.max(0, Math.min(state.row, rows().length - 1));
}

function colAtTime(rowIndex, time) {
  const row = rows()[rowIndex];
  if (!row || time === null) return 0;
  const idx = row.programs.findIndex((p) => p.start <= time && time < p.end);
  return idx === -1 ? 0 : idx;
}

function moveVertical(delta) {
  const time = focusedTime();
  const next = state.row + delta;
  if (next < 0 || next >= rows().length) return;
  state.row = next;
  state.col = colAtTime(next, time);
  render();
}

async function moveHorizontal(delta) {
  const row = rows()[state.row];
  if (!row) return;
  const next = state.col + delta;
  if (next >= 0 && next < row.programs.length && isVisible(row.programs[next])) {
    state.col = next;
    render();
    return;
  }
  await shiftWindow(delta);
}

function isVisible(program) {
  return program.end > state.guide.start && program.start < state.guide.end;
}

async function shiftWindow(delta) {
  const earliest = state.guide.now - (state.guide.now % STEP_SECONDS);
  const latest = earliest + MAX_AHEAD_SECONDS;
  const next = state.guide.start + delta * STEP_SECONDS;
  if (next < earliest || next > latest) return;
  // Back at the current slot: follow "now" again so periodic refreshes advance the guide.
  state.start = next === earliest ? null : next;
  await loadGuide();
}

// ---------- Rendering ----------

function px(seconds) {
  return `calc(var(--px-per-min) * ${seconds / 60})`;
}

function render() {
  const g = state.guide;
  $("clock").textContent = g.now_label;

  const grid = el("div", "grid");
  const timeline = el("div", "timeline");
  timeline.append(el("div", "corner"));
  const slots = el("div", "slots");
  for (const slot of g.slots) {
    const s = el("div", "slot", slot.label);
    s.style.left = px(slot.time - g.start);
    s.style.width = px(STEP_SECONDS);
    slots.append(s);
  }
  timeline.append(slots);
  grid.append(timeline);

  if (g.channels.length === 0) {
    grid.append(el("div", "loading", "No channels to show. Add favorites or turn off \"Show favorites only\" in Settings (S)."));
  }

  g.channels.forEach((channel, rowIndex) => {
    const row = el("div", rowIndex === state.row ? "row focused-row" : "row");
    const info = el("div", "channel");
    info.append(el("span", "number", channel.number), el("span", "name", channel.name));
    if (channel.favorite) info.append(el("span", "star", "\u2605"));
    row.append(info);

    const lane = el("div", "programs");
    channel.programs.forEach((p, colIndex) => {
      const visibleStart = Math.max(p.start, g.start);
      const visibleEnd = Math.min(p.end, g.end);
      const classes = ["program"];
      if (p.airing) classes.push("airing");
      if (p.locked) classes.push("locked");
      if (rowIndex === state.row && colIndex === state.col) classes.push("focused");

      const cell = el("div", classes.join(" "));
      cell.style.left = px(visibleStart - g.start);
      cell.style.width = px(visibleEnd - visibleStart);
      cell.append(el("div", "title", p.title), el("div", "time", `${p.start_label} – ${p.end_label}`));
      cell.addEventListener("click", () => {
        state.row = rowIndex;
        state.col = colIndex;
        render();
        openDetails();
      });
      lane.append(cell);
    });
    row.append(lane);
    grid.append(row);
  });

  if (g.now >= g.start && g.now < g.end) {
    const line = el("div", "now-line");
    line.style.left = `calc(var(--channel-col) + ${px(g.now - g.start)})`;
    grid.append(line);
  }

  $("guide").replaceChildren(grid);
  const focused = document.querySelector(".program.focused");
  if (focused) focused.scrollIntoView({ block: "nearest", inline: "nearest" });
}

// ---------- Overlays ----------

function openDetails() {
  const p = focusedProgram();
  if (!p) return;
  const channel = rows()[state.row];
  $("details-channel").textContent = `${channel.number}  ${channel.name}`;
  $("details-title").textContent = p.title;
  $("details-time").textContent = `${p.start_label} – ${p.end_label}`;
  $("details-rating").textContent = p.rating;
  $("details-genre").textContent = p.genre;
  $("details-airing").classList.toggle("hidden", !p.airing);
  $("details-description").textContent = p.locked
    ? "This program is locked by parental control. Change the maximum rating in Settings."
    : p.description;
  openOverlay("details");
}

function openSettings() {
  const form = $("settings-form");
  const s = state.settings;
  form.clock_format.value = s.clock_format;
  form.utc_offset_hours.value = String(s.utc_offset_hours);
  form.max_rating.value = s.max_rating;
  form.favorites_only.checked = s.favorites_only;

  const list = $("favorites-list");
  list.replaceChildren(...state.channels.map((c) => {
    const label = el("label");
    const box = el("input");
    box.type = "checkbox";
    box.name = "favorites";
    box.value = c.id;
    box.checked = s.favorites.includes(c.id);
    label.append(box, ` ${c.number} ${c.name}`);
    return label;
  }));

  $("settings-error").classList.add("hidden");
  openOverlay("settings");
}

function openOverlay(name) {
  state.overlay = name;
  $(name).classList.remove("hidden");
}

function closeOverlay() {
  if (!state.overlay) return;
  $(state.overlay).classList.add("hidden");
  state.overlay = null;
}

async function submitSettings(event) {
  event.preventDefault();
  const form = event.target;
  const patch = {
    clock_format: form.clock_format.value,
    utc_offset_hours: Number(form.utc_offset_hours.value),
    max_rating: form.max_rating.value,
    favorites_only: form.favorites_only.checked,
    favorites: [...form.querySelectorAll("input[name=favorites]:checked")].map((b) => b.value),
  };
  try {
    await saveSettings(patch);
  } catch (err) {
    $("settings-error").textContent = err.message;
    $("settings-error").classList.remove("hidden");
    return;
  }
  closeOverlay();
  await loadGuide();
}

async function toggleFavorite() {
  const channel = rows()[state.row];
  if (!channel) return;
  const favorites = channel.favorite
    ? state.settings.favorites.filter((id) => id !== channel.id)
    : [...state.settings.favorites, channel.id];
  try {
    await saveSettings({ favorites });
  } catch (err) {
    showBanner(`Could not update favorites: ${err.message}`);
    return;
  }
  await loadGuide();
}

// ---------- Input ----------

async function onKey(event) {
  if (state.overlay) {
    if (event.key === "Escape" || (event.key === "Backspace" && state.overlay === "details")) {
      event.preventDefault();
      closeOverlay();
    }
    return;
  }
  const actions = {
    ArrowUp: () => moveVertical(-1),
    ArrowDown: () => moveVertical(1),
    ArrowLeft: () => moveHorizontal(-1),
    ArrowRight: () => moveHorizontal(1),
    Enter: openDetails,
    f: toggleFavorite,
    F: toggleFavorite,
    s: openSettings,
    S: openSettings,
  };
  const action = actions[event.key];
  if (!action || !state.guide) return;
  event.preventDefault();
  await action();
}

function buildTimeZoneOptions() {
  const select = $("tz-select");
  for (let offset = -12; offset <= 14; offset += 0.5) {
    const sign = offset < 0 ? "-" : "+";
    const abs = Math.abs(offset);
    const label = `UTC${sign}${String(Math.floor(abs)).padStart(2, "0")}:${abs % 1 ? "30" : "00"}`;
    const option = el("option", null, label);
    option.value = String(offset);
    select.append(option);
  }
}

async function init() {
  buildTimeZoneOptions();
  document.addEventListener("keydown", onKey);
  $("settings-form").addEventListener("submit", submitSettings);
  $("settings-cancel").addEventListener("click", closeOverlay);
  try {
    await loadSettings();
  } catch (err) {
    showBanner(`Could not load settings: ${err.message}`);
    return;
  }
  await loadGuide();
  setInterval(loadGuide, REFRESH_MS);
}

init();
