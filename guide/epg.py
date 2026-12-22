"""EPG backend contract.

In production the guide fetches the EPG from the catalog backend. Here the
backend response is simulated by `data/epg.json`, which follows the contract:

    {
      "version": 1,
      "generated_at": "<ISO-8601 UTC>",
      "channels": [
        {
          "id": str, "number": int, "name": str, "genre": str,
          "logo": str, "language": str,
          "programs": [
            {"id": str, "title": str, "start": "<ISO-8601 UTC>", "end": "<ISO-8601 UTC>",
             "rating": str, "genre": str, "description": str,
             // optional details (defaults applied when missing):
             "thumbnail": str, "series_title": str, "season": int, "episode": int,
             "episode_title": str, "year": int}
          ]
        }
      ]
    }

Programs are back-to-back and cover the contract's day. A real backend returns
today's schedule; the simulation re-anchors the contract day onto the current
day and repeats it, so the guide always has live content.
"""

import calendar
import json
import time
from pathlib import Path

DEFAULT_PATH = Path(__file__).resolve().parent.parent / "data" / "epg.json"
DAY = 86400
PROGRAM_FIELDS = ("id", "title", "start", "end", "rating", "genre", "description")
PROGRAM_DETAIL_DEFAULTS = {"thumbnail": "", "series_title": "", "season": 0, "episode": 0, "episode_title": "", "year": 0}
CHANNEL_FIELDS = ("id", "number", "name", "genre", "programs")


class ContractError(ValueError):
    pass


def parse_iso_utc(value):
    """'2026-01-05T10:30:00Z' -> epoch seconds."""
    try:
        return calendar.timegm(time.strptime(value, "%Y-%m-%dT%H:%M:%SZ"))
    except (TypeError, ValueError):
        raise ContractError(f"invalid UTC timestamp: {value!r}") from None


def load_epg(path=DEFAULT_PATH):
    """Load and validate the EPG contract. Returns {"channels": [...], "day_start": epoch}."""
    try:
        raw = json.loads(Path(path).read_text())
    except (OSError, ValueError) as e:
        raise ContractError(f"cannot read EPG contract: {e}") from None
    if not isinstance(raw, dict) or raw.get("version") != 1:
        raise ContractError("unsupported EPG contract version")

    generated_at = parse_iso_utc(raw.get("generated_at"))
    day_start = generated_at - generated_at % DAY

    channels = [_validate_channel(c, day_start) for c in raw.get("channels", [])]
    if not channels:
        raise ContractError("EPG contract has no channels")
    ids = [c["id"] for c in channels]
    if len(set(ids)) != len(ids):
        raise ContractError("duplicate channel id")
    return {"channels": sorted(channels, key=lambda c: c["number"]), "day_start": day_start}


def _validate_channel(channel, day_start):
    for field in CHANNEL_FIELDS:
        if field not in channel:
            raise ContractError(f"channel missing field {field!r}: {channel.get('id')}")
    programs = []
    for p in channel["programs"]:
        for field in PROGRAM_FIELDS:
            if field not in p:
                raise ContractError(f"program missing field {field!r} on channel {channel['id']}")
        start, end = parse_iso_utc(p["start"]), parse_iso_utc(p["end"])
        if end <= start:
            raise ContractError(f"program {p['id']} ends before it starts")
        details = {}
        for field, default in PROGRAM_DETAIL_DEFAULTS.items():
            value = p.get(field, default)
            if isinstance(value, bool) or not isinstance(value, type(default)):
                raise ContractError(f"program {p['id']} field {field!r} must be {type(default).__name__}")
            details[field] = value
        programs.append({**p, **details, "offset": start - day_start, "duration": end - start})

    programs.sort(key=lambda p: p["offset"])
    if not programs:
        raise ContractError(f"channel {channel['id']} has no programs")
    if programs[0]["offset"] != 0 or programs[-1]["offset"] + programs[-1]["duration"] != DAY:
        raise ContractError(f"channel {channel['id']} schedule must cover the full day")
    for prev, nxt in zip(programs, programs[1:]):
        if prev["offset"] + prev["duration"] != nxt["offset"]:
            raise ContractError(f"gap or overlap after program {prev['id']} on channel {channel['id']}")
    return {**channel, "programs": programs}


def programs_in_window(channel, start, end):
    """Programs of a channel overlapping [start, end), as epoch-second instances.

    The contract day is projected onto every calendar day (UTC), simulating a
    backend that serves the same line-up daily. Programs that started before
    `start` but are still airing are included with their real start time.
    """
    if end <= start:
        return []
    result = []
    day = start - start % DAY
    while day <= start:
        for p in channel["programs"]:
            p_start = day + p["offset"]
            p_end = p_start + p["duration"]
            if p_end > start and p_start < end:
                result.append({
                    **{k: p[k] for k in PROGRAM_FIELDS if k not in ("start", "end")},
                    **{k: p[k] for k in PROGRAM_DETAIL_DEFAULTS},
                    "start": p_start,
                    "end": p_end,
                })
        day += DAY
    return result


def is_airing(program, now):
    return program["start"] <= now < program["end"]
