"""G3.3 bounded, verified telemetry traces on the Flashback-clean timeline.

One existing owned SQLite worker reads <=96 selected packet #6 references per
viewport. Never open a second cursor or infer samples across missing data.
The models are plain immutable-facing dictionaries, safe for the Tk thread.
"""
from bisect import bisect_right
import math
import struct
from live_protocol_090 import decode_packet
from replay_stream_090 import ReplayTimelineError090

MAX_SAMPLES = 96
BACK_SECONDS = 24.0
AHEAD_SECONDS = 12.0
MAX_LOOKBACK_FRAMES = 128
MAX_SAMPLE_AGE_SECONDS = 0.65


def sample_indices_090(times, packet_ids, *, origin, seconds, duration,
                       bins=MAX_SAMPLES):
    """Choose <=bins actual packet #6 rows via indexed O(bins*log N) probes.

    Missing packets remain missing; packet #16 aero and other types are not
    silently substituted for measured speed, throttle or brake.
    """
    if (type(bins) is not int or not 1 <= bins <= MAX_SAMPLES
            or not math.isfinite(origin) or not math.isfinite(seconds)
            or not math.isfinite(duration) or duration < 0
            or seconds < 0 or seconds > duration or len(times) != len(packet_ids)):
        raise ValueError("Invalid Replay trace range")
    start = max(0.0, seconds - BACK_SECONDS)
    end = min(float(duration), seconds + AHEAD_SECONDS)
    if end <= start:
        end = min(float(duration), start + .001)
    indices = set()
    for bucket in range(bins):
        t = start + (end - start) * (bucket + .5) / bins
        index = bisect_right(times, origin + t) - 1
        visited = 0
        while index >= 0 and visited < MAX_LOOKBACK_FRAMES:
            age = t - (float(times[index]) - origin)
            if age < -1e-5:
                index -= 1
                visited += 1
                continue
            if age > MAX_SAMPLE_AGE_SECONDS:
                break
            if packet_ids[index] == 6:
                indices.add(index)
                break
            index -= 1
            visited += 1
    return start, end, tuple(sorted(indices))


def decode_trace_090(rows, frames, *, origin, start, end, seams=()):
    """Build measured chart model with source sequence for gap detection."""
    if (len(rows) != len(frames) or len(frames) > MAX_SAMPLES
            or (seams and len(seams) != len(rows))):
        raise ReplayTimelineError090("Unbounded or mismatched chart source")
    points = []
    for index, (ref, frame) in enumerate(zip(rows, frames)):
        if (ref.sequence != frame.sequence
                or ref.capture_seconds != frame.capture_seconds
                or ref.packet_id != 6 or frame.packet[6] != 6
                or struct.unpack_from("<f", frame.packet, 15)[0] != ref.game_seconds):
            raise ReplayTimelineError090("Chart source no longer matches clean index")
        parsed = decode_packet(frame.packet)
        if parsed is None or parsed[2] != 6:
            raise ReplayTimelineError090("Invalid sampled player telemetry")
        data = parsed[3]
        position = float(ref.game_seconds - origin)
        if not math.isfinite(position) or position < 0:
            raise ReplayTimelineError090("Invalid chart chronology")
        speed, throttle, brake = (data.get(key) for key in
                                  ("speed", "throttle", "brake"))
        speed = speed if type(speed) is int and 0 <= speed <= 500 else None
        throttle = (throttle * 100 if type(throttle) is float
                    and math.isfinite(throttle) and 0 <= throttle <= 1 else None)
        brake = (brake * 100 if type(brake) is float
                 and math.isfinite(brake) and 0 <= brake <= 1 else None)
        points.append({"seconds": position, "sequence": int(ref.sequence),
                       "break_before": bool(seams[index]) if seams else False,
                       "speed": speed, "throttle": throttle, "brake": brake})
    return {"start": float(start), "end": float(end), "points": tuple(points)}
