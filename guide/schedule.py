"""Channel line-up and program schedule.

Each channel has a looping schedule template. The loop is anchored at EPOCH,
so the schedule is deterministic for any point in time and programs naturally
run across midnight and day boundaries.
"""

import json
from pathlib import Path

EPOCH = 1704067200  # 2024-01-01T00:00:00Z
DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def load_channels(path=DATA_DIR / "channels.json"):
    channels = json.loads(Path(path).read_text())
    return sorted(channels, key=lambda c: c["number"])


def load_templates(path=DATA_DIR / "schedule.json"):
    return json.loads(Path(path).read_text())


def programs_in_window(template, start, end):
    """Return programs from a looping template that overlap [start, end).

    Times are epoch seconds. Programs that started before `start` but are
    still airing are included with their real start time.
    """
    if not template or end <= start:
        return []

    cycle = sum(p["duration_min"] for p in template) * 60
    t = start - ((start - EPOCH) % cycle)
    programs = []
    i = 0
    while t < end:
        entry = template[i % len(template)]
        p_end = t + entry["duration_min"] * 60
        if p_end > start:
            programs.append({
                "title": entry["title"],
                "rating": entry["rating"],
                "genre": entry["genre"],
                "description": entry["description"],
                "start": t,
                "end": p_end,
            })
        t = p_end
        i += 1
    return programs


def is_airing(program, now):
    return program["start"] <= now < program["end"]
