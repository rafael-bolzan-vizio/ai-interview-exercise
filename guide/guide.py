"""Builds the guide view model returned by GET /api/guide."""

from guide.parental import is_locked
from guide.epg import PROGRAM_DETAIL_DEFAULTS, is_airing, programs_in_window
from guide.timefmt import SLOT_SECONDS, floor_to_slot, format_time

MIN_HOURS, MAX_HOURS = 1, 6
LOCKED_TITLE = "Locked"


def build_guide(channels, settings, now, start=None, hours=3):
    hours = max(MIN_HOURS, min(MAX_HOURS, int(hours)))
    start = floor_to_slot(now if start is None else int(start))
    end = start + hours * 3600

    def label(ts):
        return format_time(ts, settings["utc_offset_hours"], settings["clock_format"])

    rows = []
    for channel in channels:
        programs = []
        for p in programs_in_window(channel, start, end):
            locked = is_locked(p["rating"], settings["max_rating"])
            # Locked content is redacted server-side so the client never sees it.
            details = {k: v for k, v in PROGRAM_DETAIL_DEFAULTS.items()} if locked else {k: p[k] for k in PROGRAM_DETAIL_DEFAULTS}
            programs.append({
                "id": p["id"],
                "title": LOCKED_TITLE if locked else p["title"],
                "description": "" if locked else p["description"],
                **details,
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
