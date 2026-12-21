"""Headless 0.9.3 radio thread: evidence -> chronological transcript -> TTS once."""
from pathlib import Path
import sys
import threading
import unittest
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from engineer_conversation import EngineerConversation
from engineer_voice import LocalRadioVoice
from verified_facts import VerifiedFact


def facts(*, ers=.12, fuel=10, lap=2, now=10, session="race"):
    values = {"ers": (ers, "fraction"), "fuel": (fuel, "kg"), "lap": (lap, "lap")}
    return tuple(VerifiedFact(
        channel=key, value=float(value), unit=unit, source="LIVE",
        session_key=session, profile_key="pilot", observed_at=now,
        age_seconds=0, provenance="validated-live-snapshot", confidence="measured")
        for key, (value, unit) in values.items())


class TranscriptTests(unittest.TestCase):
    def test_newest_first_and_resolved_ers_does_not_erase_history(self):
        radio = EngineerConversation()
        start = radio.update(facts(now=10), now=10)
        self.assertEqual([e.code for e in start], ["RADIO_ON", "LOW_ERS"])
        self.assertEqual([e.code for e in radio.entries], ["LOW_ERS", "RADIO_ON"])
        self.assertEqual(radio.update(facts(now=11), now=11), ())
        recovered = radio.update(facts(ers=.58, now=12), now=12)
        self.assertEqual([e.code for e in recovered], ["ERS_RECOVERED"])
        self.assertEqual([e.code for e in radio.entries],
                         ["ERS_RECOVERED", "LOW_ERS", "RADIO_ON"])
        self.assertGreater(radio.entries[0].sequence, radio.entries[1].sequence)

    def test_signal_loss_creates_one_event_keeps_history_and_returns(self):
        radio = EngineerConversation()
        radio.update(facts(now=10), now=10)
        new = radio.update((), now=11)
        self.assertEqual([x.code for x in new], ["SIGNAL_LOST"])
        self.assertEqual(radio.update((), now=12), ())
        self.assertEqual([x.code for x in radio.entries][:2],
                         ["SIGNAL_LOST", "LOW_ERS"])
        reconnect = radio.update(facts(now=13), now=13)
        self.assertEqual([x.code for x in reconnect], ["RADIO_ON"])
        self.assertEqual(len(radio.entries), 4)

    def test_profile_session_isolation_and_simulation_provenance(self):
        radio = EngineerConversation()
        radio.update(facts(now=10), now=10, simulation=True)
        self.assertTrue(all(e.simulation for e in radio.entries))
        radio.update(facts(now=15, session="new-race"), now=15)
        self.assertTrue(all(e.session_key == "new-race" for e in radio.entries))
        self.assertTrue(all(not e.simulation for e in radio.entries))

    def test_unchanged_normal_conditions_do_not_invent_dialogue(self):
        radio = EngineerConversation()
        intro = radio.update(facts(ers=.75, lap=1, now=10), now=10)
        self.assertEqual([e.code for e in intro], ["RADIO_ON"])
        for i in range(11, 200):
            self.assertEqual(radio.update(facts(ers=.75, lap=1, now=i), now=i), ())
        self.assertEqual(len(radio.entries), 1)

    def test_short_race_neutral_radio_updates_on_laps_two_and_four(self):
        radio = EngineerConversation()
        codes = []
        for lap in range(1, 6):
            for tick in range(3):
                now = lap * 10 + tick * .2
                new = radio.update(facts(ers=.75, fuel=12.5, lap=lap, now=now),
                                   now=now)
                codes.extend(x.code for x in new)
        self.assertEqual(codes, ["RADIO_ON", "LAP_STATUS", "LAP_STATUS"])
        self.assertEqual([x.lap for x in radio.entries], [4, 2, 1])
        self.assertTrue(all("12.5" in e.text for e in radio.entries if e.code == "LAP_STATUS"))

    def test_voice_worker_fifo_dedup_and_mute(self):
        done = threading.Event()
        received = []
        def fake_speech(text):
            received.append(text)
            if len(received) == 2:
                done.set()
        engine = LocalRadioVoice(runner=fake_speech)
        radio = EngineerConversation()
        first = radio.update(facts(now=10), now=10)
        for entry in first:
            self.assertTrue(engine.submit(entry))
            self.assertFalse(engine.submit(entry))
        self.assertTrue(done.wait(3), "worker did not drain bounded queue")
        self.assertEqual(received, [x.text for x in first])
        engine.set_enabled(False)
        later = radio.update(facts(ers=.6, now=11), now=11)[0]
        self.assertFalse(engine.submit(later))
        engine.close()

    def test_no_voice_on_unsupported_platform_without_injected_runner(self):
        engine = LocalRadioVoice(enabled=False)
        self.assertFalse(engine.enabled)
        engine.close()


if __name__ == "__main__":
    unittest.main()
