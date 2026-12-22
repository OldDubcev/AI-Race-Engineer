"""Standalone offline neural voice worker, explicit synth/play IPC.

Build separately from ARE. Piper 1.9.2, Dmitri medium, CPU only.
The app supplies short UTF-8 text, never telemetry or account data.
"""
from array import array
import io
import json
import math
from pathlib import Path
import sys
import time
import wave


def reply(status, **values):
    print(json.dumps({"status": status, **values}, ensure_ascii=True), flush=True)


# Conservative radio profile: approximately -1.26 semitones, a little
# more low-mid body, smooth peaks. No artificial noise or clipping.
PITCH_RATE = .93
BODY_GAIN = .28
BODY_CUTOFF_HZ = 300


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

    alpha = 1 - math.exp(-2 * math.pi * BODY_CUTOFF_HZ / rate)
    low = 0.0
    for i, sample in enumerate(pcm):
        x = sample / 32768
        low += alpha * (x - low)
        y = x + BODY_GAIN * low
        magnitude = abs(y)
        # Keep consonants intact; gently restrain only louder peaks.
        if magnitude > .72:
            magnitude = .72 + .48 * (magnitude - .72)
        pcm[i] = round(math.copysign(min(.98, magnitude), y) * 32767)
    if sys.byteorder != "little":
        pcm.byteswap()

    # Changing PCM playback rate lowers pitch without metallic pitch-shift
    # artifacts or a second inference pass. Duration reflects the actual WAV.
    output_rate = round(rate * PITCH_RATE)
    duration = frames / output_rate
    if not .1 <= duration <= 20:
        raise ValueError("Invalid radio audio duration")
    output = io.BytesIO()
    with wave.open(output, "wb") as wav:
        wav.setparams((1, 2, output_rate, frames, "NONE", "not compressed"))
        wav.writeframes(pcm.tobytes())
    return output.getvalue(), duration


def synthesize(voice, text):
    if not isinstance(text, str) or not text.strip() or len(text) > 400:
        raise ValueError("Invalid radio text")
    from piper_tts import SynthesisConfig
    config = SynthesisConfig(length_scale=.94, sentence_silence=.10, volume=.85)
    output = io.BytesIO()
    with wave.open(output, "wb") as wav:
        voice.synthesize_wav(text, wav, syn_config=config)
    return mature_radio_tone(output.getvalue())


def run(model, *, probe_dir=None):
    from piper_tts import PiperVoice
    # CPU inference, no network/HTTP server; model resides beside executable.
    voice = PiperVoice.load(str(model), use_cuda=False)
    if probe_dir is not None:
        probe_dir.mkdir(parents=True, exist_ok=True)
        for index, text in enumerate(("Инженер на связи. Работаем.", "До машины впереди одна секунда. Копи заряд для атаки.",
                                      "Сохраняй темп. Сзади приближаются."), 1):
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
