"""Independent updater process, called only after the manager has exited.

Does not alter Data/ or any pilot recordings. Every update is verified twice.
"""
import datetime
import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from update_crypto import validate_bundle,load_trusted_keys,UpdateError,safe_app_member


def digest(x):return hashlib.sha256(x).hexdigest()

def hidden_child_flags():
    """Never flash a console from a windowed Launcher on Windows."""
    return getattr(subprocess,'CREATE_NO_WINDOW',0) if os.name=='nt' else 0

def atomic_write(path,data):
    path=pathlib.Path(path); path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_name(path.name+'.'+uuid.uuid4().hex+'.tmp')
    try:
        with tmp.open('wb') as f:f.write(data);f.flush();os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:tmp.unlink(missing_ok=True)

class ExclusiveLock:
    def __init__(self,base,timeout=15):self.path=base/'manager.lock';self.file=None;self.timeout=timeout
    def __enter__(self):
        self.path.parent.mkdir(parents=True,exist_ok=True)
        limit=time.monotonic()+self.timeout
        while time.monotonic()<limit:
            self.file=self.path.open('a+b');f=self.file;f.seek(0);f.write(b'0');f.flush();f.seek(0)
            try:
                if os.name=='nt':
                    import msvcrt
                    msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
                else:
                    import fcntl
                    fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
                return self
            except OSError:
                f.close();self.file=None;time.sleep(.2)
        raise UpdateError('Менеджер или игра ещё используют файлы. Установка отменена.')
    def __exit__(self,exc_type,exc,tb):
        f=self.file
        if f:
            if os.name=='nt':
                import msvcrt
                f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
            else:
                import fcntl
                fcntl.flock(f,fcntl.LOCK_UN)
            f.close()


def verify_code_folder(folder):
    try:
        m=json.loads((folder/'manifest.json').read_text(encoding='utf-8'))
        if set(m)!={'version','legacy','entry','hashes'} or m['legacy']:raise ValueError('manifest')
        expected='production_bootstrap_090.py' if m['version'].startswith('0.9.') else 'race.py'
        if m['version'].startswith('0.9.'):
            v=json.loads((folder/'version.json').read_text(encoding='utf-8'))
            if v.get('version')!=m['version']:raise ValueError('version')
            entry=v.get('launcher_entry',expected)
            if entry not in ('production_bootstrap_090.py','race.py'):raise ValueError('entrypoint')
            expected=entry
            if expected=='race.py' and 'production_bootstrap_090.py' not in m['hashes']:
                raise ValueError('missing integrated host')
        if m['entry']!=expected or expected not in m['hashes']:raise ValueError('entrypoint')
        for name,h in m['hashes'].items():
            if not safe_app_member(name) or (folder/name).is_symlink() or digest((folder/name).read_bytes())!=h:raise ValueError('hash')
        return m
    except (OSError,ValueError,KeyError,TypeError) as e:raise UpdateError('Старая версия повреждена, отменяем обновление') from e


def verify_present(base):
    try:
        key=(base/'active-version.txt').read_text(encoding='utf-8').strip()
        if len(key)!=20 or any(x not in 'abcdef0123456789' for x in key):raise ValueError('key')
        verify_code_folder(base/'versions'/key)
        return key
    except (ValueError,OSError) as e:raise UpdateError('Основная установленная версия повреждена') from e


def backup_copy(base, old_key):
    b=base/'update-backups'/datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    b.mkdir(parents=True,exist_ok=False)
    for name in ('manager.py','update_center.py','update_worker.py','update_crypto.py','release_history.json'):
        src=base/name
        if src.exists():shutil.copy2(src,b/name)
    (b/'active-version.txt').write_text(old_key,encoding='utf-8')
    return b


def prepare_new_version(base,verified,tag):
    files=verified['app_files'];hashes={name:digest(data) for name,data in files.items()}
    manifest=json.loads(files['version.json'])
    if manifest.get('version')!=tag[1:]:
        raise UpdateError('Versioned updater source mismatch')
    default_entry='production_bootstrap_090.py' if tag.startswith('v0.9.') else 'race.py'
    entry=manifest.get('launcher_entry',default_entry)
    if entry not in ('race.py','production_bootstrap_090.py'):
        raise UpdateError('Invalid verified launch entry')
    if entry=='race.py' and tag.startswith('v0.9.') and 'production_bootstrap_090.py' not in files:
        raise UpdateError('Integrated bootstrap missing')
    key=digest(json.dumps(hashes,sort_keys=True).encode())[:20]
    folder=base/'versions'/key
    if folder.exists():
        existing=verify_code_folder(folder)
        if existing['version']!=tag[1:] or existing['hashes']!=hashes:raise UpdateError('Обнаружен конфликт версии')
        return key
    (base/'versions').mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.are-code-',dir=base/'versions') as td:
        p=pathlib.Path(td)/'stage';p.mkdir()
        for name,bytes_ in files.items():
            target=p/name
            target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes(bytes_)
        (p/'manifest.json').write_text(json.dumps({'version':tag[1:],'legacy':False,'entry':entry,'hashes':hashes}),encoding='utf8')
        verify_code_folder(p)
        p.rename(folder)
    return key


def selftest_manager(base):
    command=([sys.executable,'--manager-healthcheck'] if getattr(sys,'frozen',False)
             else [sys.executable,str(base/'manager.py'),'--healthcheck'])
    r=subprocess.run(command,cwd=base,capture_output=True,timeout=25,
                     creationflags=hidden_child_flags())
    if r.returncode:raise UpdateError('Обновлённый менеджер не прошёл контроль запуска')


def apply(base,bundle,manifest,tag):
    base=pathlib.Path(base);keys=load_trusted_keys(base/'update_trust.json')
    verified=validate_bundle(bundle,manifest.read_bytes(),keys,tag)
    with ExclusiveLock(base):
        # Downloaded files are checked again after taking the lock.
        verified=validate_bundle(bundle,manifest.read_bytes(),keys,tag)
        old=verify_present(base)
        old_version=json.loads((base/'versions'/old/'version.json').read_text(encoding='utf-8'))
        if old_version.get('data_schema',1)!=1:raise UpdateError('Формат данных требует ручного переноса')
        from update_center import version
        if version(tag)<=version(old_version['version']):raise UpdateError('Версия обновления не новее установленной')
        new=prepare_new_version(base,verified,tag)
        backup=backup_copy(base,old)
        try:
            for name,data in verified['manager_files'].items():
                atomic_write(base/name,data)
            selftest_manager(base)
            atomic_write(base/'active-version.txt',new.encode())
            meta={'from':old,'to':new,'tag':tag,'backup':str(backup),'applied':datetime.datetime.now(datetime.timezone.utc).isoformat(),'rolled_back':False}
            atomic_write(backup/'update.json',json.dumps(meta,ensure_ascii=False,indent=2).encode())
        except Exception:
            for name in ('manager.py','update_center.py','update_worker.py','update_crypto.py','release_history.json'):
                orig=backup/name
                if orig.exists():atomic_write(base/name,orig.read_bytes())
                else:(base/name).unlink(missing_ok=True)
            atomic_write(base/'active-version.txt',old.encode())
            raise
        return {'tag':tag,'backup':str(backup)}



def repair_manager_only(base, bundle, manifest, tag):
    """Replace a legacy manager from the SAME signed app release, without
    touching active app version, profiles or recordings.

    A normal apply() deliberately rejects same-version installations. That
    protects app updates but must not prevent repairing an old manager.
    """
    base=pathlib.Path(base)
    keys=load_trusted_keys(base/'update_trust.json')
    verified=validate_bundle(bundle,manifest.read_bytes(),keys,tag)
    with ExclusiveLock(base):
        verified=validate_bundle(bundle,manifest.read_bytes(),keys,tag)
        active=verify_present(base)
        version=json.loads((base/'versions'/active/'version.json').read_text(encoding='utf-8'))
        if tag != 'v'+version['version'] or version.get('data_schema',1)!=1:
            raise UpdateError('Ремонт менеджера разрешён только для текущей версии приложения')
        from update_center import version as parse_version
        if parse_version(tag)<(0,8,4):
            raise UpdateError('Старая версия не поддерживает безопасный ремонт менеджера')
        if not verified.get('manager_files'):
            raise UpdateError('Подписанный пакет не содержит менеджер')
        backup=backup_copy(base,active)
        try:
            for name,data in verified['manager_files'].items():
                atomic_write(base/name,data)
            selftest_manager(base)
            # Must NOT call prepare_new_version or touch active-version.txt.
            if verify_present(base)!=active:
                raise UpdateError('Активная версия изменилась при ремонте менеджера')
            meta={'from':active,'to':active,'tag':tag,
                  'kind':'manager-only-repair','backup':str(backup),
                  'applied':datetime.datetime.now(datetime.timezone.utc).isoformat(),
                  'rolled_back':False}
            atomic_write(backup/'update.json',
                         json.dumps(meta,ensure_ascii=False,indent=2).encode())
        except Exception:
            for name in ('manager.py','update_center.py','update_worker.py',
                         'update_crypto.py','release_history.json'):
                orig=backup/name
                if orig.exists():
                    atomic_write(base/name,orig.read_bytes())
                else:
                    (base/name).unlink(missing_ok=True)
            # active-version remains exactly the same; restore nevertheless
            # if a concurrent or external process altered it.
            atomic_write(base/'active-version.txt',active.encode())
            raise
        return {'tag':tag,'backup':str(backup),'manager_only':True}


def rollback(base):
    base=pathlib.Path(base)
    with ExclusiveLock(base):
        current=verify_present(base)
        root=base/'update-backups'
        if not root.is_dir():raise UpdateError('Нет резервной копии для отката')
        backups=sorted([p for p in root.iterdir() if p.is_dir()],reverse=True)
        for folder in backups:
            info=folder/'update.json'
            if not info.exists():continue
            d=json.loads(info.read_text(encoding='utf8'))
            if d.get('rolled_back') or d.get('to')!=current:continue
            old=d['from'];verify_code_folder(base/'versions'/old)
            originals={name:(folder/name).read_bytes() for name in ('manager.py','update_center.py','update_worker.py','update_crypto.py','release_history.json') if (folder/name).exists()}
            for name,data in originals.items():atomic_write(base/name,data)
            selftest_manager(base)
            atomic_write(base/'active-version.txt',old.encode())
            d['rolled_back']=True
            atomic_write(info,json.dumps(d,ensure_ascii=False,indent=2).encode())
            return old
        raise UpdateError('Для текущей версии нет доступного отката')


def run():
    args=sys.argv[1:]
    if len(args)<2 or args[0] not in ('--apply','--rollback'):return 2
    base=pathlib.Path(args[1]);status=base/'update_status.json'
    try:
        if args[0]=='--apply':
            if len(args)!=5:raise UpdateError('Неверная команда установщика')
            result=apply(base,pathlib.Path(args[2]),pathlib.Path(args[3]),args[4])
            message='Установлена '+result['tag']
        else:
            rollback(base);message='Предыдущая версия восстановлена'
        atomic_write(status,json.dumps({'ok':True,'message':message},ensure_ascii=False).encode())
    except Exception as e:
        atomic_write(status,json.dumps({'ok':False,'message':str(e)},ensure_ascii=False).encode())
    finally:
        try:
            command=([sys.executable] if getattr(sys,'frozen',False)
                     else [sys.executable,str(base/'manager.py')])
            subprocess.Popen(command,cwd=base,creationflags=hidden_child_flags())
        except Exception:pass
    return 0

if __name__=='__main__':sys.exit(run())
