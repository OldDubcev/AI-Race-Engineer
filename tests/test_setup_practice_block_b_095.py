"""Post-Candidate 39: actual packet -> plan -> garage -> actual trial -> result."""
from dataclasses import replace
import struct
import unittest

from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"app"))

from live_setup_advisor import LiveSetupCore
from production_live_090 import directed_practice
from setup_recommendation_gate import (directional_evidence,build_practice_probe,
    revalidate_practice_probe,menu_anchor,qualify_menu)
from setup_diagnostics import practice_hypotheses
from setup_telemetry import FIELDS
from test_setup_live_advisor_095 import OWNER,stream
from test_setup_recommendation_gate_095 import live


def packets(*,offset=0.,lap_offset=0,pressure=23.5,wear_rate=.12,garage=False,other=False,laps=3,front_camber=None,fuel_start=24.,wear_delay=0,garage_lap=5):
    for raw,t in stream(neutral=True,laps=laps):
        if garage and t>1.:
            break
        b=bytearray(raw);n=round(t*2)
        struct.pack_into("<fII",b,15,t+offset,round((t+offset)*2)+1,round((t+offset)*2)+1)
        if b[6]==1:b[2]=25
        if b[6]==5:
            struct.pack_into("<f",b,29+29+8,pressure)
            if front_camber is not None:
                struct.pack_into("<f",b,29+4,front_camber)
            if other:b[29]+=1
        if b[6]==7:
            struct.pack_into("<f",b,34,fuel_start-n*.05)
        if b[6]==10:
            w=max(0,n-wear_delay)
            struct.pack_into("<4f",b,29,2+w*.06,2+w*.06,2+w*wear_rate,2+w*.06)
        if b[6]==2:
            b[62]+=lap_offset
            if garage:
                b[62]=garage_lap
                b[29+44]=0
                struct.pack_into("<f",b,49,0.)
        if b[6]==6 and garage:
            struct.pack_into("<H",b,29,0)
        yield bytes(b),t+offset


def drive(core,**kwargs):
    for raw,t in packets(**kwargs):
        core.ingest(raw,t,OWNER)


def snapshot(core,garage=False):
    p=core.practice_cycle.plan;c=p.probe.candidate
    snap=live(c,setup=dict(zip(FIELDS,core.collector.setup_values)),
              track=c.temperatures[0],air=c.temperatures[2],
              speed=0 if garage else 180,driver_status=0 if garage else 1)
    snap.session_uid=OWNER[1];snap.generation=OWNER[3]
    snap.data["weekend"].update(core.context)
    snap.data["setup_metadata"].update(session_uid=OWNER[1],
        engine_braking_percent=core.setup_aux[0],ballast=core.setup_aux[1])
    return snap


class PracticeBlockB(unittest.TestCase):
    def started(self):
        core=LiveSetupCore(); drive(core)
        p=core.practice_cycle.plan
        self.assertIsNotNone(p)
        self.assertEqual(p.stage,"box")
        self.assertEqual(p.hypothesis.parameter,"front_left_pressure")
        self.assertEqual((p.probe.before,p.probe.after),(23.5,23.6))
        self.assertFalse(directional_evidence(p.probe.candidate))
        return core

    def test_complete_raw_cycle_and_result(self):
        core=self.started()
        state=core.state(); now=state.updated_at
        box=directed_practice(state,snapshot(core),None,OWNER[0],now).ai_advice
        self.assertIn("вернись в боксы",box.text)
        self.assertNotIn("23.6",box.text)
        self.assertEqual(box.key,directed_practice(state,snapshot(core),None,OWNER[0],now).ai_advice.key)
        # Real garage transition, unchanged setup.
        drive(core,offset=31.,garage=True)
        state=core.state(); now=state.updated_at
        gate=directed_practice(state,snapshot(core,True),None,OWNER[0],now).ai_advice
        self.assertIn("было 23.5",gate.text)
        self.assertIn("попробуй 23.6",gate.text)
        self.assertIn("не гарантированное улучшение",gate.text)
        self.assertIn("Тот же состав и близкий возраст шин",gate.text)
        self.assertIn("На первом зачётном круге около",gate.text)
        self.assertIn("учти топливо на выезд",gate.text)
        # Detect the requested step over several real garage packets.
        drive(core,offset=32.5,garage=True,pressure=23.6)
        p=core.practice_cycle.plan
        self.assertIsNotNone(p.garage_sequence)
        self.assertIsNotNone(p.variant_id)
        # Fresh tyres and comparable starting fuel, 3 full timed laps.
        drive(core,offset=34.,lap_offset=5,pressure=23.6,wear_rate=.065)
        p=core.practice_cycle.plan
        self.assertEqual(p.stage,"result",p.result)
        self.assertEqual(p.outcome,"keep_for_check",p.result)
        self.assertIn("Износ передней левой шины",p.result)
        self.assertNotIn("Проедь ещё три",p.result)
        self.assertIn("оставим",p.result)
        self.assertEqual(len(p.source_ranges),6)
        self.assertEqual(len(core.state().practice_results),1)
        state=core.state()
        report=directed_practice(state,snapshot(core),None,OWNER[0],state.updated_at).ai_advice
        self.assertEqual(report.kind,"result")
        self.assertLessEqual(len(report.text),400)
        core.practice_cycle.expire(core.last_at+160.)
        self.assertEqual(len(core.state().practice_results),1)
        self.assertIsNone(core.practice_cycle.plan)

    def test_real_accumulator_garage_promotion_to_radio_result(self):
        from live_protocol_090 import LiveAccumulator090
        from live_setup_advisor import practice_owner,safe_radio_window
        from engineer_conversation import EngineerConversation
        from verified_facts import VerifiedFact
        accum=LiveAccumulator090();core=LiveSetupCore();radio=EngineerConversation()
        promotions=[]
        def feed(**kwargs):
            for raw,t in packets(**kwargs):
                accepted=accum.ingest(raw,t)
                if accum.last_confirmed_setup_change:
                    self.assertTrue(accepted and raw[6]==5)
                    promotions.append(t)
                if accepted:
                    core.ingest(raw,t,practice_owner(accum.snapshot(t),OWNER[0]),
                                confirmed_setup_change=accum.last_confirmed_setup_change)
        def radio_input(garage=False):
            state=core.state();t=core.last_at;owner=state.owner
            advice=directed_practice(state,accum.snapshot(t),None,OWNER[0],t).ai_advice
            self.assertIsNotNone(advice)
            # Radio timing is controlled; test the actual conversation and
            # its safe-window contract, not physical speech hardware.
            v=dict(session_type_id=1,flashback_count=0,safety_car=0,speed=0 if garage else 150,
                   driver_status=0 if garage else 1,pit_status=0,steer=.03,brake=0,throttle=.5,lap=state.lap)
            facts=tuple(VerifiedFact(k,float(val),"code","LIVE",f"{owner[1]}:0:{owner[3]}",
                        owner[0],t,0.,"native-event-counter" if k=="flashback_count" else "packet")
                        for k,val in v.items())
            self.assertTrue(safe_radio_window(replace(state,advice=advice),facts,t))
            if not radio.entries:
                radio.update(facts,now=t-10.)
            radio.update(facts,now=t)
            return advice,t
        feed()
        p=core.practice_cycle.plan
        self.assertIsNotNone(p)
        # Establish owner first; the opening greeting has its own cooldown.
        box,t=radio_input()
        self.assertIn("вернись в боксы",box.text)
        entry=radio.setup_check(box,now=t,validator=lambda:True)
        self.assertIsNotNone(entry)
        # Advance real packet clock through a garage wait; the accepted
        # receiver does not promote provisional setup packets here.
        for i in range(10):
            feed(offset=31.+i*1.5,garage=True)
        numeric,t=radio_input(True)
        self.assertIn("попробуй 23.6",numeric.text)
        self.assertIsNotNone(radio.setup_check(numeric,now=t,validator=lambda:True))
        feed(offset=46.,garage=True,pressure=23.6)
        self.assertFalse(promotions)
        self.assertTrue(accum.snapshot(core.last_at).setup_pending)
        self.assertEqual(core.state().setup_id,p.baseline[0].setup_id)
        feed(offset=47.5,lap_offset=5,pressure=23.6,wear_rate=.065,laps=4)
        self.assertEqual(len(promotions),1)
        p=core.practice_cycle.plan
        self.assertEqual(p.stage,"result",p.result)
        self.assertEqual(p.outcome,"keep_for_check",p.result)
        report,t=radio_input()
        self.assertEqual(report.kind,"result")
        self.assertIsNotNone(radio.setup_check(report,now=t,validator=lambda:True))
        self.assertEqual(len([r for r in radio.entries if r.code=="SETUP_CHECK"]),3)

    def test_worse_and_inconclusive_outcomes(self):
        for rate,expected in ((.18,"revert_for_check"),(.12,"inconclusive")):
            with self.subTest(rate=rate):
                core=self.started()
                drive(core,offset=31.,garage=True,pressure=23.6)
                drive(core,offset=32.5,lap_offset=5,pressure=23.6,wear_rate=rate)
                p=core.practice_cycle.plan
                self.assertEqual(p.stage,"result")
                self.assertEqual(p.outcome,expected,p.result)
                if expected=="inconclusive":
                    self.assertIn("восстанови исходное значение",p.result)

    def test_request_restore_requires_actual_flying_promotion(self):
        from live_protocol_090 import LiveAccumulator090
        from live_setup_advisor import practice_owner
        acc=LiveAccumulator090();core=LiveSetupCore()
        promotions=[]
        def feed(**kwargs):
            for raw,t in packets(**kwargs):
                if acc.ingest(raw,t):
                    if acc.last_confirmed_setup_change:
                        promotions.append(t)
                    core.ingest(raw,t,practice_owner(acc.snapshot(t),OWNER[0]),
                                confirmed_setup_change=acc.last_confirmed_setup_change)
        feed()
        p=core.practice_cycle.plan
        for i in range(10):
            feed(offset=31.+i*1.5,garage=True)
        feed(offset=46.,garage=True,pressure=23.6)
        # A synthetic inconclusive trial: same wear progression as baseline.
        feed(offset=47.5,lap_offset=5,pressure=23.6,laps=4,wear_delay=20,fuel_start=25.)
        p=core.practice_cycle.plan
        self.assertEqual(p.stage,"result",p.result)
        self.assertEqual(p.rollback_status,"requested",p.result)
        self.assertEqual(len(promotions),1)
        start=core.last_at+1.5
        for i in range(10):
            feed(offset=start+i*1.5,garage=True,pressure=23.6,garage_lap=11)
        msg=directed_practice(core.state(),acc.snapshot(core.last_at),None,OWNER[0],core.last_at).ai_advice
        self.assertIn("23.5",msg.text)
        self.assertIn(":rollback_garage:",msg.code)
        feed(offset=start+15.,garage=True,pressure=23.5,garage_lap=11)
        self.assertEqual(len(promotions),1)
        self.assertEqual(core.practice_cycle.plan.rollback_status,"requested")
        feed(offset=start+16.5,lap_offset=10,pressure=23.5,laps=1)
        self.assertEqual(len(promotions),2)
        self.assertEqual(core.practice_cycle.plan.rollback_status,"restored")
        self.assertEqual(core.practice_cycle.results[-1].rollback_status,"restored")
        self.assertTrue(any(e.rollback_status=="restored" for e in core.memory.experiments))

    def test_rollback_timeout_and_other_configuration_are_not_restoration(self):
        from live_setup_evaluation import PracticeCycleTracker,PRACTICE_BOX_SECONDS
        core=self.started()
        drive(core,offset=31.,garage=True,pressure=23.6)
        drive(core,offset=32.5,lap_offset=5,pressure=23.6,wear_rate=.12)
        p=core.practice_cycle.plan
        self.assertEqual(p.rollback_status,"requested")
        tracker=core.practice_cycle
        # An authoritative but different full configuration never confirms restoration.
        old=p.baseline[0]
        self.assertTrue(tracker.confirmed_setup_change(p.stage_at+1,99999,"other",old.conditions.setup_values,
                                                       old.conditions.auxiliary_setup))
        self.assertEqual(tracker.plan.rollback_status,"superseded")
        tracker.plan=p
        self.assertFalse(tracker.confirmed_setup_change(p.stage_at+PRACTICE_BOX_SECONDS+1,99999,p.key[0],
                        old.conditions.setup_values,old.conditions.auxiliary_setup))
        self.assertEqual(tracker.plan.rollback_status,"not_confirmed")

    def test_raw_directional_evidence_insufficient_fuel_is_not_edit(self):
        from live_setup_evaluation import PracticeCycleTracker
        from setup_recommendation_gate import legacy_trial_ready
        from test_setup_engineering_block_b_095 import collect
        core=LiveSetupCore()
        def sink(raw,t):
            b=bytearray(raw)
            if b[6]==1: b[2]=25
            if b[6]==7: struct.pack_into("<f",b,34,5.-round(t*2)*.05)
            core.ingest(bytes(b),t,OWNER)
        collect(direct="front_suspension",packet_sink=sink)
        laps=tuple(core.collector.laps[-3:]);questions=practice_hypotheses(laps)
        self.assertTrue(any(h.status=="directional" for h in questions),questions)
        self.assertFalse(core.trial_options)
        for defer in (True,False):
            tracker=PracticeCycleTracker()
            tracker.completed_lap(laps,questions,OWNER,core.context,core.last_at,
                                  defer=defer,legacy_available=False)
            if defer:
                self.assertTrue(tracker.resolve_review(tracker.pending,None,core.last_at,fallback=True))
            self.assertEqual(tracker.plan.stage,"baseline")
            self.assertIsNone(tracker.plan.probe)

    def test_all_twenty_adjacent_menu_steps_at_both_bounds(self):
        # Isolate the menu/gate, not the physical symptom detector. The
        # latter is exercised by Block A and the engineering A/B tests.
        from decimal import Decimal
        from unittest.mock import patch
        from setup_recommendation_gate import REFERENCE_TRIAL_GRIDS,probe_values_match
        from setup_telemetry import configuration_id
        core=self.started(); plan=core.practice_cycle.plan
        for i,k in enumerate(FIELDS):
            lo,hi,step=map(Decimal,REFERENCE_TRIAL_GRIDS[k])
            for current,target in ((lo,lo+step),(hi,hi-step)):
                with self.subTest(parameter=k,current=current):
                    values=list(plan.baseline[0].conditions.setup_values);values[i]=float(current)
                    sid=configuration_id(dict(zip(FIELDS,values)))
                    laps=tuple(replace(l,setup_id=sid,conditions=replace(l.conditions,setup_values=tuple(values)))
                               for l in plan.baseline)
                    h=replace(plan.hypothesis,parameter=k)
                    with patch("setup_diagnostics.practice_hypotheses",return_value=(h,)):
                        probe=build_practice_probe(laps,h,OWNER,core.context)
                    self.assertIsNotNone(probe)
                    self.assertEqual((probe.before,probe.after),(float(current),float(target)))
                    self.assertFalse(directional_evidence(probe.candidate))
                    snap=live(probe.candidate,setup=dict(zip(FIELDS,values)),
                              track=probe.candidate.temperatures[0],air=probe.candidate.temperatures[2])
                    snap.session_uid=OWNER[1];snap.generation=OWNER[3]
                    snap.data["weekend"].update(core.context)
                    snap.data["setup_metadata"].update(session_uid=OWNER[1],
                        engine_braking_percent=core.setup_aux[0],ballast=core.setup_aux[1])
                    self.assertTrue(revalidate_practice_probe(probe,snap,profile_id=OWNER[0],
                        received_at=core.last_at,now=core.last_at,simulation=False,source_verified=lambda _:True))
                    changed=values.copy();changed[i]=float(target)
                    self.assertTrue(probe_values_match(probe,values,changed))
                    changed[(i+1)%20]+=1
                    self.assertFalse(probe_values_match(probe,values,changed))

    def test_gate_rejects_stale_owner_menu_disagreement_and_wrong_step(self):
        core=self.started()
        p=core.practice_cycle.plan; snap=snapshot(core,True); now=core.last_at
        kwargs=dict(profile_id=OWNER[0],received_at=now,now=now,simulation=False,
                    source_verified=lambda x:x is p.probe)
        self.assertTrue(revalidate_practice_probe(p.probe,snap,**kwargs))
        self.assertFalse(revalidate_practice_probe(p.probe,snap,**dict(kwargs,simulation=True)))
        self.assertFalse(revalidate_practice_probe(p.probe,snap,**dict(kwargs,now=now+2)))
        self.assertFalse(revalidate_practice_probe(p.probe,snap,**dict(kwargs,source_verified=lambda _:False)))
        anchor=menu_anchor(snap,profile_id=OWNER[0],received_at=now,now=now)
        scope=qualify_menu(snap,anchor=anchor,revision="synthetic",confirmed=True,
            rows={"front_left_pressure":("22.5","29.5","0.5")},
            profile_id=OWNER[0],received_at=now,now=now)
        self.assertIsNotNone(scope)
        self.assertFalse(revalidate_practice_probe(p.probe,snap,scope=scope,**kwargs))
        snap.data["weekend"]["session_type"]=5
        self.assertFalse(revalidate_practice_probe(p.probe,snap,**kwargs))
        fake=replace(p.hypothesis,rationale="unmeasured")
        self.assertIsNone(build_practice_probe(p.baseline,fake,OWNER,core.context))

    def test_wrong_or_unconfirmed_change_cannot_be_attributed(self):
        for other,garage_seen in ((True,True),(False,False)):
            with self.subTest(other=other,garage_seen=garage_seen):
                core=self.started()
                if garage_seen:
                    drive(core,offset=31.,garage=True,pressure=23.6,other=other)
                drive(core,offset=32.5 if garage_seen else 31.,lap_offset=5,pressure=23.6,other=other)
                p=core.practice_cycle.plan
                self.assertEqual(p.stage,"result")
                self.assertNotEqual(p.outcome,"keep_for_check")
                self.assertIn("отменён",p.result)

    def test_baseline_task_waits_for_new_laps_and_does_not_repeat(self):
        from live_setup_evaluation import PracticeCycleTracker
        from setup_traffic import TRAFFIC_EXCLUSIONS
        core=self.started()
        original=core.practice_cycle.plan.baseline
        near=tuple(replace(l,exclusions=(next(iter(TRAFFIC_EXCLUSIONS)),)) for l in original)
        tracker=PracticeCycleTracker()
        tracker.completed_lap(near,practice_hypotheses(near),OWNER,core.context,1.)
        p=tracker.plan
        self.assertEqual(p.stage,"baseline")
        self.assertIsNone(p.probe)
        tracker.completed_lap(near,practice_hypotheses(near),OWNER,core.context,2.)
        self.assertEqual(tracker.plan.completed,0)
        tracker.expire(1000.)
        self.assertEqual(tracker.plan.stage,"result")
        tracker.expire(1200.)
        tracker.completed_lap(near,practice_hypotheses(near),OWNER,core.context,1201.)
        self.assertIsNone(tracker.plan)

    def test_new_measured_lap_promotes_unstarted_baseline_without_waiting_three_more(self):
        from live_setup_evaluation import PracticeCycleTracker
        from setup_traffic import UNKNOWN
        core=LiveSetupCore();drive(core,laps=4)
        laps=tuple(core.collector.laps[-4:])
        first=replace(laps[0],exclusions=("traffic_unknown",),
                      traffic_bins=tuple((i,UNKNOWN) for i,_ in laps[0].traffic_bins))
        baseline=(first,*laps[1:3])
        recent=laps[1:]
        for defer in (False,True):
            with self.subTest(defer=defer):
                tracker=PracticeCycleTracker()
                tracker.completed_lap(baseline,practice_hypotheses(baseline),OWNER,core.context,1.)
                old=tracker.plan
                self.assertEqual(old.stage,"baseline")
                self.assertIsNone(old.garage_sequence)
                self.assertEqual(old.hypothesis.status,"needs_controlled_baseline")
                # Same observation and pinned source cannot trigger any edit.
                tracker.completed_lap(baseline,practice_hypotheses(baseline),OWNER,core.context,2.,defer=defer)
                self.assertIs(tracker.plan,old)
                # One actual new lap completes an independently valid rolling
                # window. A planned but unstarted baseline must not postpone it.
                tracker.completed_lap(recent,practice_hypotheses(recent),OWNER,core.context,3.,defer=defer)
                if defer:
                    self.assertIsNotNone(tracker.pending)
                    self.assertTrue(tracker.resolve_review(tracker.pending,None,4.,fallback=True))
                p=tracker.plan
                self.assertEqual(p.stage,"box")
                self.assertEqual(p.hypothesis.parameter,"front_left_pressure")
                self.assertEqual(p.baseline,recent)
                self.assertFalse(p.confirmed)
                self.assertEqual(p.completed,0)
        # An already started control sortie must not be replaced on the
        # strength of a rolling window that includes pre-garage laps.
        tracker=PracticeCycleTracker()
        tracker.completed_lap(baseline,practice_hypotheses(baseline),OWNER,core.context,1.)
        tracker.plan=replace(tracker.plan,garage_sequence=recent[-1].start_sequence)
        tracker.completed_lap(recent,practice_hypotheses(recent),OWNER,core.context,3.)
        self.assertEqual(tracker.plan.stage,"baseline")

    def test_persistent_wear_trend_rejects_isolated_peak_or_reversed_side(self):
        from setup_diagnostics import repeated_wear_difference
        self.assertAlmostEqual(repeated_wear_difference(((1.2,1),(1.5,1),(1.6,1)),0,1),.5)
        self.assertIsNone(repeated_wear_difference(((1.04,1),(1.05,1),(1.9,1)),0,1))
        self.assertIsNone(repeated_wear_difference(((1.6,1),(1.5,1),(.9,1)),0,1))

    def test_measured_traffic_permits_only_exploratory_pressure(self):
        from setup_diagnostics import exploratory_wear_baseline,diagnostic_baseline
        from setup_traffic import NEAR
        core=self.started()
        original=core.practice_cycle.plan.baseline
        # Preserve the actual packet-derived resource evidence. Explicit
        # spatial traffic flags and independently observed game completion.
        near=tuple(replace(l,exclusions=("traffic_near","controls_unknown"),
            traffic_bins=tuple((i,NEAR) for i,_ in l.traffic_bins),
            game_completed=True,game_valid=True) for l in original)
        self.assertFalse(diagnostic_baseline(near))
        self.assertTrue(diagnostic_baseline(near,regional=True))
        self.assertTrue(exploratory_wear_baseline(near))
        hypotheses=practice_hypotheses(near)
        pressure=next(h for h in hypotheses if h.parameter=="front_left_pressure")
        camber=next(h for h in hypotheses if h.parameter=="front_camber")
        self.assertEqual(pressure.status,"experimental")
        self.assertEqual(camber.status,"needs_controlled_baseline")
        self.assertIsNotNone(build_practice_probe(near,pressure,OWNER,core.context))
        unknown=tuple(replace(l,traffic_bins=()) for l in near)
        self.assertFalse(exploratory_wear_baseline(unknown))
        self.assertFalse(any(h.status=="experimental" for h in practice_hypotheses(unknown)))

    def test_exploratory_wear_does_not_claim_improvement_in_traffic(self):
        from live_setup_evaluation import evaluate_practice_probe
        from setup_traffic import NEAR
        from setup_recommendation_gate import build_practice_probe
        core=self.started()
        original=core.practice_cycle.plan
        def traffic(l):
            return replace(l,exclusions=("traffic_near",),
                traffic_bins=tuple((i,NEAR) for i,_ in l.traffic_bins),
                game_completed=True,game_valid=True)
        near=tuple(map(traffic,original.baseline))
        h=next(h for h in practice_hypotheses(near) if h.parameter=="front_left_pressure")
        probe=build_practice_probe(near,h,OWNER,core.context)
        drive(core,offset=31.,garage=True)
        drive(core,offset=32.5,garage=True,pressure=23.6)
        drive(core,offset=34.,lap_offset=5,pressure=23.6,wear_rate=.065)
        p=core.practice_cycle.plan
        variant=tuple(map(traffic,core.collector.laps[-3:]))
        measured=evaluate_practice_probe(replace(p,baseline=near,hypothesis=h,probe=probe),variant)
        self.assertIsNotNone(measured)
        self.assertEqual(measured[0],"inconclusive")
        self.assertIn("Верни исходное значение",measured[1])

    def test_baseline_counts_only_after_confirmed_garage(self):
        from live_setup_evaluation import PracticeCycleTracker
        from setup_traffic import TRAFFIC_EXCLUSIONS
        core=self.started()
        original=core.practice_cycle.plan.baseline
        near=tuple(replace(l,exclusions=(next(iter(TRAFFIC_EXCLUSIONS)),)) for l in original)
        tracker=PracticeCycleTracker()
        tracker.completed_lap(near,practice_hypotheses(near),OWNER,core.context,1.)
        p=tracker.plan
        self.assertEqual(p.stage,"baseline")
        # No garage confirmation: subsequent laps do not count as the
        # requested controlled sortie, even though a new hypothesis may open.
        last=replace(near[-1],start_sequence=p.opening_sequence,end_sequence=p.opening_sequence+1,lap=near[-1].lap+1)
        tracker.completed_lap((last,),(),OWNER,core.context,2.)
        self.assertEqual(tracker.plan.completed,0)
        tracker.observe_garage(3.,last.end_sequence,True,p.key[0],original[0].conditions.setup_values,
                               original[0].conditions.auxiliary_setup)
        self.assertEqual(tracker.plan.garage_sequence,last.end_sequence)
        later=replace(last,start_sequence=last.end_sequence,end_sequence=last.end_sequence+1,lap=last.lap+1)
        tracker.completed_lap((later,),(),OWNER,core.context,4.)
        self.assertEqual(tracker.plan.completed,1)

    def test_rewind_revokes_plan(self):
        core=self.started()
        core.rewind((*OWNER[:3],OWNER[3]+1),core.last_game-1)
        self.assertIsNone(core.practice_cycle.plan)

    def test_baseline_invitation_radio_changes_after_garage(self):
        from live_setup_evaluation import PracticeCycleTracker
        from setup_traffic import TRAFFIC_EXCLUSIONS
        core=self.started()
        original=core.practice_cycle.plan
        track=snapshot(core)
        parked=snapshot(core,True)
        near=tuple(replace(l,exclusions=(next(iter(TRAFFIC_EXCLUSIONS)),)) for l in original.baseline)
        tracker=PracticeCycleTracker()
        tracker.completed_lap(near,practice_hypotheses(near),OWNER,core.context,core.last_at)
        core.practice_cycle=tracker
        now=core.last_at
        before=directed_practice(core.state(),track,None,OWNER[0],now).ai_advice
        self.assertIn("вернись в боксы",before.text)
        self.assertIn("Сетап не меняй",before.text)
        tracker.observe_garage(now,original.opening_sequence+1,True,original.key[0],
            original.baseline[0].conditions.setup_values,original.baseline[0].conditions.auxiliary_setup)
        after=directed_practice(core.state(),parked,None,OWNER[0],now).ai_advice
        self.assertIn("Следующий выезд",after.text)
        self.assertIn("Три зачётных круга",after.text)
        self.assertNotEqual(before.key,after.key)

    def test_gap_retains_unexecuted_box_invitation_not_confirmed_edit(self):
        core=self.started()
        original=core.practice_cycle.plan
        core.resume_gap()
        self.assertIs(core.practice_cycle.plan,original)
        self.assertIsNone(core.advice)
        self.assertIsNone(core.practice_cycle.plan.garage_sequence)
        self.assertFalse(core.practice_cycle.plan.confirmed)
        core.practice_cycle.plan=replace(original,garage_at=original.opened_at+20)
        waiting=core.practice_cycle.plan
        core.resume_gap()
        self.assertIs(core.practice_cycle.plan,waiting)
        # A gap after an actual alteration is not proof of an uninterrupted
        # trial and must not revive its pending evidence.
        core.practice_cycle.plan=replace(original,stage="trial",garage_sequence=123,confirmed=True)
        core.resume_gap()
        self.assertIsNone(core.practice_cycle.plan)

    def test_garage_arrival_grants_one_bounded_adjustment_window(self):
        from live_setup_evaluation import PRACTICE_BOX_SECONDS
        core=self.started()
        tracker=core.practice_cycle
        p=tracker.plan
        late=p.stage_at+PRACTICE_BOX_SECONDS-40
        tracker.observe_garage(late,123,True,p.key[0],p.baseline[0].conditions.setup_values,
                               p.probe.candidate.auxiliary_setup)
        self.assertEqual(tracker.plan.garage_at,late)
        tracker.expire(p.stage_at+PRACTICE_BOX_SECONDS+1)
        self.assertEqual(tracker.plan.stage,"box")
        # Repeated or later garage samples cannot refresh the deadline.
        tracker.observe_garage(late+100,125,True,p.key[0],p.baseline[0].conditions.setup_values,
                               p.probe.candidate.auxiliary_setup)
        self.assertEqual(tracker.plan.garage_at,late)
        tracker.expire(late+PRACTICE_BOX_SECONDS+1)
        self.assertEqual(tracker.plan.stage,"result")
        self.assertFalse(tracker.plan.confirmed)

    def test_stale_setup_in_garage_does_not_contradict_owned_task(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        from production_live_090 import ProductionLive090
        core=self.started()
        state=core.state()
        snap=snapshot(core,True)
        now=state.updated_at
        identity=SimpleNamespace(profile_id=OWNER[0])
        context=SimpleNamespace(identity=identity,store=SimpleNamespace(active=lambda:identity),
                                is_recording=lambda:False)
        svc=ProductionLive090(context=context,ai_factory=lambda:None)
        svc.receiver=SimpleNamespace(latest=lambda:snap,error=None)
        svc.setup_worker=SimpleNamespace(latest=lambda *args:state)
        with patch("production_live_090.time.monotonic",return_value=now):
            correct=svc.latest_setup_status()
            self.assertIn("попробуй",correct.ai_advice.text)
            saved=snap.data.pop("setup")
            stale=svc.latest_setup_status()
            self.assertIsNone(stale.ai_advice)
            self.assertIsNone(stale.advice)
            self.assertIn("текущей проверки",stale.analysis_summary)
            snap.data["setup"]=saved
            restored=svc.latest_setup_status()
            self.assertEqual(restored.ai_advice.key,correct.ai_advice.key)

    def test_low_fuel_raw_baseline_admits_only_control_task(self):
        from live_setup_evaluation import PracticeCycleTracker
        from local_engineer_ai import practice_question_context
        from setup_recommendation_gate import build_practice_probes
        core=LiveSetupCore();drive(core,fuel_start=5.)
        window=tuple(core.collector.laps[-3:])
        questions=practice_hypotheses(window)
        self.assertTrue(any(h.status=="experimental" for h in questions))
        self.assertFalse(build_practice_probes(window,questions,core.owner,core.context,
                                               allow_directional=True))
        for defer in (True,False):
            tracker=PracticeCycleTracker()
            tracker.completed_lap(window,questions,core.owner,core.context,core.last_at,defer=defer)
            if defer:
                review=tracker.pending
                self.assertIsNotNone(review)
                q=practice_question_context(review)["practice_hypotheses"]
                self.assertTrue(all("probe" not in h["actions"] and not h["directions"] for h in q))
                self.assertTrue(tracker.resolve_review(review,None,core.last_at,fallback=True))
            self.assertEqual(tracker.plan.stage,"baseline")
            self.assertIsNone(tracker.plan.probe)

    def test_garage_does_not_start_edit_when_baseline_fuel_cannot_be_repeated(self):
        core=self.started()
        state=core.state()
        p=state.practice_plan
        # Independent synthetic insufficient-fuel premise; the baseline
        # consumption itself is measured by the raw fixture.
        low=(replace(p.baseline[0],fuel_start_kg=3.0),*p.baseline[1:])
        state=replace(state,practice_plan=replace(p,baseline=low))
        advice=directed_practice(state,snapshot(core,True),None,OWNER[0],state.updated_at).ai_advice
        self.assertIn("на исходном запасе топлива нельзя",advice.text)
        self.assertNotIn("попробуй",advice.text)

    def test_garage_does_not_start_edit_without_time_for_new_series(self):
        core=self.started()
        state=core.state()
        snap=snapshot(core,True)
        snap.data["weekend"]["time_left_s"]=60
        advice=directed_practice(state,snap,None,OWNER[0],state.updated_at).ai_advice
        self.assertIn("не хватает времени",advice.text)
        self.assertNotIn("попробуй",advice.text)
