"""Private local QA: replay the actual compressed SQLite UDP stream, with a virtual clock.
Usage: python ci/replay_radio_093.py race.sqlite
No uploads, writes to source, sockets, audio or sleeps.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import sqlite3
import sys
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from engineer_conversation import EngineerConversation
from live_protocol_090 import LiveAccumulator090
from live_race_context import LiveRaceContext
from verified_facts import from_live_snapshot


def replay(path, tick_seconds=.25):
    acc, radio, context = LiveAccumulator090(), EngineerConversation(), LiveRaceContext()
    packets, events, emitted = Counter(), Counter(), []
    tick = 0.
    def poll(t):
        snap = acc.snapshot(t)
        facts = from_live_snapshot(
            snap, session_key=f"{snap.session_uid}:{snap.player_car_index}:{snap.generation}",
            profile_key="offline-qa", observed_at=t-(snap.age_seconds or 0), now=t)
        state = context.update(facts, now=t)
        for msg in radio.update(facts, now=t, context_state=state, simulation=True):
            emitted.append({"t": round(t, 2), "lap": msg.lap, "code": msg.code, "text": msg.text,
                            "measurements": dict(msg.measurements)})
    with sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True) as db:
        for t, compressed in db.execute("SELECT t,b FROM packets ORDER BY rowid"):
            while tick < t:
                poll(tick)
                tick += tick_seconds
            packet = compressed if compressed[:2] == b"\xea\x07" else zlib.decompress(compressed)
            packets[packet[6]] += 1
            if packet[6] == 3:
                events[packet[29:33].decode("ascii", "replace")] += 1
            acc.ingest(packet, t)
        poll(t)
    return {"packets": sum(packets.values()), "native_events": events,
            "flashbacks_recognized": acc.flashback_count,
            "duration_s": round(t, 2), "radio_counts": Counter(e["code"] for e in emitted),
            "messages": emitted}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recording")
    args = parser.parse_args()
    print(json.dumps(replay(args.recording), ensure_ascii=False, indent=2))
