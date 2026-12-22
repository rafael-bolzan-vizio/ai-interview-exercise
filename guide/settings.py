"""User settings: defaults, validation and persistence."""

import json
import os
import time
from pathlib import Path

from guide.parental import RATINGS

CLOCK_FORMATS = ("12h", "24h")
MIN_OFFSET, MAX_OFFSET = -12, 14


class SettingsError(ValueError):
    pass


def system_utc_offset_hours():
    offset = time.localtime().tm_gmtoff / 3600
    return round(offset * 2) / 2


def default_settings():
    return {
        "clock_format": "12h",
        "utc_offset_hours": system_utc_offset_hours(),
        "max_rating": "TV-MA",
        "favorites": [],
        "favorites_only": False,
    }


def validate(patch, channel_ids):
    """Validate a partial settings update. Returns a normalized copy."""
    if not isinstance(patch, dict):
        raise SettingsError("settings must be a JSON object")

    allowed = default_settings().keys()
    unknown = sorted(set(patch) - set(allowed))
    if unknown:
        raise SettingsError(f"unknown setting(s): {', '.join(unknown)}")

    clean = {}
    for key, value in patch.items():
        if key == "clock_format":
            if value not in CLOCK_FORMATS:
                raise SettingsError(f"clock_format must be one of {CLOCK_FORMATS}")
        elif key == "utc_offset_hours":
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise SettingsError("utc_offset_hours must be a number")
            if not MIN_OFFSET <= value <= MAX_OFFSET or (value * 2) % 1:
                raise SettingsError(
                    f"utc_offset_hours must be between {MIN_OFFSET} and {MAX_OFFSET} in 0.5 steps")
        elif key == "max_rating":
            if value not in RATINGS:
                raise SettingsError(f"max_rating must be one of {RATINGS}")
        elif key == "favorites":
            if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
                raise SettingsError("favorites must be a list of channel ids")
            missing = [v for v in value if v not in channel_ids]
            if missing:
                raise SettingsError(f"unknown channel id(s): {', '.join(missing)}")
            value = list(dict.fromkeys(value))
        elif key == "favorites_only":
            if not isinstance(value, bool):
                raise SettingsError("favorites_only must be true or false")
        clean[key] = value
    return clean


def merge(current, patch):
    """Apply a validated partial update on top of the current settings."""
    updated = dict(current)
    updated.update(patch)
    return updated


class SettingsStore:
    """Settings persisted as a JSON file."""

    def __init__(self, path, channel_ids):
        self.path = Path(path)
        self.channel_ids = set(channel_ids)

    def load(self):
        settings = default_settings()
        if not self.path.exists():
            return settings
        try:
            saved = json.loads(self.path.read_text())
            return merge(settings, validate(saved, self.channel_ids))
        except (ValueError, SettingsError):
            # A corrupt or outdated file must never brick the guide.
            return settings

    def update(self, patch):
        settings = merge(self.load(), validate(patch, self.channel_ids))
        self._write(settings)
        return settings

    def _write(self, settings):
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(settings, indent=2))
        os.replace(tmp, self.path)
