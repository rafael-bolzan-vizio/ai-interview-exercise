# FreeView TV Guide

A small, dependency-free TV guide that behaves like the live guide on a smart TV: a channel/time grid you drive with the arrow keys, a focused-program panel with thumbnail and episode info, parental control, and display settings. The guide data comes from a simulated backend contract.

It is built as a realistic, self-contained codebase for engineering exercises: small enough to read in 15 minutes, structured like a production app (backend contract, API, view model, remote-driven UI, tests).

**Using AI tools (Copilot, ChatGPT, Claude, ...) while working on it is expected.** Think out loud: what you ask, why, and how you verify the answer.

---

## 1. Setup

### Requirements
- Python **3.9+** (standard library only, nothing to `pip install`)
- A modern browser

### Run locally
```bash
git clone <this repo>
cd ai-interview-exercise
python3 server.py
```
Open **http://localhost:8000**.

Optional environment variables:

| Variable | Default | Purpose |
|---|---|---|
| `PORT` | `8000` | HTTP port |
| `HOST` | `127.0.0.1` | Bind address |

### Run in GitHub Codespaces
**Code → Codespaces → Create codespace on main.** The dev container installs Python 3.12 and Copilot, forwards port 8000, and opens the app in a browser tab when you start `python3 server.py`.

### Reset
Settings are persisted to `settings.json` in the repo root (git-ignored). Delete it to go back to defaults.

---

## 2. The idea

The app models the core loop of a live TV guide:

1. A **backend** publishes an EPG (Electronic Program Guide): the channel line-up and, for each channel, the day's programs with times, ratings and details metadata.
2. The **guide service** turns that into a *view model* for a time window: which programs overlap the window, what is on now, how times should be displayed for this user, and what the user is allowed to see (parental control).
3. A **remote-driven UI** renders the grid, keeps a focused program, shows its details, and lets the user change settings without a mouse.

Everything is in-process and file-backed so it runs anywhere, but the boundaries are the same ones you'd have in production:

```
 data/epg.json  ──▶  guide/epg.py  ──▶  guide/guide.py  ──▶  server.py  ──▶  web/app.js
 (backend          (contract           (view model:         (HTTP API,       (render, focus,
  contract)         validation,         window, airing,      static files,    navigation,
                    daily projection)   labels, redaction)   thumbnails)      settings UI)
                                              ▲
                                     guide/settings.py
                                     guide/parental.py
                                     guide/timefmt.py
```

---

## 3. Using the app

Everything works with the keyboard, like a TV remote. The mouse also works as a fallback.

| Key | In the guide | In a menu |
|---|---|---|
| ← → | Move between programs; at the edge, scroll the guide 30 min in time (up to 24 h ahead) | Change the value of the focused row |
| ↑ ↓ | Move between channels; ↑ from the first row focuses the top bar | Move between rows |
| Enter | Open full program details / activate the focused top-bar button | Activate the row (e.g. **Back**) |
| Esc / Backspace | — | Back / close |

- **Focused-program panel** (above the grid): thumbnail, title, `S# E#: episode title`, `CH · time · rating · year`, time left and a progress bar while airing, and the description. It dims when focus leaves the guide.
- **Top bar → Settings:** a TV-style menu. Each change is applied immediately.
  - *Clock format:* 12-hour / 24-hour
  - *Time zone:* UTC offset, −12 to +14 in 30-min steps
  - *Parental control:* maximum rating (TV-Y, TV-G, TV-PG, TV-14, TV-MA). Programs above it are shown as **Locked** and their details are redacted by the server.

---

## 4. Project structure

```
server.py                 HTTP server: JSON API, static files, thumbnails. Entry point.
guide/
  epg.py                  EPG backend contract: load, validate, project onto the current day, "airing now"
  guide.py                builds the guide view model for GET /api/guide (labels, lock/redaction, slots)
  timefmt.py              30-min slot math and clock formatting (12h/24h, UTC offset)
  parental.py             rating order and the lock decision
  settings.py             settings defaults, validation, merge, JSON persistence
  thumbs.py               generated placeholder thumbnails (PNG, stdlib only)
data/
  epg.json                simulated backend response (the EPG contract, v1)
  epg-v2.json             next contract version (adds categories), see docs/feature-channel-categories.md
docs/
  feature-channel-categories.md   product brief: Channel Categories & Favorites (+ images/, .pdf)
  bug-tickets.pdf                 open bug tickets FV-207 and FV-212
web/
  index.html              page skeleton: top bar, focused-program panel, grid, details + settings overlays
  app.js                  rendering, focus zones and key map, API calls
  styles.css              TV-style look
tests/
  test_epg.py             contract validation, window selection, day boundaries
  test_guide.py           view model: slots, airing flag, labels, redaction
  test_timefmt.py         clock formatting edge cases
  test_parental.py        rating comparison
  test_settings.py        validation, merge, persistence
  test_api.py             end-to-end over HTTP against a real server with a fixed clock
.devcontainer/            Codespaces configuration
```

---

## 5. Architecture

### 5.1 EPG backend contract (`data/epg.json`, `guide/epg.py`)

In production the guide would fetch this from the catalog service; here it is a file with the same shape:

```json
{
  "version": 1,
  "generated_at": "2026-01-05T00:00:00Z",
  "channels": [
    {
      "id": "freeview-news", "number": 101, "name": "FreeView News",
      "genre": "News", "logo": "/logos/freeview-news.png", "language": "en",
      "programs": [
        {
          "id": "freeview-news-0000",
          "title": "Headlines",
          "series_title": "Headlines", "season": 0, "episode": 0, "episode_title": "", "year": 2026,
          "start": "2026-01-05T00:00:00Z", "end": "2026-01-05T01:00:00Z",
          "rating": "TV-G", "genre": "News",
          "description": "Top stories, weather and traffic.",
          "thumbnail": "/thumbs/freeview-news-0000.png"
        }
      ]
    }
  ]
}
```

Rules enforced by `load_epg()` at startup (a bad contract raises `ContractError` with a precise message):
- `version` must be `1`; `generated_at`, `start`, `end` are ISO-8601 **UTC** (`...Z`).
- Channels: `id` (unique), `number`, `name`, `genre`, `programs`. Returned sorted by `number`.
- Programs: required `id`, `title`, `start`, `end`, `rating`, `genre`, `description`; `end > start`; **back-to-back with no gaps or overlaps**, covering the contract day from 00:00 to 24:00 UTC.
- Details fields are optional with defaults: `thumbnail` `""`, `series_title` `""`, `season` `0`, `episode` `0`, `episode_title` `""`, `year` `0`. `season = 0` means "not episodic" (movies, live news). Types are checked.

**Daily projection.** A real backend returns today's schedule. The simulation keeps the file static and `programs_in_window()` projects the contract day onto the calendar day(s) a requested window touches, so the guide always has live content. Times are converted to epoch seconds here; everything downstream works in epoch seconds and only formats at the edge.

**Thumbnails** are referenced by URL in the contract. `guide/thumbs.py` serves `/thumbs/<program-id>.png` as a generated gradient card so no assets or network are needed; swap it for a CDN URL and nothing else changes.

### 5.2 View model (`guide/guide.py`)

`build_guide(channels, settings, now, start=None, hours=3)` returns everything the UI needs, already formatted:

```json
{
  "now": 1767621600, "now_label": "8:00 AM",
  "start": 1767621600, "end": 1767632400,
  "slots": [{"time": 1767621600, "label": "8:00 AM"}, ...],
  "channels": [
    {"id": "freeview-news", "number": 101, "name": "FreeView News",
     "programs": [
       {"id": "...", "title": "Headlines", "series_title": "...", "season": 0, "episode": 0,
        "episode_title": "", "year": 2026, "thumbnail": "/thumbs/....png",
        "rating": "TV-G", "genre": "News", "description": "...",
        "start": 1767618000, "end": 1767621600,
        "start_label": "7:00 AM", "end_label": "8:00 AM",
        "locked": false, "airing": true}
     ]}
  ]
}
```

Design decisions:
- The window starts at the current 30-min slot (`floor_to_slot`), 1–6 hours long. Programs that started before the window are included with their real start so the UI can clip them.
- Time labels are rendered server-side using the user's `clock_format` and `utc_offset_hours`; the client never does time-zone math.
- **Parental control is enforced on the server.** A locked program keeps `rating`, `genre` and times (so the grid still lays out) but `title`, `description` and all details fields are blanked. The client cannot leak what it never received.

### 5.3 Settings (`guide/settings.py`)

`SettingsStore` persists a JSON file with atomic writes. `validate()` accepts partial updates and rejects unknown keys and bad values; `merge()` applies a validated patch on top of the current settings. A corrupt or outdated file falls back to defaults rather than breaking the app.

| Key | Values | Default |
|---|---|---|
| `clock_format` | `"12h"` \| `"24h"` | `"12h"` |
| `utc_offset_hours` | −12 … 14, in 0.5 steps | the machine's current offset |
| `max_rating` | `TV-Y` `TV-G` `TV-PG` `TV-14` `TV-MA` | `TV-MA` (no restriction) |

### 5.4 HTTP API (`server.py`)

`ThreadingHTTPServer` from the standard library. `App` holds the loaded contract and the settings store and takes an injectable `clock` so the whole stack can be tested at a fixed time.

| Method | Path | Description |
|---|---|---|
| GET | `/api/guide?start=<epoch>&hours=<1-6>` | Guide view model. `start` defaults to the current slot; must be within −1 day … +7 days |
| GET | `/api/channels` | Channel line-up without programs |
| GET | `/api/settings` | Current settings |
| PUT | `/api/settings` | Partial update, e.g. `{"clock_format": "24h"}`. Returns the full settings, or `400 {"error": "..."}` |
| GET | `/thumbs/<program-id>.png` | Program thumbnail (generated) |
| GET | `/`, `/app.js`, `/styles.css` | Static UI (path-traversal safe) |

Errors are JSON with an `error` field; validation problems are `400`, unknown routes `404`.

### 5.5 Front end (`web/`)

Plain HTML/CSS/JS, no framework, no build step.

- **State** lives in one object (`state`): the loaded guide, settings, the window start (`null` = follow "now"), focused `row`/`col`, and the current focus **zone**.
- **Focus zones and key map.** Input is routed through `KEYMAP[state.zone][key]` with zones `guide`, `topbar`, `details`, `settings`. Adding a screen means adding a zone and its keys, not another global handler.
- **Rendering** is a full re-render of the grid from the view model (`render()`), positioning programs by minutes from the window start (`--px-per-min`). The focused-program panel (`renderFocusedProgram()`) is derived from the same state on every render.
- **Time navigation.** Moving past the last visible program shifts the window by 30 min and reloads; returning to the current slot switches back to "follow now" so the periodic refresh (every 60 s) advances the guide.
- **Settings menu** applies each change immediately with a partial `PUT` and reloads the guide, like a TV.

---

## 6. Tests

```bash
python3 -m unittest -v            # whole suite
python3 -m unittest tests.test_epg # one module
python3 -m unittest tests.test_api.ApiTest.test_guide   # one test
```

Layers:

| Suite | What it proves |
|---|---|
| `test_epg.py` | The shipped contract is valid; every validation rule rejects a bad contract (13 cases); window selection includes already-airing programs, excludes exact-boundary programs; details defaults |
| `test_guide.py` | Slot generation and clamping; `airing` flag; labels follow settings; locked programs are fully redacted, unlocked ones are not |
| `test_timefmt.py` | 12h/24h formatting incl. noon and midnight; UTC offsets incl. half hours; slot flooring |
| `test_parental.py` | Rating order, "at the limit" allowed, unknown ratings locked |
| `test_settings.py` | Validation matrix, merge immutability, persistence, invalid update does not write, corrupt file falls back |
| `test_api.py` | Real HTTP server on a random port with a **fixed clock** and a temp settings file: guide, custom windows, bad params, settings round-trip and partial update, parental effect on the guide, thumbnails, static files, path traversal, 404s |

Conventions:
- Tests use the standard `unittest` module only.
- Time-dependent behaviour is tested by injecting `now` (`build_guide(..., now)`) or the server clock (`App(clock=lambda: NOW)`), never by sleeping or depending on the wall clock.
- There are no JavaScript tests; UI logic is kept thin and the view model is tested on the Python side.

---

## 7. Extending the project

Typical changes and where they go:

| Change | Touch |
|---|---|
| New field from the backend | `data/epg.json`, defaults/validation in `epg.py`, pass-through (and redaction policy) in `guide.py`, render in `app.js` |
| New setting | `settings.py` (default + validation), `SETTINGS_ROWS` in `app.js`, consume it in `guide.py` |
| New screen or overlay | A zone in `KEYMAP`, open/close via `openOverlay`/`closeOverlay`, markup in `index.html` |
| New API endpoint | A branch in `Handler.do_GET`/`do_PUT`, a method on `App`, a test in `test_api.py` |

Keep logic in Python where it can be unit-tested; keep the client to rendering and input.

---

## 8. Troubleshooting

| Symptom | Check |
|---|---|
| `ContractError: ...` on startup | `data/epg.json` violates a rule in §5.1; the message names the channel/program |
| `Address already in use` | Another server on 8000: `PORT=8001 python3 server.py` |
| Guide shows odd times | Settings → Time zone; the default is taken from the machine's offset at startup |
| Everything shows **Locked** | Settings → Parental control is set low (e.g. TV-Y) |
| Settings seem stuck | Delete `settings.json` and restart |
