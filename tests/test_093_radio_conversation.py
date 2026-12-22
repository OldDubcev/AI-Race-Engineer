"""Radio realism / freshness regressions for the 0.9.3 candidate."""
from pathlib import Path
import sys
import threading
import unittest
from dataclasses import replace
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from engineer_conversation import EngineerConversation, RadioEntry
from engineer_voice import LocalRadioVoice
from verified_facts import VerifiedFact


def facts(now, *, session="uid:21:1", rewind=0, **values):
    values = {"lap": 2, "ers": .5, "safety_car": 0, "pit_status": 0, **values, "flashback_count": rewind}
    return tuple(VerifiedFact(key, float(value), "", "LIVE", session, "pilot",
                              now, 0, "native-event-counter" if key == "flashback_count" else "test")
                 for key, value in values.items())


class TranscriptTests(unittest.TestCase):
    def test_no_ers_dashboard_narration_or_reconnect(self):
        radio = EngineerConversation()
        self.assertEqual([x.code for x in radio.update(facts(0, ers=.12), now=0)], ["RADIO_ON"])
        for t in (1, 2, 3, 10, 20):
            self.assertEqual(radio.update(facts(t, ers=.52), now=t), ())
        self.assertEqual(radio.update((), now=21), ())
        self.assertEqual(radio.update(facts(30), now=30), ())
        self.assertEqual(len(radio.entries), 1)

    def test_native_flashback_preserves_radio_silences_rejoin(self):
        radio = EngineerConversation()
        radio.update(facts(0), now=0)
        radio.update(facts(18, gap_behind=.8), now=18)
        radio.update(facts(20, gap_behind=.8), now=20)
        radio.update((), now=21)
        self.assertEqual(radio.update(facts(30, session="uid:21:3", rewind=1), now=30), ())
        self.assertEqual([e.code for e in radio.entries], ["DEFEND", "RADIO_ON"])
        self.assertEqual([e.code for e in radio.update(facts(50, session="other:21:4", rewind=1), now=50)], ["RADIO_ON"])
        self.assertEqual(len(radio.entries), 1)

    def test_tactical_priority_and_cooldown(self):
        radio = EngineerConversation()
        radio.update(facts(0), now=0)
        self.assertEqual([e.code for e in radio.update(facts(15, gap_behind=.7, damage_max=25), now=15)], ["CAR_DAMAGE"])
        self.assertEqual([e.code for e in radio.update(facts(30, gap_behind=.7, damage_max=25), now=30)], ["DEFEND"])
        self.assertEqual(radio.update(facts(40, gap_behind=.6, damage_max=25), now=40), ())
        self.assertEqual([e.code for e in radio.update(facts(60, tyre_wear_max=72), now=60)], ["TYRES_CRITICAL"])

    def test_depleted_energy_requires_time_and_never_uses_stale_percentage(self):
        radio = EngineerConversation()
        radio.update(facts(0), now=0)
        for t in range(1, 10):
            self.assertEqual(radio.update(facts(t, ers=.03 if t < 5 else .52, speed=160), now=t), ())
        for t in range(20, 28):
            self.assertEqual(radio.update(facts(t, ers=.03, speed=160), now=t), ())
        self.assertEqual([e.code for e in radio.update(facts(28, ers=.03, speed=160), now=28)], ["ENERGY_LIMITED"])

    def test_no_attack_while_neutralized_or_in_pits(self):
        radio = EngineerConversation()
        radio.update(facts(0), now=0)
        for t in (15, 20, 35, 40):
            calls = radio.update(facts(t, safety_car=1, gap_behind=.4, gap_ahead=.5), now=t)
            self.assertFalse({"DEFEND", "ATTACK", "CLOSING"} & {e.code for e in calls})
        self.assertIn("SAFETY_CAR", {e.code for e in radio.entries})
        for t in (60, 65):
            calls = radio.update(facts(t, safety_car=0, pit_status=2,
                                       gap_ahead=.5, gap_behind=.4), now=t)
            self.assertFalse({"DEFEND", "ATTACK", "CLOSING"} & {e.code for e in calls})

    def test_qualified_wear_trend_and_completed_pit(self):
        radio = EngineerConversation()
        radio.update(facts(0, lap=2, pit_stops=0), now=0)
        for lap, wear in ((2, 40), (3, 47), (4, 54)):
            now = lap * 100
            radio.update(facts(now, lap=lap, age=lap, compound=17,
                               tyre_wear_max=wear, total=20, pit_stops=0), now=now)
        self.assertIn("PIT_APPROACH", {e.code for e in radio.entries})
        radio.update(facts(410, lap=4, pit_status=2, pit_stops=1), now=410)
        calls = radio.update(facts(430, lap=5, pit_status=0, pit_stops=1), now=430)
        self.assertEqual([e.code for e in calls], ["PIT_COMPLETE"])

    def test_raw_native_flashback_counter_changes_inside_same_lap(self):
        from live_protocol_090 import LiveAccumulator090
        from verified_facts import from_live_snapshot
        import struct
        acc = LiveAccumulator090()
        packet = bytearray(1399)
        packet[:2] = b"\xea\x07"
        packet[5], packet[6], packet[27] = 1, 2, 21
        packet[7:15] = b"abcdefgh"
        o = 29 + 21*57
        packet[o+32], packet[o+33] = 4, 6
        acc.ingest(bytes(packet), 1)
        event = bytearray(packet[:45])
        event[6] = 3
        event[29:33] = b"FLBK"
        struct.pack_into("<If", event, 33, 100, 25.0)
        acc.ingest(bytes(event), 2)
        acc.ingest(bytes(packet), 3)
        snap = acc.snapshot(3)
        fs = from_live_snapshot(snap, session_key="uid:21:3", profile_key="pilot",
                                observed_at=3, now=3)
        self.assertEqual(next(f.value for f in fs if f.channel == "flashback_count"), 1)
        self.assertEqual(next(f.value for f in fs if f.channel == "lap"), 6)

    def test_voice_drops_expired_and_recovered_energy(self):
        voice = LocalRadioVoice(runner=lambda text: None, clock=lambda: 20)
        entry = RadioEntry(1, 10, 2, "session", "pilot", "ENERGY_LIMITED", "energy", ("ers",), 3, False)
        self.assertFalse(voice.submit(entry))
        voice.refresh(facts(20, ers=.52))
        self.assertFalse(voice.submit(replace(entry, created_at=20)))
        voice.close()

    def test_voice_worker_dedup_and_mute(self):
        done = threading.Event()
        received = []
        def speak(text):
            received.append(text)
            done.set()
        voice = LocalRadioVoice(runner=speak, clock=lambda: 10)
        entry = RadioEntry(1, 10, 2, "session", "pilot", "RADIO_ON", "hello", (), 2, False)
        self.assertTrue(voice.submit(entry))
        self.assertFalse(voice.submit(entry))
        self.assertTrue(done.wait(3))
        self.assertEqual(received, ["hello"])
        voice.set_enabled(False)
        self.assertFalse(voice.submit(replace(entry, sequence=2)))
        voice.close()


if __name__ == "__main__":
    unittest.main()
