"""Prepare temporary verified installed code for launcher integration smoke test.

Only under caller-specified LOCALAPPDATA in the ephemeral GitHub runner.
No personal profiles or recordings are created.
"""
import hashlib
import json
import os
import pathlib
import shutil

ROOT=pathlib.Path(__file__).resolve().parents[1]
APP=ROOT/'app'
CLIENT=ROOT/'client'


def main():
    if 'LOCALAPPDATA' not in os.environ:
        raise RuntimeError('LOCALAPPDATA must explicitly point to isolated CI sandbox')
    root=pathlib.Path(os.environ['LOCALAPPDATA'])/'AI Race Engineer'
    if root.exists():
        raise RuntimeError('Test installation location must be empty')
    metadata=json.loads((APP/'version.json').read_text(encoding='utf-8'))
    files={name:(APP/name).read_bytes() for name in metadata['sha256']}
    files['version.json']=(APP/'version.json').read_bytes()
    hashes={name:hashlib.sha256(payload).hexdigest() for name,payload in files.items()}
    for name,payload in files.items():
        expected=metadata['sha256'].get(name)
        if expected is not None and hashes[name]!=expected:
            raise RuntimeError('Invalid app release source hash for '+name)
    key=hashlib.sha256(json.dumps(hashes,sort_keys=True).encode()).hexdigest()[:20]
    folder=root/'versions'/key
    for name,payload in files.items():
        dst=folder/name
        dst.parent.mkdir(parents=True,exist_ok=True)
        dst.write_bytes(payload)
    (folder/'manifest.json').write_text(json.dumps({
        'version':metadata['version'],'legacy':False,'entry':'race.py',
        'hashes':hashes}),encoding='utf-8')
    for name in ('manager.py','update_center.py','update_crypto.py',
                 'update_worker.py','release_history.json'):
        shutil.copyfile(CLIENT/name,root/name)
    (root/'active-version.txt').write_text(key,encoding='utf-8')
    shutil.copyfile(ROOT/'keys'/'release-public.json',root/'update_trust.json')
    print(key)


if __name__=='__main__':
    main()
