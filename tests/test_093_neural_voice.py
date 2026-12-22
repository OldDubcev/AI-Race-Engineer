"""Real subprocess IPC without a neural model or audio device."""
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from engineer_voice import LocalRadioVoice, PiperClient
from engineer_conversation import RadioEntry

FAKE = r'''
import json, sys, time
from pathlib import Path
log = Path(sys.argv[1])
def mark(s):
    with log.open("a", encoding="utf-8") as f: f.write(s + "\n")
def reply(s):
    print(json.dumps({"status":s}), flush=True)
mark("boot")
reply("ready")
for line in sys.stdin:
    obj = json.loads(line)
    op = obj["op"]
    mark(op)
    if op == "synth": time.sleep(.25)
    if op == "play": time.sleep(.05)
    reply({"synth":"synthesized", "play":"played", "discard":"discarded"}[op])
'''


class NeuralVoiceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        script = root / "fake.py"
        script.write_text(FAKE, encoding="utf-8")
        self.log = root / "log"
        self.command = (sys.executable, str(script), str(self.log))

    def lines(self):
        return self.log.read_text(encoding="utf-8").splitlines() if self.log.exists() else []

    def wait_for(self, label, timeout=4):
        until = time.monotonic() + timeout
        while time.monotonic() < until:
            if label in self.lines():
                return
            time.sleep(.01)
        self.fail(f"missing {label}; observed {self.lines()}")

    def test_persistent_real_ipc_synth_without_automatic_playback(self):
        client = PiperClient(self.command)
        self.addCleanup(client.stop)
        client.start()
        client.request("synth", text="Инженер на связи.")
        self.assertNotIn("play", self.lines())
        client.request("discard")
        client.start()
        client.request("synth", text="Копи заряд.")
        client.request("play")
        self.assertEqual(self.lines(), ["boot", "synth", "discard", "synth", "play"])

    def test_expired_after_synthesis_is_discarded(self):
        clock = [10.]
        voice = LocalRadioVoice(piper_command=self.command, clock=lambda: clock[0])
        self.addCleanup(voice.close)
        voice.warmup()
        self.wait_for("boot")
        entry = RadioEntry(1, 10., 2, "s", "p", "ATTACK", "Атака", (), 2, False)
        self.assertTrue(voice.submit(entry))
        self.wait_for("synth")
        clock[0] = 14.
        self.wait_for("discard")
        self.assertNotIn("play", self.lines())

    def test_cancel_during_synthesis_never_plays(self):
        voice = LocalRadioVoice(piper_command=self.command)
        self.addCleanup(voice.close)
        voice.warmup()
        self.wait_for("boot")
        entry = RadioEntry(1, time.monotonic(), 2, "s", "p", "ATTACK", "Атака", (), 2, False)
        self.assertTrue(voice.submit(entry))
        self.wait_for("synth")
        voice.cancel_pending()
        time.sleep(.4)
        self.assertNotIn("play", self.lines())
        self.assertEqual(voice.backend, "Дмитрий")

    def test_urgent_preempts_active_neural_synthesis(self):
        voice = LocalRadioVoice(piper_command=self.command)
        self.addCleanup(voice.close)
        voice.warmup()
        self.wait_for("boot")
        entry = RadioEntry(1, time.monotonic(), 2, "s", "p", "ATTACK", "Атака", (), 2, False)
        self.assertTrue(voice.submit(entry))
        self.wait_for("synth")
        urgent = RadioEntry(2, time.monotonic(), 2, "s", "p", "CAR_DAMAGE", "Повреждение", (), 1, False)
        self.assertTrue(voice.submit(urgent))
        self.wait_for("play")
        self.assertEqual(self.lines().count("play"), 1)
        self.assertEqual(self.lines().count("synth"), 2)
        self.assertEqual(self.lines().count("boot"), 2)


if __name__ == "__main__":
    unittest.main()
