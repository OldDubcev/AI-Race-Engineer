"""Build the portable Windows onedir application (not an installer).

Called by GitHub Actions on Windows. The EXE is not Authenticode-signed.
User data lives in LOCALAPPDATA, never inside dist or the ZIP.
"""
import json
import os
import pathlib
import subprocess
import sys
from generate_brand_assets import build as build_brand_icon
from windows_version_info import build_version_file

ROOT = pathlib.Path(__file__).resolve().parents[1]
APP = ROOT / 'app'
OUT = ROOT / 'out' / 'windows-exe'


def command():
    if os.name != 'nt':
        raise RuntimeError('Portable Windows executable must be built on Windows')
    version = json.loads((APP / 'version.json').read_text(encoding='utf-8'))['version']
    if not version.startswith('0.8.'):
        raise RuntimeError('This CI packager currently targets v0.8.x')
    icon = build_brand_icon()
    version_file = build_version_file(
        OUT / 'resources', product='AI Race Engineer',
        description='AI Race Engineer Race Control',
        original_filename='AI Race Engineer.exe', version=version)
    return [
        sys.executable, '-m', 'PyInstaller',
        '--icon', str(icon),
        '--version-file', str(version_file),
        '--noconfirm', '--clean', '--onedir', '--windowed',
        '--name', 'AI Race Engineer',
        '--distpath', str(OUT / 'dist'),
        '--workpath', str(OUT / 'build'),
        '--specpath', str(OUT / 'spec'),
        '--add-data', f'{APP / "version.json"}{os.pathsep}.',
        str(APP / 'race.py'),
    ]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    subprocess.run(command(), check=True, cwd=ROOT)
    exe = OUT / 'dist' / 'AI Race Engineer' / 'AI Race Engineer.exe'
    if not exe.is_file():
        raise RuntimeError('PyInstaller did not produce the expected EXE')
    print('PORTABLE_EXE_BUILT:', exe)


if __name__ == '__main__':
    main()
