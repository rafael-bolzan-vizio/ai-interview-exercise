"use strict";

const HOURS = 3;
const STEP_SECONDS = 30 * 60;
const MAX_AHEAD_SECONDS = 24 * 3600;
const REFRESH_MS = 60 * 1000;

const RATING_OPTIONS = [
  ["TV-Y", "TV-Y (all children)"],
  ["TV-G", "TV-G (general audience)"],
  ["TV-PG", "TV-PG (parental guidance)"],
  ["TV-14", "TV-14 (14 and older)"],
  ["TV-MA", "TV-MA (no restriction)"],
];

// Settings menu rows. Left/Right cycles `options`; Enter opens a `submenu` or runs an `action`.
const SETTINGS_ROWS = [
  { key: "clock_format", label: "Clock format", options: [["12h", "12-hour"], ["24h", "24-hour"]] },
  { key: "utc_offset_hours", label: "Time zone", options: timeZoneOptions() },
  { key: "max_rating", label: "Parental control", options: RATING_OPTIONS },
  { key: "favorites_only", label: "Show favorites only", options: [[false, "Off"], [true, "On"]] },
  { key: "favorites", label: "Favorite channels", submenu: "favorites" },
  { key: "back", label: "Back", action: "close" },
];

const TOPBAR_ACTIONS = ["favorites-only", "settings"];

const state = {
  guide: null,
  channels: [],
  settings: null,
  start: null,       // epoch seconds of the left edge; null = follow "now"
  row: 0,
  col: 0,
  zone: "guide",     // "guide" | "topbar" | "details" | "settings" | "favorites"
  topIndex: 1,
  settingsIndex: 0,
  favIndex: 0,
};

const $ = (id) => document.getElementById(id);

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function timeZoneOptions() {
  const options = [];
  for (let offset = -12; offset <= 14; offset += 0.5) {
    const sign = offset < 0 ? "-" : "+";
    const abs = Math.abs(offset);
    options.push([offset, `UTC${sign}${String(Math.floor(abs)).padStart(2, "0")}:${abs % 1 ? "30" : "00"}`]);
  }
  return options;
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

// ---------- Guide focus ----------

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
  const next = state.row + delta;
  if (next < 0) {
    state.zone = "topbar";
    render();
    return;
  }
  if (next >= rows().length) return;
  const time = focusedTime();
  state.row = next;
  state.col = colAtTime(next, time);
  render();
}

async function moveHorizontal(delta) {
  const row = rows()[state.row];
  if (!row) return;
  const next = state.col + delta;
  if (next >= 0 && next < row.programs.length) {
    state.col = next;
    render();
    return;
  }
  await shiftWindow(delta);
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
  renderTopbar();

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
    grid.append(el("div", "loading", "No channels to show. Add favorites or turn off \"Favorites only\"."));
  }

  const guideFocused = state.zone === "guide";
  g.channels.forEach((channel, rowIndex) => {
    const row = el("div", guideFocused && rowIndex === state.row ? "row focused-row" : "row");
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
      if (guideFocused && rowIndex === state.row && colIndex === state.col) classes.push("focused");

      const cell = el("div", classes.join(" "));
      cell.style.left = px(visibleStart - g.start);
      cell.style.width = px(visibleEnd - visibleStart);
      cell.append(el("div", "title", p.title), el("div", "time", `${p.start_label} – ${p.end_label}`));
      cell.addEventListener("click", () => {
        state.zone = "guide";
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

function renderTopbar() {
  const on = state.settings && state.settings.favorites_only;
  $("btn-favorites-only").textContent = `\u2605 Favorites only: ${on ? "On" : "Off"}`;
  $("btn-favorites-only").classList.toggle("active", !!on);
  document.querySelectorAll("#topbar-buttons .tv-button").forEach((button, i) => {
    button.classList.toggle("focused", state.zone === "topbar" && i === state.topIndex);
  });
}

// ---------- Top bar ----------

async function activateTopbar() {
  const action = TOPBAR_ACTIONS[state.topIndex];
  if (action === "settings") return openSettings();
  if (action === "favorites-only") return applySetting("favorites_only", !state.settings.favorites_only);
}

// ---------- Details ----------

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

// ---------- Settings menu ----------

function openSettings() {
  state.settingsIndex = 0;
  renderSettings();
  openOverlay("settings");
}

function settingValueLabel(row) {
  const current = state.settings[row.key];
  const option = row.options.find(([value]) => value === current);
  return option ? option[1] : String(current);
}

function renderSettings() {
  const items = SETTINGS_ROWS.map((row, i) => {
    const li = el("li", "menu-row" + (i === state.settingsIndex ? " focused" : ""));
    li.append(el("span", "menu-label", row.label));
    if (row.options) {
      const value = el("span", "menu-value");
      value.append(el("span", "chevron", "\u2039"), el("span", "value-text", settingValueLabel(row)), el("span", "chevron", "\u203a"));
      li.append(value);
    } else if (row.submenu) {
      const count = state.settings.favorites.length;
      li.append(el("span", "menu-value", `${count} selected  \u203a`));
    }
    li.addEventListener("click", () => {
      state.settingsIndex = i;
      activateSettingsRow();
    });
    return li;
  });
  $("settings-menu").replaceChildren(...items);
}

async function changeSetting(delta) {
  const row = SETTINGS_ROWS[state.settingsIndex];
  if (!row.options) return;
  const index = row.options.findIndex(([value]) => value === state.settings[row.key]);
  const next = (index + delta + row.options.length) % row.options.length;
  await applySetting(row.key, row.options[next][0]);
}

async function activateSettingsRow() {
  const row = SETTINGS_ROWS[state.settingsIndex];
  if (row.action === "close") return closeOverlay();
  if (row.submenu === "favorites") return openFavorites();
  if (row.options) return changeSetting(1);
}

// Applies one setting immediately, like a TV does.
async function applySetting(key, value) {
  const errorBox = $(state.zone === "favorites" ? "favorites-error" : "settings-error");
  try {
    await saveSettings({ [key]: value });
    errorBox.classList.add("hidden");
  } catch (err) {
    errorBox.textContent = err.message;
    errorBox.classList.remove("hidden");
  }
  if (state.zone === "settings") renderSettings();
  if (state.zone === "favorites") renderFavorites();
  await loadGuide();
}

// ---------- Favorites sub-menu ----------

function openFavorites() {
  state.favIndex = 0;
  renderFavorites();
  openOverlay("favorites");
}

function renderFavorites() {
  const favorites = state.settings.favorites;
  const items = state.channels.map((c, i) => {
    const checked = favorites.includes(c.id);
    const li = el("li", "menu-row" + (i === state.favIndex ? " focused" : ""));
    li.append(el("span", "checkbox" + (checked ? " checked" : ""), checked ? "\u2714" : ""));
    li.append(el("span", "menu-label", `${c.number}  ${c.name}`));
    li.append(el("span", "menu-value muted", c.genre));
    li.addEventListener("click", () => {
      state.favIndex = i;
      toggleFavoriteChannel(c.id);
    });
    return li;
  });
  $("favorites-menu").replaceChildren(...items);
  const focused = document.querySelector("#favorites-menu .focused");
  if (focused) focused.scrollIntoView({ block: "nearest" });
}

async function toggleFavoriteChannel(channelId) {
  const current = state.settings.favorites;
  const favorites = current.includes(channelId)
    ? current.filter((id) => id !== channelId)
    : [...current, channelId];
  await applySetting("favorites", favorites);
}

// ---------- Overlays ----------

function openOverlay(name) {
  state.zone = name;
  $(name).classList.remove("hidden");
  render();
}

function closeOverlay() {
  const current = state.zone;
  $(current).classList.add("hidden");
  if (current === "favorites") {
    state.zone = "settings";
    renderSettings();
  } else {
    state.zone = current === "settings" ? "topbar" : "guide";
  }
  render();
}

// ---------- Input ----------

const KEYMAP = {
  guide: {
    ArrowUp: () => moveVertical(-1),
    ArrowDown: () => moveVertical(1),
    ArrowLeft: () => moveHorizontal(-1),
    ArrowRight: () => moveHorizontal(1),
    Enter: openDetails,
  },
  topbar: {
    ArrowLeft: () => { state.topIndex = Math.max(0, state.topIndex - 1); render(); },
    ArrowRight: () => { state.topIndex = Math.min(TOPBAR_ACTIONS.length - 1, state.topIndex + 1); render(); },
    ArrowDown: () => { state.zone = "guide"; render(); },
    Enter: activateTopbar,
  },
  details: {
    Escape: closeOverlay,
    Backspace: closeOverlay,
  },
  settings: {
    ArrowUp: () => { state.settingsIndex = Math.max(0, state.settingsIndex - 1); renderSettings(); },
    ArrowDown: () => { state.settingsIndex = Math.min(SETTINGS_ROWS.length - 1, state.settingsIndex + 1); renderSettings(); },
    ArrowLeft: () => changeSetting(-1),
    ArrowRight: () => changeSetting(1),
    Enter: activateSettingsRow,
    Escape: closeOverlay,
    Backspace: closeOverlay,
  },
  favorites: {
    ArrowUp: () => { state.favIndex = Math.max(0, state.favIndex - 1); renderFavorites(); },
    ArrowDown: () => { state.favIndex = Math.min(state.channels.length - 1, state.favIndex + 1); renderFavorites(); },
    Enter: () => toggleFavoriteChannel(state.channels[state.favIndex].id),
    Escape: closeOverlay,
    Backspace: closeOverlay,
  },
};

async function onKey(event) {
  if (!state.guide) return;
  const action = KEYMAP[state.zone][event.key];
  if (!action) return;
  event.preventDefault();
  await action();
}

async function init() {
  document.addEventListener("keydown", onKey);
  document.querySelectorAll("#topbar-buttons .tv-button").forEach((button, i) => {
    // Keep native focus off the buttons so Enter is handled by the remote-style key map only.
    button.addEventListener("mousedown", (event) => event.preventDefault());
    button.addEventListener("click", () => {
      state.zone = "topbar";
      state.topIndex = i;
      activateTopbar();
    });
  });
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
