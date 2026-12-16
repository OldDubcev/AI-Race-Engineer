import re,datetime,sqlite3,contextlib,os,sys,pathlib,zipfile,json,hashlib,shutil,tempfile,subprocess,tkinter as tk,threading,queue
from tkinter import messagebox,filedialog
from update_center import find_update,stage_download
from update_crypto import safe_app_member
LAUNCHER_VERSION='1.8.0'  # Signed manager source compatibility; NOT the frozen Launcher EXE version
BASE=pathlib.Path(os.environ.get('LOCALAPPDATA',str(pathlib.Path.home())))/'AI Race Engineer'
LIB=BASE/'versions'; DATA=BASE/'Data'; ACTIVE=BASE/'active-version.txt'

def frozen_launcher_version(version_api=None):
    """Read the actual running Windows EXE's numeric VERSIONINFO.

    This is distinct from LAUNCHER_VERSION: that constant describes the
    signed manager source and must remain compatible with launcher_host.py.
    Never read the application version, Python interpreter or a manifest
    describing a different Launcher binary.
    """
    if os.name != 'nt' or not getattr(sys, 'frozen', False):
        return None
    try:
        import ctypes

        class FixedFileInfo(ctypes.Structure):
            _fields_ = [(name, ctypes.c_uint32) for name in (
                'dwSignature', 'dwStrucVersion', 'dwFileVersionMS',
                'dwFileVersionLS', 'dwProductVersionMS', 'dwProductVersionLS',
                'dwFileFlagsMask', 'dwFileFlags', 'dwFileOS', 'dwFileType',
                'dwFileSubtype', 'dwFileDateMS', 'dwFileDateLS',
            )]

        api = version_api if version_api is not None else ctypes.WinDLL(
            'version', use_last_error=True)
        size_fn = api.GetFileVersionInfoSizeW
        size_fn.argtypes = [ctypes.c_wchar_p, ctypes.c_void_p]
        size_fn.restype = ctypes.c_uint32
        size = size_fn(sys.executable, None)
        if not (0 < size <= 1024 * 1024):
            return None

        read_fn = api.GetFileVersionInfoW
        read_fn.argtypes = [ctypes.c_wchar_p, ctypes.c_uint32,
                            ctypes.c_uint32, ctypes.c_void_p]
        read_fn.restype = ctypes.c_int
        blob = ctypes.create_string_buffer(size)
        if not read_fn(sys.executable, 0, size, blob):
            return None

        query_fn = api.VerQueryValueW
        query_fn.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p,
                             ctypes.POINTER(ctypes.c_void_p),
                             ctypes.POINTER(ctypes.c_uint32)]
        query_fn.restype = ctypes.c_int
        ptr = ctypes.c_void_p()
        length = ctypes.c_uint32()
        if not query_fn(blob, '\\', ctypes.byref(ptr), ctypes.byref(length)):
            return None
        if not ptr.value or length.value < ctypes.sizeof(FixedFileInfo):
            return None
        info = ctypes.cast(ptr, ctypes.POINTER(FixedFileInfo)).contents
        if info.dwSignature != 0xFEEF04BD:
            return None
        parts = (info.dwFileVersionMS >> 16,
                 info.dwFileVersionMS & 0xFFFF,
                 info.dwFileVersionLS >> 16,
                 info.dwFileVersionLS & 0xFFFF)
        if not any(parts):
            return None
        return '.'.join(map(str, parts if parts[3] else parts[:3]))
    except (AttributeError, ImportError, OSError, TypeError, ValueError, OverflowError):
        return None


def launcher_version_label():
    if not getattr(sys, 'frozen', False):
        return 'Launcher (разработка)'
    version = frozen_launcher_version()
    return 'Launcher v' + version if version else 'Launcher (версия EXE недоступна)'

def digest(b): return hashlib.sha256(b).hexdigest()

def hidden_child_flags():
    """Never flash a console from a windowed Launcher on Windows."""
    return getattr(subprocess,'CREATE_NO_WINDOW',0) if os.name=='nt' else 0
def safe_legacy_member(n):
    return isinstance(n,str) and 1<=len(n)<=120 and pathlib.Path(n).name==n and all(x not in n for x in ('/', '\\', '..', ':', '\x00'))
def add(files,version,legacy=False):
    if not files or any(not (safe_legacy_member(n) if legacy else safe_app_member(n)) for n in files): raise ValueError('Недопустимые имена файлов')
    entry=('production_bootstrap_090.py' if version.startswith('0.9.') and 'production_bootstrap_090.py' in files
           else 'race.py' if 'race.py' in files else 'telemetry.py')
    if entry not in files: raise ValueError('Нет точки запуска')
    if version.startswith('0.9.') and entry!='production_bootstrap_090.py':
        raise ValueError('0.9 требует интегрированную точку запуска')
    for n,b in files.items():
        if n.endswith('.py'): compile(b,n,'exec')
    hashes={n:digest(b) for n,b in files.items()}; key=digest(json.dumps(hashes,sort_keys=True).encode())[:20]
    LIB.mkdir(parents=True,exist_ok=True); dest=LIB/key
    if not dest.exists():
        with tempfile.TemporaryDirectory(dir=LIB) as td:
            p=pathlib.Path(td)/'stage'; p.mkdir()
            for n,b in files.items():
                dst=p/n;dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes(b)
            (p/'manifest.json').write_text(json.dumps(dict(version=version,legacy=legacy,entry=entry,hashes=hashes)),encoding='utf-8'); p.rename(dest)
    verify(dest); return key
def verify(p):
    m=json.loads((p/'manifest.json').read_text(encoding='utf-8'))
    for n,h in m['hashes'].items():
        if not (safe_legacy_member(n) if m.get('legacy') else safe_app_member(n)) or (p/n).is_symlink() or digest((p/n).read_bytes())!=h: raise ValueError('Повреждён файл: '+n)
    return m
def package(path):
    with zipfile.ZipFile(path) as z:
        m=json.loads(z.read('version.json')); names=set(m['sha256'])
        if m['product']!='AI Race Engineer' or set(z.namelist())!=names|{'version.json'} or len(z.namelist())!=len(names)+1: raise ValueError('Неверный пакет')
        f={n:z.read(n) for n in names}
        if any(digest(b)!=m['sha256'][n] for n,b in f.items()): raise ValueError('Контрольная сумма не совпадает')
        f['version.json']=z.read('version.json'); return add(f,m['version'])
def activate(key):
    m=verify(LIB/key)
    if m['legacy'] or schema(key)!=1: raise ValueError('Несовместимая версия: только отдельный запуск')
    tmp=ACTIVE.with_suffix('.tmp'); tmp.write_text(key); tmp.replace(ACTIVE)
def migrate():
    for name in ('app','previous'):
        p=BASE/name
        if (p/'version.json').exists():
            m=json.loads((p/'version.json').read_text(encoding='utf-8')); f={n:(p/n).read_bytes() for n in m['sha256']}
            if any(digest(b)!=m['sha256'][n] for n,b in f.items()): raise ValueError('Повреждена установленная версия '+name)
            f['version.json']=(p/'version.json').read_bytes(); key=add(f,m['version'])
            if name=='app' and not ACTIVE.exists(): activate(key)
def launch(key):
    p=LIB/key; m=verify(p); work=BASE/'runs'/key; work.mkdir(parents=True,exist_ok=True)
    for n in m['hashes']:
        dst=work/n;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p/n,dst)
    env=os.environ.copy()
    if m['legacy'] or key!=ACTIVE.read_text().strip(): env['LOCALAPPDATA']=str(BASE/'isolated'/key)
    log('Запуск '+m['version'])
    if getattr(sys,'frozen',False):
        env['ARE_LAUNCHER_BASE']=str(BASE)
        return subprocess.call([sys.executable,'--run-version',key],cwd=work,env=env,
                               creationflags=hidden_child_flags())
    return subprocess.call([sys.executable,str(work/m['entry'])],cwd=work,env=env,
                           creationflags=hidden_child_flags())

def schema(key):
    p=LIB/key; m=verify(p)
    if m['legacy']: return None
    v=json.loads((p/'version.json').read_text(encoding='utf-8'))
    if (v['version'] in ('0.3.0 Acceptance','0.3.0 Acceptance Build 2','0.3.0 Acceptance Build 3','0.3.0 Acceptance Build 4') or re.fullmatch(r'0\.(?:4|5|6|7|8|9|[1-9]\d)\.\d+',v['version'])) and v.get('data_schema',1)==1: return 1
    return None

def log(msg):
    with (BASE/'operations.log').open('a',encoding='utf-8') as f: f.write(datetime.datetime.now().isoformat(timespec='seconds')+' '+msg+'\n')

def display(v):
    mapped={"0.3.0 Acceptance":"v0.3.0","0.3.0 Acceptance Build 2":"v0.3.1","0.3.0 Acceptance Build 3":"v0.3.2","0.3.0 Acceptance Build 4":"v0.3.3"}.get(v,v)
    return 'v'+mapped if re.fullmatch(r'(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)',mapped) else mapped

def sortkey(v):
    v=display(v)
    nums=tuple(int(x) for x in re.findall(r'\d+',v))
    return nums+(0,)*(5-len(nums))

@contextlib.contextmanager
def lock():
    BASE.mkdir(parents=True,exist_ok=True)
    with (BASE/'manager.lock').open('a+b') as f:
        f.seek(0); f.write(b'0'); f.flush(); f.seek(0)
        if os.name=='nt':
            import msvcrt
            try: msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
            except OSError: raise ValueError('Менеджер или инженер уже запущен')
        else:
            import fcntl
            fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        yield

def shortcut():
    if os.name!='nt': raise ValueError('Ярлык доступен только в Windows')
    env=os.environ.copy()
    # The desktop shortcut must point to THIS frozen launcher, not a stale
    # extracted EXE or the Python interpreter. No shell interpolation of paths.
    env['ARE_LAUNCH']=sys.executable if getattr(sys,'frozen',False) else str(BASE/'LAUNCH.bat')
    env['ARE_LAUNCH_ICON']=env['ARE_LAUNCH']+',0' if getattr(sys,'frozen',False) else ''
    script=("$ErrorActionPreference='Stop'; "
            "$target=$env:ARE_LAUNCH; "
            "if (-not (Test-Path -LiteralPath $target -PathType Leaf)) { throw 'Launcher target not found' }; "
            "$w=New-Object -ComObject WScript.Shell; "
            "$d=[Environment]::GetFolderPath('DesktopDirectory'); "
            "$s=$w.CreateShortcut((Join-Path $d 'AI Race Engineer.lnk')); "
            "$s.TargetPath=$target; "
            "$s.WorkingDirectory=Split-Path -Parent $target; "
            "if ($env:ARE_LAUNCH_ICON) { $s.IconLocation=$env:ARE_LAUNCH_ICON }; "
            "$s.Save(); "
            "$check=$w.CreateShortcut((Join-Path $d 'AI Race Engineer.lnk')); "
            "if ($check.TargetPath -ne $target) { throw 'Shortcut target mismatch' }")
    # PowerShell, unlike gh.exe, previously lacked console suppression.
    flags=getattr(subprocess,'CREATE_NO_WINDOW',0) if os.name=='nt' else 0
    subprocess.run(['powershell.exe','-NoProfile','-NonInteractive',
                    '-WindowStyle','Hidden','-Command',script],
                   env=env,check=True,creationflags=flags)
    log('Ярлык восстановлен')

def health():
    lines=[]
    for p in LIB.iterdir():
        if not p.is_dir(): continue
        try: lines.append('OK: '+verify(p)['version'])
        except Exception as e: lines.append('ОШИБКА: '+p.name+' '+str(e))
    for p in (DATA/'recordings').glob('*.sqlite'):
        try:
            with sqlite3.connect(p.resolve().as_uri()+'?mode=ro',uri=True) as db:
                check=db.execute('pragma quick_check').fetchall(); n=db.execute('select count(*) from snapshots').fetchone()[0]; db.execute('select t,b from packets limit 1')
            lines.append(('OK' if check==[('ok',)] else 'ОШИБКА')+': '+p.name+' / '+str(n)+' кадров')
        except Exception as e: lines.append('ОШИБКА базы: '+p.name+' '+str(e))
    lines.append('Свободно: '+str(shutil.disk_usage(BASE).free//2**30)+' ГиБ')
    lines.append('Изоляция: отдельные каталоги, не системная песочница. Миграции схем не реализованы.')
    return '\n'.join(lines)

def release_notes(key):
    p=LIB/key; m=verify(p); v=m['version']; notes={}
    if (BASE/'release_history.json').exists(): notes=json.loads((BASE/'release_history.json').read_text(encoding='utf-8'))
    if not m['legacy']:
        meta=json.loads((p/'version.json').read_text(encoding='utf-8'))
        if isinstance(meta.get('release_notes'),str): return display(v)+'\n\n'+meta['release_notes']
    return display(v)+'\n\n'+notes.get(v,'Паспорт релиза отсутствует. Изменения не подтверждены.')

def main():
    migrate(); root=tk.Tk(); root.title('AI Race Engineer — Launcher'); root.geometry('860x840'); root.configure(bg='#101722'); rows=[]
    def label(t): return tk.Label(root,text=t,bg='#101722',fg='#e4edff')
    title=label(''); title.config(font=('Segoe UI',18)); title.pack(pady=12)
    label(launcher_version_label()+'   •   Основная версия приложения — общее хранилище').pack()
    def safe(fn):
        try: fn()
        except Exception as e: messagebox.showerror('Операция остановлена',str(e)); log('Ошибка: '+str(e))
    def button(t,f): tk.Button(root,text=t,command=lambda:safe(f),bg='#24477f',fg='white',width=46).pack(pady=3)
    def run(key):
        root.withdraw()
        try: code=launch(key)
        finally: root.deiconify()
        if code: raise ValueError('Код завершения: '+str(code))
    def active(): return ACTIVE.read_text().strip()
    button('Запустить AI Race Engineer',lambda:run(active()))
    def update():
        p=filedialog.askopenfilename(filetypes=[('Обновление','*.areupdate')]);
        if p:
            key=package(p); activate(key); log('Обновление '+verify(LIB/key)['version']); refresh()
    button('Установить обновление из файла',update)
    online_status=tk.StringVar(value='GitHub: проверка обновлений при запуске…')
    tk.Label(root,textvariable=online_status,bg='#101722',fg='#85b6ff').pack(pady=3)
    online_events=queue.Queue()
    busy={'value':False}
    def start_worker(action, automatic=False):
        if busy['value']:return
        busy['value']=True
        def task():
            try:
                if action=='check':
                    current=display(verify(LIB/ACTIVE.read_text().strip())['version'])
                    from update_center import find_update
                    result=find_update(current,'stable')
                    online_events.put(('found',result))
                else:
                    assert action=='download'
                    pkg,mf=stage_download(available['release']['tag'],BASE)
                    online_events.put(('prepared',(pkg,mf,available['release']['tag'])))
            except Exception as e:online_events.put(('error-auto' if automatic else 'error',str(e)))
        threading.Thread(target=task,daemon=True).start()
        online_status.set('GitHub: проверка...' if action=='check' else 'GitHub: скачивание и проверка подписи...')
    poll_task={'id':None}
    closing={'value':False}
    def shutdown():
        if closing['value']:return
        closing['value']=True
        task_id=poll_task['id']
        if task_id is not None:
            try:root.after_cancel(task_id)
            except tk.TclError:pass
            poll_task['id']=None
        try:root.destroy()
        except tk.TclError:pass
    root.protocol('WM_DELETE_WINDOW',shutdown)
    def spawn_worker(*args):
        worker=BASE/'update_worker.py'
        if not worker.exists():raise ValueError('Не найден независимый установщик')
        command=([sys.executable,'--update-worker',*map(str,args)]
                 if getattr(sys,'frozen',False)
                 else [sys.executable,str(worker),*map(str,args)])
        subprocess.Popen(command,cwd=BASE,creationflags=hidden_child_flags())
        shutdown()  # Releases manager.lock; independent worker performs the swap.
    available={'release':None}
    def poll_online():
        if closing['value']:return
        try:
            while True:
                kind,data=online_events.get_nowait();busy['value']=False
                if kind in ('error','error-auto'):
                    online_status.set('GitHub: проверка недоступна — можно попробовать вручную')
                    if kind=='error':messagebox.showerror('Онлайн-обновления',data)
                elif kind=='found':
                    if data is None:online_status.set('Установлена последняя стабильная версия')
                    else:
                        available['release']=data
                        online_status.set('Доступно обновление '+data['tag'])
                        about=str(data.get('notes',''))[:1800]
                        if messagebox.askyesno('Новая версия '+data['tag'],
                            'Найден релиз '+data['tag']+'\n\n'+about+'\n\nСкачать, проверить подпись и установить?'):
                            start_worker('download')
                elif kind=='prepared':
                    pkg,mf,tag=data
                    online_status.set('Подпись проверена. Перезапуск для установки '+tag)
                    spawn_worker('--apply',BASE,pkg,mf,tag)
                    return  # The root was destroyed; no callbacks may touch it.
        except queue.Empty:pass
        if not closing['value']:
            try:poll_task['id']=root.after(160,poll_online)
            except tk.TclError:pass
    button('Проверить наличие обновлений (GitHub)',lambda:start_worker('check'))
    button('Откатить последнее онлайн-обновление',lambda:spawn_worker('--rollback',BASE))
    poll_task['id']=root.after(160,poll_online)
    root.after(1000,lambda:start_worker('check',automatic=True))
    status=BASE/'update_status.json'
    if status.exists():
        try:
            event=json.loads(status.read_text(encoding='utf-8'))
            root.after(450,lambda:messagebox.showinfo('Обновление',event.get('message')) if event.get('ok') else messagebox.showerror('Обновление',event.get('message')))
        except (ValueError,OSError):pass
        status.unlink(missing_ok=True)

    label('Архив версий — отдельный запуск').pack(pady=6)
    box=tk.Listbox(root,height=11,bg='#182334',fg='white',selectbackground='#345b99'); box.pack(fill='x',padx=18)
    def refresh():
        rows.clear(); box.delete(0,'end'); title.config(text=display(verify(LIB/active())['version']))
        entries=[]
        for p in LIB.iterdir():
            if not p.is_dir() or p.name==active(): continue
            try: entries.append((p.name,verify(p)['version']))
            except Exception as e: log('Повреждённая версия '+p.name+': '+str(e))
        for key,v in sorted(entries,key=lambda x:sortkey(x[1]),reverse=True): rows.append(key); box.insert('end',display(v))
    def selected():
        if not box.curselection(): raise ValueError('Выберите архивную версию')
        return rows[box.curselection()[0]]
    button('История изменений основной версии',lambda:messagebox.showinfo('История изменений',release_notes(active())))
    button('История изменений выбранной версии',lambda:messagebox.showinfo('История изменений',release_notes(selected())))
    button('Запустить архивную версию отдельно',lambda:run(selected()))
    def promote():
        key=selected()
        if schema(key)!=1: raise ValueError('Совместимость не подтверждена. Только отдельный запуск.')
        if messagebox.askyesno('Смена основной версии','Использовать общее хранилище с выбранной сборкой?'):
            activate(key); log('Смена основной версии '+verify(LIB/key)['version']); refresh()
    button('Назначить совместимую версию основной',promote)
    button('Диагностика файлов и записей',lambda:messagebox.showinfo('Диагностика',health()))
    def report():
        p=filedialog.asksaveasfilename(defaultextension='.txt',initialfile='ARE_diagnostics.txt')
        if p: pathlib.Path(p).write_text(health()+'\n\nЖурнал:\n'+((BASE/'operations.log').read_text(encoding='utf-8') if (BASE/'operations.log').exists() else ''),encoding='utf-8')
    button('Экспорт диагностического отчёта',report)
    button('Восстановить ярлык рабочего стола',shortcut)
    button('Журнал операций',lambda:messagebox.showinfo('Журнал', (BASE/'operations.log').read_text(encoding='utf-8')[-5000:] if (BASE/'operations.log').exists() else 'Пусто'))
    box.bind('<Double-Button-1>',lambda e:safe(lambda:run(selected())))
    root.bind('<Return>',lambda e:safe(lambda:run(active())))
    refresh(); root.mainloop()
if __name__=='__main__':
    try:
        if len(sys.argv)>1 and sys.argv[1]=='--healthcheck':
            assert callable(main) and callable(package) and callable(activate)
            print('HEALTH_OK')
            sys.exit(0)
        with lock(): main()
    except Exception as e:
        root=tk.Tk(); root.withdraw(); messagebox.showerror('AI Race Engineer',str(e)); root.destroy()
