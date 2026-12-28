"""LIVE setup history follows FLBK target without reusing stale telemetry."""
import struct
import unittest
from test_weekend_engineering import session, setup, flbk, UID, setup_observation
from live_protocol_090 import LiveAccumulator090, EXPECTED
from setup_lab_model import SetupLabModel


def overall(packet, frame):
    b=bytearray(packet)
    struct.pack_into("<I",b,23,frame)
    return bytes(b)


class SetupLiveRewindTests(unittest.TestCase):
    def setUp(self):
        self.a=LiveAccumulator090()
        self.m=SetupLabModel()
        self.now=100.

    def ingest(self,packet,*,poll=True):
        self.now+=.01
        self.a.ingest(packet,self.now)
        if poll:
            self.poll()

    def poll(self,profile="p"):
        self.m.update(self.a.snapshot(self.now),profile_id=profile,
                      source="udp",now=self.now)

    def change(self,clock,diff,frame=0):
        if self.a._setup_gate.active is None:
            self.ingest(overall(session(clock=clock),frame))
            self.ingest(overall(setup(clock,diff),frame))
            return
        for offset,driver,pit,speed in ((-1.5,0,1,0),(-1.,0,1,0),
                                        (-.5,1,0,150),(0.,1,0,150)):
            self.now+=.6
            self.ingest(overall(session(clock=clock+offset),frame))
            for packet in setup_observation(clock+offset,diff,driver=driver,pit=pit,speed=speed):
                self.ingest(overall(packet,frame))

    def history(self):
        return [(v.number,v.game_seconds,v.as_dict()["on_throttle_diff"])
                for v in self.m.versions]

    def test_rollback_only_abandoned_branch_and_reuse_numbers(self):
        self.change(10,60,10)
        self.change(30,55,30)
        self.change(50,65,50)
        self.change(60,60,60)
        generation=self.a.generation
        self.ingest(overall(flbk(65,40),65))
        self.assertGreater(self.a.generation,generation)
        self.assertEqual(self.history(),[(1,10,60),(2,30,55)])
        self.assertEqual(self.m.current()[0],"historical")
        self.ingest(overall(setup(64,65),64))   # old branch, queued datagram
        self.assertEqual(self.m.current()[0],"historical")
        self.ingest(overall(session(clock=40),66))
        self.ingest(overall(setup(40,55),66))
        self.assertEqual(self.m.current()[0],"live")
        self.assertEqual(self.history(),[(1,10,60),(2,30,55)])
        self.change(45,70,70)
        self.assertEqual(self.history()[-1],(3,45,70))
        self.change(55,60,80)
        self.assertEqual(self.history()[-1],(1,55,60))

    def test_multiple_rewinds_between_ui_polls_and_exact_target(self):
        self.change(10,60)
        self.change(20,55)
        self.change(30,65)
        self.ingest(flbk(40,30),poll=False)
        self.ingest(session(clock=30),poll=False)
        self.ingest(flbk(35,20),poll=False)
        self.poll()
        self.assertEqual(self.history(),[(1,10,60)])
        self.change(20,55)
        self.assertEqual(self.history()[-1],(2,20,55))

    def test_safety_car_no_history_loss_but_real_stage_change_resets(self):
        self.change(10,60)
        b=bytearray(flbk(12,0))
        b[29:33]=b"SCAR"
        self.ingest(bytes(b))
        self.assertEqual(self.history(),[(1,10,60)])
        self.assertEqual(self.m.current()[0],"historical")
        self.change(13,60)
        self.assertEqual(self.history(),[(1,10,60)])
        self.ingest(session(stage=5,clock=14,link=25))
        self.assertEqual(self.history(),[])
        self.ingest(setup(14,70))
        self.assertEqual(self.history(),[(1,14,70)])
        self.a.invalidate()
        self.poll()
        self.assertEqual(self.history(),[])

    def test_bad_target_and_profile_change_fail_closed(self):
        self.change(10,60)
        self.ingest(flbk(20,float("nan")))
        self.assertEqual(self.history(),[])
        self.change(21,55)
        self.poll("other")
        self.assertEqual(self.history(),[(1,21,55)])

    def test_new_uid_during_rewind_is_not_blocked(self):
        self.change(10,60)
        self.ingest(flbk(20,5))
        uid=b"ABCDEFGH"
        self.ingest(session(clock=90,uid=uid))
        self.ingest(setup(90,55,uid))
        self.assertEqual(self.history(),[(1,90,55)])


if __name__=="__main__":
    unittest.main()
