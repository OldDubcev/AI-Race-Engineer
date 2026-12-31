
import unittest
from test_093_radio_conversation import facts
from engineer_conversation import EngineerConversation, RACE_ONLY, RadioEntry
from engineer_voice import LocalRadioVoice
from verified_facts import from_live_snapshot
from types import SimpleNamespace

class SessionRadio095Tests(unittest.TestCase):
    def test_race_calls_only_in_confirmed_race(self):
        for stage in (1, 2, 3, 4, 5, 10, 14, 0, 15, 16, 17):
            radio=EngineerConversation()
            for t in range(25):
                radio.update(facts(t, session_type_id=stage, gap_behind=.8,
                    gap_ahead=5, position=5, speed=180),now=t)
            codes={e.code for e in radio.entries}
            self.assertEqual("DEFEND" in codes,stage in (15,16,17))
            if stage not in (15,16,17):
                self.assertFalse(codes & RACE_ONLY)
    def test_session_fact_and_voice_revalidation(self):
        s=SimpleNamespace(status="LIVE",data={"session_type_id":1},
            data_ages={"session_type_id":.1})
        fs=from_live_snapshot(s,session_key="s",profile_key="p",observed_at=1,now=1)
        self.assertEqual(fs[0].value,1)
        voice=LocalRadioVoice(enabled=False,clock=lambda:20)
        self.addCleanup(voice.close)
        entry=RadioEntry(1,20,2,"s","p","DEFEND","defend",(),2,False)
        voice.refresh(facts(20,session_type_id=1,gap_behind=.8))
        self.assertFalse(voice._valid(entry,20))
        voice.refresh(facts(20,session_type_id=15,gap_behind=.8))
        self.assertTrue(voice._valid(entry,20))
