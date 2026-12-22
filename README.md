# FreeView TV Guide

A small free-streaming TV guide, similar to a smart-TV live channel guide: a channel/time grid you navigate with the arrow keys, program details, parental control and display settings.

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
| Enter | Open program details / activate a button |
| Esc (or Backspace) | Back / close |

The top-bar **Settings** button opens a TV-style menu: Up/Down picks a row, Left/Right changes its value (applied immediately).

Settings are saved to `settings.json` (git-ignored). Delete it to reset to defaults.

## Test

```bash
python3 -m unittest -v
```

## Architecture

```
server.py               HTTP server: JSON API + static web files
guide/
  epg.py                EPG backend contract: load + validate, project onto the current day, "airing now"
  guide.py              builds the guide view model for GET /api/guide
  timefmt.py            time-slot math and clock formatting (12h/24h, UTC offset)
  parental.py           rating order and lock decision
  settings.py           settings defaults, validation, merge and persistence
data/
  epg.json              simulated backend response (EPG contract, see below)
web/
  index.html            page layout, details + settings panels
  app.js                rendering, focus zones (guide / top bar / menus), API calls
  styles.css            TV-style look
tests/                  unittest suites (logic + HTTP API)
```

### EPG backend contract

In production the guide fetches the EPG from the catalog backend. Here the response is simulated by `data/epg.json`:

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
          "id": "freeview-news-0000", "title": "Headlines",
          "start": "2026-01-05T00:00:00Z", "end": "2026-01-05T01:00:00Z",
          "rating": "TV-G", "genre": "News", "description": "Top stories, weather and traffic."
        }
      ]
    }
  ]
}
```

- Timestamps are ISO-8601 UTC. Each channel's programs are back-to-back and cover the contract day (00:00 to 24:00 UTC).
- `guide/epg.py` validates the contract on startup (required fields, `end > start`, no gaps or overlaps, full-day coverage) and fails fast with a `ContractError`.
- A real backend returns today's schedule. The simulation projects the contract day onto the current day and repeats it, so the guide always has live content.

### Data flow

1. The browser calls `GET /api/guide?start=<epoch>&hours=3`.
2. `guide.build_guide` selects each channel's programs for that window, applies the user's settings (time format, time zone, parental lock) and returns ready-to-render rows.
3. `web/app.js` draws the grid and handles navigation. Each settings change is sent as a partial `PUT /api/settings` and the guide is reloaded.

### API

| Method | Path | Description |
|---|---|---|
| GET | `/api/guide?start=&hours=` | Guide window. `start` = epoch seconds (defaults to the current half hour), `hours` = 1-6 (default 3) |
| GET | `/api/channels` | Channel line-up (without programs) |
| GET | `/api/settings` | Current settings |
| PUT | `/api/settings` | Partial update, e.g. `{"clock_format": "24h"}`. Returns the full settings, or `400` with `{"error": ...}` |

### Settings

| Key | Values |
|---|---|
| `clock_format` | `"12h"` or `"24h"` |
| `utc_offset_hours` | -12 to 14, in 0.5 steps |
| `max_rating` | `TV-Y`, `TV-G`, `TV-PG`, `TV-14`, `TV-MA` (programs above it are locked) |
