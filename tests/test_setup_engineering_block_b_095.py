"""Block B: wire-level synthetic regional experiments, not physical calibration."""
from dataclasses import replace
import struct
import unittest

from test_setup_live_advisor_095 import stream, OWNER, LiveSetupCore, EXPECTED
from setup_telemetry import FIELDS
from setup_diagnostics import RULES, compare_parameter, region_observation, engineering_trials
from setup_corner_phases import classify_lap_phases
from local_engineer_ai import EngineeringAssessment, validate_engineering


def collect(parameter=None, *, direct=False):
    case="front_anti_roll_bar" if direct is True else direct
    core=LiveSetupCore()
    core.reset(OWNER)
    if parameter:
        core.seq=10000
    for raw,t in stream():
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
        if parameter=="brake_pressure" and dist==100: speed=160
        if parameter:
            t+=100
            struct.pack_into("<fII",b,15,t,n+1001,n+1001)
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
            if parameter: b[o+33]+=5
            m=bytearray(EXPECTED[13]);m[:29]=b[:29];m[6]=13
            travel=[10.]*4; wheel=[speed/3.6]*4; lat=[50.]*4; vert=[100.]*4
            # Change the relevant proxy at the predefined region; leave guards stable.
            angle=.1; yaw=.02; heights=[10.,10.]; acc=[1.]*4
            if dist in (150,200,250,300):
                if parameter in ("front_wing","off_throttle_diff","front_anti_roll_bar","front_toe"):
                    angle=.2
                if parameter in ("rear_wing","rear_toe","rear_anti_roll_bar"): yaw=.06
                if parameter=="on_throttle_diff": wheel[:2]=[speed/3.6*1.4]*2
                if parameter in ("front_camber","rear_camber"):
                    ix=2 if parameter.startswith("front") else 0
                    lat[ix:ix+2]=[30.,30.]
                if parameter in FIELDS[16:]: lat[FIELDS.index(parameter)-16]=30.
                if dist==200:
                    if parameter=="front_suspension": travel[2:]=[14.,14.]
                    if parameter=="rear_suspension": travel[:2]=[14.,14.]
                    if parameter=="front_ride_height": heights[0]=5.
                    if parameter=="rear_ride_height": heights[1]=5.
                if case and dist==200:
                    angle=.14
                    if case in ("rear_wing","rear_anti_roll_bar","off_throttle_diff_increase"): yaw=.11
                    if case in ("front_suspension","rear_suspension","front_ride_height","rear_ride_height"):
                        ix=2 if case.startswith("front") else 0
                        travel[ix:ix+2]=[14.,14.]
                        vert[ix:ix+2]=[50.,50.]
                        acc[ix:ix+2]=[4.,4.]
                        if "ride_height" in case: heights[0 if ix==2 else 1]=1.
            if parameter=="front_brake_bias" and dist==100: wheel[2:]=[speed/3.6*.7]*2
            for offset,values in ((0,travel),(32,acc),(48,wheel),(96,lat),(172,vert),(212,[.1]*4),(228,[.01]*4)):
                struct.pack_into("<4f",m,o+offset,*values)
            struct.pack_into("<f",m,o+148,.2)
            struct.pack_into("<f",m,o+168,angle)
            struct.pack_into("<2f",m,o+188,*heights)
            struct.pack_into("<f",m,o+204,yaw)
            core.ingest(bytes(m),t,OWNER)
            aero=bytearray(EXPECTED[16]);aero[:29]=b[:29];aero[6]=16;aero[o+8]=1
            core.ingest(bytes(aero),t,OWNER)
        core.ingest(bytes(b),t,OWNER)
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


if __name__=="__main__":
    unittest.main()
