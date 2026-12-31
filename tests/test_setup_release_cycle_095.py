"""E release contract: uninterrupted synthetic RAW -> advice -> edit -> effect.

No model, game, device, real menu values, archive button, or network required.
The chosen assessment is a validated synthetic model response. The physical
Qwen/voice/garage gates are separate and cannot be certified by this test.
"""
import struct
import unittest
from dataclasses import replace
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"app"))

from engineer_conversation import EngineerConversation
from live_protocol_090 import LiveAccumulator090
from live_setup_advisor import (LiveSetupCore, practice_owner, decision_for,
                                _deep_advice, safe_radio_window)
from local_engineer_ai import engineering_reviews, Selection
from production_live_090 import directed_practice
from setup_recommendation_gate import menu_anchor, qualify_menu
from setup_lab_model import SetupLabModel
from test_setup_engineering_block_b_095 import collect
from verified_facts import from_live_snapshot


class ReleaseCycle095(unittest.TestCase):
    def test_one_owned_raw_session_from_box_call_to_measured_followup(self):
        accumulator=LiveAccumulator090()
        core=LiveSetupCore()
        history=SetupLabModel()
        radio=EngineerConversation()
        source=object()
        last={}

        def facts_at(t):
            snap=accumulator.snapshot(t)
            return from_live_snapshot(snap,session_key=f"{snap.session_uid}:"
                f"{snap.player_car_index}:{snap.generation}",profile_key="p",
                observed_at=t,now=t)

        def feed(raw,t):
            raw=bytearray(raw)
            raw[2:5]=bytes((25,1,27))
            raw=bytes(raw)
            last[raw[6]]=raw
            accepted=accumulator.ingest(raw,t)
            snap=accumulator.snapshot(t)
            history.update(snap,profile_id="p",source=source,now=t)
            if accepted:
                core.ingest(raw,t,practice_owner(snap,"p"))
            # Establish real radio owner before the first driver action.
            if t==.5 and raw[6]==2:
                radio.update(facts_at(t),now=t)
            return accepted

        # Actual packed synthetic Session, Setup, controls, MotionEx and
        # LapData go through the production accumulator AND analysis core.
        collect(direct="front_suspension",packet_sink=feed)
        state=core.state()
        decision=decision_for(state)
        self.assertIsNotNone(decision)
        assessment=next(r for r in engineering_reviews(
            decision.context["analysis_hypotheses"]).values()
            if r.status=="directional_trial" and r.parameter=="front_suspension")
        selection=Selection(assisted=True,analysis=assessment)

        def directed(t,scope):
            actual=core.state()
            d=decision_for(actual)
            self.assertEqual(d.token,decision.token)
            reviewed=_deep_advice(actual,selection,d)
            return directed_practice(reviewed,accumulator.snapshot(t),scope,"p",t)

        def emit(advice,t,validator):
            facts=facts_at(t)
            radio.update(facts,now=t)
            self.assertTrue(safe_radio_window(replace(core.state(),advice=advice),facts,t))
            entry=radio.setup_check(advice,now=t,validator=validator)
            self.assertIsNotNone(entry)
            self.assertEqual(entry.text,advice.text)
            self.assertEqual(entry.code,"SETUP_CHECK")
            return entry

        now=core.last_at
        box=directed(now,None).ai_advice
        self.assertIn(":box:front_suspension:decrease",box.code)
        self.assertIn("вернись в боксы",box.text)
        self.assertEqual(len(history.versions),1)
        emit(box,now,lambda:directed(now,None).ai_advice==box)

        # Fresh stopped garage. Repeated candidate setup values cannot be
        # counted as applied until the native accumulator confirms driving.
        template=last.copy()
        def reframe(raw,t):
            b=bytearray(raw)
            struct.pack_into("<fII",b,15,t,round(t*2)+1,round(t*2)+1)
            return b

        def garage(t,value):
            for kind in (1,4,7,10,6,0,2,5):
                b=reframe(template[kind],t)
                if kind==6:
                    struct.pack_into("<Hfff",b,29,0,0.,0.,0.)
                if kind==2:
                    b[63]=1  # pit
                    b[73]=0  # garage driver status
                    struct.pack_into("<f",b,49,950.)
                if kind==5:
                    b[49]=value  # front suspension
                feed(bytes(b),t)

        # Advance the capture clock continuously; do not bypass radio cooldown.
        for i in range(21):
            garage(31+i*.5,37)
        now=41.
        automatic=directed(now,None).ai_advice
        self.assertIn(":garage:front_suspension:36",automatic.code)
        self.assertIn("reference_trial_grid",automatic.evidence)
        self.assertIn("Если настройка доступна",automatic.text)
        snap=accumulator.snapshot(now)
        kw=dict(profile_id="p",received_at=now,now=now)
        anchor=menu_anchor(snap,**kw)
        self.assertIsNotNone(anchor)
        # Explicit deliberately synthetic grid, NOT an actual game specification.
        scope=qualify_menu(snap,anchor=anchor,revision="synthetic",
                           rows={"front_suspension":("0","100","1")},
                           confirmed=True,**kw)
        self.assertIsNotNone(scope)
        numeric=directed(now,scope).ai_advice
        self.assertIn(":garage:front_suspension:36",numeric.code)
        self.assertIn("было 37",numeric.text)
        self.assertIn("36",numeric.text)
        emit(automatic,now,lambda:directed(now,None).ai_advice==automatic)
        # A stale snapshot must not generate another numerical instruction.
        self.assertIsNone(directed_practice(
            _deep_advice(core.state(),selection,decision_for(core.state())),
            snap,scope,"p",now+200).ai_advice)

        for t in (41.5,42.,42.5):
            garage(t,36)
            self.assertTrue(accumulator.snapshot(t).setup_pending)
            self.assertEqual(core.state().setup_id,state.setup_id)
            self.assertEqual(len(history.versions),1)

        # Continue the same session, first an outlap and then measured laps.
        # Keep speed/steer/brake/gas unchanged at the selected region; only
        # the configured setting and associated synthetic suspension signal
        # change. This proves the software chain, not real vehicle physics.
        def variant(raw,elapsed):
            t=43.+elapsed
            b=reframe(raw,t)
            if b[6]==5:
                b[49]=36
            if b[6]==2:
                b[62]+=5
                if elapsed==0:
                    b[73]=3
            if b[6]==13:
                n=round(elapsed*2)
                dist=950 if n==0 else ((n-1)%20)*50
                if dist==200:
                    struct.pack_into("<4f",b,29,*([10.]*4))
                    struct.pack_into("<4f",b,61,*([1.]*4))
                    struct.pack_into("<4f",b,201,*([100.]*4))
            feed(bytes(b),t)

        collect(direct="front_suspension",packet_sink=variant,laps=4)
        after=core.state()
        self.assertEqual(after.owner,state.owner)
        self.assertNotEqual(after.setup_id,state.setup_id)
        self.assertEqual([v.number for v in history.versions],[1,2])
        self.assertEqual(after.effect.status,"observed")
        self.assertEqual(after.effect.baseline_laps,(2,3,4))
        self.assertEqual(after.effect.variant_laps,(8,9,10))
        self.assertEqual(after.effect.changes,(("front_suspension",37,36),))
        self.assertEqual(after.effect.parameter_effect.status,"better")
        self.assertEqual(after.effect.pace_status,"inconclusive")
        self.assertEqual(after.advice.kind,"result")
        self.assertIn("улучшение",after.advice.text)
        self.assertIn("причинность ещё не доказана",after.advice.text)
        self.assertTrue(core.calibrations)
        result=emit(after.advice,core.last_at,
                    lambda:core.state().advice==after.advice)
        self.assertIn("live_setup_effect",result.evidence)
        self.assertEqual(len([r for r in radio.entries if r.code=="SETUP_CHECK"]),3)


if __name__=="__main__":
    unittest.main()
