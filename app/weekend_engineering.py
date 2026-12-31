"""0.9.4 Weekend Engineering: observed game context and conservative permissions.

EA 2026 packed Session layout, 926 bytes. A parcFermeRules flag is NOT a
lock-state signal. No FIA regulation is silently treated as game behavior.
No sockets, disk I/O, GUI or setup advice in this module.
"""
from dataclasses import dataclass
import math
import struct

from setup_telemetry import FIELDS
from session_metadata import SESSION_TYPES, TRACKS

PRACTICE = frozenset(range(1, 5))
QUALIFYING = frozenset(range(5, 10))
SPRINT_QUALIFYING = frozenset(range(10, 15))
RACE = frozenset(range(15, 18))


def _code(value, allowed):
    return value if type(value) is int and value in allowed else None


def decode_weekend(packet):
    """Return observed session context, independent of the legacy dashboard.

    Zero link identifiers are unavailable, never wildcard matches.
    Game build and formula are distinct from the UDP wire format.
    """
    if (not isinstance(packet, bytes) or len(packet) != 926
            or packet[:2] != b"\xea\x07" or packet[5:7] != bytes((1,1))
            or not any(packet[7:15]) or packet[27] >= 24):
        return None
    clock = struct.unpack_from("<f", packet, 15)[0]
    if not math.isfinite(clock) or clock < 0:
        return None
    season, weekend, session = struct.unpack_from("<3I", packet, 670)
    n = packet[732]
    schedule = tuple(packet[733:733+n]) if 1 <= n <= 12 else ()
    stage = _code(packet[35], SESSION_TYPES)
    if (not schedule or any(s not in SESSION_TYPES or s == 18 for s in schedule)
            or stage not in schedule):
        schedule = ()
    length = struct.unpack_from("<H", packet, 33)[0]
    s2, s3 = struct.unpack_from("<ff", packet, 745)
    # EA 2026 packed Session: sector starts are measured distances, not
    # nominal FIA map lengths. Unknown/zero/NaN are never guessed.
    sectors = (s2, s3) if (1000 <= length <= 30000 and
        math.isfinite(s2) and math.isfinite(s3) and 0 < s2 < s3 < length) else None
    return {
        "track_length_m": length if 1000 <= length <= 30000 else None,
        "sector_starts_m": sectors,
        "session_uid": packet[7:15].hex(),
        "player_index": packet[27],
        "packet_format": 2026,
        "game_build": tuple(packet[2:5]),
        "formula": _code(packet[37], (0,1,2,3,4,6,8,9,13)),
        "session_type": stage,
        "circuit_id": _code(struct.unpack_from("<b", packet, 36)[0], TRACKS),
        "season_link": season or None,
        "weekend_link": weekend or None,
        "session_link": session or None,
        "schedule": schedule,
        "game_mode": packet[694],
        "rule_set": packet[695],
        "equal_car": _code(packet[708], (0,1)),
        "parc_ferme_rules": _code(packet[723], (0,1)),
        "spectating": _code(packet[44], (0,1)),
        "network_game": _code(packet[154], (0,1)),
        "time_left_s": struct.unpack_from("<H", packet, 38)[0],
        "weather": _code(packet[29], range(6)),
        "steering_assist": _code(packet[685], (0,1)),
        "braking_assist": _code(packet[686], range(4)),
    }


def decode_player_team(packet):
    if (not isinstance(packet, bytes) or len(packet) != 1470
            or packet[:2] != b"\xea\x07" or packet[5:7] != bytes((1,4))
            or not any(packet[7:15]) or not packet[27] < packet[29] <= 24):
        return None
    # Team ID is uint16 in 2026; car number is an observed identity hint,
    # not a career/R&D identifier. No name-based matching.
    o = 30 + 60 * packet[27]
    team = struct.unpack_from("<H", packet, o+5)[0]
    return team if team != 65535 else None


def weekend_key(profile_id, context, team_id):
    """Observed grouping key, not proof of identical R&D or physics state.

    Different careers/revisions require explicit confirmation before A/B.
    If the game provides no link IDs, keep sessions separate.
    """
    if not isinstance(profile_id, str) or not profile_id or not isinstance(context, dict):
        return None
    fields = ("packet_format", "game_build", "formula", "game_mode", "rule_set",
              "equal_car", "season_link", "weekend_link", "circuit_id")
    if (type(team_id) is not int or not 0 <= team_id < 65535
            or any(context.get(k) is None for k in fields)
            or not context.get("season_link") or not context.get("weekend_link")
            or not context.get("session_link")
            or context.get("spectating") != 0):
        return None
    return (profile_id, team_id) + tuple(context[k] for k in fields)


def _fresh(snapshot, key, limit=1.0):
    if getattr(snapshot, "status", None) != "LIVE":
        return None
    ages = getattr(snapshot, "data_ages", None)
    data = getattr(snapshot, "data", None)
    if not isinstance(ages, dict) or not isinstance(data, dict):
        return None
    age = ages.get(key)
    if type(age) not in (float,int) or not math.isfinite(age) or not 0 <= age <= limit:
        return None
    return data.get(key)


@dataclass(frozen=True)
class WeekendView:
    profile_id: str
    session_uid: str
    player_index: int
    generation: int
    context: dict
    key: tuple | None
    stage: str
    format: str
    next_session: int | None
    parc_status: str
    permissions: tuple
    setup: dict | None
    setup_metadata: dict | None
    # No positive claim of editability based solely on UDP.
    permission_source: str = "unconfirmed-game-menu"
    car_revision: str | None = None

    def allows(self, parameter):
        return dict(self.permissions).get(parameter) == "confirmed_available"


def permissions_for(context, *, session_valid=True):
    """A conservative UI policy, not a simulation of game lock mechanics.

    'potential' means possible window, NOT permission to change a setting.
    During qualification/race all controls remain unconfirmed/restricted
    until actual game-menu evidence exists. Sprint reopening is not assumed.
    No recommendation may rely on potential or unknown states.
    """
    stage = context.get("session_type")
    rules = context.get("parc_ferme_rules")
    if not session_valid or context.get("spectating") != 0 or stage is None or rules is None:
        status, state = "unknown", "unknown"
    elif rules == 0:
        status, state = "rules_off", "potential"
    elif stage in PRACTICE:
        status, state = "practice_window_unverified", "potential"
    elif stage in QUALIFYING | SPRINT_QUALIFYING | RACE:
        status, state = "restriction_risk", "restricted_unverified"
    else:
        status, state = "unknown", "unknown"
    return status, tuple((field, state) for field in FIELDS)


def from_live_weekend(snapshot, *, profile_id):
    """One immutable-facing view of current owner; fail closed on stale input."""
    if not isinstance(profile_id, str) or not profile_id:
        return None
    ctx = _fresh(snapshot, "weekend")
    if (not isinstance(ctx, dict) or not getattr(snapshot, "session_uid", None)
            or ctx.get("session_uid") != snapshot.session_uid
            or ctx.get("player_index") != snapshot.player_car_index
            or ctx.get("spectating") != 0):
        return None
    team = _fresh(snapshot, "player_team", limit=15.0)
    stage = ctx.get("session_type")
    schedule = ctx.get("schedule", ())
    # A repeated stage is ambiguous; don't guess which occurrence follows.
    following = None
    if stage in schedule and schedule.count(stage) == 1:
        at = schedule.index(stage)
        if at+1 < len(schedule):
            following = schedule[at+1]
    fmt = ("sprint" if any(s in SPRINT_QUALIFYING for s in schedule)
           else "standard" if schedule and sum(s in RACE for s in schedule) == 1
           else "unknown")
    status, permissions = permissions_for(ctx)
    setup = _fresh(snapshot, "setup")
    meta = _fresh(snapshot, "setup_metadata")
    if (not isinstance(setup, dict) or set(setup) != set(FIELDS)
            or not isinstance(meta, dict)
            or meta.get("session_uid") != snapshot.session_uid
            or meta.get("player_index") != snapshot.player_car_index):
        setup = meta = None
    return WeekendView(profile_id, snapshot.session_uid, snapshot.player_car_index,
                       snapshot.generation, dict(ctx), weekend_key(profile_id,ctx,team),
                       SESSION_TYPES.get(stage,"Неизвестно"), fmt, following,
                       status, permissions, dict(setup) if setup else None,
                       dict(meta) if meta else None)
