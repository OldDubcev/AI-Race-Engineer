"""PCM tone profile regression tests, no model or audio device required."""
import io
import math
from pathlib import Path
import struct
import sys
from types import SimpleNamespace
import unittest
import wave
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ci/voice_pack"))
from piper_worker import (mature_radio_tone, PITCH_RATE, NASAL_CENTER_HZ,
                          pronunciation_text, assemble_utterance, SENTENCE_GAP_S,
                          EDGE_FADE_S, SPEECH_LENGTH_SCALE, SPEECH_NOISE_W)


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
        self.assertLess(gains[1], .75)  # moderate nasal cut; retain vowel definition
        self.assertGreater(gains[2], 1.0)  # retain speech presence
        self.assertLess(gains[2], 1.32)  # no excessive treble

    def test_broad_nasal_cut(self):
        for hz in (750, 1050, 1450):
            samples = sine(hz)
            _, pcm = read(mature_radio_tone(wav_bytes(samples))[0])
            with self.subTest(hz=hz):
                self.assertLess(rms(pcm[200:]) / rms(samples[200:]), .90)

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

    def test_preposition_first_syllable_stress(self):
        self.assertEqual(pronunciation_text("Прогрей шины перед атакой."),
                         "Прогрей шины [[ pʲˈerʲɪt ]] атакой.")
        self.assertEqual(pronunciation_text("Перед машины повреждён."),
                         "Перед машины повреждён.")

    def test_no_unrelated_or_partial_matches(self):
        for phrase in ("Копи угля.", "Копилка.", "Копить заряд.", "Копи бумаги."):
            self.assertEqual(pronunciation_text(phrase), phrase)


class UtteranceAssemblyTests(unittest.TestCase):
    def chunk(self, amplitude, duration=.3, rate=RATE):
        return SimpleNamespace(sample_rate=rate, sample_channels=1, sample_width=2,
                               audio_float_array=[amplitude] * round(rate * duration))

    def test_one_gain_for_all_sentences_preserves_relative_emphasis(self):
        params, pcm = read(assemble_utterance([self.chunk(.5), self.chunk(.25)]))
        length = round(RATE * .3)
        gap = round(RATE * SENTENCE_GAP_S)
        self.assertEqual(params.nframes, 2 * length + gap)
        self.assertAlmostEqual(pcm[length // 2] / pcm[length + gap + length // 2], 2, delta=.01)
        self.assertEqual(pcm[length:length+gap], (0,) * gap)

    def test_soft_edges_no_syllables_removed(self):
        params, pcm = read(assemble_utterance([self.chunk(.5)]))
        self.assertEqual(params.nframes, round(RATE * .3))
        self.assertEqual(params.framerate, RATE)
        self.assertEqual(pcm[0], 0)
        self.assertEqual(pcm[-1], 0)
        self.assertGreater(pcm[20], 0)
        self.assertGreater(pcm[100], pcm[20])
        self.assertEqual(pcm[100], pcm[200])
        self.assertEqual(pcm[-101], pcm[-201])

    def test_weak_consonant_at_sentence_edges_survives(self):
        chunk = self.chunk(.5)
        for i in range(100, 160):
            chunk.audio_float_array[i] = .02
            chunk.audio_float_array[-1-i] = -.02
        _, pcm = read(assemble_utterance([chunk]))
        self.assertGreater(pcm[120], 500)
        self.assertLess(pcm[-121], -500)

    def test_invalid_audio_chunks_rejected(self):
        for chunks in ([], [self.chunk(0)], [self.chunk(float("nan"))],
                       [self.chunk(.2), self.chunk(.2, rate=16000)]):
            with self.subTest(chunks=len(chunks)), self.assertRaises(ValueError):
                assemble_utterance(chunks)

    def test_natural_speed_and_reduced_rhythm_variation(self):
        self.assertGreaterEqual(SPEECH_LENGTH_SCALE, .9)
        self.assertLessEqual(SPEECH_LENGTH_SCALE, 1)
        self.assertLess(SPEECH_NOISE_W, .333)
