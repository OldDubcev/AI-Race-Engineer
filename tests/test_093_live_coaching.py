"""ARE 0.9.3 G4-B contextual coaching: real packet family + fail closed.

All data is deterministic and synthetic; no real user Data, PS5 or cloud.
"""
from pathlib import Path
import struct
import sys
import unittest
from types import SimpleNamespace

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"app"))
from verified_facts import from_live_snapshot
from live_race_context import LiveRaceContext
from live_coaching_rules import assess_live_context
from live_engineer_feed import LiveEngineerFeed
from live_protocol_090 import LiveAccumulator090, EXPECTED


def verified(lap, *, t, fuel=30.0, ers=.8, wear=25., age=None,
             compound=16, session="race:0:1", profile="driver",
             tyre_age_stale=False, safety_unknown=True):
    data=dict(lap=lap,fuel=fuel,ers=ers,wear=[wear]*4,age=lap-1 if age is None else age,
              compound=compound,lastlap=91000)
    ages={k:.1 for k in data}
    if tyre_age_stale:
        ages["wear"]=3.0
    return from_live_snapshot(
        SimpleNamespace(status="LIVE",data=data,data_ages=ages,
                        ers_unit="fraction"),
        session_key=session,profile_key=profile,
        observed_at=t-.1,now=t)


def sequence(*, ers=(.75,.58,.42,.29),
             fuel=(15,13,11,8), wear=(25,29,34,40)):
    ctx=LiveRaceContext(max_gap_s=15)
    feed=LiveEngineerFeed()
    results=[]
    for n in range(4):
        t=10+n*10
        facts=verified(n+2,t=t,ers=ers[n],fuel=fuel[n],wear=wear[n])
        state=ctx.update(facts,now=t)
        results.extend(feed.update(facts,now=t,context_state=state))
    return ctx, feed, results


class LiveCoachingTests(unittest.TestCase):
    def test_three_distinct_contextual_observations_with_evidence(self):
        ctx,feed,reported=sequence()
        self.assertEqual({a.code for a in reported},
                         {"ERS_DECLINING","FUEL_TREND","TYRE_WEAR_RISING"})
        self.assertEqual([a.code for a in reported],
                         ["FUEL_TREND","ERS_DECLINING","TYRE_WEAR_RISING"])
        self.assertEqual(len(feed.messages),3)
        self.assertEqual(len(ctx.snapshot().boundaries),4)
        self.assertTrue(all(a.session_key=="race:0:1" for a in reported))
        self.assertTrue(all(a.evidence for a in reported))
        self.assertTrue(all("не подтверждены" in a.text for a in reported))
        self.assertTrue(all("до финиша" not in a.title.lower()
                            for a in reported))

    def test_repeated_same_lap_is_silent_and_does_not_spam(self):
        ctx,feed,_=sequence()
        for i in range(20):
            t=41+i*.25
            facts=verified(5,t=t,ers=.29,fuel=8,wear=40)
            state=ctx.update(facts,now=t)
            self.assertEqual(feed.update(facts,now=t,context_state=state),())
        self.assertEqual(len(feed.messages),3)

    def test_missing_qualifier_suppresses_every_advice(self):
        ctx=LiveRaceContext(max_gap_s=15)
        for lap in range(2,6):
            t=lap*10
            facts=verified(lap,t=t,wear=28+lap*4)
            # Missing age in verified tuple => cannot prove same tyre set.
            facts=tuple(f for f in facts if f.channel!="age")
            s=ctx.update(facts,now=t)
        self.assertEqual(assess_live_context(s),())

    def test_same_compound_tyre_reset_prevents_cross_stint_advice(self):
        ctx=LiveRaceContext(max_gap_s=15)
        for lap,age,wear in ((2,1,25),(3,2,30),(4,0,3),(5,1,7)):
            s=ctx.update(verified(lap,t=lap*10,age=age,wear=wear),
                         now=lap*10)
        self.assertEqual(len(s.boundaries),2)
        self.assertEqual(assess_live_context(s),())

    def test_missing_lap_and_session_change_do_not_leak_advice(self):
        ctx=LiveRaceContext(max_gap_s=15)
        for lap in (2,3,5,6):
            s=ctx.update(verified(lap,t=lap*10),now=lap*10)
        self.assertEqual(assess_live_context(s),())
        s=ctx.update(verified(7,t=71,session="new:0:3"),now=71)
        self.assertEqual(len(s.boundaries),1)
        self.assertEqual(assess_live_context(s),())

    def test_fuel_refill_and_ers_recovery_are_not_alerts(self):
        _,_,a=sequence(ers=(.2,.35,.47,.65),fuel=(16,18,20,22),
                       wear=(25,25,25,25))
        self.assertEqual(a,[])

    def test_stale_wear_cannot_trigger_tyre_coaching(self):
        ctx=LiveRaceContext(max_gap_s=15)
        for lap in range(2,6):
            facts=verified(lap,t=lap*10,tyre_age_stale=True,
                           wear=20+lap*5)
            state=ctx.update(facts,now=lap*10)
        self.assertNotIn("TYRE_WEAR_RISING",
                         [a.code for a in assess_live_context(state)])

    def test_observed_trends_are_not_safety_or_pit_predictions(self):
        ctx,_,_=sequence()
        advice=assess_live_context(ctx.snapshot())
        self.assertEqual({a.confidence for a in advice},{"предварительная"})
        self.assertTrue(all("Не подтверждены зелёные круги" in a.caveat
                            for a in advice))
        for a in advice:
            self.assertFalse(hasattr(a, "fuel_forecast"))
            self.assertFalse(hasattr(a, "pit_window"))
            self.assertEqual(a.observed_laps,(2,3,4,5))


def header_packet(kind,lap=4):
    p=bytearray(EXPECTED[kind] if kind in EXPECTED else 45)
    p[:2]=b"\xea\x07"
    p[5]=1
    p[6]=kind
    struct.pack_into("<Q",p,7,987654)
    p[27]=0
    if kind==2:
        p[29+32]=1
        p[29+33]=lap
        struct.pack_into("<I",p,29,89000)
    return bytes(p)


class NativeBoundaryTests(unittest.TestCase):
    def test_native_flashback_resets_even_when_lap_number_is_identical(self):
        a=LiveAccumulator090()
        self.assertTrue(a.ingest(header_packet(2,lap=5),now=10))
        before=a.snapshot(now=10.1)
        event=bytearray(header_packet(3))
        event[29:33]=b"FLBK"
        self.assertFalse(a.ingest(bytes(event),now=10.3))
        rewound=a.snapshot(now=10.31)
        self.assertEqual(rewound.session_uid,before.session_uid)
        self.assertEqual(rewound.setup_timeline_epoch,before.setup_timeline_epoch)
        self.assertEqual(rewound.data,{})
        self.assertGreater(a.generation,before.generation)
        self.assertTrue(a.ingest(header_packet(2,lap=5),now=10.5))
        after=a.snapshot(now=10.6)
        self.assertNotEqual(before.generation,after.generation)
        self.assertEqual(after.data["lap"],5)

    def test_native_safety_car_transition_breaks_unqualified_trend(self):
        a=LiveAccumulator090()
        a.ingest(header_packet(2,lap=5),now=10)
        before=a.generation
        event=bytearray(header_packet(3))
        event[29:33]=b"SCAR"
        self.assertFalse(a.ingest(bytes(event),now=10.2))
        self.assertGreater(a.generation,before)

    def test_cross_session_event_does_not_invalidate_owned_live_state(self):
        a=LiveAccumulator090()
        a.ingest(header_packet(2,lap=5),now=10)
        before=a.generation
        packet=bytearray(header_packet(3))
        struct.pack_into("<Q",packet,7,999999)
        packet[29:33]=b"FLBK"
        self.assertFalse(a.ingest(bytes(packet),now=10.2))
        self.assertEqual(a.generation,before)


if __name__=="__main__":
    unittest.main()
