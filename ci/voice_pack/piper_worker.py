"""Standalone offline neural voice worker, explicit synth/play IPC.

Build separately from ARE. Piper 1.9.2, Dmitri medium, CPU only.
The app supplies short UTF-8 text, never telemetry or account data.
"""
import io
import json
from pathlib import Path
import sys
import time
import wave


def reply(status, **values):
    print(json.dumps({"status": status, **values}, ensure_ascii=True), flush=True)


def synthesize(voice, text):
    if not isinstance(text, str) or not text.strip() or len(text) > 400:
        raise ValueError("Invalid radio text")
    from piper_tts import SynthesisConfig
    config = SynthesisConfig(length_scale=.95, sentence_silence=.08, volume=.85)
    output = io.BytesIO()
    with wave.open(output, "wb") as wav:
        voice.synthesize_wav(text, wav, syn_config=config)
    blob = output.getvalue()
    with wave.open(io.BytesIO(blob), "rb") as wav:
        duration = wav.getnframes() / wav.getframerate()
        if not 0.1 <= duration <= 20 or wav.getnchannels() != 1 or wav.getsampwidth() != 2:
            raise ValueError("Invalid radio audio")
    return blob, duration


def run(model, *, probe_dir=None):
    from piper_tts import PiperVoice
    # CPU inference, no network/HTTP server; model resides beside executable.
    voice = PiperVoice.load(str(model), use_cuda=False)
    if probe_dir is not None:
        probe_dir.mkdir(parents=True, exist_ok=True)
        for index, text in enumerate(("Инженер на связи. Работаем.", "До машины впереди одна секунда. Копи заряд для атаки."), 1):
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
