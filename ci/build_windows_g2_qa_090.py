"""Unsigned, isolated G4 QA PyInstaller build. Never release/sign/publish."""
from pathlib import Path
import os
import subprocess
import sys
from ui_assets_manifest_090 import pyinstaller_preview_asset_args

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"out"/"windows-g2-qa-090"
NAME="AI Race Engineer G4 QA"

def command():
    if os.name!="nt":
        raise RuntimeError("G4 QA EXE must be built on a Windows runner")
    assets=pyinstaller_preview_asset_args(ROOT)
    return [
        sys.executable,"-m","PyInstaller",
        "--noconfirm","--clean","--onedir","--windowed",
        "--name",NAME,
        "--distpath",str(OUT/"dist"),
        "--workpath",str(OUT/"build"),
        "--specpath",str(OUT/"spec"),
        "--paths",str(ROOT/"app"),
        "--paths",str(ROOT/"ci"),
        "--hidden-import","entrypoint_090",
        "--hidden-import","g1_integrated_host_090",
        "--hidden-import","profiles",
        "--hidden-import","ui.onboarding_091",
        "--hidden-import","ui.bug_report",
        "--hidden-import","PIL._tkinter_finder",
        "--collect-submodules","ui",
        *assets,
        str(ROOT/"ci"/"g2_qa_app_090.py")
    ]

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    subprocess.run(command(),cwd=ROOT,check=True)
    exe=OUT/"dist"/NAME/(NAME+".exe")
    if not exe.is_file():
        raise FileNotFoundError("G4 QA unsigned exe is missing")
    (exe.parent / "LIVE ANALYTICS DEMO.cmd").write_bytes(
        (f'@echo off\r\nstart "" "%~dp0{exe.name}" --analytics-demo\r\n').encode("ascii"))
    print("G4_QA_UNSIGNED_WINDOWS_EXE:",exe,flush=True)

if __name__=="__main__":
    main()
