"""Private GitHub Releases; authenticated with installed GitHub CLI, never tokens in UI."""
import json
import pathlib
import shutil
import subprocess
import tempfile
import os
import re
from update_crypto import ASSET, MANIFEST, validate_bundle, load_trusted_keys, UpdateError
REPO='OldDubcev/AI-Race-Engineer'
VERSION=re.compile(r'v?(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)\Z')


def version(s):
    m=VERSION.fullmatch(s or '')
    if not m:raise UpdateError('Неизвестный формат версии '+str(s))
    return tuple(map(int,m.groups()))


def gh_exe():
    path=shutil.which('gh')
    if not path and os.name=='nt':
        import os as _os
        for base in (_os.environ.get('ProgramFiles',''),_os.environ.get('ProgramW6432',''),_os.environ.get('LOCALAPPDATA','')):
            if base:
                for p in (pathlib.Path(base)/'GitHub CLI'/'gh.exe', pathlib.Path(base)/'Programs'/'GitHub CLI'/'gh.exe'):
                    if p.is_file():return str(p)
    if not path:raise UpdateError('Установите GitHub CLI и войдите в свой аккаунт (gh auth login).')
    return path


def run_gh(args,timeout=45):
    try:
        # Hidden PyInstaller apps must not spawn visible gh.exe consoles.
        # CREATE_NO_WINDOW is Windows-only; keep subprocess semantics elsewhere.
        flags=getattr(subprocess,'CREATE_NO_WINDOW',0) if os.name=='nt' else 0
        p=subprocess.run([gh_exe(),*args],capture_output=True,timeout=timeout,
                         check=False,creationflags=flags)
    except (OSError,subprocess.TimeoutExpired) as e:
        raise UpdateError('Нет ответа от GitHub. Проверьте подключение к интернету.') from e
    if p.returncode!=0:
        # Never echo stderr: it can contain user paths or authentication details.
        raise UpdateError('GitHub не дал доступ к закрытому репозиторию. Проверьте вход командой gh auth status.')
    return p.stdout


def find_update(installed, channel='stable'):
    if channel not in ('stable','preview'):raise UpdateError('Неизвестный канал обновлений')
    raw=run_gh(['api','--method','GET',f'repos/{REPO}/releases?per_page=100'])
    if len(raw)>4*1024*1024:raise UpdateError('Ответ GitHub слишком большой')
    try: lst=json.loads(raw)
    except (ValueError,UnicodeDecodeError) as e:raise UpdateError('Неверный ответ GitHub') from e
    if not isinstance(lst,list):raise UpdateError('Не найден список релизов GitHub')
    variants=[]
    for r in lst:
        if not isinstance(r,dict) or r.get('draft') or (channel=='stable' and r.get('prerelease')):continue
        try:
            tag=r['tag_name']; v=version(tag)
            if v<=version(installed):continue
            assets={a.get('name') for a in r.get('assets',[]) if isinstance(a,dict)}
            if not {ASSET,MANIFEST}.issubset(assets):continue
            variants.append((v,{'tag':tag,'name':r.get('name',tag),'notes':str(r.get('body') or '')[:3000],'url':r.get('html_url','')}))
        except (KeyError,ValueError,UpdateError):continue
    return max(variants,key=lambda x:x[0])[1] if variants else None


def stage_download(tag,base):
    # Download into a private temp folder and verify signed bytes BEFORE offering install.
    if not re.fullmatch(r'v(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)',tag):raise UpdateError('Некорректный номер релиза')
    base=pathlib.Path(base)
    keys=load_trusted_keys(base/'update_trust.json')
    folder=base/'downloads';folder.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder,prefix='.download-') as td:
        p=pathlib.Path(td)
        for asset in (MANIFEST,ASSET):
            raw=run_gh(['release','download',tag,'--repo',REPO,'--pattern',asset,'--dir',str(p)],timeout=180)
            f=p/asset
            if not f.is_file() or f.is_symlink():raise UpdateError('Отсутствует загруженный файл '+asset)
            if f.stat().st_size>22*1024*1024:raise UpdateError('Превышен допустимый размер обновления')
        validate_bundle(p/ASSET,(p/MANIFEST).read_bytes(),keys,tag)
        target=folder/tag
        if target.exists():
            shutil.rmtree(target)
        target.mkdir(parents=True,exist_ok=False)
        for item in (ASSET,MANIFEST):
            (p/item).replace(target/item)
        return target/ASSET,target/MANIFEST
