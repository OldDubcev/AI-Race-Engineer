"""Synthetic Weekend Engineering tests; actual game permission remains unverified."""
from contextlib import closing
from pathlib import Path
import sqlite3
import struct
import sys
import tempfile
import unittest
import zlib

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"app"))
from weekend_engineering import decode_weekend, from_live_weekend, weekend_key
from setup_history import read_setup_history, select_weekend_versions
from live_protocol_090 import LiveAccumulator090
from replay_flashback_090 import build_clean_index_090
from replay_stream_090 import ReplayPacketCursor090, ReplayTimelineError090
from test_setup_telemetry import sample

UID = b"12345678"
PLAYER = 23


def session(stage=1, uid=UID, rules=1, weekend=12, schedule=(1,2,3,5,15),
            clock=1, season=11, link=13):
    b=bytearray(926)
    struct.pack_into("<H",b,0,2026)
    b[2:7]=bytes((26,1,27,1,1))
    b[7:15]=uid
    struct.pack_into("<f",b,15,clock)
    b[27]=PLAYER
    b[45]=255  # spectator car index is NOT the spectating flag
    b[35:38]=bytes((stage,3,13))
    struct.pack_into("<3I",b,670,season,weekend,link)
    b[694:696]=bytes((7,12))
    b[723]=rules
    b[732]=len(schedule)
    b[733:733+len(schedule)]=bytes(schedule)
    return bytes(b)


def team(uid=UID, clock=1):
    b=bytearray(1470)
    b[:2]=b"\xea\x07"
    b[5:7]=bytes((1,4))
    b[7:15]=uid
    b[27]=PLAYER
    b[29]=24
    struct.pack_into("<f",b,15,clock)
    struct.pack_into("<H",b,30+60*PLAYER+5,480)
    return bytes(b)


def setup(clock, diff=60, uid=UID):
    b=bytearray(sample())
    b[7:15]=uid
    b[29+50*PLAYER+2]=diff
    struct.pack_into("<f",b,15,clock)
    return bytes(b)


def setup_observation(clock, diff=60, *, driver=0, pit=1, speed=0, player=PLAYER, uid=UID):
    """Actual packet shapes for setup confirmation, owned driving context."""
    base=bytearray(setup(clock,diff,uid))
    if player!=PLAYER:
        base=bytearray(sample(player=player,uid=uid))
        base[29+50*player+2]=diff
        struct.pack_into("<f",base,15,clock)
    lap=bytearray(1399)
    telemetry=bytearray(1448)
    for kind,b in ((2,lap),(6,telemetry)):
        b[:29]=base[:29]
        b[6]=kind
    o=29+57*player
    lap[o+34]=pit
    lap[o+44]=driver
    struct.pack_into("<H",telemetry,29+59*player,speed)
    return bytes(lap),bytes(telemetry),bytes(base)


def confirmed_change(clock,diff):
    return tuple(p for t,driver,pit,speed in
                 ((clock-1.5,0,1,0),(clock-1.,0,1,0),
                  (clock-.5,1,0,150),(clock,1,0,150))
                 for p in setup_observation(t,diff,driver=driver,pit=pit,speed=speed))


def flbk(clock,target):
    b=bytearray(45)
    b[:2]=b"\xea\x07"
    b[5:7]=bytes((1,3))
    b[7:15]=UID
    b[27]=PLAYER
    b[29:33]=b"FLBK"
    struct.pack_into("<f",b,15,clock)
    struct.pack_into("<If",b,33,10,target)
    return bytes(b)


class WeekendTests(unittest.TestCase):
    def test_layout_and_weekend_isolation(self):
        s=decode_weekend(session())
        self.assertEqual((s["season_link"],s["weekend_link"],s["session_link"]),(11,12,13))
        self.assertEqual(s["game_build"],(26,1,27))
        self.assertEqual(s["parc_ferme_rules"],1)
        self.assertEqual(s["spectating"],0)
        spectator=bytearray(session())
        spectator[44]=1
        self.assertEqual(decode_weekend(bytes(spectator))["spectating"],1)
        self.assertIsNone(weekend_key("pilot",decode_weekend(bytes(spectator)),480))
        self.assertEqual(s["schedule"],(1,2,3,5,15))
        key=weekend_key("pilot",s,480)
        self.assertIsNotNone(key)
        q=decode_weekend(session(stage=5,uid=b"ABCDEFGH",link=22))
        self.assertEqual(key,weekend_key("pilot",q,480))
        self.assertNotEqual(key,weekend_key("other",q,480))
        self.assertNotEqual(key,weekend_key("pilot",q,481))
        self.assertIsNone(weekend_key("pilot",decode_weekend(session(season=0)),480))
        self.assertNotEqual(key,weekend_key("pilot",decode_weekend(session(weekend=14)),480))
        self.assertIsNone(decode_weekend(session()[:-1]))

    def test_permissions_no_false_allow_and_sprint(self):
        a=LiveAccumulator090()
        a.ingest(session(),10)
        a.ingest(team(),10)
        a.ingest(setup(1),10)
        w=from_live_weekend(a.snapshot(10.1),profile_id="pilot")
        self.assertEqual(w.format,"standard")
        self.assertEqual(w.next_session,2)
        self.assertEqual(w.parc_status,"practice_window_unverified")
        self.assertFalse(w.allows("on_throttle_diff"))
        self.assertEqual(w.setup["on_throttle_diff"],60)
        uid=b"ABCDEFGH"
        a.ingest(session(10,uid=uid,schedule=(1,10,16,5,15)),11)
        w=from_live_weekend(a.snapshot(11.1),profile_id="pilot")
        self.assertEqual(w.format,"sprint")
        self.assertEqual(w.parc_status,"restriction_risk")
        self.assertIsNone(w.setup)
        self.assertIsNone(w.key)
        a.ingest(session(5,uid=uid,rules=0),12)
        self.assertEqual(from_live_weekend(a.snapshot(12.1),profile_id="pilot").parc_status,"rules_off")
        a.ingest(session(5,uid=uid,rules=7),13)
        self.assertEqual(from_live_weekend(a.snapshot(13.1),profile_id="pilot").parc_status,"unknown")
        self.assertIsNone(from_live_weekend(a.snapshot(15.1),profile_id="pilot"))

    def test_reused_session_uid_cannot_carry_previous_setup(self):
        a=LiveAccumulator090()
        a.ingest(session(),10)
        a.ingest(team(),10)
        a.ingest(setup(1),10)
        first=from_live_weekend(a.snapshot(10.1),profile_id="pilot")
        self.assertIsNotNone(first.setup)
        self.assertIsNotNone(first.key)
        # Team packet is lower-frequency; keep a bounded identity hint.
        a.ingest(session(clock=14),14)
        self.assertIsNotNone(from_live_weekend(
            a.snapshot(14.1),profile_id="pilot").key)
        a.ingest(setup(14),14)
        a.ingest(session(stage=5,link=22,clock=14),14.2)
        second=from_live_weekend(a.snapshot(14.3),profile_id="pilot")
        self.assertIsNone(second.setup)
        self.assertIsNone(second.key)
        self.assertGreater(second.generation,first.generation)
        self.assertFalse(second.allows("front_wing"))

    def test_owned_history_excludes_flashback_and_keeps_versions(self):
        packets=[session(clock=1),team(clock=1),setup(1,60),
                 setup(2,60),setup(3,55),flbk(3,2.5),
                 session(clock=2.5),team(clock=2.5),setup(2.5,65),
                 setup(4,65),*confirmed_change(6,70)]
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/"practice.sqlite"
            with closing(sqlite3.connect(path)) as db:
                db.execute("CREATE TABLE snapshots(t REAL,state TEXT)")
                db.execute("CREATE TABLE packets(t REAL,b BLOB)")
                db.executemany("INSERT INTO packets VALUES (?,?)",
                    [(i*.2,zlib.compress(p)) for i,p in enumerate(packets)])
                db.commit()
            before=path.read_bytes()
            allowed=[True]
            guard=lambda pid,p: allowed[0] and pid=="pilot" and p==path
            idx=build_clean_index_090(path,profile_id="pilot",authorize=guard)
            kwargs=dict(recording_id="practice",session_uid=UID.hex(),player_index=PLAYER)
            with ReplayPacketCursor090(path,profile_id="pilot",authorize=guard) as c:
                result=read_setup_history(c,idx,**kwargs)
                self.assertEqual([v.setup.as_dict()["on_throttle_diff"] for v in result.versions],[60,65,70])
                self.assertTrue(result.versions[1].break_before)
                key=result.versions[0].weekend_key
                self.assertIsNotNone(key)
                self.assertEqual(len(select_weekend_versions([result],key)),3)
                self.assertEqual(select_weekend_versions([result],None),())
                self.assertIsNone(result.versions[0].car_revision)
                with self.assertRaises(ReplayTimelineError090):
                    read_setup_history(c,idx,**dict(kwargs,player_index=0))
                allowed[0]=False
                with self.assertRaises(ReplayTimelineError090):
                    read_setup_history(c,idx,**kwargs)
            self.assertEqual(path.read_bytes(),before)

    def test_archive_filters_garage_and_outlap_transient_without_losing_verified_edit(self):
        packets=[session(clock=0),team(clock=0),setup(0,60)]
        for t,diff,driver,pit,speed in (
                (7.5,90,0,1,0),(8.,90,0,1,0),
                (23.,90,3,1,80),(36.5,90,3,0,150),
                (37.,60,3,0,152),(114.,60,1,0,250),
                (115.,60,1,0,250),(596.,60,0,1,0)):
            packets.extend(setup_observation(t,diff,driver=driver,pit=pit,speed=speed))
        packets.extend(confirmed_change(610,55))
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/"practice.sqlite"
            with closing(sqlite3.connect(path)) as db:
                db.execute("CREATE TABLE snapshots(t REAL,state TEXT)")
                db.execute("CREATE TABLE packets(t REAL,b BLOB)")
                db.executemany("INSERT INTO packets VALUES (?,?)",
                    [(i*.2,zlib.compress(p)) for i,p in enumerate(packets)])
                db.commit()
            guard=lambda pid,p: pid=="pilot" and p==path
            idx=build_clean_index_090(path,profile_id="pilot",authorize=guard)
            with ReplayPacketCursor090(path,profile_id="pilot",authorize=guard) as c:
                result=read_setup_history(c,idx,recording_id="practice",
                    session_uid=UID.hex(),player_index=PLAYER)
            self.assertEqual([v.setup.as_dict()["on_throttle_diff"] for v in result.versions],[60,55])


if __name__ == "__main__":
    unittest.main()
