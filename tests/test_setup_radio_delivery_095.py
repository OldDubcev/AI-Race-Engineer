"""Real subprocess IPC / simulated speaker, never a physical audio claim."""
from collections import deque
from dataclasses import replace
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"app"))
from engineer_voice import LocalRadioVoice, PiperClient, PiperFailure
from engineer_conversation import EngineerConversation, RadioEntry
from test_setup_live_ui_095 import baseline, facts_at
from ui.live_screens_090 import LiveScreens090


SIDE_CAR = r'''
import json, sys
from pathlib import Path
log, mode = Path(sys.argv[1]), sys.argv[2]
def mark(op):
    with log.open("a", encoding="utf-8") as f:
        f.write(op+"\n")
def reply(status,**extra):
    print(json.dumps(dict(status=status,**extra)),flush=True)
mark("boot")
reply("ready")
for line in sys.stdin:
    op=json.loads(line)["op"]
    mark(op)
    count=log.read_text(encoding="utf-8").splitlines().count(op)
    if op=="synth" and (mode=="synth_always" or mode=="synth_once" and count==1):
        reply("error",kind="ValueError")
    elif op=="play" and mode=="play_once" and count==1:
        reply("error",kind="RuntimeError")
    else:
        reply({"synth":"synthesized","play":"played","discard":"discarded"}[op])
'''


def until(predicate, timeout=4):
    end=time.monotonic()+timeout
    while time.monotonic()<end:
        value=predicate()
        if value:
            return value
        time.sleep(.01)
    return predicate()


class PracticeDeliveryTests(unittest.TestCase):
    def command(self,mode):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root=Path(temp.name)
        path=root/"sidecar.py"
        path.write_text(SIDE_CAR,encoding="utf-8")
        log=root/"operations"
        def operations():
            return log.read_text(encoding="utf-8").splitlines() if log.exists() else []
        return (sys.executable,str(path),str(log),mode),operations

    def entry(self,seq=1,now=None):
        return RadioEntry(seq,time.monotonic() if now is None else now,3,"3132333435363738:0",
            "p","SETUP_CHECK","Проверим темп по следующему кругу.",("live_stint_report",),3,False)

    def test_synth_error_restarts_then_waits_for_safe_window_and_confirms(self):
        command,ops=self.command("synth_once")
        voice=LocalRadioVoice(piper_command=command)
        self.addCleanup(voice.close)
        entry=self.entry()
        facts=facts_at(time.monotonic())
        braking=tuple(replace(f,value=.65) if f.channel=="brake" else f for f in facts)
        voice.refresh(braking)
        self.assertTrue(voice.submit(entry,validator=lambda:True))
        self.assertTrue(until(lambda:ops().count("synth")==2))
        self.assertNotIn("play",ops())
        self.assertEqual(voice.setup_delivery(entry),"queued")
        voice.refresh(facts_at(time.monotonic()))
        self.assertTrue(until(lambda:voice.setup_delivery(entry)=="played"))
        self.assertEqual(ops().count("play"),1)
        self.assertEqual(ops().count("boot"),2)
        self.assertFalse(voice.submit(entry,validator=lambda:True))
        self.assertIn("подтверждено 1",voice.practice_delivery(("p","3132333435363738",0,1)))

    def test_failed_synthesis_uses_reserve_for_same_entry_not_next_entry(self):
        command,ops=self.command("synth_always")
        voice=LocalRadioVoice(piper_command=command)
        self.addCleanup(voice.close)
        entry=self.entry()
        voice.refresh(facts_at(time.monotonic()))
        reserve=[]
        # Substitute only the OS audio call; the real IPC emits both errors.
        def fallback(text):
            reserve.append(text)
        voice._speak_sapi=fallback
        self.assertTrue(voice.submit(entry,validator=lambda:True))
        self.assertTrue(until(lambda:reserve))
        self.assertEqual(reserve,[entry.text])
        self.assertEqual(ops().count("synth"),2)
        self.assertNotIn("play",ops())
        self.assertIn("синтез / ValueError",voice.component_status)
        self.assertIn("эта же реплика",voice.component_status)

    def test_failed_playback_is_uncertain_never_repeat_then_recovers(self):
        command,ops=self.command("play_once")
        clock=[100.]
        voice=LocalRadioVoice(piper_command=command,clock=lambda:clock[0])
        self.addCleanup(voice.close)
        entry=self.entry(now=clock[0])
        voice.refresh(facts_at(clock[0]))
        self.assertTrue(voice.submit(entry,validator=lambda:True))
        self.assertTrue(until(lambda:voice.setup_delivery(entry)=="uncertain"))
        self.assertEqual(ops().count("play"),1)
        self.assertFalse(voice.submit(entry,validator=lambda:True))
        self.assertIn("воспроизведение / RuntimeError",voice.component_status)
        clock[0]+=16.
        voice.refresh(facts_at(clock[0]))
        next_entry=self.entry(2,clock[0])
        self.assertTrue(voice.submit(next_entry,validator=lambda:True))
        self.assertTrue(until(lambda:voice.setup_delivery(next_entry)=="played"))
        self.assertEqual(ops().count("play"),2)
        self.assertEqual(voice.backend,"Руслан")

    def test_sidecar_error_reason_is_not_hidden_by_generic_timeout(self):
        command,_=self.command("synth_always")
        client=PiperClient(command)
        self.addCleanup(client.stop)
        client.start()
        with self.assertRaises(PiperFailure) as err:
            client.request("synth",text="Проверка.")
        self.assertEqual(err.exception.reason,"ValueError")
        self.assertEqual(err.exception.stage,"synthesized")

    def test_supplemental_cooldown_does_not_delay_the_next_primary(self):
        state=baseline().state()
        t=state.updated_at
        radio=EngineerConversation()
        radio.update(facts_at(t-10),now=t-10)
        radio.update(facts_at(t),now=t)
        first=radio.setup_check(state.advice,now=t,validator=lambda:True)
        self.assertIsNotNone(first)
        ai=replace(state.advice,code="ai:extra",text="Повтори скорость входа.",
                   evidence=("local_ai_selection",))
        self.assertIsNone(radio.setup_check(ai,now=t+10,validator=lambda:True))
        self.assertIsNotNone(radio.setup_check(ai,now=t+12,validator=lambda:True))
        second=replace(state.advice,code="progress:next",text="Ещё один измеренный круг.")
        self.assertIsNotNone(radio.setup_check(second,now=t+45,validator=lambda:True))

    def test_radio_journal_keeps_measured_region_and_lap_values(self):
        state=baseline().state()
        t=state.updated_at
        radio=EngineerConversation()
        radio.update(facts_at(t-10),now=t-10)
        radio.update(facts_at(t),now=t)
        a=replace(state.advice,region_m=(100,150),measured_events=(
            (2,102.5,155.,(("throttle_drop",.6),),"clear"),))
        entry=radio.setup_check(a,now=t,validator=lambda:True)
        self.assertIsNotNone(entry)
        self.assertEqual(dict(entry.measurements)["region_start_m"],100)
        self.assertEqual(dict(entry.measurements)["region_end_m"],150)
        self.assertEqual(dict(entry.measurements)["lap_2_throttle_drop"],.6)
        self.assertEqual(dict(entry.measurements)["lap_2_speed_kph"],155.)

    def test_pending_factual_report_survives_ai_arrival_and_started_is_not_ack(self):
        state=baseline().state()
        now=state.updated_at
        service=Mock()
        service.latest_setup_status.return_value=state
        host=LiveScreens090.__new__(LiveScreens090)
        host._closed=host.simulation=False
        host.service=service
        host._radio=EngineerConversation()
        host._radio.update(facts_at(now-10),now=now-10)
        host._radio.update(facts_at(now),now=now)
        host._setup_announced=deque(maxlen=128)
        host._setup_pending=None
        host._voice=Mock()
        host._voice.setup_delivery.return_value="queued"
        braking=tuple(replace(f,value=.65) if f.channel=="brake" else f for f in facts_at(now))
        host._maybe_setup_check(now,braking)
        entry=host._voice.submit.call_args.args[0]
        validator=host._voice.submit.call_args.kwargs["validator"]
        extra=replace(state.advice,code="ai:independent",text="Повтори скорость входа.",
                      evidence=("local_ai_selection",))
        service.latest_setup_status.return_value=replace(state,ai_advice=extra)
        self.assertTrue(validator())
        host._voice.setup_delivery.return_value="started"
        host._maybe_setup_check(now+1,facts_at(now+1))
        self.assertEqual(host._setup_pending[1],entry)
        self.assertFalse(host._setup_announced)
        host._voice.setup_delivery.return_value="played"
        host._radio.update(facts_at(now+46),now=now+46)
        host._maybe_setup_check(now+46,facts_at(now+46))
        self.assertIn(state.advice.key,host._setup_announced)
        self.assertEqual(host._voice.submit.call_count,2)
        self.assertEqual(host._voice.submit.call_args.args[0].text,extra.text)
        self.assertEqual(sum(e.code=="SETUP_CHECK" for e in host._radio.entries),2)


if __name__=="__main__":
    unittest.main()
