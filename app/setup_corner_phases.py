"""A2: measured driving phases on contiguous distance samples.

Not a track map, not a tyre model, not an understeer/oversteer classifier.
Only a conservative description of controls, lateral load and speed trends.
No interpolation; every phase has exact raw evidence references. Thresholds
are provisional detection defaults, not universal F1 physics.
"""
from dataclasses import dataclass
import math

from setup_run_evidence import BIN_METRES, LapEvidence, DistanceSample

STEER_MIN = .08
LATERAL_G_MIN = .35
BRAKE_MIN = .15
EXIT_THROTTLE = .6
SPEED_TREND_KPH = 4.
MAX_SAMPLE_INTERVAL = 6.


@dataclass(frozen=True)
class PhasePoint:
    bin_index: int
    distance_m: float
    phase: str
    lap_sequence: int
    control_sequence: int
    g_sequence: int
    speed_kph: float
    brake: float
    throttle: float
    abs_steer: float
    abs_lateral_g: float
    motion_sequence: int | None
    rear_slip_wire: tuple | None


@dataclass(frozen=True)
class CornerPhaseWindow:
    first_bin: int
    last_bin: int
    points: tuple[PhasePoint, ...]


@dataclass(frozen=True)
class PhaseEvidence:
    profile_id: str
    recording_id: str
    session_uid: str
    player_index: int
    lap: int
    setup_id: str | None
    excluded_reasons: tuple[str, ...]
    measured_bins: int
    unclassified_bins: int
    windows: tuple[CornerPhaseWindow, ...]
    # For descriptive calibration only: not a claim of matched clean stints.
    prefilter_pass: bool


def _finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def _valid(sample, lap):
    if not isinstance(sample, DistanceSample):
        return False
    numbers = (sample.distance_m, sample.game_seconds, sample.speed_kph,
               sample.steer, sample.brake, sample.throttle, sample.lateral_g)
    if not all(_finite(v) for v in numbers):
        return False
    if (type(sample.bin_index) is not int or sample.bin_index < 0
            or not 0 <= sample.distance_m < 30000
            or sample.bin_index != int(sample.distance_m // BIN_METRES)
            or sample.game_seconds < 0 or not 0 <= sample.speed_kph <= 450
            or not -1 <= sample.steer <= 1
            or not 0 <= sample.brake <= 1 or not 0 <= sample.throttle <= 1
            or abs(sample.lateral_g) > 10):
        return False
    # Control/G samples can precede the first lap-distance row by their TTL.
    # Do not demand >=start here; the collector binds their exact fresh rows
    # in the same owner/chronology. Never accept a future source reference.
    return (type(sample.sequence) is int
            and lap.start_sequence <= sample.sequence < lap.end_sequence
            and all(type(seq) is int and 1 <= seq <= sample.sequence
                    for seq in (sample.control_sequence, sample.g_sequence)))


def _adjacent(a, b):
    return (b.bin_index == a.bin_index + 1
            and 0 < b.distance_m - a.distance_m <= 2*BIN_METRES
            and 0 < b.game_seconds - a.game_seconds <= MAX_SAMPLE_INTERVAL
            and a.sequence < b.sequence)


def _turn(s):
    # Steering alone can represent corrections on a straight; lateral load
    # alone can be noise or a transient. Both must be observed.
    return (s.speed_kph >= 40 and abs(s.steer) >= STEER_MIN
            and abs(s.lateral_g) >= LATERAL_G_MIN)


def _point(s, phase):
    slip = s.rear_slip_wire
    motion = s.motion_sequence
    if (type(motion) is not int or not 1 <= motion <= s.sequence
            or not isinstance(slip, tuple) or len(slip) != 2
            or not all(_finite(v) for v in slip)):
        motion = slip = None
    return PhasePoint(s.bin_index, s.distance_m, phase, s.sequence,
        s.control_sequence, s.g_sequence, s.speed_kph, s.brake, s.throttle,
        abs(s.steer), abs(s.lateral_g), motion, slip)


def _windows(segment):
    """Partition a segment by observed turn samples with optional braking/exit.

    Require a run of at least two consecutive turning bins. Single-bin turns
    stay unknown at this resolution. Do not invent apex location, corner
    number or link distinct steering-sign turns into one.
    """
    n = len(segment)
    i = 0
    previous_end = -1
    while i < n:
        if not _turn(segment[i]):
            i += 1
            continue
        j = i + 1
        while (j < n and _turn(segment[j])
               and segment[j].steer * segment[j-1].steer > 0):
            j += 1
        if j-i < 2:
            i = j
            continue
        begin = i
        # Only directly preceding measured braking, not a fabricated approach.
        if i > previous_end + 1 and segment[i-1].brake >= BRAKE_MIN and not _turn(segment[i-1]):
            begin -= 1
        end = j
        if (j < n and not _turn(segment[j]) and segment[j].brake < BRAKE_MIN
                and segment[j].throttle >= EXIT_THROTTLE
                and segment[j].speed_kph - segment[j-1].speed_kph >= SPEED_TREND_KPH):
            end += 1
        points = []
        for k in range(begin,end):
            s = segment[k]
            if k < i:
                phase = "approach_braking"
            elif k >= j:
                phase = "exit_acceleration"
            else:
                delta = s.speed_kph-segment[k-1].speed_kph if k > 0 else None
                if s.brake >= BRAKE_MIN or (k == i and delta is not None and delta <= -SPEED_TREND_KPH):
                    phase = "turn_entry"
                elif (k >= i+1 and delta is not None and delta >= SPEED_TREND_KPH
                      and s.throttle >= EXIT_THROTTLE and abs(s.steer) <= abs(segment[k-1].steer)):
                    phase = "turn_exit"
                else:
                    phase = "cornering"
            points.append(_point(s,phase))
        yield CornerPhaseWindow(points[0].bin_index,points[-1].bin_index,tuple(points))
        previous_end=end-1
        i=end


def classify_lap_phases(lap):
    """Return descriptive phase evidence; never erase lap exclusions."""
    if not isinstance(lap,LapEvidence):
        raise TypeError("Measured lap evidence required")
    segments=[]
    segment=[]
    valid_count=0
    last_bin=-1
    if len(lap.samples) > 600:
        raise ValueError("Distance sample limit")
    for s in lap.samples:
        if not isinstance(s,DistanceSample) or type(s.bin_index) is not int or s.bin_index <= last_bin:
            raise ValueError("Unordered distance evidence")
        last_bin=s.bin_index
        if not _valid(s,lap):
            if segment:
                segments.append(segment)
                segment=[]
            continue
        valid_count+=1
        if segment and not _adjacent(segment[-1],s):
            segments.append(segment)
            segment=[]
        segment.append(s)
    if segment:
        segments.append(segment)
    windows=tuple(w for part in segments for w in _windows(part))
    classified=sum(len(w.points) for w in windows)
    return PhaseEvidence(lap.profile_id,lap.recording_id,lap.session_uid,lap.player_index,
        lap.lap,lap.setup_id,lap.exclusions,valid_count,
        len(lap.samples)-classified,windows,lap.eligible)


@dataclass(frozen=True)
class RepeatedPhase:
    bin_index: int
    phase: str
    laps: tuple[int, ...]
    points: tuple[PhasePoint, ...]


def matched_run(laps, *, min_laps=3, local_traffic=False, live_observation=False):
    """Select consecutive comparable measured laps within one stable setup run.

    Strict prefilter and same owner/session/configuration/conditions required.
    No comparison of different setups or claim of causal repeatability. A
    future diagnostic must still account for driving and track evolution.
    """
    if type(min_laps) is not int or not 3 <= min_laps <= 12:
        raise ValueError("Require at least three laps for recurring evidence")
    if len(laps)>256:
        raise ValueError("Lap evidence limit")
    if any(not isinstance(l,LapEvidence) for l in laps):
        raise TypeError("Measured laps required")
    from setup_traffic import TRAFFIC_EXCLUSIONS
    # Missing control samples elsewhere do not invalidate a locally covered
    # repeated corner. observe_lap still demands complete local evidence.
    allowed=TRAFFIC_EXCLUSIONS | ({"controls_unknown"} if live_observation else set())
    clean=sorted((l for l in laps if l.source==("LIVE_RAW" if live_observation else "REPLAY")
        and (l.eligible or (local_traffic and set(l.exclusions)<=allowed))),key=lambda l:l.start_sequence)
    if len(clean)<min_laps:
        return ()
    if any(a.end_sequence>b.start_sequence or a.lap>=b.lap for a,b in zip(clean,clean[1:])):
        raise ValueError("Duplicate or overlapping lap evidence")
    if len({(l.profile_id,l.recording_id,l.session_uid,l.player_index,l.setup_id,
             l.context,l.weather,l.compound) for l in clean})!=1:
        raise ValueError("Mixed recurring-phase context")
    if any(a.end_sequence!=b.start_sequence or b.lap!=a.lap+1 for a,b in zip(clean,clean[1:])):
        return ()
    if any(l.setup_id is None or l.context is None or l.weather is None or l.compound is None
           for l in clean):
        return ()
    # Provisional tight within-run bounds, not validated A/B matching.
    for field,limit in (("fuel_start_kg",6. if live_observation else 2.),("tyre_age_start",2.),("wear_start_percent",5.)):
        vals=[getattr(l,field) for l in clean]
        if not all(_finite(v) for v in vals) or max(vals)-min(vals)>limit:
            return ()
    return tuple(clean)


def repeated_phases(laps, *, min_laps=3):
    """Find recurring measured phase/bin pairs within a matched run."""
    clean=matched_run(laps,min_laps=min_laps)
    groups={}
    for l in clean:
        for w in classify_lap_phases(l).windows:
            for p in w.points:
                groups.setdefault((p.bin_index,p.phase),[]).append((l.lap,p))
    return tuple(RepeatedPhase(k[0],k[1],tuple(l for l,_ in pairs),
                 tuple(p for _,p in pairs)) for k,pairs in sorted(groups.items())
                 if len(pairs)>=min_laps)



# D1: conservative version-scoped circuit landmarks, no visual track asset.
PHASES={"approach_braking":"торможение","turn_entry":"вход в поворот",
        "cornering":"дуга поворота","turn_exit":"выход из поворота",
        "exit_acceleration":"разгон на выходе"}

# Hungaroring, F1 25 2026 packet/build 25.1.27, 4378 m timing distance.
# Number order: FIA 2026 Budapest circuit map, p. 2. Distance windows:
# repeated observed owned practice laps (rounded conservatively to 25 m).
# Not transferable to another build, circuit length, direction or sector.
# 1A/12A and gaps deliberately have no numbered claim.
HUNGARY_2026=(
    (1,1,550,700),(2,1,1025,1250),(3,1,1250,1425),
    (4,2,1750,1900),(5,2,1925,2225),(6,2,2325,2400),
    (7,2,2400,2475),(8,2,2525,2650),(9,2,2650,2825),
    (10,2,2850,3000),(11,2,3025,3200),(12,3,3475,3600),
    (13,3,3700,3925),(14,3,3950,4225),
)


# D+: factual distance annotations only, never a track geometry or game asset.
# 20 measured game profiles: Richard Hawes / ShfonicDashTracks, CC BY 4.0.
# https://github.com/shfonic/ShfonicDashTracks/tree/532b88607e77cfae44a04ad099d0970039c0b74b
# Changes: extracted only length, sector starts and numbered distance spans;
# rounded game length as a session compatibility check; omitted all geometry.
# CC BY 4.0: https://creativecommons.org/licenses/by/4.0/
# 4 real reference profiles: published MultiViewer corner-distance fractions
# (via LMC4S/F1-25-Trace), FIA sector lengths and observed game length
# scalar from NoGoat/Track-N-Race. These are NOT measured game corner bounds.
# See docs/ARE_095_TRACK_INTELLIGENCE.md for attribution and reference URLs.
# (id, slug, expected integer game length, source length, S2 start, S3 start,
# source type, ((turn, start, end, apex), ...)); None is unknown, not guessed.
TRACK_CATALOGUE = {
    0: ('melbourne', 5276, 5276.4, 1757.4, 3179.1, 'game', (
        (1, 317, 424, 381),(2, 418, 575, 481),(3, 1060, 1160, 1109),(4, 1187, 1323, 1252),(5, 1409, 1539, 1472),
        (6, 1825, 1957, 1891),(7, 1917, 2036, 1968),(8, 2036, 2565, 2169),(9, 3240, 3385, 3325),(10, 3385, 3504, 3445),
        (11, 4099, 4245, 4155),(12, 4337, 4491, 4417),(13, 4602, 4747, 4663),(14, 4747, 4893, 4811),
    )),
    2: ('shanghai', 5441, 5441.2, 1418.1, 2986.8, 'game', (
        (1, 464, 668, 573),(2, 668, 845, 809),(3, 845, 968, 897),(4, 968, 1105, 1023),(5, 1282, 1418, 1338),
        (6, 1541, 1677, 1596),(7, 1882, 2196, 2086),(8, 2250, 2468, None),(9, 2496, 2614, 2555),(10, 2618, 2741, None),
        (11, 3096, 3182, 3142),(12, 3177, 3273, 3218),(13, 3300, 3600, 3396),(14, 4759, 4846, 4800),(15, 4841, 4923, 4882),
        (16, 5114, 5237, 5168),
    )),
    3: ('sakhir', 5409, 5408.7, 1800.8, 4001.3, 'game', (
        (1, 691, 786, 741),(2, 800, 908, 839),(3, 908, 1057, 949),(4, 1464, 1640, 1532),(5, 1749, 1844, 1816),
        (6, 1844, 1979, 1906),(7, 1979, 2101, 2022),(8, 2223, 2345, 2281),(9, 2548, 2707, 2638),(10, 2711, 2792, 2750),
        (11, 3402, 3687, 3470),(12, 3714, 3985, 3850),(13, 4026, 4229, 4143),(14, 4880, 4988, 4940),(15, 4988, 5070, 5016),
    )),
    4: ('barcelona', 4664, 4657, 1619, 3384, 'reference', (
        (1, None, None, 821),(2, None, None, 903),(3, None, None, 1157),(4, None, None, 1730),(5, None, None, 2171),
        (6, None, None, 2357),(7, None, None, 2530),(8, None, None, 2622),(9, None, None, 2892),(10, None, None, 3492),
        (11, None, None, 3643),(12, None, None, 3751),(13, None, None, 4031),(14, None, None, 4342),
    )),
    5: ('monaco', 3323, 3337, 867, 2286, 'reference', (
        (1, None, None, 198),(2, None, None, 596),(3, None, None, 765),(4, None, None, 892),(5, None, None, 1123),
        (6, None, None, 1245),(7, None, None, 1325),(8, None, None, 1414),(9, None, None, 1752),(10, None, None, 2086),
        (11, None, None, 2139),(12, None, None, 2371),(13, None, None, 2527),(14, None, None, 2557),(15, None, None, 2694),
        (16, None, None, 2716),(17, None, None, 2791),(18, None, None, 2911),(19, None, None, 3003),
    )),
    6: ('montreal', 4371, 4361, 1092, 2488, 'reference', (
        (1, None, None, 226),(2, None, None, 329),(3, None, None, 708),(4, None, None, 765),(5, None, None, 991),
        (6, None, None, 1215),(7, None, None, 1303),(8, None, None, 1988),(9, None, None, 2069),(10, None, None, 2670),
        (11, None, None, 2776),(12, None, None, 3147),(13, None, None, 3869),(14, None, None, 3901),
    )),
    7: ('silverstone', 5891, 5890.5, 1814.7, 4294.3, 'game', (
        (1, 351, 531, 429),(2, 561, 723, 633),(3, 840, 974, 917),(4, 1004, 1122, 1063),(5, 1166, 1358, 1265),
        (6, 1860, 2082, 2023),(7, 2096, 2333, 2132),(8, 2392, 2731, None),(9, 2997, 3233, 3106),(10, 3528, 3691, 3647),
        (11, 3691, 3809, 3741),(12, 3809, 3971, 3908),(13, 3971, 4148, 4036),(14, 4148, 4296, 4208),(15, 4931, 5211, 5076),
        (16, 5485, 5580, 5541),(17, 5580, 5674, 5610),(18, 5699, 5861, 5793),
    )),
    9: ('hungaroring', 4378, 4377.8, 1690.3, 3246.9, 'game', (
        (1, 560, 702, 627),(2, 1031, 1229, 1141),(3, 1273, 1393, 1326),(4, 1745, 1876, 1810),(5, 1953, 2172, 2050),
        (6, 2326, 2404, 2380),(7, 2403, 2469, 2417),(8, 2524, 2644, 2593),(9, 2666, 2798, 2728),(10, 2886, 2984, 2937),
        (11, 3017, 3204, 3114),(12, 3467, 3599, 3529),(13, 3698, 3895, 3791),(14, 3961, 4224, 4100),
    )),
    10: ('spa', 7006, 7006.1, 2325.3, 5065.2, 'game', (
        (1, 334, 474, 393),(2, 966, 1111, 1066),(3, 1106, 1247, 1167),(4, 1247, 1387, 1290),(5, 2353, 2480, None),
        (6, 2476, 2599, None),(7, 2612, 2739, 2666),(8, 2950, 3178, 3073),(9, 3248, 3389, 3313),(10, 3740, 3951, 3851),
        (11, 3951, 4197, 4079),(12, 4425, 4618, 4542),(13, 4618, 4759, 4675),(14, 4899, 5039, 4969),(15, 5092, 5285, 5190),
        (16, 5759, 6040, 5900),(17, 6111, 6304, 6198),(18, 6708, 6778, 6760),(19, 6778, 6866, 6813),
    )),
    11: ('monza', 5798, 5797.9, 1898.8, 3727.1, 'game', (
        (1, 886, 955, 934),(2, 959, 1017, 972),(3, 1250, 1787, 1410),(4, 2092, 2170, 2150),(5, 2165, 2238, 2191),
        (6, 2456, 2659, 2572),(7, 2819, 2935, 2885),(8, 3894, 3996, 3957),(9, 3996, 4112, None),(10, 4112, 4214, 4145),
        (11, 5086, 5536, 5202),
    )),
    12: ('singapore', 4928, 4927.9, 1656.3, 3475.9, 'game', (
        (1, 383, 469, 443),(2, 469, 556, 506),(3, 556, 642, 593),(4, 655, 729, 704),(5, 902, 1075, 984),
        (6, 1334, 1544, 1470),(7, 1766, 1865, 1820),(8, 1988, 2075, 2033),(9, 2174, 2297, 2225),(10, 2618, 2692, 2656),
        (11, 2767, 2841, 2798),(12, 2841, 2915, 2868),(13, 3038, 3137, 3081),(14, 3582, 3668, 3619),(15, 3816, 3952, 3875),
        (16, 4310, 4397, 4363),(17, 4397, 4496, 4422),(18, 4669, 4780, 4725),(19, 4792, 4878, 4827),
    )),
    13: ('suzuka', 5810, 5809.9, 2227, 4690.2, 'game', (
        (1, 612, 772, 699),(2, 772, 946, 859),(3, 1048, 1168, 1128),(4, 1165, 1296, 1226),(5, 1296, 1460, 1384),
        (6, 1456, 1660, 1604),(7, 1689, 1864, 1766),(8, 2242, 2359, 2301),(9, 2403, 2519, 2464),(10, 2723, 2825, 2798),
        (11, 2854, 3014, 2927),(12, 3058, 3640, 3436),(13, 3742, 3902, 3816),(14, 3902, 4092, 3992),(15, 4878, 5082, 4984),
        (16, 5359, 5431, 5407),(17, 5431, 5519, 5460),(18, 5519, 5737, 5664),
    )),
    14: ('abu-dhabi', 5280, 5280.3, 1211.3, 3540.6, 'game', (
        (1, 344, 476, 410),(2, 569, 728, 652),(3, 728, 993, 834),(4, 966, 1112, 1021),(5, 1363, 1562, 1465),
        (6, 2607, 2700, 2669),(7, 2700, 2779, 2726),(8, 2779, 3017, 2872),(9, 3586, 3930, 3692),(10, 4010, 4169, 4102),
        (11, 4169, 4314, 4248),(12, 4314, 4433, 4380),(13, 4434, 4549, 4487),(14, 4555, 4673, 4610),(15, 4808, 4991, 4896),
        (16, 5019, 5193, 5123),
    )),
    15: ('austin', 5514, 5513.8, 1660.9, 3924.8, 'game', (
        (1, 580, 732, 667),(2, 815, 1009, 904),(3, 1119, 1222, 1190),(4, 1216, 1313, 1274),(5, 1313, 1410, 1362),
        (6, 1410, 1631, 1465),(7, 1672, 1783, 1731),(8, 1838, 1948, 1916),(9, 1962, 2045, 1990),(10, 2114, 2280, 2193),
        (11, 2529, 2653, 2598),(12, 3731, 3842, 3800),(13, 3952, 4074, 4021),(14, 4090, 4146, 4118),(15, 4270, 4353, 4313),
        (16, 4464, 4574, 4519),(17, 4574, 4657, 4613),(18, 4671, 4892, 4823),(19, 4989, 5127, 5063),(20, 5293, 5445, 5362),
    )),
    16: ('interlagos', 4294, 4294.3, 1215.8, 3162.1, 'game', (
        (1, 269, 431, 398),(2, 431, 506, 476),(3, 506, 807, 603),(4, 1356, 1507, 1438),(5, 1528, 1733, 1625),
        (6, 1980, 2109, 2048),(7, 2109, 2239, None),(8, 2292, 2411, None),(9, 2411, 2594, 2454),(10, 2723, 2841, 2787),
        (11, 2895, 3121, 2992),(12, 3218, 3336, 3279),(13, 3358, 3455, 3412),(14, 3584, 3821, 3687),(15, 3928, 4176, 4058),
    )),
    17: ('red-bull-ring', 4323, 4323.4, 1205, 2936.1, 'game', (
        (1, 412, 520, 462),(2, 910, 1214, 1084),(3, 1354, 1452, 1409),(4, 2156, 2286, 2225),(5, 2319, 2536, 2481),
        (6, 2601, 2871, 2752),(7, 2947, 3164, 3066),(8, 3164, 3370, 3229),(9, 3717, 3879, 3803),(10, 3955, 4074, 4009),
    )),
    19: ('mexico-city', 4525, 4524.5, 2037.7, 3592.2, 'game', (
        (1, 1213, 1327, 1292),(2, 1338, 1406, 1382),(3, 1406, 1485, 1433),(4, 2121, 2200, 2176),(5, 2223, 2291, 2252),
        (6, 2347, 2472, 2415),(7, 2710, 2790, 2763),(8, 2812, 2914, 2869),(9, 2914, 3039, 2966),(10, 3096, 3209, 3167),
        (11, 3209, 3323, 3253),(12, 3799, 3901, 3855),(13, 3992, 4078, 4055),(14, 4082, 4128, 4107),(15, 4128, 4173, 4150),
        (16, 4184, 4286, None),(17, 4286, 4513, 4411),
    )),
    20: ('baku', 5994, 5994.3, 2034.9, 4082.6, 'game', (
        (1, 255, 364, 317),(2, 626, 697, 661),(3, 1494, 1567, 1532),(4, 1721, 1800, 1758),(5, 2043, 2126, 2103),
        (6, 2133, 2193, 2161),(7, 2524, 2591, 2554),(8, 2731, 2774, 2764),(9, 2775, 2794, 2781),(10, 2794, 2824, 2811),
        (11, 2824, 2884, 2855),(12, 2896, 2960, 2922),(13, 3230, 3410, 3317),(14, 3425, 3576, 3541),(15, 3738, 3801, 3771),
        (16, 4082, 4178, 4118),(17, 4297, 4357, 4328),(18, 4492, 4612, 4571),(19, 4657, 4807, 4715),(20, 4973, 5138, 5071),
    )),
    26: ('zandvoort', 4259, 4258.9, 1488.9, 2966.7, 'game', (
        (1, 278, 480, 403),(2, 630, 779, 704),(3, 779, 939, 822),(4, 939, 1142, 1057),(5, 1142, 1356, 1266),
        (6, 1356, 1548, 1417),(7, 1548, 1847, None),(8, 1964, 2124, 2033),(9, 2199, 2370, 2263),(10, 2402, 2626, 2526),
        (11, 3053, 3138, 3103),(12, 3138, 3266, None),(13, 3437, 3608, 3518),(14, 3608, 3939, 3779),
    )),
    29: ('jeddah', 6175, 6175.3, 2111.9, 4174.4, 'game', (
        (1, 449, 537, 514),(2, 542, 619, 567),(3, 650, 758, 696),(4, 975, 1068, 1030),(5, 1068, 1223, 1167),
        (6, 1254, 1346, 1305),(7, 1377, 1447, 1418),(8, 1447, 1548, 1488),(9, 1563, 1687, 1656),(10, 1687, 1795, 1745),
        (11, 1795, 1873, 1822),(12, 1873, 2027, 1939),(13, 2322, 2662, 2445),(14, 2662, 2956, 2894),(15, 2956, 3091, 3059),
        (16, 3095, 3157, 3126),(17, 3157, 3250, 3190),(18, 3358, 3498, 3447),(19, 3529, 3730, 3642),(20, 3730, 3931, 3858),
        (21, 3931, 4148, None),(22, 4256, 4372, 4329),(23, 4364, 4473, 4402),(24, 4504, 4628, 4556),(25, 4705, 4984, 4820),
        (26, 5045, 5432, 5247),(27, 5510, 5680, 5620),
    )),
    30: ('miami', 5410, 5412, 1866, 3596, 'reference', (
        (1, None, None, 383),(2, None, None, 488),(3, None, None, 580),(4, None, None, 1153),(5, None, None, 1292),
        (6, None, None, 1442),(7, None, None, 1582),(8, None, None, 1683),(9, None, None, 2214),(10, None, None, 2496),
        (11, None, None, 3142),(12, None, None, 3256),(13, None, None, 3387),(14, None, None, 3463),(15, None, None, 3482),
        (16, None, None, 3574),(17, None, None, 4905),(18, None, None, 5046),(19, None, None, 5256),
    )),
    31: ('las-vegas', 6199, 6199.3, 1705, 3377.5, 'game', (
        (1, 249, 342, 313),(2, 342, 451, 388),(3, 497, 621, 565),(4, 621, 761, 668),(5, 1523, 1631, 1584),
        (6, 1740, 1958, 1880),(7, 2011, 2082, 2062),(8, 2082, 2160, 2108),(9, 2201, 2315, 2247),(10, 2548, 2874, 2779),
        (11, 2905, 3201, 3045),(12, 3201, 3289, 3247),(13, 3527, 4381, 4024),(14, 5143, 5220, 5205),(15, 5220, 5283, 5249),
        (16, 5283, 5391, 5324),(17, 5966, 47, 6110),
    )),
    32: ('lusail', 5418, 5417.5, 2110, 3680.1, 'game', (
        (1, 679, 910, 801),(2, 1018, 1208, 1113),(3, 1276, 1412, 1331),(4, 1656, 1819, 1743),(5, 1833, 1996, None),
        (6, 2145, 2281, None),(7, 2512, 2729, 2623),(8, 2729, 2892, 2743),(9, 2892, 3028, 2960),(10, 3109, 3272, 3186),
        (11, 3272, 3557, 3489),(12, 3720, 3910, 3811),(13, 3910, 4073, 4002),(14, 4128, 4291, 4209),(15, 4453, 4630, 4535),
        (16, 4909, 5092, 5000),
    )),
    42: ('madrid', 5411, 5411.2, 1806.1, 3858.3, 'game', (
        (1, 393, 475, 448),(2, 475, 542, 497),(3, 549, 705, 665),(4, 1166, 1478, None),(5, 1478, 1553, 1539),
        (6, 1573, 1641, None),(7, 1655, 1722, None),(8, 1872, 1953, 1912),(9, 1939, 2034, 1966),(10, 2183, 2278, 2251),
        (11, 2278, 2441, 2360),(12, 2482, 2984, 2699),(13, 3241, 3363, 3303),(14, 3418, 3567, 3472),(15, 3594, 3852, 3689),
        (16, 3879, 3960, 3947),(17, 3947, 4041, 4001),(18, 4164, 4313, 4240),(19, 4326, 4530, 4435),(20, 4747, 4882, 4787),
        (21, 4882, 4991, 4937),(22, 5167, 5303, 5237),
    )),
}


# Recognizable named landmarks; not every numbered F1 turn has an official
# name. Prefer a real name or a numbered group, never invent a new label.
TRACK_NAMES = {
    0: ((1,2,"связка Джонс—Брэбэм"),(3,3,"Спортс-центр"),(5,5,"Уайтфорд"),(14,14,"Прост")),
    2: ((1,2,"первый затяжной поворот"),(14,14,"шпилька")),
    4: ((1,2,"первая связка"),(3,3,"Рено"),(9,9,"Кампса"),(10,10,"Ла-Кайша")),
    5: ((1,1,"Сент-Девот"),(3,3,"Массне"),(4,4,"Казино"),(6,6,"шпилька Фэрмонт"),
        (8,8,"Портье"),(9,9,"тоннель"),(10,11,"Нувель-шикана"),(12,12,"Табак"),
        (13,16,"бассейн"),(18,18,"Раскасс"),(19,19,"Антони Ногес")),
    6: ((1,2,"связка Сенна"),(10,10,"шпилька"),(13,14,"Стена чемпионов")),
    7: ((1,1,"Эбби"),(6,6,"Бруклендс"),(7,7,"Лаффилд"),(9,9,"Копс"),
        (10,14,"Мэгготс—Беккетс—Чэпел"),(15,15,"Стоу"),(16,17,"Вейл"),(18,18,"Клаб")),
    10: ((1,1,"Ла-Сурс"),(2,4,"О-Руж—Радийон"),(5,6,"Ле-Комб"),(8,8,"Риваж"),
         (10,11,"Пуон"),(12,13,"Фань"),(16,17,"Бланшимон"),(18,19,"Бас-Стоп")),
    11: ((1,2,"Реттифило"),(3,3,"Курва-Гранде"),(4,5,"Роджа"),
         (6,6,"Лесмо-1"),(7,7,"Лесмо-2"),(8,10,"Аскари"),(11,11,"Параболика")),
    13: ((3,7,"эссес"),(8,9,"Дегнер"),(11,11,"шпилька"),(13,14,"Спун"),
         (15,15,"130R"),(16,17,"финальная шикана")),
    15: ((3,6,"эссес"),(12,15,"стадион"),(16,18,"длинная правая связка")),
    16: ((1,2,"эска Сенны"),(3,3,"Курва-ду-Сол"),(12,12,"Жунсан")),
    17: ((1,1,"поворот Ники Лауды"),(3,3,"Ремус"),(9,9,"Риндт")),
    19: ((13,15,"стадион Форо-Соль"),(17,17,"Перальтада")),
    20: ((8,12,"замковая секция"),),
    26: ((1,1,"Тарзан"),(3,3,"Хюгенхольц"),(7,7,"Схейвлак"),
         (11,12,"шикана Ханса Эрнста"),(14,14,"Ари Лёйендейк")),
    29: ((13,13,"банкинг"),),
    31: ((13,13,"изгиб Стрип"),),
    42: ((12,12,"Ла-Монументаль"),),
}


@dataclass(frozen=True)
class TrackObservation:
    lap: int
    distance: float
    speed: float
    steer: float
    lateral_g: float
    brake: float
    throttle: float
    sector: int


def _layout(context, length):
    """Verified session mapping; real-reference rows never become game data."""
    if not isinstance(context,dict) or context.get("packet_format")!=2026:
        return None
    build=context.get("game_build")
    if not isinstance(build,tuple) or len(build)!=3 or build[0]!=25:
        return None
    p=TRACK_CATALOGUE.get(context.get("circuit_id"))
    if p is None or type(length) is not int or abs(length-p[1])>3:
        return None
    if context.get("track_length_m",length)!=length:
        return None
    sectors=context.get("sector_starts_m")
    if (not isinstance(sectors,tuple) or len(sectors)!=2 or not all(_finite(x) for x in sectors)
            or not 0<sectors[0]<sectors[1]<length):
        return None
    # Matching precisely measured game sectors is stronger than a nominal
    # circuit name/length. Real-world references have a wider, still bounded,
    # compatibility gate and require separate local corroboration.
    tolerance=30 if p[5]=="game" else 110
    if max(abs(x-y) for x,y in zip(sectors,p[3:5]))>tolerance:
        return None
    return p, (0.,*sectors,float(length))


def track_profile(context,length):
    """Compact factual passport for UI/model; no copyrighted shape or map."""
    layout=_layout(context,length)
    if not layout:
        return None
    p,bounds=layout
    from session_metadata import TRACKS
    return dict(circuit=TRACKS.get(context["circuit_id"],p[0]),length_m=length,
        sectors_m=tuple(round(v,1) for v in bounds[1:3]),turns=len(p[6]),
        source=("game_recorded" if p[5]=="game" else "real_reference"))


def _to_live(x,p,bounds):
    """Piecewise adjustment using the actual three measured sector lengths."""
    reference=(0.,p[3],p[4],p[2])
    i=next((i for i in range(3) if x<=reference[i+1]),2)
    return bounds[i]+(x-reference[i])/(reference[i+1]-reference[i])*(bounds[i+1]-bounds[i])


def _observed_sector(region,bounds,sector,margin=1.):
    # A broad window which crosses a timing split cannot claim a single
    # sector merely because the selected samples belong to one side.
    return sector in (1,2,3) and bounds[sector-1]-margin<=region[0] and region[1]<=bounds[sector]+margin


def _game_corners(p,bounds,region,sector):
    """Intersection with measured game spans; not nearest-corner guessing."""
    a,b=region
    matches=[]
    complete=[]
    for n,start,end,_ in p[6]:
        spans=((start,end),) if start<=end else ((start,p[2]),(0,end))
        for x,y in spans:
            lo,hi=_to_live(x,p,bounds),_to_live(y,p,bounds)
            overlap=min(b,hi)-max(a,lo)
            if overlap>=min(15.,(b-a)/2):
                matches.append(n)
                if lo<=a and b<=hi:
                    complete.append(n)
    numbers=sorted(set(matches))
    if not numbers or len(numbers)>3 or numbers!=list(range(numbers[0],numbers[-1]+1)):
        return (),False
    if len(numbers)==1 and numbers==complete:
        return tuple(numbers),False
    # A long straight touching a corner at only one end is not that corner.
    # Allow an independently measured region that substantially overlaps
    # the corner/connected group; label it as the vicinity, not exact bounds.
    spans=[]
    for n,start,end,_ in p[6]:
        if n not in numbers:
            continue
        for x,y in (((start,end),) if start<=end else ((start,p[2]),(0,end))):
            lo,hi=_to_live(x,p,bounds),_to_live(y,p,bounds)
            if lo<b and hi>a:
                spans.append((max(a,lo),min(b,hi)))
    covered=0.; last=a
    for x,y in sorted(spans):
        covered+=max(0.,y-max(x,last));last=max(last,y)
    if covered<.5*(b-a) and (len(numbers)!=1 or covered<.45*(b-a)):
        return (),False
    return tuple(numbers),True


def _game_segment(p,bounds,region,phase=None):
    """An actual gap, not a nearest-corner guess. Preserve the phase when
    it describes braking approaching or accelerating away from that gap."""
    a,b=region
    spans=[]
    for n,start,end,_ in p[6]:
        for lo,hi in (((start,end),) if start<=end else ((0,end),(start,p[2]))):
            spans.append((_to_live(lo,p,bounds),_to_live(hi,p,bounds),n))
    spans.sort()
    if b<=spans[0][0] or a>=spans[-1][1]:
        return f"Прямая старт-финиш, перед поворотом {spans[0][2]}"
    for (_,end,n),(start,_,following) in zip(spans,spans[1:]):
        if end<=a<b<=start and n!=following:
            if phase=="approach_braking" and 0<=start-b<=100:
                return f"Торможение перед поворотом {following}"
            if phase in ("turn_exit","exit_acceleration") and 0<=a-end<=100:
                return f"Разгон после поворота {n}"
            return f"Между поворотами {n} и {following}"
    return None


def _phase_transition(p,bounds,region,phase,observations):
    """A measured timing window may include a tail of a numbered turn and
    the adjacent straight. Anchor the transition, not a nearest apex.
    Require the same compact one-turn geometry and samples on both sides
    of its boundary in two independently completed laps.
    """
    if phase not in ("turn_exit","exit_acceleration","approach_braking","turn_entry"):
        return None
    a,b=region
    if b-a>250:
        return None
    spans=sorted((_to_live(lo,p,bounds),_to_live(hi,p,bounds),n)
        for n,start,end,_ in p[6]
        for lo,hi in (((start,end),) if start<=end else ((0,end),(start,p[2]))))
    intersected=[(lo,hi,n) for lo,hi,n in spans if min(b,hi)>max(a,lo)]
    if len(intersected)!=1:
        return None
    lo,hi,n=intersected[0]
    exit_phase=phase in ("turn_exit","exit_acceleration")
    if exit_phase:
        if not lo+.35*(hi-lo)<=a<=hi-15 or not hi<b<=hi+200:
            return None
        boundary=hi;label=f"Выход из поворота {n} и разгон после него"
    else:
        if not lo-200<=a<lo or not lo+15<=b<=lo+.65*(hi-lo):
            return None
        boundary=lo;label=f"Торможение и вход в поворот {n}"
    before=set();after=set()
    for o in observations:
        if (not isinstance(o,TrackObservation) or not a<=o.distance<b
                or _distance_sector(o.distance,bounds)!=o.sector):
            continue
        (before if o.distance<boundary else after).add(o.lap)
    return label if len(before&after)>=2 else None


def _distance_sector(distance,bounds):
    if not 0<=distance<bounds[-1]:
        return None
    return 1 if distance<bounds[1] else 2 if distance<bounds[2] else 3


def _crossing(region,bounds):
    return tuple(i for i in (1,2,3)
                 if min(region[1],bounds[i])>max(region[0],bounds[i-1]))


def _reference_corners(p,bounds,region,sector,observations):
    """Real apex positions are approximate. Require repeat local turning
    samples, measured sector, unique closely matching landmark or a compact
    adjacent group. Never manufacture a game span for an isolated apex.
    """
    a,b=region
    anchors=[(n,_to_live(apex,p,bounds)) for n,_,_,apex in p[6]]
    anchors=[(n,x) for n,x in anchors if bounds[sector-1]<=x<=bounds[sector]]
    support={}
    signs={}
    bylap={}
    for o in observations:
        if (not isinstance(o,TrackObservation) or o.sector!=sector
                or not all(_finite(v) for v in (o.distance,o.speed,o.steer,o.lateral_g))
                or abs(o.steer)<STEER_MIN or abs(o.lateral_g)<LATERAL_G_MIN or o.speed<40
                or not a-35<=o.distance<=b+35):
            continue
        near=sorted((abs(o.distance-x),n) for n,x in anchors if a-50<=x<=b+50)
        if not near or near[0][0]>65:
            continue
        # Assign no exact single number if two apexes are indistinguishable.
        candidates=tuple(sorted(n for d,n in near if d<=65 and d<=near[0][0]+25))
        bylap.setdefault(o.lap,set()).update(candidates)
        for n in candidates:
            support.setdefault(n,set()).add(o.lap)
            signs.setdefault(n,{}).setdefault(o.lap,set()).add(1 if o.steer>0 else -1)
    numbers=sorted(n for n,ls in support.items() if len(ls)>=2)
    if not numbers or len(numbers)>3 or numbers!=list(range(numbers[0],numbers[-1]+1)):
        return ()
    if len(numbers)==1:
        n=numbers[0]
        # Adjacent unsupported reference apexes can be indistinguishable at
        # 50m resolution; only a separate, consistently steered bend qualifies.
        x=next(x for k,x in anchors if k==n)
        if any(k!=n and abs(x-y)<85 for k,y in anchors):
            return ()
        directions=[next(iter(v)) for v in signs[n].values() if len(v)==1]
        if len(directions)<2 or len(set(directions))!=1:
            return ()
    elif sum(set(numbers)<=v for v in bylap.values())<2:
        return ()
    return tuple(numbers)


def _landmark_name(circuit,numbers):
    if not numbers:
        return None
    options=[(b-a,name) for a,b,name in TRACK_NAMES.get(circuit,())
             if a<=numbers[0] and numbers[-1]<=b]
    return min(options)[1] if options else None


def _local_metrics(observations,region,sector,sector_span=()):
    from statistics import median
    grouped={}
    for o in observations:
        if (isinstance(o,TrackObservation) and (o.sector==sector or o.sector in sector_span)
                and region[0]<=o.distance<region[1] and all(_finite(v) for v in
                    (o.speed,o.steer,o.lateral_g,o.brake,o.throttle))):
            grouped.setdefault(o.lap,[]).append(o)
    if len(grouped)<2:
        return ()
    mins=[min(o.speed for o in rows) for rows in grouped.values()]
    peak_g=[max(abs(o.lateral_g) for o in rows) for rows in grouped.values()]
    braking=[max(o.brake for o in rows) for rows in grouped.values()]
    throttle=[max(o.throttle for o in rows) for rows in grouped.values()]
    speed=round(median(mins))
    return (("laps",len(grouped)),("min_speed_kph",speed),
            ("speed_band","slow" if speed<110 else "medium" if speed<180 else "fast"),
            ("peak_lateral_g",round(median(peak_g),2)),
            ("peak_brake",round(median(braking),2)),("peak_throttle",round(median(throttle),2)))


@dataclass(frozen=True)
class TrackLocation:
    region: tuple
    sector: int | None
    phase: str | None
    corner: str | None=None
    direction: str | None=None
    name: str | None=None
    confidence: str="distance_only"
    vicinity: bool=False
    measured: tuple=()
    segment: str | None=None
    sector_span: tuple=()

    @property
    def identified(self):
        return bool(self.corner or self.segment)

    @property
    def text(self):
        parts=[]
        if self.corner:
            label=("Район поворотов " if "–" in self.corner else "Район поворота ") if self.vicinity else (
                "Связка поворотов " if "–" in self.corner else "Поворот ")
            parts.append(label+self.corner+(f" ({self.name})" if self.name else ""))
        elif self.segment:
            parts.append(self.segment)
        # Measured steering direction is evidence, not a pilot-facing
        # replacement for a numbered corner. Keep it in the structured data.
        if self.sector_span:
            parts.append("граница секторов "+" и ".join(map(str,self.sector_span)))
        elif self.sector:
            parts.append(f"сектор {self.sector}")
        if self.phase in PHASES:
            if not self.segment:
                parts.append(PHASES[self.phase])
            elif self.segment.startswith(("Между поворотами", "Прямая старт-финиш")):
                parts.append("руление под нагрузкой" if self.phase=="cornering" else PHASES[self.phase])
        if not self.identified:
            parts.append("номер поворота не подтверждён")
        text=", ".join(parts)
        return text[0].upper()+text[1:]+"."

    @property
    def topic(self):
        return ("corner",self.corner,self.phase) if self.corner else ("segment",self.segment) if self.segment else ("distance",self.region,self.phase)


def locate(context,length,region,phase=None,sector=None,direction=None,*,observations=(),sector_span=()):
    if (not isinstance(region,tuple) or len(region)!=2 or
            any(type(x) not in (int,float) or not math.isfinite(x) for x in region)
            or not 0<=region[0]<region[1]<=30000):
        return None
    sector=sector if sector in (1,2,3) else None
    corner=None;name=None;confidence="distance_only";vicinity=False;segment=None
    layout=_layout(context,length)
    verified_span=()
    if layout:
        p,bounds=layout
        # Last 50 m bin may extend a few metres beyond the timing line.
        clipped=(region[0],min(region[1],bounds[-1]))
        valid=clipped[0]<clipped[1] and region[1]<=bounds[-1]+50
        fits=valid and _observed_sector(clipped,bounds,sector,8. if p[5]=="game" else 1.)
        # Two observed adjacent sectors may establish a corner which
        # genuinely crosses a timing split (e.g. Bahrain T5). Do not infer
        # a sector span from a broad region or arbitrary caller assertion.
        if valid and p[5]=="game" and sector_span in ((1,2),(2,3)) and clipped[1]-clipped[0]<=250:
            seen={o.sector for o in observations if isinstance(o,TrackObservation)
                  and clipped[0]<=o.distance<clipped[1]
                  and _distance_sector(o.distance,bounds)==o.sector}
            if seen==set(sector_span) and _crossing(clipped,bounds)==sector_span:
                verified_span=sector_span
                sector=None
        # A distance bin can overhang a split even with a single observed
        # sector. Narrow only its spatial projection, not source evidence;
        # require repeat observations and at least half the original window.
        projected=clipped
        clipped_projection=False
        if valid and not fits and not verified_span and p[5]=="game" and sector in (1,2,3):
            lo=max(clipped[0],bounds[sector-1]);hi=min(clipped[1],bounds[sector])
            local=[o for o in observations if isinstance(o,TrackObservation)
                   and clipped[0]<=o.distance<clipped[1]]
            if (hi-lo>=.5*(clipped[1]-clipped[0]) and clipped[1]-clipped[0]<=250
                    and len({o.lap for o in local})>=2
                    and all(o.sector==sector and lo<=o.distance<hi for o in local)):
                projected=(lo,hi);fits=True;clipped_projection=True
        if fits or verified_span:
            if p[5]=="game":
                numbers,vicinity=_game_corners(p,bounds,projected,sector)
                vicinity=vicinity or clipped_projection or bool(verified_span)
                if not numbers:
                    segment=(_phase_transition(p,bounds,projected,phase,observations)
                             or _game_segment(p,bounds,projected,phase))
                confidence="game_aligned" if numbers else confidence
            else:
                numbers=_reference_corners(p,bounds,region,sector,observations)
                confidence="local_reference" if numbers else confidence
                vicinity=bool(numbers)
            if numbers:
                corner=str(numbers[0]) if len(numbers)==1 else f"{numbers[0]}–{numbers[-1]}"
                name=_landmark_name(context["circuit_id"],numbers)
    elif ("sector_starts_m" not in context and context.get("packet_format")==2026
            and context.get("circuit_id")==9 and context.get("game_build")==(25,1,27)
            and length==4378 and sector is not None):
        # Original locally qualified D landmark: compatibility for callers
        # without a Session packet; never override a contradictory live split.
        a,b=region
        rows=[n for n,s,lo,hi in HUNGARY_2026 if s==sector and lo<=a and b<=hi]
        if len(rows)==1:
            corner=str(rows[0])
        elif sector==2 and 2325<=a<2400<b<=2475:
            corner="6–7"
        if corner:
            confidence="local_recording"
    return TrackLocation(region,sector,phase,corner,direction if direction in ("левый","правый") else None,
        name,confidence,vicinity,_local_metrics(observations,region,sector,verified_span),segment,verified_span)


def locate_laps(context,length,region,phase,sector,laps):
    """Common live/archive binding to retained, owner-matched sensor rows."""
    if not region:
        return None
    from setup_diagnostics import data_for
    sectors=set(); observations=[]; bend=[]; sector_counts={}
    laps=tuple(laps)[-8:]
    if len({(l.profile_id,l.recording_id,l.session_uid,l.player_index,l.context) for l in laps})>1:
        return locate({},length,region,phase,sector)
    if any(a.end_sequence>b.start_sequence for a,b in zip(laps,laps[1:])):
        return locate({},length,region,phase,sector)
    layout=_layout(context,length)
    bounds=layout[1] if layout else None
    for lap in laps:
        if {"pit_or_non_flying","caution","caution_or_unknown","partial_start","partial_finish",
            "distance_regression"}.intersection(lap.exclusions):
            continue
        # Reject mixed geometry without refusing other measured facts.
        ls=getattr(lap,"sector_starts_m",None)
        if context.get("sector_starts_m") is not None and (ls!=context["sector_starts_m"]
                or getattr(lap,"track_length_m",None)!=length):
            return locate({},length,region,phase,sector)
        if layout and (not lap.context or len(lap.context)!=13 or
                (lap.context[0],lap.context[1],lap.context[10])!=
                (context.get("packet_format"),context.get("game_build"),context.get("circuit_id"))):
            return locate({},length,region,phase,sector)
        signs=set()
        for sample in lap.samples:
            if not _valid(sample,lap) or not region[0]-35<=sample.distance_m<region[1]+35:
                continue
            v=data_for(sample,lap)[0].get("sector")
            geometric=_distance_sector(sample.distance_m,bounds) if bounds else None
            actual=int(v)+1 if v in (0,1,2) else geometric
            if actual is None:
                continue
            inside=region[0]<=sample.distance_m<region[1]
            # The distance plus verified timing splits independently give
            # the sector. An explicit contradictory measurement is not
            # overwritten, except the small timing-line sampling tolerance.
            if inside and bounds and geometric!=actual and not (
                    bounds[actual-1]-8<=sample.distance_m<=bounds[actual]+8):
                return locate({},length,region,phase,None)
            if inside:
                sectors.add(actual)
                sector_counts[actual]=sector_counts.get(actual,0)+1
                if _turn(sample):
                    signs.add(1 if sample.steer>0 else -1)
            observations.append(TrackObservation(lap.lap,sample.distance_m,sample.speed_kph,
                sample.steer,sample.lateral_g,sample.brake,sample.throttle,actual))
        if len(signs)==1:
            bend.append(next(iter(signs)))
    if not sectors:
        return locate({},length,region,phase,sector)
    if sector is None:
        sector=next(iter(sectors)) if len(sectors)==1 else None
    elif sectors!={sector}:
        # Caller-supplied phase sector can be stale or refer to just one
        # side of a combined measured region. Never use a wrong singleton.
        sector=None
    span=tuple(sorted(sectors)) if len(sectors)==2 else ()
    if sector is None and len(sectors)==2 and sector_counts:
        candidate=max(sector_counts,key=sector_counts.get)
        if (layout and layout[0][5]=="game"
                and sector_counts[candidate]>=.9*sum(sector_counts.values())
                and _observed_sector((region[0],min(region[1],length)),layout[1],candidate,8.)):
            sector=candidate;span=()
    direction=("правый" if bend[0]>0 else "левый") if len(bend)>=2 and len(set(bend))==1 else None
    return locate(context,length,region,phase,sector,direction,observations=tuple(observations),sector_span=span)



def related(region_a,region_b):
    """Same or neighbouring 50 m observation, not arbitrary sector-wide merge."""
    if not region_a or not region_b:
        return region_a==region_b
    return (region_a[0]<region_b[1]+50 and region_b[0]<region_a[1]+50
            and max(region_a[1],region_b[1])-min(region_a[0],region_b[0])<=250)
