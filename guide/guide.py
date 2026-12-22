"""Builds the guide view model returned by GET /api/guide."""

from guide.parental import is_locked
from guide.schedule import is_airing, programs_in_window
from guide.timefmt import SLOT_SECONDS, floor_to_slot, format_time

MIN_HOURS, MAX_HOURS = 1, 6
LOCKED_TITLE = "Locked"


def build_guide(channels, templates, settings, now, start=None, hours=3):
    hours = max(MIN_HOURS, min(MAX_HOURS, int(hours)))
    start = floor_to_slot(now if start is None else int(start))
    end = start + hours * 3600

    def label(ts):
        return format_time(ts, settings["utc_offset_hours"], settings["clock_format"])

    favorites = set(settings["favorites"])
    rows = []
    for channel in channels:
        is_favorite = channel["id"] in favorites
        if settings["favorites_only"] and not is_favorite:
            continue
        programs = []
        for p in programs_in_window(templates.get(channel["id"], []), start, end):
            locked = is_locked(p["rating"], settings["max_rating"])
            programs.append({
                "title": LOCKED_TITLE if locked else p["title"],
                "description": "" if locked else p["description"],
                "rating": p["rating"],
                "genre": p["genre"],
                "start": p["start"],
                "end": p["end"],
                "start_label": label(p["start"]),
                "end_label": label(p["end"]),
                "locked": locked,
                "airing": is_airing(p, now),
            })
        rows.append({
            "id": channel["id"],
            "number": channel["number"],
            "name": channel["name"],
            "favorite": is_favorite,
            "programs": programs,
        })

    return {
        "now": now,
        "now_label": label(now),
        "start": start,
        "end": end,
        "slots": [{"time": t, "label": label(t)} for t in range(start, end, SLOT_SECONDS)],
        "channels": rows,
    }
