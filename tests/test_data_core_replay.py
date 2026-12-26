"""End-to-end synthetic Data Core checks using the original archive contract."""
from contextlib import closing
from pathlib import Path
import sqlite3
import struct
import sys
import tempfile
import unittest
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from data_core_replay import read_clean_measurements
from live_protocol_090 import LiveAccumulator090
from replay_flashback_090 import build_clean_index_090
from replay_stream_090 import ReplayPacketCursor090, ReplayTimelineError090
from verified_facts import from_live_snapshot
from test_setup_telemetry import sample

UID = b"12345678"
PLAYER = 23


def motion(clock, angle):
    p = bytearray(273)
    p[:2] = b"\xea\x07"
    p[5:7] = bytes((1, 13))
    p[7:15] = UID
    struct.pack_into("<fI", p, 15, clock, 42)
    p[27] = PLAYER
    struct.pack_into("<f", p, 29+168, angle)
    return bytes(p)


def setup(clock):
    p = bytearray(sample())
    struct.pack_into("<f", p, 15, clock)
    return bytes(p)


def flashback(clock, target):
    p = bytearray(45)
    p[:2] = b"\xea\x07"
    p[5:7] = bytes((1, 3))
    p[7:15] = UID
    p[27] = PLAYER
    struct.pack_into("<f", p, 15, clock)
    p[29:33] = b"FLBK"
    struct.pack_into("<If", p, 33, 40, target)
    return bytes(p)


class DataCoreReplayTests(unittest.TestCase):
    def test_owned_sqlite_rewind_and_live_parity(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "practice.sqlite"
            packets = (setup(1), motion(2, .9), flashback(2, 1.5),
                       motion(1.5, .25), motion(3, -.5))
            with closing(sqlite3.connect(path)) as db:
                db.execute("CREATE TABLE snapshots(t REAL,state TEXT)")
                db.execute("CREATE TABLE packets(t REAL,b BLOB)")
                db.executemany("INSERT INTO packets VALUES (?,?)",
                    [(i*.1, zlib.compress(p)) for i,p in enumerate(packets)])
                db.commit()
            before = path.read_bytes()
            enabled = [True]
            guard = lambda pid, p: enabled[0] and pid=="pilot" and p==path
            index = build_clean_index_090(path, profile_id="pilot", authorize=guard)
            kwargs = dict(recording_id="practice", session_uid=UID.hex(),
                          player_index=PLAYER)
            with ReplayPacketCursor090(path, profile_id="pilot", authorize=guard) as cursor:
                rows = read_clean_measurements(cursor, index, start=0, count=2, **kwargs)
                tail = read_clean_measurements(cursor, index, start=2, count=2, **kwargs)
                self.assertEqual([r.sequence for r in rows+tail], [1,4,5])
                self.assertTrue(rows[1].break_before)
                self.assertFalse(tail[0].break_before)
                self.assertEqual(rows[0].setup.as_dict()["on_throttle_diff"], 60)
                self.assertEqual(rows[1].game_seconds, 1.5)
                f = next(f for f in rows[1].facts if f.channel=="front_wheels_angle")
                self.assertEqual((f.value, f.unit, f.source), (.25,"rad","REPLAY"))
                self.assertEqual(f.provenance, "clean-raw:practice:4")
                projected = read_clean_measurements(cursor, index, start=0, count=3,
                    fact_channels_by_packet={13: ("front_wheels_angle",)}, **kwargs)
                full = rows + tail
                self.assertEqual([(r.sequence,r.break_before,r.setup,r.session_context,
                                   r.track_length_m) for r in projected],
                                 [(r.sequence,r.break_before,r.setup,r.session_context,
                                   r.track_length_m) for r in full])
                self.assertEqual(projected[1].facts,(f,))
                self.assertEqual(projected[0].facts,())
                with self.assertRaises(ReplayTimelineError090):
                    read_clean_measurements(cursor,index,start=0,
                        fact_channels_by_packet={},**dict(kwargs,player_index=0))

                live = LiveAccumulator090()
                live.ingest(packets[3], 10)
                facts = from_live_snapshot(live.snapshot(10.1), session_key=UID.hex(),
                         profile_key="pilot", observed_at=10, now=10.1)
                current = next(x for x in facts if x.channel==f.channel)
                self.assertEqual((current.value,current.unit),(f.value,f.unit))
                self.assertEqual(current.source, "LIVE")
                with self.assertRaises(ValueError):
                    read_clean_measurements(cursor,index,start=0,count=257,**kwargs)
                with self.assertRaises(ReplayTimelineError090):
                    read_clean_measurements(cursor,index,start=0,
                        **dict(kwargs,player_index=0))
                enabled[0] = False
                with self.assertRaises(ReplayTimelineError090):
                    read_clean_measurements(cursor,index,start=0,**kwargs)
            self.assertEqual(path.read_bytes(),before)

    def test_ab_metadata_preserved_under_projection(self):
        session=bytearray(926)
        team=bytearray(1470)
        for data,kind in ((session,1),(team,4)):
            data[:2]=b"\xea\x07"
            data[5:7]=bytes((1,kind))
            data[7:15]=UID
            data[27]=PLAYER
            struct.pack_into("<fI",data,15,1,42)
        session[30:32]=bytes((32,25))
        struct.pack_into("<H",session,33,5000)
        session[35:38]=bytes((2,7,0))
        session[685:687]=bytes((1,2))
        team[29]=24
        struct.pack_into("<H",team,30+60*PLAYER+5,7)
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"practice.sqlite"
            packets=(bytes(session),bytes(team),motion(2,.2))
            with closing(sqlite3.connect(path)) as db:
                db.execute("CREATE TABLE snapshots(t REAL,state TEXT)")
                db.execute("CREATE TABLE packets(t REAL,b BLOB)")
                db.executemany("INSERT INTO packets VALUES (?,?)",
                               [(i*.1,zlib.compress(p)) for i,p in enumerate(packets)])
                db.commit()
            guard=lambda pid,p: pid=="pilot" and p==path
            index=build_clean_index_090(path,profile_id="pilot",authorize=guard)
            with ReplayPacketCursor090(path,profile_id="pilot",authorize=guard) as cursor:
                rows=read_clean_measurements(cursor,index,recording_id="practice",
                    session_uid=UID.hex(),player_index=PLAYER,start=0,fact_channels_by_packet={})
                self.assertEqual(rows[0].environment,(32,25,1,2))
                self.assertEqual(rows[0].track_length_m,5000)
                self.assertEqual(rows[1].team_id,7)
                self.assertIsNone(rows[2].team_id)
                self.assertIsNone(rows[2].environment)
                self.assertTrue(all(not row.facts for row in rows))

    def test_live_metadata_and_bounded_state(self):
        a = LiveAccumulator090()
        self.assertTrue(a.ingest(setup(1), 0))
        s = a.snapshot(.1)
        self.assertEqual(s.data["setup_metadata"]["session_uid"],UID.hex())
        self.assertEqual(s.data["setup_metadata"]["player_index"],PLAYER)
        self.assertEqual(s.data["setup_metadata"]["session_time"],1)
        p = motion(2,.125)
        for i in range(600):
            a.ingest(p, 1+i/100)
        s = a.snapshot(7)
        self.assertNotIn("setup",s.data)
        self.assertNotIn("setup_metadata",s.data)
        self.assertEqual(s.data["front_wheels_angle"],.125)
        self.assertLessEqual(len(a.data),100)
        self.assertEqual(set(a.data),set(a.data_at))
        a.invalidate()
        self.assertEqual(a.snapshot(7.1).data, {})

    def test_legacy_missing_setup_not_fabricated(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"old.sqlite"
            with closing(sqlite3.connect(path)) as db:
                db.execute("CREATE TABLE snapshots(t REAL,state TEXT)")
                db.execute("CREATE TABLE packets(t REAL,b BLOB)")
                db.execute("INSERT INTO packets VALUES (?,?)",(0,motion(1,.25)))
                db.commit()
            guard=lambda pid,p: pid=="pilot" and p==path
            idx=build_clean_index_090(path,profile_id="pilot",authorize=guard)
            with ReplayPacketCursor090(path,profile_id="pilot",authorize=guard) as c:
                r=read_clean_measurements(c,idx,recording_id="old",
                     session_uid=UID.hex(),player_index=PLAYER,start=0)
                self.assertIsNone(r[0].setup)
                self.assertEqual(len(r),1)


if __name__ == "__main__":
    unittest.main()

