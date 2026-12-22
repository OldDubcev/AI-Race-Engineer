"""PCM tone profile regression tests, no model or audio device required."""
import io
import math
from pathlib import Path
import struct
import sys
import unittest
import wave
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ci/voice_pack"))
from piper_worker import mature_radio_tone, PITCH_RATE, NASAL_CENTER_HZ, pronunciation_text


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
    def test_native_pitch_and_actual_duration(self):
        blob, duration = mature_radio_tone(wav_bytes(sine(200)))
        params, pcm = read(blob)
        self.assertEqual(params.nchannels, 1)
        self.assertEqual(params.sampwidth, 2)
        self.assertEqual(params.nframes, RATE)
        self.assertEqual(PITCH_RATE, 1.0)
        self.assertEqual(params.framerate, RATE)
        self.assertAlmostEqual(duration, RATE / params.framerate)
        crossings = sum(a <= 0 < b for a, b in zip(pcm, pcm[1:]))
        self.assertAlmostEqual(crossings / duration, 200, delta=2)

    def test_body_without_dulling_high_band(self):
        gains = []
        for hz in (150, NASAL_CENTER_HZ, 3000):
            samples = sine(hz)
            _, pcm = read(mature_radio_tone(wav_bytes(samples))[0])
            gains.append(rms(pcm[200:]) / rms(samples[200:]))
        self.assertGreater(gains[0], 1.05)
        self.assertLess(gains[1], .64)  # nasal band attenuated >= 3.9 dB
        self.assertGreater(gains[2], 1.0)  # retain speech presence
        self.assertLess(gains[2], 1.25)  # no excessive treble

    def test_broad_nasal_cut(self):
        for hz in (750, 1050, 1450):
            samples = sine(hz)
            _, pcm = read(mature_radio_tone(wav_bytes(samples))[0])
            with self.subTest(hz=hz):
                self.assertLess(rms(pcm[200:]) / rms(samples[200:]), .83)

    def test_deterministic_profile_for_live_and_samples(self):
        samples = wav_bytes(sine(1050))
        self.assertEqual(mature_radio_tone(samples), mature_radio_tone(samples))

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


class RussianStressTests(unittest.TestCase):
    def test_contextual_imperative_stress(self):
        self.assertEqual(pronunciation_text("Копи заряд для атаки."),
                         "[[ kɐpʲˈi ]] заряд для атаки.")
        self.assertEqual(pronunciation_text("Накопи энергию."),
                         "[[ nəkɐpʲˈi ]] энергию.")

    def test_no_unrelated_or_partial_matches(self):
        for phrase in ("Копи угля.", "Копилка.", "Копить заряд.", "Копи бумаги."):
            self.assertEqual(pronunciation_text(phrase), phrase)
