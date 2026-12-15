"""G3.1: versioned, optional, read-only-source cache for Flashback-clean indexes.

The file is an untrusted optimization, NOT proof of ownership or a replacement
for ReplayPacketCursor090. All parsing, validation and disk access happen in the
Replay worker. No source SQLite or its schema is ever modified.
"""
from array import array
import hashlib
import hmac
import json
import math
import os
from pathlib import Path
import struct
import sys
import tempfile

from replay_flashback_090 import (
    MAX_CLEAN_REFERENCES, CleanFlashbackIndex090, CleanReferenceCollection090,
    build_clean_index_090,
)
from replay_stream_090 import ReplayTimelineError090

MAGIC = b"AREG3I01"
ALGORITHM = "flashback-clean-g3-c3-v1"
FORMAT = 1
MAX_BYTES = MAX_CLEAN_REFERENCES * 21 + 8192
MAX_META = 2048


def _identity(path, profile_id):
    """O(1) fingerprint for a completed, authorized source file.

    ctime guards against same-size rewrites with restored mtime. A separate
    first/last RAW source check and per-read packet validation remain mandatory.
    A cache cannot be used while SQLite has WAL/journal sidecars.
    """
    if (path.suffix.lower() != ".sqlite" or path.is_symlink()
            or any(parent.is_symlink() for parent in path.parents)):
        raise ReplayTimelineError090("Unsafe Replay archive for index cache")
    resolved = path.resolve(strict=True)
    st = resolved.stat()
    if not resolved.is_file() or st.st_size <= 0:
        raise ReplayTimelineError090("Missing Replay source")
    key = hashlib.sha256(
        (profile_id + "\x00" + os.fspath(resolved)).encode("utf-8")).hexdigest()
    stats = (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)
    stamp = hashlib.sha256(repr(stats).encode("ascii")).hexdigest()
    sidecars = any(resolved.with_name(resolved.name + suffix).exists()
                   for suffix in ("-wal", "-shm", "-journal"))
    return key, stamp, sidecars


def _folder(path):
    # Owned QA archives live under profiles/<profile>/recordings. The cache
    # sits alongside that directory, never in the SQLite source or its WAL.
    if path.parent.name.lower() == "recordings":
        return path.parent.parent / "replay-index-cache"
    return path.parent / ".replay-index-cache"


def _safe_folder(root):
    return not root.is_symlink() and not any(p.is_symlink() for p in root.parents)


def _encode(index, source_stamp):
    refs = index.references
    arrays = (refs._sequences, refs._captures, refs._game_times, refs._ids)
    count = len(refs)
    if (not 1 <= count <= MAX_CLEAN_REFERENCES
            or index.unresolved_flashback or index.unresolved_restart):
        raise ValueError("Unverified index cannot be cached")
    payload = b"".join(a.tobytes() for a in arrays)
    info = {
        "format": FORMAT, "algorithm": ALGORITHM, "order": sys.byteorder,
        "source": source_stamp, "count": count,
        "flashback_count": index.flashback_count,
        "discarded_references": index.discarded_references,
        "untimed_events": index.untimed_events,
        "game_clock_restarts": index.game_clock_restarts,
        "discarded_previous_epoch": index.discarded_previous_epoch,
    }
    meta = json.dumps(info, sort_keys=True, separators=(",", ":")).encode("ascii")
    if len(meta) > MAX_META or len(payload) != count * 21:
        raise ValueError("Index cache overflow")
    return (MAGIC + struct.pack("<I", len(meta)) + meta + payload
            + hashlib.sha256(meta + payload).digest())


def _decode(raw, source_stamp, max_refs):
    if not MAGIC == raw[:8] or len(raw) < 8 + 4 + 32:
        raise ValueError("Unknown cache format")
    meta_size = struct.unpack_from("<I", raw, 8)[0]
    if not 0 < meta_size <= MAX_META:
        raise ValueError("Cache metadata exceeds bound")
    start = 12 + meta_size
    meta, payload, digest = raw[12:start], raw[start:-32], raw[-32:]
    if not hmac.compare_digest(hashlib.sha256(meta + payload).digest(), digest):
        raise ValueError("Cache checksum failed")
    info = json.loads(meta)
    if (type(info) is not dict or info.get("format") != FORMAT
            or info.get("algorithm") != ALGORITHM
            or info.get("order") != sys.byteorder
            or info.get("source") != source_stamp):
        raise ValueError("Cache version or source changed")
    count = info.get("count")
    if type(count) is not int or not 1 <= count <= max_refs:
        raise ValueError("Cache count exceeds bound")
    if len(payload) != count * 21:
        raise ValueError("Truncated cache index")
    counters = ("flashback_count", "discarded_references", "untimed_events",
                "game_clock_restarts", "discarded_previous_epoch")
    if any(type(info.get(k)) is not int or not 0 <= info[k] <= MAX_CLEAN_REFERENCES * 8
           for k in counters):
        raise ValueError("Invalid cache chronology summary")
    pos = 0
    decoded = []
    for kind, width in (("I", 4), ("d", 8), ("d", 8), ("B", 1)):
        arr = array(kind)
        if arr.itemsize != width:
            raise ValueError("Incompatible cache machine format")
        arr.frombytes(payload[pos:pos + count * width])
        decoded.append(arr)
        pos += count * width
    sequences, captures, game_times, ids = decoded
    previous_seq, previous_capture, previous_game = 0, -1.0, -1.0
    for seq, capture, game, packet_id in zip(
            sequences, captures, game_times, ids):
        if (seq <= previous_seq or not math.isfinite(capture)
                or not math.isfinite(game) or capture < previous_capture
                or game < previous_game or game < 0 or packet_id > 255):
            raise ValueError("Inconsistent cached chronology")
        previous_seq, previous_capture, previous_game = seq, capture, game
    return CleanFlashbackIndex090(
        references=CleanReferenceCollection090(
            sequences, captures, game_times, ids),
        flashback_count=info["flashback_count"],
        discarded_references=info["discarded_references"],
        unresolved_flashback=False,
        first_game_seconds=game_times[0],
        last_game_seconds=game_times[-1],
        untimed_events=info["untimed_events"],
        game_clock_restarts=info["game_clock_restarts"],
        discarded_previous_epoch=info["discarded_previous_epoch"],
        unresolved_restart=False,
    )


def _load(cache_file, stamp, max_refs):
    if cache_file.is_symlink() or not cache_file.is_file():
        raise ValueError("Cache absent or unsafe")
    if cache_file.stat().st_size > MAX_BYTES:
        raise ValueError("Oversized Replay cache")
    with cache_file.open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("Oversized Replay cache")
    return _decode(raw, stamp, max_refs)


def _source_edges_match(index, cursor):
    """Do not trust a cached reference without checking original RAW packets."""
    refs = index.references
    positions = [0] if len(refs) == 1 else [0, len(refs) - 1]
    expected = [refs[i] for i in positions]
    frames = cursor.read_sequences([r.sequence for r in expected])
    for frame, ref in zip(frames, expected):
        if (frame.sequence != ref.sequence
                or frame.capture_seconds != ref.capture_seconds
                or frame.packet[6] != ref.packet_id
                or struct.unpack_from("<f", frame.packet, 15)[0] != ref.game_seconds):
            raise ValueError("Cached reference no longer matches RAW")


def _store(cache_file, index, stamp):
    root = cache_file.parent
    if not _safe_folder(root):
        return
    temporary = None
    try:
        root.mkdir(exist_ok=True)
        if not _safe_folder(root):
            return
        content = _encode(index, stamp)
        with tempfile.NamedTemporaryFile(
                mode="wb", prefix=".g3-", suffix=".tmp",
                dir=root, delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, cache_file)
        temporary = None
    except (OSError, ValueError):
        # The source Replay is always more important than a cache write.
        pass
    finally:
        if temporary is not None:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass


def load_clean_index_cached_090(path, *, profile_id, authorize, cursor,
                                max_refs=MAX_CLEAN_REFERENCES, cache_root=None):
    """Return (verified_clean_index, MISS|HIT|INVALID) from a worker.

    Caller opens the authorized, read-only cursor first. Authorization is
    rechecked here even on a hit; subsequent bounded reads recheck it again.
    """
    path = Path(path)
    if (type(profile_id) is not str or not profile_id or not callable(authorize)
            or not isinstance(max_refs, int) or not 1 <= max_refs <= MAX_CLEAN_REFERENCES):
        raise ValueError("Invalid Replay cache authorization parameters")
    if authorize(profile_id, path) is not True:
        raise ReplayTimelineError090("Replay access denied or writer active")
    before = _identity(path, profile_id)
    key, stamp, sidecars = before
    root = Path(cache_root) if cache_root is not None else _folder(path)
    cache_file = root / (key + ".areidx")
    status = "MISS"
    loaded = None
    if sidecars or not _safe_folder(root):
        status = "INVALID"
    elif cache_file.exists() or cache_file.is_symlink():
        try:
            loaded = _load(cache_file, stamp, max_refs)
            _source_edges_match(loaded, cursor)
        except (OSError, ValueError, TypeError, IndexError, KeyError,
                ReplayTimelineError090):
            status = "INVALID"
            loaded = None
        else:
            status = "HIT"
    result = loaded
    if result is None:
        result = build_clean_index_090(
            path, profile_id=profile_id, authorize=authorize, max_refs=max_refs)
    if _identity(path, profile_id) != before:
        raise ReplayTimelineError090("Replay source changed during index load")
    if authorize(profile_id, path) is not True:
        raise ReplayTimelineError090("Replay ownership revoked during index load")
    if (loaded is None and not sidecars and result.references
            and not result.unresolved_flashback and not result.unresolved_restart):
        _store(cache_file, result, stamp)
    return result, status
