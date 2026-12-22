# Feature brief: Channel Categories & Favorites

| | |
|---|---|
| **Feature** | Channel Categories (backend-driven) + Favorites (user-driven) |
| **Requested by** | Product · Design |
| **Target** | FreeView TV Guide 2.5 |
| **Backend contract** | EPG v2 — `data/epg-v2.json` (provided by the backend team) |
| **Status** | Ready for development |

---

## 1. Why

Our line-up has grown from 12 to 28 channels and will keep growing. Users tell us the guide is hard to scan: sports fans scroll past news and kids channels, parents want to jump straight to kids content. Smart-TV guides solve this with a **category rail** on the left of the grid. We also get frequent requests for **favorites**, so users can build their own short list.

Success looks like: a user can reach any category in two key presses from the guide, and favorite a channel without leaving the guide.

---

## 2. What the backend gives us (EPG v2)

The backend team has published the v2 contract. It is a superset of v1 with two additions:

1. A top-level **`categories`** list. The backend owns naming and **order** of the rail.
2. A **`category`** id on every channel.

```json
{
  "version": 2,
  "generated_at": "2026-01-05T00:00:00Z",
  "categories": [
    { "id": "news",          "name": "News",          "order": 1 },
    { "id": "sports",        "name": "Sports",        "order": 2 },
    { "id": "movies",        "name": "Movies",        "order": 3 },
    { "id": "entertainment", "name": "Entertainment", "order": 4 },
    { "id": "kids",          "name": "Kids & Family", "order": 5 },
    { "id": "lifestyle",     "name": "Lifestyle",     "order": 6 },
    { "id": "music",         "name": "Music",         "order": 7 },
    { "id": "local",         "name": "Local",         "order": 8 }
  ],
  "channels": [
    {
      "id": "sports-zone", "number": 201, "name": "Sports Zone",
      "genre": "Sports", "category": "sports",
      "logo": "/logos/sports-zone.png", "language": "en",
      "programs": [ "... unchanged from v1 ..." ]
    }
  ]
}
```

Contract rules (agreed with backend):
- `categories[].id` is unique; `order` is a positive integer and defines rail order. Names are display-ready.
- Every `channel.category` references an existing `categories[].id`. The backend considers a dangling reference a **contract error**.
- A category may legitimately have **zero channels** today (e.g. a seasonal category). Product decision: **hide empty categories** from the rail.
- `genre` stays on the channel for backward compatibility; the UI should use `category`, not `genre`, for the rail.
- The app must keep working with a **v1** contract (no `categories`, no `category`): in that case the rail shows only **All** and **Favorites**.

The sample file `data/epg-v2.json` has 28 channels across the 8 categories above. It currently fails to load because the app only accepts `version: 1`; supporting v2 is part of this work.

---

## 3. User experience

### 3.1 Category rail (Design ①–⑥)

A vertical rail on the **left** of the guide, 220 px wide, between the screen edge and the channel column. The focused-program panel stays full-width above both.

Rail content, top to bottom:
1. **All** (default selection)
2. **★ Favorites** (always present, see §3.2)
3. Backend categories, in `order`, **excluding empty ones**

Behaviour:
- Exactly one rail item is **selected** at any time (highlighted with the accent bar, persists while the user navigates the grid). Selecting a category **filters the grid rows** to channels in that category; the time window, the now-line and the focused-program panel behave as today.
- **Reaching the rail:** from the guide, press **←** on a channel name (see 3.3) to move focus into the rail, landing on the currently selected item. The focused-program panel dims while the rail has focus (same as when a menu is open).
- **In the rail:** **↑/↓** move, **Enter** selects (filters the grid and returns focus to the first program of the first row), **→** or **Esc** returns focus to the guide without changing the selection.
- Changing category resets the focused row to the first visible channel but keeps the current **time window**.
- The selected category is **remembered** across reloads and server restarts (store it in settings; it is a user preference like the clock format).
- The hero panel info line gains a **category chip** with the category name (Design ⑥). For a v1 contract the chip is hidden.

### 3.2 Favorites (Design ⑦–⑩)

Favorites is a **client-defined** category: the backend knows nothing about it.

- Users favorite a **channel** (not a program). Favorites persist across reloads and server restarts.
- **Favorites** always appears as the second rail item. Selecting it shows only favorite channels, in **channel-number order** (not the order they were added).
- When there are no favorites, selecting it shows the **empty state** (Design ⑩) with a short instruction on how to add one. The grid header (time slots) is hidden in the empty state.
- Favorite channels show a **★** at the right end of the channel cell in **every** category view, not only in Favorites.
- Removing the last favorite while the Favorites view is selected shows the empty state immediately.

### 3.3 Favoriting a channel: the channel cell becomes focusable (Design ⑦–⑧)

Today the channel column (number + name) is not focusable. It becomes a focus target:

- From the **first** program of a row, **←** focuses the row's channel cell. **→** returns to the first program. **↑/↓** move between channel cells. **←** again moves to the rail.
- With a channel cell focused, the focused-program panel keeps showing that channel's **currently airing** program, and shows a hint line: `Enter: ☆ Add to Favorites` or `Enter: ★ Remove from Favorites`.
- **Enter** toggles the favorite. The ★ in the cell and the hint update immediately. No confirmation dialog.
- Scrolling the time window with ←/→ is only possible from program cells, never from the channel cell.

### 3.4 Interaction with parental control

Category filtering and favorites have **no effect** on parental control. Locked programs remain locked and redacted in every view, including Favorites.

---

## 4. Functional requirements

| ID | Requirement |
|---|---|
| R1 | The app loads EPG contract **v2** (`categories` + `channel.category`) and still loads **v1**. |
| R2 | A `channel.category` that does not exist in `categories` is a contract error with a message naming the channel. |
| R3 | `categories[].order` defines rail order; ties are broken by `name`. |
| R4 | Empty categories are not shown in the rail. |
| R5 | The rail shows **All**, **Favorites**, then categories. **All** is selected by default. |
| R6 | Selecting a rail item filters the grid to the matching channels; All shows every channel. |
| R7 | The selected category persists across reload and server restart. An unknown persisted category (e.g. removed by the backend) falls back to **All** without error. |
| R8 | Navigation: ← from first program → channel cell; ← from channel cell → rail; → from rail → guide; ↑/↓ in rail; Enter in rail selects and returns focus to the guide; Esc in rail returns focus without changing selection. |
| R9 | Focus is never lost: after any filter change the focus is on a valid program cell (or the empty state). |
| R10 | Users can favorite/unfavorite a channel from its channel cell with Enter. |
| R11 | Favorites persist across reload and server restart; stored as channel ids; unknown ids (channel removed from line-up) are ignored, not an error. |
| R12 | Favorite channels show ★ in the channel cell in all views. |
| R13 | The Favorites view lists favorites in channel-number order and shows the empty state when there are none. |
| R14 | The hero panel shows a category chip (name) for the focused channel when the contract provides categories, and the favorite hint when a channel cell is focused. |
| R15 | Parental control redaction is unchanged in every view. |
| R16 | Existing behaviour outside this feature (time navigation, settings menu, details overlay, auto-refresh) is unchanged. |
| R17 | Automated tests cover: v1/v2 loading, dangling category error, rail order/empty-category rule, filtering, favorites persistence and validation, selected-category fallback. |

---

## 5. Acceptance criteria (QA script)

1. Start with `data/epg-v2.json`. Rail shows: All, ★ Favorites, News, Sports, Movies, Entertainment, Kids & Family, Lifestyle, Music, Local. All is selected; 28 rows.
2. ←, ← from the first program: focus is on the rail on **All**; hero panel is dimmed. ↓ ↓ ↓ Enter: **Sports** selected, 4 rows (201, 202, 203, 204), focus on the first program of 201, hero shows a *Sports* chip.
3. Reload the page: Sports is still selected.
4. ← on the first program of 203: channel cell focused; hero says `Enter: ☆ Add to Favorites`. Enter: ★ appears on 203; hint flips to Remove. Repeat on 101 via All.
5. Rail → ★ Favorites: rows are 101, 203 (number order). Restart the server, reload: same.
6. On the Favorites view, unfavorite both: empty state appears with the instruction text; no JS errors.
7. Settings → Parental control TV-PG, back to Sports: locked programs are still "Locked" and redacted.
8. Edit `epg-v2.json`, set a channel's `category` to `"gaming"` (not in the list): server fails to start with an error naming that channel. Revert.
9. Remove all channels of `music` from the file: the Music item disappears from the rail. Revert.
10. Point the app back at `data/epg.json` (v1): rail shows All and Favorites only; no chip in the hero; everything else works.
11. `python3 -m unittest -v` passes, including new tests for R1–R4, R6, R7, R11, R13.

---

## 6. Out of scope

- Category **icons/logos** in the rail (next iteration; backend will add `icon` to `categories`).
- Reordering favorites or a "manage favorites" screen in Settings.
- Per-program favorites or reminders.
- Multiple categories per channel.
- Cloud sync of favorites.

---

## 7. Design references

Mockups from the design team (annotated). Visual language follows the existing app: accent `#ffb400` for selection and focus, surface `#151b2b`, 220 px rail width, 8 px radius.

| # | File | Shows |
|---|---|---|
| ① ② | `images/01-default-all.png` | Default state: rail with All selected, full line-up |
| ③ ④ | `images/02-rail-focused.png` | Focus in the rail, hero dimmed |
| ⑤ ⑥ | `images/03-category-selected.png` | Sports selected, filtered rows, category chip in hero |
| ⑦ ⑧ | `images/04-channel-focused-favorite.png` | Channel cell focused, favorite hint in hero |
| ⑨ | `images/05-favorites-category.png` | Favorites view with starred channels |
| ⑩ | `images/06-favorites-empty.png` | Favorites empty state |

![Default](images/01-default-all.png)
![Rail focused](images/02-rail-focused.png)
![Category selected](images/03-category-selected.png)
![Channel focused](images/04-channel-focused-favorite.png)
![Favorites](images/05-favorites-category.png)
![Favorites empty](images/06-favorites-empty.png)

---

## 8. Open questions for the developer to raise

These are deliberately left open. Raise them with product (your interviewer) before or while implementing:

- Where should the selected category live: settings or a separate client-only store? What are the trade-offs?
- Should the backend `/api/guide` do the filtering, or the client? Consider payload size with 28+ channels and future growth.
- What should happen to the focused program's **time** when switching category: keep the column by time (like ↑/↓ today) or go to the first program?
- Should Favorites be hidden when empty instead of showing an empty state? (Product currently says: always show.)
