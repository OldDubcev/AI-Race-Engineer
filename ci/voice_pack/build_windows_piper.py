"""Build and smoke-check the unsigned candidate's offline voice sidecar.

No model download at application run time. Separate process boundaries retain
upstream source/attribution, and this script is not a production release gate.
"""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import urllib.request

VERSION = "1.9.2"
WHEEL = f"piper_tts-{VERSION}-cp39-abi3-win_amd64.whl"
SDIST = f"piper_tts-{VERSION}.tar.gz"
PIPER_HASHES = {
    WHEEL: "0c89e953a9a8dd43fbac1137774607a6d8dc41364575c8ac743e17f5b1ff526c",
    SDIST: "cc3504e9e0d2e38e24526830a665a62b50e9e428787f0bf8aecde59f3243593e",
}
REVISION = "0ca208afc2a2ee102b1e961e72e0a7e4907be3d0"
MODEL = "ru_RU-dmitri-medium.onnx"
MODEL_HASH = "9ed9941bac7373f2ec1be36627e0e71a349a59ca5522d4363fd50701db05193a"
MODEL_BASE = f"https://huggingface.co/rhasspy/piper-voices/resolve/{REVISION}/"


def download(url, path, digest=None):
    if not url.startswith("https://"):
        raise ValueError("HTTPS required")
    request = urllib.request.Request(url, headers={"User-Agent": "ARE-voice-pack/0.9.3"})
    with urllib.request.urlopen(request, timeout=120) as source, path.open("wb") as target:
        shutil.copyfileobj(source, target)
    with path.open("rb") as file:
        actual = hashlib.file_digest(file, "sha256").hexdigest()
    if digest and actual != digest:
        path.unlink()
        raise RuntimeError(f"SHA256 mismatch: {path.name}")
    return actual


def main():
    if sys.platform != "win32":
        raise RuntimeError("Run on Windows x64 CI")
    root = Path(__file__).resolve().parents[2]
    out = root / "out" / "voice-pack-093"
    target = root / "out/windows-093-candidate/dist/AI Race Engineer/voice"
    out.mkdir(parents=True, exist_ok=True)
    target.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(f"https://pypi.org/pypi/piper-tts/{VERSION}/json", timeout=45) as response:
        metadata = json.load(response)
    for name in (WHEEL, SDIST):
        item = next(x for x in metadata["urls"] if x["filename"] == name)
        if item["digests"]["sha256"] != PIPER_HASHES[name]:
            raise RuntimeError("PyPI digest differs from reviewed pin")
        download(item["url"], out / name, PIPER_HASHES[name])
    # Isolated from the application's signed package/requirements.
    venv = out / "venv"
    subprocess.run([sys.executable, "-m", "venv", str(venv)], check=True)
    python = venv / "Scripts/python.exe"
    subprocess.run([str(python), "-m", "pip", "install", "pyinstaller==6.16.0", str(out / WHEEL)], check=True)
    subprocess.run([str(python), "-m", "PyInstaller", "--noconfirm", "--clean",
                    "--onedir", "--console", "--name", "ARE-Piper",
                    "--collect-all", "piper_tts", "--collect-all", "onnxruntime",
                    "--distpath", str(target), "--workpath", str(out / "build"),
                    "--specpath", str(out), str(root / "ci/voice_pack/piper_worker.py")], check=True)
    pack = target / "ARE-Piper"
    hashes = {}
    for filename in (MODEL, MODEL + ".json", "MODEL_CARD"):
        path = pack / filename
        hashes[filename] = download(MODEL_BASE + "ru/ru_RU/dmitri/medium/" + filename,
                                    path, MODEL_HASH if filename == MODEL else None)
    # Include upstream corresponding source, model provenance and build inputs.
    source = pack / "source"
    source.mkdir(exist_ok=True)
    shutil.copy2(out / SDIST, source / SDIST)
    for name in ("piper_worker.py", "build_windows_piper.py"):
        shutil.copy2(root / "ci/voice_pack" / name, source / name)
    freeze = subprocess.check_output([str(python), "-m", "pip", "freeze"], text=True)
    (source / "pip-freeze.txt").write_text(freeze, encoding="utf-8")
    (source / "PROVENANCE.json").write_text(json.dumps({
        "piper_version": VERSION, "piper_sha256": PIPER_HASHES,
        "piper_source": "https://github.com/OHF-Voice/piper1-gpl/tree/d38c23a6bfcd8f35341a01f44136883a622402bd",
        "model_revision": REVISION, "model": MODEL_BASE, "model_file_hashes": hashes,
        "license": "Piper runtime GPL-3.0; see included source; model repository MIT, dataset CC0 per MODEL_CARD",
    }, indent=2), encoding="utf-8")
    # Include dependency licences from the isolated runtime, even when
    # PyInstaller has stripped dist-info metadata from the executable.
    licenses = source / "licenses"
    licenses.mkdir(exist_ok=True)
    for info in (venv / "Lib/site-packages").glob("*.dist-info"):
        for license_file in info.rglob("*"):
            if license_file.is_file() and any(
                    word in license_file.name.lower() for word in ("license", "copying", "notice", "copyright")):
                dest = licenses / info.name / license_file.relative_to(info)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(license_file, dest)
    # Execute the very same frozen sidecar and persistent protocol that the app
    # uses, without requiring an audio device on a GitHub runner.
    sys.path.insert(0, str(root / "app"))
    from engineer_voice import PiperClient
    client = PiperClient((str(pack / "ARE-Piper.exe"), str(pack / MODEL)), stderr=None)
    try:
        client.start()
        report = []
        for text in ("Инженер на связи. Работаем.",
                     "До машины впереди одна секунда. Копи заряд для атаки."):
            response = client.request("synth", text=text, timeout=15)
            if not 0.1 <= response["duration_s"] <= 20 or response["synthesis_s"] <= 0:
                raise RuntimeError("Non-audio or malformed synthesis result")
            report.append(response)
            client.request("discard")
        (out / "voice-qa.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        print("ARE_093_NEURAL_VOICE_SYNTHESIS_PASS", json.dumps(report))
    finally:
        client.stop()
    # Optional listening samples: original fixed Russian radio phrases,
    # no private race data and no machine audio playback in CI.
    subprocess.run([str(pack / "ARE-Piper.exe"), str(pack / MODEL),
                    "--probe", str(out / "samples")], check=True, timeout=60)


if __name__ == "__main__":
    main()
