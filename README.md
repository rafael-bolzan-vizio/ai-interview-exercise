# FreeView TV Guide

A small free-streaming TV guide, similar to a smart-TV live channel guide: a channel/time grid you navigate with the arrow keys, program details, favorites, parental control and display settings.

**Using AI tools (Copilot, ChatGPT, Claude, ...) is expected and encouraged.** Please think out loud: tell us what you ask the AI, why, and how you verify its answers.

## Requirements

- Python 3.9+ — **no dependencies**, standard library only
- A web browser

Or open it in GitHub Codespaces: **Code → Codespaces → Create codespace on main**.

## Run

```bash
python3 server.py
```

Open http://localhost:8000.

Everything is driven with the keyboard, like a TV remote:

| Key | Action |
|---|---|
| Arrow keys | Move focus. Left/Right at the edge scrolls the guide in time; Up from the first row moves to the top-bar buttons |
| Enter | Open program details / activate a button / open a sub-menu |
| Esc (or Backspace) | Back / close |

Top-bar buttons: **Favorites only** (toggle) and **Settings**. In Settings, Up/Down picks a row, Left/Right changes its value (applied immediately), Enter opens **Favorite channels** where Enter toggles a channel.

Settings are saved to `settings.json` (git-ignored). Delete it to reset to defaults.

## Test

```bash
python3 -m unittest -v
```

## Architecture

```
server.py               HTTP server: JSON API + static web files
guide/
  schedule.py           channel line-up, looping schedule expansion, "airing now"
  guide.py              builds the guide view model for GET /api/guide
  timefmt.py            time-slot math and clock formatting (12h/24h, UTC offset)
  parental.py           rating order and lock decision
  settings.py           settings defaults, validation, merge and persistence
data/
  channels.json         channel line-up
  schedule.json         per-channel looping schedule template
web/
  index.html            page layout, details + settings panels
  app.js                rendering, focus zones (guide / top bar / menus), API calls
  styles.css            TV-style look
tests/                  unittest suites (logic + HTTP API)
```

### Data flow

1. The browser calls `GET /api/guide?start=<epoch>&hours=3`.
2. `guide.build_guide` expands each channel's schedule for that window, applies the user's settings (time format, time zone, parental lock, favorites filter) and returns ready-to-render rows.
3. `web/app.js` draws the grid and handles navigation. Each settings change is sent as a partial `PUT /api/settings` and the guide is reloaded.

### API

| Method | Path | Description |
|---|---|---|
| GET | `/api/guide?start=&hours=` | Guide window. `start` = epoch seconds (defaults to the current half hour), `hours` = 1-6 (default 3) |
| GET | `/api/channels` | Channel line-up |
| GET | `/api/settings` | Current settings |
| PUT | `/api/settings` | Partial update, e.g. `{"clock_format": "24h"}`. Returns the full settings, or `400` with `{"error": ...}` |

### Settings

| Key | Values |
|---|---|
| `clock_format` | `"12h"` or `"24h"` |
| `utc_offset_hours` | -12 to 14, in 0.5 steps |
| `max_rating` | `TV-Y`, `TV-G`, `TV-PG`, `TV-14`, `TV-MA` (programs above it are locked) |
| `favorites` | list of channel ids |
| `favorites_only` | `true` / `false` |
