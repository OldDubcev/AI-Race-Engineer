"""Pure bounded game-time event density used by the G3 Replay strip."""
from dataclasses import dataclass
import math

@dataclass(frozen=True)
class EventDensityBucket090:
    index: int
    count: int
    dominant_code: str | None

class EventTimeline090:
    def __init__(self, markers, *, origin_seconds, duration_seconds, bins=96):
        if (type(bins) is not int or not 8 <= bins <= 160
                or type(origin_seconds) not in (int, float)
                or not math.isfinite(origin_seconds)
                or type(duration_seconds) not in (int, float)
                or not math.isfinite(duration_seconds)
                or duration_seconds <= 0):
            raise ValueError("Invalid bounded event timeline geometry")
        self.duration_seconds = float(duration_seconds)
        self.bins = bins
        counts = [0] * bins
        codes = [dict() for _ in range(bins)]
        for marker in markers:
            position = marker.game_seconds - origin_seconds
            if (not math.isfinite(position) or position < 0
                    or position > duration_seconds):
                raise ValueError("Event outside clean game-time interval")
            index = min(bins - 1, int(position / duration_seconds * bins))
            counts[index] += 1
            by_code = codes[index]
            by_code[marker.code] = by_code.get(marker.code, 0) + 1
        self.maximum = max(counts, default=0)
        self.buckets = tuple(EventDensityBucket090(
            index=i, count=counts[i],
            dominant_code=(max(codes[i], key=lambda code: (codes[i][code], code))
                           if counts[i] else None))
            for i in range(bins))

    def seconds_at_fraction(self, fraction):
        if (type(fraction) not in (int, float)
                or not math.isfinite(fraction) or not 0 <= fraction <= 1):
            raise ValueError("Invalid timeline click")
        return float(fraction) * self.duration_seconds
