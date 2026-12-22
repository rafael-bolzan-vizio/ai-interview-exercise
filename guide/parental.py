"""Parental control based on US TV Parental Guidelines."""

# Ordered from least to most restrictive.
RATINGS = ["TV-Y", "TV-G", "TV-PG", "TV-14", "TV-MA"]


def is_locked(rating, max_rating):
    """True when a program's rating is above the allowed maximum."""
    if rating not in RATINGS:
        # Unrated or unknown content is treated as restricted.
        return True
    return RATINGS.index(rating) > RATINGS.index(max_rating)
