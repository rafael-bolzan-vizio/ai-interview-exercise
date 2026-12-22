import time

SLOT_SECONDS = 30 * 60


def floor_to_slot(ts):
    return ts - (ts % SLOT_SECONDS)


def format_time(ts, utc_offset_hours, clock_format):
    """Format epoch seconds as a wall-clock label, e.g. '7:30 PM' or '19:30'."""
    local = time.gmtime(ts + int(utc_offset_hours * 3600))
    hour, minute = local.tm_hour, local.tm_min
    if clock_format == "24h":
        return f"{hour:02d}:{minute:02d}"
    suffix = "AM" if hour < 12 else "PM"
    hour12 = hour % 12 or 12
    return f"{hour12}:{minute:02d} {suffix}"
