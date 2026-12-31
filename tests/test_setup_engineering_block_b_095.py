"""Block B: wire-level synthetic regional experiments, not physical calibration."""
from dataclasses import replace
import struct
import unittest

from test_setup_live_advisor_095 import stream, OWNER, LiveSetupCore, EXPECTED
from setup_telemetry import FIELDS
from setup_diagnostics import RULES, compare_parameter, region_observation, engineering_trials
from setup_corner_phases import classify_lap_phases
from local_engineer_ai import EngineeringAssessment, validate_engineering


def collect(parameter=None, *, direct=False, signal_parameter="match", later=False, packet_sink=None, laps=3):
    signal=parameter if signal_parameter=="match" else signal_parameter
    case="front_anti_roll_bar" if direct is True else direct
    core=LiveSetupCore()
    core.reset(OWNER)
    if parameter or later:
        core.seq=20000 if later else 10000
    for raw,t in stream(laps=laps):
        b=bytearray(raw)
        k=b[6]
        n=round(t*2)
        dist=950 if n==0 else ((n-1)%20)*50
        o=29
        speed,gas,steer,brake,g=(200,.9,0.,0.,0)
        if dist==50: speed,gas,steer,brake=200,.05,.01,.65
        if dist==100: speed,gas,steer,brake=150,.05,.01,.65
        if dist==150: speed,gas,steer,brake,g=140,.05,.16,.3,1000
        if dist==200: speed,gas,steer,brake,g=140,.25,.20,.05,1000
        if dist==250: speed,gas,steer,brake,g=150,.8,.18,0.,1000
        if dist==300: speed,gas,steer,brake=160,.9,.04,0.
        if case and dist in (150,200):
            gas,brake=.25,.05
            if case in ("front_wing","rear_wing"): speed=185
            if case in ("off_throttle_diff","off_throttle_diff_increase"): gas=.05
            if dist==200:
                steer=(-.30 if case in ("rear_wing","rear_anti_roll_bar","off_throttle_diff_increase") else .30)
        if case in ("rear_wing","rear_anti_roll_bar","off_throttle_diff_increase") and dist==250:
            steer=-.18
        if signal=="brake_pressure" and dist==100: speed=160
        if parameter or later:
            t+=200 if later else 100
            offset=2001 if later else 1001
            struct.pack_into("<fII",b,15,t,n+offset,n+offset)
        if k==5 and parameter:
            i=FIELDS.index(parameter)
            if i<4: b[o+i]+=1
            elif i<8:
                j=o+4+4*(i-4)
                struct.pack_into("<f",b,j,struct.unpack_from("<f",b,j)[0]+.05)
            elif i<16: b[o+20+i-8]+=(-1 if i==14 else 1)
            else:
                j=o+29+4*(i-16)
                struct.pack_into("<f",b,j,struct.unpack_from("<f",b,j)[0]+.1)
        elif k==7:
            b[o:o+4]=bytes((0,0,0,55 if parameter=="front_brake_bias" else 54))
            b[o+25]=16
            b[o+41]=1
        elif k==6:
            struct.pack_into("<Hfff",b,o,speed,gas,steer,brake)
            b[o+15]=4
            struct.pack_into("<4f",b,o+39,21.5,22.5,23.5,24.5)
        elif k==0:
            struct.pack_into("<3f",b,o,float(dist),0.,0.)
            struct.pack_into("<3h",b,o+36,g,0,1900 if case in ("front_suspension","rear_suspension","front_ride_height","rear_ride_height") and dist==200 else 1000)
        elif k==2:
            if parameter or later: b[o+33]+=10 if later else 5
            m=bytearray(EXPECTED[13]);m[:29]=b[:29];m[6]=13
            travel=[10.]*4; wheel=[speed/3.6]*4; lat=[50.]*4; vert=[100.]*4
            # Change the relevant proxy at the predefined region; leave guards stable.
            angle=.1; yaw=.02; heights=[10.,10.]; acc=[1.]*4
            if dist in (150,200,250,300):
                if signal in ("front_wing","off_throttle_diff","front_anti_roll_bar","front_toe"):
                    angle=.2
                if signal in ("rear_wing","rear_toe","rear_anti_roll_bar"): yaw=.06
                if signal=="on_throttle_diff": wheel[:2]=[speed/3.6*1.4]*2
                if signal in ("front_camber","rear_camber"):
                    ix=2 if signal.startswith("front") else 0
                    lat[ix:ix+2]=[30.,30.]
                if signal in FIELDS[16:]: lat[FIELDS.index(signal)-16]=30.
                if dist==200:
                    if signal=="front_suspension": travel[2:]=[14.,14.]
                    if signal=="rear_suspension": travel[:2]=[14.,14.]
                    if signal=="front_ride_height": heights[0]=5.
                    if signal=="rear_ride_height": heights[1]=5.
                if case and dist==200:
                    angle=.14
                    if case in ("rear_wing","rear_anti_roll_bar","off_throttle_diff_increase"): yaw=.11
                    if case in ("front_suspension","rear_suspension","front_ride_height","rear_ride_height"):
                        ix=2 if case.startswith("front") else 0
                        travel[ix:ix+2]=[14.,14.]
                        vert[ix:ix+2]=[50.,50.]
                        acc[ix:ix+2]=[4.,4.]
                        if "ride_height" in case: heights[0 if ix==2 else 1]=1.
            if signal=="front_brake_bias" and dist==100: wheel[2:]=[speed/3.6*.7]*2
            for offset,values in ((0,travel),(32,acc),(48,wheel),(96,lat),(172,vert),(212,[.1]*4),(228,[.01]*4)):
                struct.pack_into("<4f",m,o+offset,*values)
            struct.pack_into("<f",m,o+148,.2)
            struct.pack_into("<f",m,o+168,angle)
            struct.pack_into("<2f",m,o+188,*heights)
            struct.pack_into("<f",m,o+204,yaw)
            core.ingest(bytes(m),t,OWNER)
            if packet_sink is not None: packet_sink(bytes(m),t)
            aero=bytearray(EXPECTED[16]);aero[:29]=b[:29];aero[6]=16;aero[o+8]=1
            core.ingest(bytes(aero),t,OWNER)
            if packet_sink is not None: packet_sink(bytes(aero),t)
        core.ingest(bytes(b),t,OWNER)
        if packet_sink is not None: packet_sink(bytes(b),t)
    return tuple(core.collector.laps),core


REGION={
    "front_wing":4,"rear_wing":4,"on_throttle_diff":5,"off_throttle_diff":3,
    "front_camber":4,"rear_camber":4,"front_toe":3,"rear_toe":3,
    "front_suspension":4,"rear_suspension":4,"front_anti_roll_bar":4,"rear_anti_roll_bar":4,
    "front_ride_height":4,"rear_ride_height":4,"brake_pressure":2,"front_brake_bias":2,
    **{p:4 for p in FIELDS[16:]},
}


class EngineeringBlockBTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.baseline,cls.core=collect()

    def test_fine_subsegment_requires_actual_same_gear_phase_and_matching_anchors(self):
        from setup_diagnostics import fine_points, comparable_inputs
        lap=self.baseline[-1]
        samples={s.bin_index:s for s in lap.samples}
        a,b=samples[3],samples[4]
        # Explicit synthetic subsegment: same measured gear, asphalt and
        # steering response inside bin 4; independent source sequences.
        def adjust(sample,distance,gear):
            blocks=tuple(replace(block,values=tuple(
                (k,distance if k=="world_x" else gear if k=="gear" else v)
                for k,v in block.values)) for block in sample.sensor_blocks)
            return replace(sample,bin_index=4,distance_m=distance,steer=.2,throttle=.25,
                           brake=.05,speed_kph=140.,sensor_blocks=blocks)
        lo,hi=adjust(a,200.,4),adjust(b,210.,4)
        measured=replace(lap,fine_samples=(lo,hi))
        phase={4:"cornering"}
        row=region_observation(measured,"front_anti_roll_bar",4,phases=phase,fine_index=21)
        self.assertIsNotNone(row)
        self.assertEqual(row.fine_index,21)
        self.assertEqual(row.bin_index,4)
        coarse=region_observation(lap,"front_anti_roll_bar",4)
        self.assertFalse(comparable_inputs(row,coarse))  # no mixed resolutions
        self.assertTrue(comparable_inputs(row,replace(row,lap=lap.lap+1)))
        self.assertFalse(comparable_inputs(row,replace(row,fine_index=22)))
        self.assertFalse(comparable_inputs(row,replace(row,signature=(row.signature[0]+5,*row.signature[1:]))))
        for changed in (replace(measured,fine_samples=(hi,)),
                        replace(measured,fine_samples=(lo,adjust(b,210.,5))),
                        replace(measured,fine_samples=(lo,replace(hi,brake=.4))),
                        replace(measured,fine_samples=(lo,replace(hi,sequence=lap.end_sequence))),
                        replace(measured,traffic_bins=tuple((i,"near") for i,_ in lap.traffic_bins))):
            self.assertIsNone(region_observation(changed,"front_anti_roll_bar",4,phases=phase,fine_index=21))
        self.assertEqual(fine_points(replace(measured,fine_samples=(hi,lo))),{})
        self.assertIsNone(region_observation(measured,"front_anti_roll_bar",4,phases={4:"turn_entry"},fine_index=21))

    def test_actual_decoded_parameter_experiments_all_20(self):
        a=self.baseline[-3:]
        self.assertEqual(len(a),3)
        self.assertTrue(all(l.eligible for l in a),[(l.lap,l.exclusions) for l in a])
        for parameter,i in REGION.items():
            with self.subTest(parameter=parameter):
                b,_=collect(parameter)
                b=b[-3:]
                self.assertTrue(all(l.eligible for l in b),[(l.lap,l.exclusions) for l in b])
                self.assertIsNotNone(region_observation(a[0],parameter,i))
                self.assertIsNotNone(region_observation(b[0],parameter,i))
                result=compare_parameter(a,b,parameter,(i*50,(i+1)*50))
                self.assertIsNotNone(result)
                self.assertEqual(result.status,"worse")
                self.assertIsNotNone(result.followup_direction)
                self.assertEqual(len(result.source_ranges),6)
                from live_setup_evaluation import evaluate_live
                outcome=evaluate_live(a,b,setup_id=b[0].setup_id,
                    change_sequence=a[-1].end_sequence+1,region=(i*50,(i+1)*50))
                self.assertEqual(outcome.parameter_effect,result)
                self.assertIn("ухудшение",outcome.radio_text)
                self.assertIn("прежнему значению",outcome.radio_text)
                traffic=tuple(replace(l,traffic_bins=tuple((bin_i,"near") for bin_i,_ in l.traffic_bins)) for l in b)
                self.assertIsNone(compare_parameter(a,traffic,parameter,(i*50,(i+1)*50)))
                # No direction from an unmeasured sensor or mere setup change.
                no_sensors=tuple(replace(l,samples=tuple(replace(s,sensor_blocks=()) for s in l.samples)) for l in b)
                self.assertIsNone(compare_parameter(a,no_sensors,parameter,(i*50,(i+1)*50)))

    def test_direct_mechanisms_distinguish_speed_phase_and_load(self):
        for case,parameter,direction in (
            ("front_wing","front_wing","increase"),("rear_wing","rear_wing","increase"),
            ("off_throttle_diff","off_throttle_diff","decrease"),
            ("off_throttle_diff_increase","off_throttle_diff","increase"),
            ("front_anti_roll_bar","front_anti_roll_bar","decrease"),
            ("rear_anti_roll_bar","rear_anti_roll_bar","decrease"),
            ("front_suspension","front_suspension","decrease"),("rear_suspension","rear_suspension","decrease"),
            ("front_ride_height","front_ride_height","increase"),("rear_ride_height","rear_ride_height","increase")):
            with self.subTest(case=case):
                laps,_=collect(direct=case)
                trials=engineering_trials(laps[-3:])
                self.assertTrue(any(t.parameter==parameter and t.direction==direction for t in trials),trials)

    def test_direct_front_mechanical_trial_and_semantic_guard(self):
        laps,core=collect(direct=True)
        trials=engineering_trials(laps[-3:])
        self.assertTrue(any(t.parameter=="front_anti_roll_bar" and t.direction=="decrease" for t in trials),trials)
        from live_setup_advisor import decision_for
        d=decision_for(core.state())
        self.assertIsNotNone(d)
        hs=d.context["analysis_hypotheses"]
        h=next(h for h in hs if h["directional_allowed"])
        assessment=EngineeringAssessment(h["id"],"directional_trial",tuple(e["id"] for e in h["evidence"][:3]),
            h["alternatives"][0]["id"],h["parameter"],h["direction"],h["test_id"])
        self.assertEqual(validate_engineering(assessment,hs),assessment)
        from threading import Lock
        from types import SimpleNamespace
        from live_setup_advisor import LiveSetupWorker
        from local_engineer_ai import Selection
        state=core.state()
        worker=SimpleNamespace(_lock=Lock(),_latest=state,_owner=state.owner,
            ai=SimpleNamespace(activity="probe",resolve=lambda token:Selection(assisted=True,analysis=assessment)))
        result=LiveSetupWorker.latest(worker,state.updated_at,state.owner)
        self.assertIsNotNone(result.ai_advice)
        self.assertEqual(result.ai_advice.parameter,h["parameter"])
        self.assertIn("local_ai_analysis",result.ai_advice.evidence)
        self.assertIsNone(LiveSetupWorker.latest(worker,state.updated_at,("other",*state.owner[1:])))
        for wrong in (replace(assessment,direction="increase" if h["direction"]=="decrease" else "decrease"),
                      replace(assessment,evidence_ids=("invented","unknown")),
                      replace(assessment,alternative_id="made up")):
            with self.assertRaises(ValueError): validate_engineering(wrong,hs)


    def test_all_20_calibrated_targets_both_directions_and_garage_gate(self):
        from live_setup_evaluation import evaluate_live
        from setup_recommendation_gate import (calibration_from_result,calibrated_candidate,
            menu_anchor,qualify_menu,prepare_catalog,trial_radio_payload)
        from test_setup_recommendation_gate_095 import live
        for parameter,i in REGION.items():
            for improves in (False,True):
                with self.subTest(parameter=parameter,improves=improves):
                    a=collect(signal_parameter=parameter)[0][-3:] if improves else self.baseline[-3:]
                    b=collect(parameter,signal_parameter=None if improves else parameter)[0][-3:]
                    region=(i*50,(i+1)*50)
                    result=evaluate_live(a,b,setup_id=b[0].setup_id,
                        change_sequence=a[-1].end_sequence+1,region=region)
                    self.assertIsNotNone(result.parameter_effect,result)
                    self.assertEqual(result.parameter_effect.status,"better" if improves else "worse")
                    calibration=calibration_from_result(OWNER,a,b,result)
                    self.assertIsNotNone(calibration,result)
                    window=collect(signal_parameter=parameter,later=True)[0][-3:] if improves else b
                    qualified=calibrated_candidate(calibration,window,OWNER)
                    self.assertIsNotNone(qualified)
                    c,_=qualified
                    self.assertEqual(c.target,calibration.preferred_value)
                    self.assertIsNone(calibrated_candidate(calibration,window,("other",*OWNER[1:])))
                    # Build the current verified LIVE context from the actual
                    # decoded lap evidence. Grid fixtures describe ONLY test values.
                    snap=live(c,setup=dict(zip(FIELDS,window[0].conditions.setup_values)),
                              track=c.temperatures[0],air=c.temperatures[2])
                    snap.session_uid=OWNER[1];snap.player_car_index=OWNER[2];snap.generation=OWNER[3]
                    snap.data["weekend"].update(session_uid=OWNER[1],session_link=c.session_link,
                        session_type=window[0].context[9],player_index=OWNER[2])
                    snap.data["setup_metadata"].update(session_uid=OWNER[1],player_index=OWNER[2],
                        engine_braking_percent=c.auxiliary_setup[0],ballast=c.auxiliary_setup[1])
                    kwargs=dict(profile_id=OWNER[0],received_at=100.,now=100.1,simulation=False)
                    anchor=menu_anchor(snap,**kwargs)
                    self.assertIsNotNone(anchor,snap.data)
                    grids={p:("-5","5",".05") if p.endswith(("_camber","_toe")) else
                        ("10","50",".1") if p in FIELDS[16:] else ("0","100","1") for p in FIELDS}
                    scope=qualify_menu(snap,anchor=anchor,revision="synthetic",
                                       rows=grids,confirmed=True,**kwargs)
                    self.assertIsNotNone(scope,snap.data["setup"])
                    self.assertEqual(len(scope.catalog),20)
                    kw=dict(kwargs,car_revision="synthetic",source_verified=lambda x:x is c)
                    self.assertIsNone(prepare_catalog(c,snap,**kw))
                    proposal=prepare_catalog(c,snap,scope=scope,**kw)
                    self.assertIsNotNone(proposal,c)
                    self.assertAlmostEqual(proposal.after,c.target,places=5)
                    message,proof=trial_radio_payload(proposal)
                    self.assertIn("проверенное значение",message)
                    self.assertIn("calibrated-ab",proof)
                    snap.data["speed"]=90
                    self.assertIsNone(prepare_catalog(c,snap,scope=scope,**kw))

    def test_qualified_menu_drives_live_radio_and_revokes(self):
        from setup_recommendation_gate import menu_anchor,qualify_menu,remember_menu,qualified_rows
        from production_live_090 import qualified_live_advice
        from test_setup_recommendation_gate_095 import live
        from tempfile import TemporaryDirectory
        from types import SimpleNamespace
        from pathlib import Path
        laps,core=collect(direct=True)
        state=core.state()
        a=next(a for a in state.trial_options if a.candidate is not None and a.parameter=="front_anti_roll_bar")
        c=a.candidate
        snap=live(c,setup=dict(zip(FIELDS,laps[-1].conditions.setup_values)),
                  track=c.temperatures[0],air=c.temperatures[2])
        snap.session_uid=OWNER[1];snap.generation=OWNER[3]
        snap.data["weekend"].update(session_uid=OWNER[1],session_link=c.session_link,session_type=laps[-1].context[9])
        snap.data["setup_metadata"].update(session_uid=OWNER[1],
            engine_braking_percent=c.auxiliary_setup[0],ballast=c.auxiliary_setup[1])
        now=state.updated_at
        kw=dict(profile_id=OWNER[0],received_at=now,now=now,simulation=False)
        anchor=menu_anchor(snap,**kw)
        self.assertIsNotNone(anchor)
        rows={c.parameter:("0","100","1")}
        scope=qualify_menu(snap,anchor=anchor,revision="synthetic",rows=rows,confirmed=True,**kw)
        self.assertIsNotNone(scope)
        self.assertIsNone(qualify_menu(snap,anchor=anchor,revision="synthetic",rows=rows,confirmed=False,**kw))
        self.assertEqual(qualified_live_advice(state,snap,None,OWNER[0],now),state)
        actual=qualified_live_advice(state,snap,scope,OWNER[0],now)
        self.assertIn("qualified_menu_catalog",actual.ai_advice.evidence)
        self.assertIn(":garage:",actual.ai_advice.code)
        self.assertEqual(actual.advice,state.advice)
        with TemporaryDirectory() as root:
            path=Path(root)/"recordings";path.mkdir()
            store=SimpleNamespace(recording_dir=lambda *a,**kw:path)
            self.assertTrue(remember_menu(store,OWNER[0],scope))
            self.assertEqual(qualified_rows(store,OWNER[0],anchor,"synthetic"),rows)
            self.assertEqual(qualified_rows(store,OWNER[0],anchor,"other"),{})
        snap.generation+=1
        self.assertEqual(qualified_live_advice(state,snap,scope,OWNER[0],now),state)
        snap.generation-=1
        snap.data["setup"][c.parameter]+=1
        self.assertEqual(qualified_live_advice(state,snap,scope,OWNER[0],now),state)


    def test_real_tracker_qualifies_reversal_and_resets_on_generation(self):
        from live_setup_evaluation import LiveEvaluationTracker
        from setup_recommendation_gate import calibrated_candidate
        a=self.baseline[-3:]
        b,core=collect("front_camber")
        b=b[-3:]
        core.evaluation=LiveEvaluationTracker()
        # Feed the retained baseline and variant produced from decoded UDP;
        # use the same real production tracker consuming them at lap boundaries.
        core.evaluation.change(a[0].setup_id,b[0].setup_id,a,a[-1].lap+1,a[-1].end_sequence+1,100.)
        core.collector.laps=list(a+b[:2])
        core._completed_lap(130.)
        core.collector.laps.append(b[-1])
        core._completed_lap(140.)
        self.assertEqual(core.evaluation.effect.status,"observed")
        self.assertEqual(len(core.calibrations),1)
        self.assertTrue(any(x.candidate is not None and x.candidate.target==a[0].conditions.setup_values[4]
                            for x in core.trial_options))
        self.assertIsNotNone(calibrated_candidate(core.calibrations[0],b,OWNER))
        core.reset((*OWNER[:3],OWNER[3]+1),invalidate=True)
        self.assertFalse(core.calibrations)
        self.assertFalse(core.trial_options)

    def test_full_brake_chain_from_high_rate_detector(self):
        from setup_wheel_rotation import BrakeRotationDetector,WheelFrame
        from setup_diagnostics import diagnose_run
        from setup_recommendation_gate import candidate_from_diagnosis
        from setup_wheel_rotation import WHEELS
        for wheels,parameter,direction in (
            (WHEELS,"brake_pressure","decrease"),
            (WHEELS[2:],"front_brake_bias","decrease"),
            (WHEELS[:2],"front_brake_bias","increase")):
            with self.subTest(wheels=wheels):
                modified=[]
                for l in self.baseline[-3:]:
                    detector=BrakeRotationDetector()
                    events=[]
                    for i in range(7):
                        sequence=l.start_sequence+20+i
                        speed=150.
                        rotation=tuple(30. if w in wheels and 2<=i<6 else 100. for w in WHEELS)
                        f=WheelFrame(i*.05,sequence,sequence-2,sequence-1,
                                     100.+i*2,speed,.05,.8 if 2<=i<6 else .1,.01,rotation)
                        events.extend(detector.feed(f,abs_enabled=0,surface=(0,0,0,0),
                            forces=(100.,)*4,status_sequence=sequence-1,motion_sequence=sequence))
                    self.assertEqual(len(events),len(wheels))
                    modified.append(replace(l,rotation_episodes=tuple(events)))
                report=diagnose_run(tuple(modified),local_traffic=True,live_observation=True)
                d=next((d for d in report.diagnoses if d.engineering_trial is not None
                    and d.engineering_trial.parameter==parameter and d.engineering_trial.direction==direction),None)
                self.assertIsNotNone(d)
                self.assertIsNotNone(candidate_from_diagnosis(tuple(modified),d,parameter,owner=OWNER))


if __name__=="__main__":
    unittest.main()
