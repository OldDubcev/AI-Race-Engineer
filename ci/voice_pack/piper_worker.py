"""Standalone offline neural voice worker, explicit synth/play IPC.

Build separately from ARE. Piper 1.9.2, Ruslan medium, CPU only.
The app supplies short UTF-8 text, never telemetry or account data.
"""
from array import array
import io
import json
import math
import re
from pathlib import Path
import sys
import time
import wave


def reply(status, **values):
    print(json.dumps({"status": status, **values}, ensure_ascii=True), flush=True)


# Keep native model pitch and playback speed. Do not simulate age
# by lowering the sample rate; audition genuinely different speakers.
PITCH_RATE = 1.0
BODY_GAIN = .24
BODY_CUTOFF_HZ = 180
NASAL_CENTER_HZ = 1050
NASAL_CUT_DB = -4.0
NASAL_Q = .85
PRESENCE_HZ = 3200
PRESENCE_DB = 2.0


def _peaking_coefficients(rate, center_hz, gain_db, quality):
    """Normalized constant-Q peaking EQ (biquad)."""
    omega = 2 * math.pi * center_hz / rate
    alpha = math.sin(omega) / (2 * quality)
    amplitude = 10 ** (gain_db / 40)
    a0 = 1 + alpha / amplitude
    return ((1 + alpha * amplitude) / a0,
            -2 * math.cos(omega) / a0,
            (1 - alpha * amplitude) / a0,
            -2 * math.cos(omega) / a0,
            (1 - alpha / amplitude) / a0)


def mature_radio_tone(blob):
    """Apply the same deterministic PCM profile to samples and live speech."""
    with wave.open(io.BytesIO(blob), "rb") as wav:
        rate = wav.getframerate()
        frames = wav.getnframes()
        if (wav.getnchannels() != 1 or wav.getsampwidth() != 2 or
                rate < 8000 or not .1 <= frames / rate <= 20):
            raise ValueError("Invalid radio audio")
        pcm = array("h", wav.readframes(frames))
    if len(pcm) != frames:
        raise ValueError("Truncated radio audio")
    if sys.byteorder != "little":
        pcm.byteswap()

    # Keep the nasal dip independent of the model sample rate.
    # A small presence lift preserves intelligibility without added hiss.
    b0, b1, b2, a1, a2 = _peaking_coefficients(rate, NASAL_CENTER_HZ, NASAL_CUT_DB, NASAL_Q)
    c0, c1, c2, d1, d2 = _peaking_coefficients(rate, PRESENCE_HZ, PRESENCE_DB, 1.0)
    z1 = z2 = w1 = w2 = low = 0.0
    alpha = 1 - math.exp(-2 * math.pi * BODY_CUTOFF_HZ / rate)
    for i, sample in enumerate(pcm):
        x = sample / 32768
        low += alpha * (x - low)
        x += BODY_GAIN * low
        # Transposed direct form II; state is reset for every utterance.
        mid = b0 * x + z1
        z1, z2 = b1 * x - a1 * mid + z2, b2 * x - a2 * mid
        y = c0 * mid + w1
        w1, w2 = c1 * mid - d1 * y + w2, c2 * mid - d2 * y
        magnitude = abs(y)
        # Keep consonants intact; gently restrain only louder peaks.
        if magnitude > .72:
            magnitude = .72 + .48 * (magnitude - .72)
        pcm[i] = round(math.copysign(min(.98, magnitude), y) * 32767)
    if sys.byteorder != "little":
        pcm.byteswap()

    # Playback stays at the native sample rate: no artificial slowing.
    output_rate = round(rate * PITCH_RATE)
    duration = frames / output_rate
    if not .1 <= duration <= 20:
        raise ValueError("Invalid radio audio duration")
    output = io.BytesIO()
    with wave.open(output, "wb") as wav:
        wav.setparams((1, 2, output_rate, frames, "NONE", "not compressed"))
        wav.writeframes(pcm.tobytes())
    return output.getvalue(), duration


# Context-aware pronunciation overrides. Piper's explicit IPA blocks bypass
# the ambiguous Russian eSpeak dictionary stress choice. Keep the original
# transcript untouched; never apply generic uppercase-vowel or hyphen hacks.
STRESS_RULES = (
    (re.compile(r"\bкопи(?=\s+(?:заряд|энергию)\b)", re.IGNORECASE), "kɐpʲˈi"),
    (re.compile(r"\bнакопи(?=\s+(?:заряд|энергию)\b)", re.IGNORECASE), "nəkɐpʲˈi"),
    (re.compile(r"\bперед(?=\s+атакой\b)", re.IGNORECASE), "pʲˈerʲɪt"),
)


def pronunciation_text(text):
    for pattern, phonemes in STRESS_RULES:
        text = pattern.sub(lambda match: f"[[ {phonemes} ]]", text)
    return text


def check_pronunciation(voice):
    """Verify real Piper phonemization, not merely the presence of markup."""
    for phrase, expected in (("Копи заряд для атаки.", "kɐpʲˈi"),
                             ("Накопи энергию.", "nəkɐpʲˈi"),
                             ("Прогрей шины перед атакой.", "pʲˈerʲɪt")):
        actual = "".join("".join(sentence) for sentence in
                         voice.phonemize(pronunciation_text(phrase)))
        if expected not in actual:
            raise RuntimeError(f"Russian stress override missing: {actual!r}")
        if any(symbol not in voice.config.phoneme_id_map for symbol in expected):
            raise RuntimeError("Russian stress override uses unsupported phonemes")
        reply("stress_verified", phrase=phrase, phonemes=actual)
    # Inspect the actual G2P output for the domain's most common stress and
    # inflection cases. These are diagnostics, not acoustic recognition.
    for phrase in ("Береги резину.", "Прогрей шины перед атакой.",
                   "Гонка возобновлена.", "Соблюдай дельту.",
                   "Штраф: одна секунда.", "Износ шин — шестьдесят один процент.",
                   "Разрыв до машины сзади — полсекунды.",
                   "Мы были быстрее на одну секунду и две десятых."):
        phonemes = "".join("".join(sentence) for sentence in voice.phonemize(pronunciation_text(phrase)))
        if not phonemes.strip():
            raise RuntimeError("Empty Russian domain phonemization")
        reply("language_review", phrase=phrase, phonemes=phonemes)


# Native sample rate, close to the model's natural speaking tempo. Reduce
# random phoneme timing variation rather than time-stretching the recording.
SPEECH_LENGTH_SCALE = 1.0
SPEECH_NOISE_SCALE = .45
SPEECH_NOISE_W = .26
SENTENCE_GAP_S = .13
EDGE_FADE_S = .003


def assemble_utterance(chunks):
    """Use one level for the whole call, preserving sentence dynamics.

    Piper normally normalizes each sentence independently. On short calls
    that can create a jump in loudness. Use raw float chunks, add a short
    inter-sentence pause and soften only their edges, never syllables.
    """
    rate = None
    samples = array("f")
    for chunk in chunks:
        if rate is None:
            rate = chunk.sample_rate
        if chunk.sample_rate != rate or chunk.sample_channels != 1 or chunk.sample_width != 2 or rate < 8000:
            raise ValueError("Invalid radio audio chunk")
        pcm = array("f", chunk.audio_float_array)
        if not pcm or len(pcm) > rate * 20 or not all(math.isfinite(x) for x in pcm):
            raise ValueError("Invalid radio audio samples")
        # Only a three-millisecond de-click: preserve quiet consonants.
        fade = min(round(rate * EDGE_FADE_S), len(pcm) // 2)
        for i in range(fade):
            gain = i / fade
            pcm[i] *= gain
            pcm[-1-i] *= gain
        if samples:
            samples.extend(array("f", [0.0]) * round(rate * SENTENCE_GAP_S))
        samples.extend(pcm)
        if len(samples) > rate * 20:
            raise ValueError("Radio audio too long")
    if not samples or rate is None:
        raise ValueError("Empty radio audio")
    peak = max(abs(x) for x in samples)
    if peak < 1e-6:
        raise ValueError("Silent radio audio")
    # Normalize once, not independently per sentence. Preserve relative
    # emphasis and leave room for the existing radio tone EQ.
    gain = .85 / peak
    pcm16 = array("h", (round(x * gain * 32767) for x in samples))
    if sys.byteorder != "little":
        pcm16.byteswap()
    output = io.BytesIO()
    with wave.open(output, "wb") as wav:
        wav.setparams((1, 2, rate, len(pcm16), "NONE", "not compressed"))
        wav.writeframes(pcm16.tobytes())
    return output.getvalue()


def synthesize(voice, text):
    if not isinstance(text, str) or not text.strip() or len(text) > 400:
        raise ValueError("Invalid radio text")
    from piper_tts import SynthesisConfig
    config = SynthesisConfig(length_scale=SPEECH_LENGTH_SCALE,
                             noise_scale=SPEECH_NOISE_SCALE,
                             noise_w_scale=SPEECH_NOISE_W,
                             normalize_audio=False, volume=1.0)
    chunks = voice.synthesize(pronunciation_text(text), syn_config=config)
    return mature_radio_tone(assemble_utterance(chunks))


def run(model, *, probe_dir=None):
    from piper_tts import PiperVoice
    # CPU inference, no network/HTTP server; model resides beside executable.
    voice = PiperVoice.load(str(model), use_cuda=False)
    if probe_dir is not None:
        probe_dir.mkdir(parents=True, exist_ok=True)
        check_pronunciation(voice)
        for index, text in enumerate(("Инженер на связи. Работаем.", "До машины впереди одна секунда. Копи заряд для атаки.",
                                      "Сохраняй темп. Машина сзади приближается.",
                                      "Береги резину. На следующем круге атакуем.",
                                      "Разрыв до машины сзади — полсекунды. Готовься защищаться.",
                                      "Износ шин — шестьдесят один процент. Контролируй скольжение.",
                                      "Пит-стоп завершён. Прогрей шины перед атакой."), 1):
            start = time.perf_counter()
            audio, seconds = synthesize(voice, text)
            (probe_dir / f"radio-sample-{index}.wav").write_bytes(audio)
            reply("probe", duration_s=round(seconds, 3), synthesis_s=round(time.perf_counter()-start, 3),
                  bytes=len(audio))
        return
    reply("ready")
    audio = None
    for line in sys.stdin.buffer:
        try:
            if len(line) > 4096:
                raise ValueError("oversized request")
            request = json.loads(line)
            op = request.get("op")
            if op == "synth":
                audio = None
                start = time.perf_counter()
                audio, seconds = synthesize(voice, request.get("text"))
                reply("synthesized", duration_s=round(seconds, 3), synthesis_s=round(time.perf_counter()-start, 3))
            elif op == "discard":
                audio = None
                reply("discarded")
            elif op == "play":
                if audio is None:
                    raise ValueError("No current utterance")
                import winsound
                # Synchronous in sidecar only. Cancellation kills this child.
                blob, audio = audio, None
                winsound.PlaySound(blob, winsound.SND_MEMORY | winsound.SND_NODEFAULT)
                reply("played")
            else:
                raise ValueError("Unknown request")
        except Exception as exc:
            audio = None
            reply("error", kind=type(exc).__name__)


if __name__ == "__main__":
    if len(sys.argv) not in (2, 4) or (len(sys.argv) == 4 and sys.argv[2] != "--probe"):
        raise SystemExit("usage: ARE-Piper model.onnx [--probe output-directory]")
    run(Path(sys.argv[1]), probe_dir=Path(sys.argv[3]) if len(sys.argv) == 4 else None)
