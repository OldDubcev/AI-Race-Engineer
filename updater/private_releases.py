"""Authenticated, read-only private GitHub release discovery. No installation."""
import json, re, shutil, subprocess
REPO=re.compile(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+\Z')
VER=re.compile(r'v?(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)\Z')
MAX_BYTES=4*1024*1024
class ReleaseError(RuntimeError): pass
def validate_repo(v):
    if not isinstance(v,str) or not REPO.fullmatch(v) or any(p in ('.','..') for p in v.split('/')):
        raise ValueError('Ожидается владелец/репозиторий')
    return v
def parse_version(v):
    m=VER.fullmatch(v) if isinstance(v,str) else None
    if not m: raise ValueError('Ожидается v0.4.0')
    return tuple(map(int,m.groups()))
def select_release(releases,current,channel='stable'):
    if channel not in ('stable','preview'): raise ValueError('Неверный канал')
    cv=parse_version(current); choices=[]
    for r in releases:
        if not isinstance(r,dict) or r.get('draft') or (channel=='stable' and r.get('prerelease')): continue
        try: rv=parse_version(r['tag_name'])
        except (ValueError,KeyError): continue
        if rv>cv: choices.append((rv,r))
    return max(choices,key=lambda p:p[0])[1] if choices else None
def private_releases(repo,runner=subprocess.run,which=shutil.which):
    repo=validate_repo(repo); cli=which('gh')
    if not cli: raise ReleaseError('GitHub CLI не найден. Установите GitHub CLI и войдите через gh auth login.')
    try: result=runner([cli,'api','--method','GET',f'repos/{repo}/releases?per_page=100'],capture_output=True,timeout=20,check=False)
    except (OSError,subprocess.TimeoutExpired) as e: raise ReleaseError('Нет связи с GitHub.') from e
    if result.returncode: raise ReleaseError('Нет доступа. Проверьте gh auth status и права на репозиторий.')
    if len(result.stdout)>MAX_BYTES: raise ReleaseError('Ответ слишком большой')
    try: parsed=json.loads(result.stdout)
    except (ValueError,UnicodeDecodeError) as e: raise ReleaseError('Некорректный JSON') from e
    if not isinstance(parsed,list): raise ReleaseError('Ожидался список релизов')
    return parsed
def check_private(repo,installed,channel='stable',runner=subprocess.run,which=shutil.which):
    return select_release(private_releases(repo,runner,which),installed,channel)
