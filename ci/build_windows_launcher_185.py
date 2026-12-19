"""Build the manual 1.8.4 to 2.0 transition runtime."""
import subprocess

from build_windows_launcher_184 import ROOT, command


if __name__ == "__main__":
    subprocess.run(command(
        version="1.8.5",
        meta_path=ROOT / "release" / "launcher-185.json",
        output=ROOT / "out" / "windows-launcher-185",
    ), check=True, cwd=ROOT)
