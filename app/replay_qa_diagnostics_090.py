"""Small redacted, user-initiated diagnostics for an owned Replay session.

No raw telemetry, driver names, game UID, account identifiers, file paths,
or SQLite contents are copied. Source sequence and UDP car indices are
technical evidence only. UI must call this on an explicit button press.
"""
from collections import Counter
import math

def build_qa_diagnostics_090(context, catalog, *, origin=0.0):
    data = context if isinstance(context, dict) else {}
    names = data.get("participant_names") or {}
    markers = tuple(catalog.markers) if catalog is not None else ()
    counts = Counter(m.code for m in markers)
    # A user observed eight apparent pit stops at 05:10–05:15.
    # Preserve a bounded, privacy-redacted excerpt of that exact time window
    # to distinguish many cars passing a speed trap from a repeated source.
    focus_start, focus_end = 310.0, 315.0
    focus = [m for m in markers
             if focus_start <= m.game_seconds - origin <= focus_end]
    focus_counts = Counter(m.code for m in focus)
    focus_indices = {}
    for code in sorted(focus_counts):
        focus_indices[code] = sorted({
            idx for m in focus if m.code == code
            for idx in m.vehicle_indices
            if type(idx) is int and 0 <= idx < 24})
    events = []
    for m in markers:
        if len(events) >= 30:
            break
        if m.code in ("OVTK", "COLL", "SPTP", "PENA", "RTMT"):
            t = m.game_seconds - origin
            events.append({
                "time_s": round(t, 3) if math.isfinite(t) else None,
                "code": m.code,
                "source_sequence": m.sequence,
                "car_indices": list(m.vehicle_indices),
            })
    return {
        "schema": "ARE-G3.3C-redacted-qa-v1",
        "session_type": data.get("session_type", "Не определено"),
        "circuit": data.get("circuit", "Не определено"),
        "player_car_index": data.get("player_car_index"),
        "participants_status": data.get("participants_status", "Не определено"),
        "participants_sample_packets": data.get("participants_samples", 0),
        "participants_active_counts": list(
            data.get("participants_active_counts", ())),
        "player_index_within_active_samples": data.get(
            "player_index_within_active_samples", 0),
        "player_slot_name_present_samples": data.get(
            "player_slot_name_present_samples", 0),
        "participants_with_verified_names": len(names),
        "session_packets_sampled": len(data.get("sources", {}).get("session", ())),
        "event_counts": dict(sorted(counts.items())),
        "focus_window_s": [focus_start, focus_end],
        "focus_counts": dict(sorted(focus_counts.items())),
        "focus_car_indices": focus_indices,
        "focus_examples": [
            {"time_s": round(m.game_seconds-origin, 3),
             "code": m.code, "source_sequence": m.sequence,
             "car_indices": list(m.vehicle_indices)}
            for m in focus[:30]],
        "event_examples": events,
        "warning": "Только подтверждённые сообщения, не число уникальных манёвров. Имена и UID скрыты.",
    }
