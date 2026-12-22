"""PCM tone profile regression tests, no model or audio device required."""
import io
import math
from pathlib import Path
import struct
import sys
import unittest
import wave
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ci/voice_pack"))
from piper_worker import mature_radio_tone, PITCH_RATE


RATE = 22050


def wav_bytes(samples, channels=1, rate=RATE):
    output = io.BytesIO()
    with wave.open(output, "wb") as wav:
        wav.setparams((channels, 2, rate, 0, "NONE", "not compressed"))
        wav.writeframes(struct.pack(f"<{len(samples)}h", *samples))
    return output.getvalue()


def read(blob):
    with wave.open(io.BytesIO(blob), "rb") as wav:
        frames = wav.getnframes()
        return wav.getparams(), struct.unpack(f"<{frames}h", wav.readframes(frames))


def sine(hz, amplitude=6000):
    return [round(amplitude * math.sin(2 * math.pi * hz * i / RATE)) for i in range(RATE)]


def rms(samples):
    return math.sqrt(sum(x * x for x in samples) / len(samples))


class RadioToneTests(unittest.TestCase):
    def test_pitch_and_actual_duration(self):
        blob, duration = mature_radio_tone(wav_bytes(sine(200)))
        params, pcm = read(blob)
        self.assertEqual(params.nchannels, 1)
        self.assertEqual(params.sampwidth, 2)
        self.assertEqual(params.nframes, RATE)
        self.assertEqual(params.framerate, round(RATE * PITCH_RATE))
        self.assertAlmostEqual(duration, RATE / params.framerate)
        crossings = sum(a <= 0 < b for a, b in zip(pcm, pcm[1:]))
        self.assertAlmostEqual(crossings / duration, 186, delta=2)

    def test_body_without_dulling_high_band(self):
        gains = []
        for hz in (150, 3000):
            samples = sine(hz)
            _, pcm = read(mature_radio_tone(wav_bytes(samples))[0])
            gains.append(rms(pcm[100:]) / rms(samples[100:]))
        self.assertGreater(gains[0], 1.15)
        self.assertGreater(gains[0], gains[1] + .1)
        self.assertGreater(gains[1], .95)

    def test_loud_pcm_headroom(self):
        _, pcm = read(mature_radio_tone(wav_bytes(sine(150, 32767)))[0])
        self.assertLessEqual(max(abs(x) for x in pcm), round(.98 * 32767))
        self.assertGreater(max(pcm), 25000)

    def test_silence_stays_silent(self):
        _, pcm = read(mature_radio_tone(wav_bytes([0] * RATE))[0])
        self.assertFalse(any(pcm))

    def test_reject_invalid_or_truncated_audio(self):
        for blob in (wav_bytes([0]*RATE, channels=2),
                     wav_bytes([0]*100),
                     wav_bytes([0]*RATE)[:-40]):
            with self.subTest(length=len(blob)), self.assertRaises(ValueError):
                mature_radio_tone(blob)
