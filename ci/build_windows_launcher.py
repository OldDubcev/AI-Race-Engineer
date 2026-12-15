"""Build the independent frozen Windows Launcher host.

The Launcher hosts verified source versions and the existing signed updater.
The tiny immutable binary needs no installed Python/BAT/CMD on the main PC.
The launcher UI code (manager.py) is shipped via signed source releases.
"""
import json
import os
import pathlib
import subprocess
import sys
from generate_brand_assets import build as build_brand_icon
from windows_version_info import build_version_file

ROOT=pathlib.Path(__file__).resolve().parents[1]
OUT=ROOT/'out'/'windows-launcher'


def command():
    if os.name!='nt':
        raise RuntimeError('Launcher EXE requires Windows build host')
    meta=json.loads((ROOT/'app/version.json').read_text(encoding='utf-8'))
    delivery=json.loads((ROOT/'release/project-delivery.json').read_text(encoding='utf-8'))
    if meta['version']!=delivery['app_version']:
        raise RuntimeError('Project delivery/app version mismatch')
    if not meta['version'].startswith('0.8.'):
        raise RuntimeError('0.8.x packaging gate')
    key=ROOT/'keys'/'release-public.json'
    if set(json.loads(key.read_text(encoding='utf-8')))!={'primary'}:
        raise RuntimeError('Missing trusted public signing key')
    icon=build_brand_icon()
    version_file=build_version_file(
        OUT/'resources', product='AI Race Engineer',
        description='AI Race Launcher',
        original_filename='AI Race Launcher.exe', version=delivery['launcher_version'])
    argv=[
        sys.executable,'-m','PyInstaller',
        '--icon',str(icon),
        '--version-file',str(version_file),
        '--noconfirm','--clean','--onedir','--windowed',
        '--name','AI Race Launcher',
        '--paths',str(ROOT/'client'),
        '--paths',str(ROOT/'app'),
        '--distpath',str(OUT/'dist'),
        '--workpath',str(OUT/'build'),
        '--specpath',str(OUT/'spec'),
        '--add-data',f'{key}{os.pathsep}bootstrap',
    ]
    # Installed signed app source is interpreted by the embedded Python
    # runtime. Its direct imports must be present in frozen Python stdlib.
    for module in (
        'bisect','csv','socket','struct','sqlite3','contextlib',
        'datetime','hashlib','zipfile','tempfile','shutil','queue',
        'threading','re','json','tkinter','tkinter.ttk',
        'tkinter.filedialog','tkinter.messagebox','time','os','uuid',
        'cryptography','update_center','update_crypto','update_worker',
        'subprocess','traceback','platform',
        'qol','bookmarks','diagnostics','screenshots',
        'session_metadata','replay','storage','strategy','profiles',
        'profile_portability','ui.theme','ui.onboarding','ui.profile_transfer',
        'ui.bug_report','ui.feedback_privacy_090',
        'PIL.Image','PIL.ImageGrab','PIL.ImageTk', 'PIL.ImageOps',
        'tkinter.simpledialog',
        # 0.9 is delivered as verified source and imports these dynamically.
        # PyInstaller cannot discover imports from future signed updates.
        'production_bootstrap_090','g1_integrated_host_090',
        'production_context_090','production_live_090',
        'recording_sink_090','live_service_090',
        'live_protocol_090','ui.app_shell_090','ui.live_screens_090',
        'ui.owned_replay_host_090','ui.legacy_actions_port_090',
        'ui.qa_theme_090','PIL._tkinter_finder',
    ):
        argv.extend(('--hidden-import',module))
    argv.append(str(ROOT/'client'/'launcher_host.py'))
    return argv


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    subprocess.run(command(),cwd=ROOT,check=True)
    target=OUT/'dist'/'AI Race Launcher'/'AI Race Launcher.exe'
    if not target.is_file():
        raise RuntimeError('Frozen Launcher executable was not produced')
    print('FROZEN_LAUNCHER_BUILT:',target)


if __name__=='__main__':
    main()
