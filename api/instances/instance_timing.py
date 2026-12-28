"""Active arena and grace-period countdowns."""

from api.instances.instance_settings import INSTANCE_TICKS_PER_MINUTE


def warning_thresholds(total_ticks):
    """Countdown warning points: 50%, 25%, 12.5%, 1 min, 30 s."""
    if total_ticks <= 0:
        return []
    raw = [total_ticks // 2, total_ticks // 4, total_ticks // 8,
           INSTANCE_TICKS_PER_MINUTE, INSTANCE_TICKS_PER_MINUTE // 2]
    return sorted({t for t in raw if 1 <= t <= total_ticks}, reverse=True)


def format_remaining(ticks):
    if ticks >= INSTANCE_TICKS_PER_MINUTE:
        minutes = ticks // INSTANCE_TICKS_PER_MINUTE
        return f"{minutes} minute{'' if minutes == 1 else 's'}"
    seconds = ticks * 60 // INSTANCE_TICKS_PER_MINUTE
    return f"{seconds} second{'' if seconds == 1 else 's'}"


def warnings(remaining, total, sent):
    """Yield each newly crossed countdown label once, longest first."""
    for threshold in warning_thresholds(total):
        if remaining <= threshold and threshold not in sent:
            sent.add(threshold)
            yield format_remaining(threshold)
