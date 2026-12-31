"""G3-C3: read-only Flashback-retained RAW packet reference index.

The legacy Replay owns one already released snapshot-cleaning algorithm.
This new isolated, strict RAW index is a separate opt-in analytics contract:
it retains packet row IDs that survived the game's FLBK rewind, never
changes captured bytes, and never claims to reconstruct the game state.
Every scan goes through the owner-verified G3 ReplayPacketCursor090.
"""
from bisect import bisect_left
from array import array
from dataclasses import dataclass
import math
import struct

from replay_stream_090 import ReplayPacketCursor090, ReplayTimelineError090

MAX_CLEAN_REFERENCES = 2_000_000
MAX_FLASHBACKS = 2_000
CONFIRMED_RESTART_PACKETS = 128
MAX_GAME_CLOCK_RESTARTS = 8


@dataclass(frozen=True)
class CleanPacketReference090:
    sequence: int
    capture_seconds: float
    game_seconds: float
    packet_id: int


@dataclass(frozen=True)
class CleanFlashbackIndex090:
    references: tuple
    flashback_count: int
    discarded_references: int
    unresolved_flashback: bool
    first_game_seconds: float | None
    last_game_seconds: float | None
    untimed_events: int = 0
    game_clock_restarts: int = 0
    discarded_previous_epoch: int = 0
    unresolved_restart: bool = False


class CleanReferenceCollection090:
    """Lazy immutable-facing view backed by compact typed arrays.

    One million refs occupy ~21 MiB instead of hundreds of MiB in Python
    dataclass/list storage. Indexing yields legacy value objects on demand.
    """

    def __init__(self, sequences, captures, game_times, packet_ids):
        self._sequences = sequences
        self._captures = captures
        self._game_times = game_times
        self._ids = packet_ids

    @property
    def game_times(self):
        return memoryview(self._game_times).toreadonly()

    def __len__(self):
        return len(self._sequences)

    def __getitem__(self, index):
        if isinstance(index, slice):
            return tuple(self[i] for i in range(*index.indices(len(self))))
        return CleanPacketReference090(
            sequence=self._sequences[index],
            capture_seconds=self._captures[index],
            game_seconds=self._game_times[index],
            packet_id=self._ids[index])

    def __iter__(self):
        for i in range(len(self)):
            yield self[i]


class FlashbackCleaner090:
    """Conservative event-sourced timeline cleaner.

    Packets are ordered by monotonic RAW capture sequence; gameplay times may
    rewind only with an explicit FLBK event. FLBK target comes from the
    official event payload '<If' at byte 33. When FLBK occurs, all previously
    retained packet refs with game time >= target are dropped, as in the
    signed v0.8.4 snapshot algorithm. Until a non-event packet reports a game
    time <= target+1, the temporary pre-rewind packets are not published.

    Strict design: if a packet jumps backwards unexpectedly or later game
    time overlaps already retained history, fail instead of silently
    constructing a fictional clean timeline.
    """

    def __init__(self, *, max_refs=MAX_CLEAN_REFERENCES):
        if type(max_refs) is not int or not 1 <= max_refs <= MAX_CLEAN_REFERENCES:
            raise ValueError("Invalid maximum clean index size")
        self.max_refs = max_refs
        self._sequences = array('I')
        self._captures = array('d')
        self._times = array('d')
        self._ids = array('B')
        self._untimed = 0
        self._epoch_candidate = []
        self._game_restarts = 0
        self._epoch_removed = 0
        self._last_capture = -1.0
        self._pending_target = None
        self._flashbacks = 0
        self._discarded = 0
        self._seen = 0

    def ingest(self, frame):
        raw = frame.packet
        if not isinstance(raw, bytes) or len(raw) < 29:
            raise ReplayTimelineError090("Malformed RAW frame")
        capture = frame.capture_seconds
        game = struct.unpack_from("<f", raw, 15)[0]
        if (not math.isfinite(game) or not math.isfinite(capture)
                or capture < self._last_capture):
            raise ReplayTimelineError090("Unreliable Replay chronology")
        self._last_capture = capture
        self._seen += 1
        if self._seen > self.max_refs * 8:
            raise ReplayTimelineError090("Raw replay index scan exceeds safety bound")
        if raw[6] == 3 and raw[29:33] == b"FLBK":
            if len(raw) < 41:
                raise ReplayTimelineError090("Malformed Flashback event")
            target = struct.unpack_from("<f", raw, 37)[0]
            if not math.isfinite(target) or target < 0:
                raise ReplayTimelineError090("Invalid Flashback target")
            self._flashbacks += 1
            if self._flashbacks > MAX_FLASHBACKS:
                raise ReplayTimelineError090("Excessive Flashback events")
            cut = bisect_left(self._times, target)
            self._discarded += len(self._times) - cut
            del self._sequences[cut:]
            del self._captures[cut:]
            del self._times[cut:]
            del self._ids[cut:]
            self._pending_target = target
            return
        # F1 25 sometimes emits a live SCAR/PMDI event with sessionTime
        # zero while neighbouring car packets remain at game t>0.
        # Such an event has NO verified game-time coordinate; omit it
        # from the indexed game-time playback rather than invent a rewind
        # or falsely attach the event to game t=0. Event capture data
        # remains intact in original RAW for future marker resolution.
        if (raw[6] == 3 and game == 0.0
                and self._times and self._times[-1] > 1.0):
            self._untimed += 1
            return
        if self._pending_target is not None:
            # A paused FLBK transition can emit BUTN/event headers with the
            # old game clock and the rewound frame ID. For a short rewind,
            # even that old clock can be inside target+1. Only a non-event
            # packet can prove that the simulator has resumed the new branch.
            # A subsequent FLBK above still supersedes the pending target.
            if raw[6] == 3 or game > self._pending_target + 1.0:
                self._discarded += 1
                return
            self._pending_target = None
        # The real Bahrain archive contains a full on-track restart:
        # after game t=161.138, all car packets restart at game t=0
        # despite an unchanged F1 session UID. Never classify a single
        # zero as an epoch boundary. Require 128 successive original
        # non-event packets with monotonic game t in [0,3] seconds.
        if self._epoch_candidate:
            previous_game = self._epoch_candidate[-1][2]
            if (raw[6] == 3 or not 0 <= game <= 3.0
                    or game < previous_game - 0.0001):
                raise ReplayTimelineError090("Unverified game-clock restart")
            self._epoch_candidate.append(
                (frame.sequence, capture, game, raw[6]))
            if len(self._epoch_candidate) == CONFIRMED_RESTART_PACKETS:
                self._game_restarts += 1
                if self._game_restarts > MAX_GAME_CLOCK_RESTARTS:
                    raise ReplayTimelineError090("Excessive session restarts")
                self._epoch_removed += len(self._times)
                self._sequences = array('I')
                self._captures = array('d')
                self._times = array('d')
                self._ids = array('B')
                for seq, cap, gt, packet_id in self._epoch_candidate:
                    self._append_reference(seq, cap, gt, packet_id)
                self._epoch_candidate.clear()
            return
        if self._times and game < self._times[-1] - 0.0001:
            if (raw[6] != 3 and 0 <= game <= 1.0
                    and self._times[-1] > 30.0
                    and self._pending_target is None):
                self._epoch_candidate.append(
                    (frame.sequence, capture, game, raw[6]))
                return
            raise ReplayTimelineError090("Game time rewound without a verified FLBK")
        self._append_reference(frame.sequence, capture, game, raw[6])

    def _append_reference(self, sequence, capture, game, packet_id):
        if len(self._sequences) >= self.max_refs:
            raise ReplayTimelineError090("Clean Replay reference limit exceeded")
        if type(sequence) is not int or not 1 <= sequence <= 0xFFFFFFFF:
            raise ReplayTimelineError090("RAW row ID exceeds compact format")
        self._times.append(game)
        self._sequences.append(sequence)
        self._captures.append(capture)
        self._ids.append(packet_id)

    def finish(self):
        # If the capture ends during a Flashback transition, keep only the
        # confirmed prior branch, and disclose that no new branch was proven.
        return CleanFlashbackIndex090(
            references=CleanReferenceCollection090(
                self._sequences, self._captures, self._times, self._ids),
            flashback_count=self._flashbacks,
            discarded_references=self._discarded,
            unresolved_flashback=self._pending_target is not None,
            untimed_events=self._untimed,
            game_clock_restarts=self._game_restarts,
            discarded_previous_epoch=self._epoch_removed,
            unresolved_restart=bool(self._epoch_candidate),
            first_game_seconds=self._times[0] if self._times else None,
            last_game_seconds=self._times[-1] if self._times else None,
        )


def build_clean_index_090(path, *, profile_id, authorize, max_refs=MAX_CLEAN_REFERENCES):
    """Build in an authorized background worker; never call from Tk callback.

    The published index is only packet references, not source packet copies;
    each cursor operation revalidates owner and active-writer policy.
    """
    cleaner = FlashbackCleaner090(max_refs=max_refs)
    with ReplayPacketCursor090(
            path, profile_id=profile_id, authorize=authorize) as cursor:
        while True:
            batch = cursor.next_batch(256)
            if not batch:
                break
            for frame in batch:
                cleaner.ingest(frame)
    return cleaner.finish()
