"""Frozen Windows launcher host; bootstrap verified signed manager/application.

The host embeds only runtime, trusted public key and client bootstrap code.
Installed manager/app scripts are checked and loaded from LOCALAPPDATA.
No user data is embedded in the binary or touched by --healthcheck.
"""
import json
import os
import pathlib
import re
import runpy
import sys
import tkinter as tk
from tkinter import messagebox

BASE=pathlib.Path(os.environ.get(
    'ARE_LAUNCHER_BASE',
    str(pathlib.Path(os.environ.get('LOCALAPPDATA',str(pathlib.Path.home())))
        / 'AI Race Engineer')))


def packaged_source(filename):
    """PyInstaller stores bootstrap assets below its extraction/data root."""
    root=pathlib.Path(getattr(sys,'_MEIPASS',pathlib.Path(__file__).resolve().parent))
    return root / 'bootstrap' / filename


def _installed_modules():
    """Never use frozen bootstrap's cached updater for installed manager code."""
    for module in ('manager','update_center','update_crypto','update_worker'):
        sys.modules.pop(module,None)
    root=str(BASE)
    if root not in sys.path:
        sys.path.insert(0,root)


def _execute(path, argv):
    oldargv=sys.argv
    previous=sys.path[:]
    try:
        sys.argv=[str(path),*argv]
        root=str(path.parent)
        if root in sys.path:
            sys.path.remove(root)
        sys.path.insert(0,root)
        return runpy.run_path(str(path),run_name='__main__')
    finally:
        sys.argv=oldargv
        sys.path[:]=previous


def _bootstrap():
    """First install validates Ed25519 signed bundle before trusting code."""
    BASE.mkdir(parents=True,exist_ok=True)
    trusted=BASE/'update_trust.json'
    if not trusted.exists():
        supplied=packaged_source('release-public.json')
        key=json.loads(supplied.read_text(encoding='utf-8'))
        if set(key)!={'primary'}:
            raise RuntimeError('Отсутствует правильный ключ доверия лаунчера')
        # Public trust anchor is shipped inside the downloaded frozen launcher.
        from update_worker import atomic_write
        atomic_write(trusted,supplied.read_bytes())
    # First launch requires authorized private GitHub access. Never silently
    # create a dummy user profile or copy personal SQLite between machines.
    from update_center import find_update,stage_download
    from update_crypto import validate_bundle,load_trusted_keys
    from update_worker import prepare_new_version,atomic_write
    available=find_update('0.0.0')
    if available is None:
        raise RuntimeError('Не найден подписанный релиз приложения для установки')
    archive,manifest=stage_download(available['tag'],BASE)
    verified=validate_bundle(archive,manifest.read_bytes(),
                             load_trusted_keys(trusted),available['tag'])
    key=prepare_new_version(BASE,verified,available['tag'])
    # Source modules are signed by the release public key.
    for name,payload in verified['manager_files'].items():
        atomic_write(BASE/name,payload)
    atomic_write(BASE/'active-version.txt',key.encode('ascii'))


def _enhance_signed_manager_ui(root):
    """Provide native frozen-host controls without changing signed manager.py.

    Launcher 1.8.3 has its own update identity; already-installed signed
    0.9.0 managers legitimately carry the historical 1.8.0 source version.
    Patch display ONLY; never execute modified unsigned manager source.
    """
    version = _launcher_183_identity()
    if not version or not root.winfo_exists():
        return
    root.title("AI Race Engineer — Launcher")
    def cleanup_managed_history():
        # The manager has already mounted its main window. Never remove
        # manually installed EXEs or archived ARE application versions.
        try:
            from launcher_binary_update import prune_verified_launcher_history
            prune_verified_launcher_history(BASE / "launcher-runtimes", sys.executable)
        except (OSError, ValueError):
            pass
    root.after(1600, cleanup_managed_history)
    children = root.winfo_children()
    for widget in children:
        if isinstance(widget, tk.Label):
            try:
                line = widget.cget("text")
                if isinstance(line, str) and line.startswith("Launcher v") and \
                        "Основная версия приложения" in line:
                    widget.configure(text="Launcher v" + version + "   •   " +
                                     "Основная версия приложения — общее хранилище")
                    break
            except tk.TclError:
                pass
    button = tk.Button(
        root, text="Проверить обновления Launcher",
        bg="#294a7f", fg="white", activebackground="#345b99",
        activeforeground="white", relief="flat", borderwidth=0,
        font=("Segoe UI", 9),
        command=lambda: _spawn_launcher_update_check(manual=True),
    )
    if children:
        button.pack(before=children[0], pady=(7, 2), ipadx=14, ipady=3)
    else:
        button.pack(pady=(7, 2), ipadx=14, ipady=3)


def _run_manager(args):
    _installed_modules()
    path=BASE/'manager.py'
    if not path.is_file():
        raise RuntimeError('Не найден обновлённый Launcher. Проверьте установку.')
    if args or _launcher_183_identity() is None:
        return _execute(path, args)
    # Frozen host owns the binary updater UI. Temporarily decorate the
    # already trusted Tk root created by signed manager.py; no on-disk source
    # is rewritten or resignature bypassed. All callbacks stay on Tk thread.
    original_tk = tk.Tk
    def host_tk(*values, **options):
        root = original_tk(*values, **options)
        root.after(80, lambda: _enhance_signed_manager_ui(root))
        return root
    tk.Tk = host_tk
    try:
        return _execute(path, args)
    finally:
        tk.Tk = original_tk


def _run_version(key, healthcheck=False):
    """Preserve historical Launcher 1.8.x entrypoint compatibility."""
    return _run_version_core(key,healthcheck=healthcheck)


def _run_version_core(key, healthcheck=False, probe=None):
    if not re.fullmatch('[a-f0-9]{20}',key or ''):
        raise RuntimeError('Некорректный ключ версии')
    original_data_root=os.environ.get('LOCALAPPDATA')
    try:
        # Legacy apps may intentionally use a separate LOCALAPPDATA, but
        # launcher code/version metadata must always resolve in the real BASE.
        os.environ['LOCALAPPDATA']=str(BASE.parent)
        _installed_modules()
        from manager import verify,LIB
        folder=LIB/key
        metadata=verify(folder)
        entry=metadata['entry']
        script=folder/entry
        if not script.is_file():
            raise RuntimeError('Файл программы отсутствует')
    finally:
        if original_data_root is None:
            os.environ.pop('LOCALAPPDATA',None)
        else:
            os.environ['LOCALAPPDATA']=original_data_root
    # Versioned source modules live in versions/<key>, not in the Launcher
    # executable's PyInstaller import archive. Resolve sibling imports from
    # that verified version directory for the duration of the application.
    # _execute restores sys.path after the app returns.
    if probe is not None:
        # GUI/SQLite probes are allowed only inside isolated CI installations.
        # Never accidentally create or select real user profiles via CLI.
        runner=os.environ.get('RUNNER_TEMP')
        if os.environ.get('GITHUB_ACTIONS')!='true' or not runner or not os.environ.get('ARE_LAUNCHER_BASE'):
            raise RuntimeError('Launcher startup probe requires isolated CI')
        try:
            BASE.resolve().relative_to(pathlib.Path(runner).resolve())
        except ValueError as exc:
            raise RuntimeError('Launcher startup probe outside runner sandbox') from exc
    return _execute(script,['--healthcheck'] if healthcheck else [probe] if probe else [])


def _installed_manager_version():
    """Read display-version metadata without executing existing on-disk code."""
    source=(BASE/'manager.py').read_text(encoding='utf-8')
    match=re.search(r"(?m)^LAUNCHER_VERSION\s*=\s*['\"](\d+\.\d+\.\d+)['\"]",source)
    if not match:
        raise RuntimeError('Не удалось определить версию установленного менеджера. Данные не изменены.')
    return tuple(int(part) for part in match.group(1).split('.'))


def _repair_legacy_manager():
    """Opt-in repair of a legacy manager using the already-published signed v0.8.4 bundle.

    A new frozen Launcher host alone does not replace signed on-disk modules.
    Never bypass the manifest's minimum manager check or alter customer Data.
    """
    if _installed_manager_version() >= (1, 8, 0):
        return
    window = tk.Tk()
    window.withdraw()
    try:
        approved = messagebox.askyesno(
            'Launcher — восстановление менеджера',
            'Обнаружен старый менеджер Launcher 1.7.\\n\\n'
            'Для корректного обновления приложения нужно восстановить '
            'подписанные модули менеджера.\\n\\n'
            'Будет загружен официальный релиз v0.8.4 и проверена подпись '
            'Ed25519. Перед заменой файлов будет создана резервная копия. '
            'Данные профилей и записи гонок не затрагиваются.\\n\\n'
            'Восстановить совместимый менеджер? Установленная версия гонки не будет понижена.')
    finally:
        window.destroy()
    if not approved:
        # Keep the older installed manager usable when the user declines.
        return

    # These imports resolve to the frozen, verified bootstrap modules, not
    # to the old installed source. Never execute an unverified download.
    from update_center import stage_download
    from update_crypto import validate_bundle, load_trusted_keys
    from update_worker import apply, repair_manager_only, verify_present
    trusted = load_trusted_keys(packaged_source('release-public.json'))
    installed_trust = load_trusted_keys(BASE/'update_trust.json')
    if trusted != installed_trust:
        raise RuntimeError('Ключ доверия не соответствует встроенному. Обновление запрещено.')
    active=verify_present(BASE)
    version=json.loads((BASE/'versions'/active/'version.json').read_text(encoding='utf-8'))['version']
    from update_center import version as parse_version
    # An older application needs a genuine signed upgrade. A current app
    # (including v0.9.0) needs ONLY a signed manager repair: apply() correctly
    # rejects same-version installs, and we must not downgrade the app.
    same_version=parse_version(version)>=parse_version('0.8.4')
    tag='v'+version if same_version else 'v0.8.4'
    archive, manifest = stage_download(tag, BASE)
    validate_bundle(archive, manifest.read_bytes(), trusted, tag)
    if same_version:
        repair_manager_only(BASE, archive, manifest, tag)
    else:
        apply(BASE, archive, manifest, tag)
    if _installed_manager_version() < (1, 8, 0):
        raise RuntimeError('Новый менеджер не установлен. Проверьте резервную копию.')



def _launcher_183_identity():
    """Only a frozen 1.8.3+ host embeds this independent release identity.

    Old frozen launchers must not start a helper that their runtime cannot
    support. This metadata is not a signature; the actual downloaded archive
    still requires an Ed25519 verified manifest.
    """
    if not getattr(sys, "frozen", False):
        return None
    # Production binaries only: each new version ships a build-time identity
    # at the exact PyInstaller extraction path. Do not infer current version
    # from a mutable installed signed manager or from an arbitrary Data file.
    for version, schema, filename in (
        ("2.0.1", "ARE-LAUNCHER-200-v1", "launcher-201.json"),
        ("2.0.0", "ARE-LAUNCHER-200-v1", "launcher-200.json"),
        ("1.8.5", "ARE-LAUNCHER-184-v1", "launcher-185.json"),
        ("1.8.4", "ARE-LAUNCHER-184-v1", "launcher-184.json"),
        ("1.8.3", "ARE-LAUNCHER-183-v1", "launcher-183.json"),
    ):
        identity = packaged_source(filename)
        if not identity.is_file():
            continue
        try:
            data = json.loads(identity.read_text(encoding="utf-8"))
            if (data.get("schema") == schema
                    and data.get("launcher_version") == version
                    and data.get("launcher_tag") == "launcher-v" + version):
                return version
        except (OSError, ValueError, TypeError):
            continue
    return None


def _check_launcher_binary_update(manual=False):
    """Separate host-owned opt-in binary update, independent of signed manager.

    The second process checks public GitHub in the background; Tk is only
    created on its main thread to ask the owner. Network failure cannot block
    the normal manager, offline race launch or private user Data.
    """
    installed = _launcher_183_identity()
    if installed is None:
        return
    try:
        from launcher_binary_update import prepare_user_update
        window = {"root": None}
        def ask_user(version, notes):
            root = tk.Tk()
            root.withdraw()
            window["root"] = root
            try:
                return messagebox.askyesno(
                    "Обновление AI Race Launcher",
                    "Доступна версия Launcher v" + version + "\n\n" +
                    str(notes)[:1500] + "\n\n" +
                    "Скачать, проверить подпись и установить в отдельную папку?\n"
                    "Старый Launcher сохранится для отката.",
                    parent=root,
                )
            finally:
                root.destroy()
                window["root"] = None
        outcome = prepare_user_update(
            installed,
            packaged_source("release-public.json"),
            BASE / "launcher-runtimes",
            confirm=ask_user,
        )
        if outcome == "up-to-date" and manual:
            root = tk.Tk()
            root.withdraw()
            try:
                messagebox.showinfo(
                    "Обновление Launcher",
                    "Установлена последняя стабильная версия Launcher v" + installed,
                    parent=root,
                )
            finally:
                root.destroy()
        if outcome == "updated":
            root = tk.Tk()
            root.withdraw()
            try:
                messagebox.showinfo(
                    "Launcher обновлён",
                    "Новая подписанная версия Launcher подготовлена. "
                    "При следующем запуске используйте ярлык AI Race Engineer "
                    "на рабочем столе. Предыдущий Launcher сохранён.",
                    parent=root,
                )
            finally:
                root.destroy()
    except Exception:
        # Automatic check must never prevent offline use. A manual request,
        # unlike a silent background check, gets an actionable status.
        if manual:
            root = tk.Tk()
            root.withdraw()
            try:
                messagebox.showwarning(
                    "Проверка обновлений Launcher",
                    "Не удалось проверить обновления Launcher. Проверьте "
                    "соединение с интернетом и повторите попытку. "
                    "Установленная версия продолжает работать офлайн.",
                    parent=root,
                )
            finally:
                root.destroy()
        return


def _spawn_launcher_update_check(manual=False):
    """No Windows console, no update while healthcheck or offline-only tests."""
    if _launcher_183_identity() is None:
        return
    import subprocess
    command = [sys.executable, "--check-launcher-update-manual" if manual
               else "--check-launcher-update"]
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
    try:
        subprocess.Popen(
            command, cwd=os.path.dirname(sys.executable) or None,
            creationflags=flags,
            close_fds=True,
        )
    except OSError:
        pass



def _run_manager_v2():
    """Version 2 graphical shell over already signed manager operations."""
    from launcher_v2_bridge import SignedManagerBridge
    from launcher_v2_ui import open_launcher_v2
    bridge = SignedManagerBridge(sys.modules[__name__])
    with bridge._fn("lock")():
        bridge._fn("migrate")()
        root = tk.Tk()
        open_launcher_v2(
            root, bridge,
            pathlib.Path(getattr(sys, "_MEIPASS", pathlib.Path(__file__).parent)) / "assets",
        )
        root.mainloop()


def _probe_frozen_launcher_signed_manager_v2():
    """Real source-backed UI test: CI-sandbox only, no personal files."""
    if os.environ.get("GITHUB_ACTIONS") != "true" or not os.environ.get("RUNNER_TEMP"):
        raise RuntimeError("Signed manager v2 probe requires CI")
    if not os.environ.get("ARE_LAUNCHER_BASE"):
        raise RuntimeError("Signed manager v2 probe requires isolated BASE")
    try:
        BASE.resolve().relative_to(pathlib.Path(os.environ["RUNNER_TEMP"]).resolve())
    except ValueError as exc:
        raise RuntimeError("Signed manager v2 probe outside CI sandbox") from exc
    if _launcher_183_identity() not in ("2.0.0", "2.0.1"):
        raise RuntimeError("Expected Launcher v2.0 identity")
    from launcher_v2_bridge import SignedManagerBridge
    from launcher_v2_ui import open_launcher_v2
    bridge = SignedManagerBridge(sys.modules[__name__])
    with bridge._fn("lock")():
        bridge._fn("migrate")()
        if not bridge.current_app_version().startswith("v0.9."):
            raise RuntimeError("Authentic ARE 0.9 baseline unavailable")
        root = tk.Tk()
        root.withdraw()
        try:
            shell = open_launcher_v2(
                root, bridge,
                pathlib.Path(getattr(sys, "_MEIPASS", pathlib.Path(__file__).parent)) / "assets",
            )
            root.update_idletasks()
            shell._draw()
            if shell.tools_open or len(shell.action_regions) != 3:
                raise RuntimeError("Signed manager launcher 2.0 main actions not ready")
            shell._hit(520, 555)()
            if not shell.tools_open or len(shell.action_regions) != 11:
                raise RuntimeError("Signed manager launcher 2.0 tools not ready")
            print("LAUNCHER_200_SIGNED_ARE_090_UI_PASS")
        finally:
            root.destroy()


def _probe_frozen_launcher_ui_v2():
    """Validate actual frozen Tk layout and the packaged image assets."""
    if _launcher_183_identity() not in ("2.0.0", "2.0.1"):
        raise RuntimeError("Launcher 2.0 identity unavailable")
    from launcher_v2_ui import open_launcher_v2, UpdateState
    class ProbeBridge:
        def current_app_version(self): return "v0.9.0"
        def current_launcher_version(self): return _launcher_183_identity()
        def check_both(self): return UpdateState("current"), UpdateState("current")
    root = tk.Tk()
    root.withdraw()
    try:
        shell = open_launcher_v2(
            root, ProbeBridge(),
            pathlib.Path(getattr(sys, "_MEIPASS", pathlib.Path(__file__).parent)) / "assets",
        )
        root.update_idletasks()
        shell._draw()
        text_items = [shell.canvas.itemcget(item, "text")
                      for item in shell.canvas.find_all()
                      if shell.canvas.type(item) == "text"]
        if root.title() != "AI Race Engineer — Launcher":
            raise RuntimeError("Missing native Launcher title")
        for expected in ("Launcher v2.0",
                         "Проверить все обновления", "Дополнительные инструменты",
                         "Запустить AI Race Engineer"):
            if not any(expected in item for item in text_items):
                raise RuntimeError("Launcher 2.0 UI missing: " + expected)
        if shell.tools_open or len(shell.action_regions) != 3:
            raise RuntimeError("Unexpected initial drawer state")
        shell._hit(520, 555)()
        root.update_idletasks()
        if any(map(int, root.resizable())):
            raise RuntimeError("Launcher must have a fixed-size native frame")
        if not shell.tools_open or len(shell.action_regions) < 9:
            raise RuntimeError("Launcher 2.0 tools drawer not wired")
        screenshot = os.environ.get("ARE_LAUNCHER_V2_SCREENSHOT")
        if screenshot:
            target = pathlib.Path(screenshot)
            runner = os.environ.get("RUNNER_TEMP")
            if os.environ.get("GITHUB_ACTIONS") != "true" or not runner:
                raise RuntimeError("Launcher UI screenshot is permitted only in isolated CI")
            try:
                target.resolve().relative_to(pathlib.Path(runner).resolve())
            except ValueError as exc:
                raise RuntimeError("Launcher UI screenshot escaped runner temp") from exc
            # Capture the actual compiled UI rather than comparing source
            # strings to the approved visual design. No user files are opened.
            root.deiconify()
            shell._toggle_tools()  # primary approved reference is collapsed
            root.update()
            from PIL import ImageGrab
            import time
            time.sleep(0.12)
            # First Configure schedules a scaled redraw via root.after(40).
            # Finish it *before* the visual screenshot, otherwise the
            # screenshot only captures the stale 760px pre-layout drawing.
            root.update()
            shell._draw()
            root.update_idletasks()
            left, top = root.winfo_rootx(), root.winfo_rooty()
            width, height = root.winfo_width(), root.winfo_height()
            ImageGrab.grab(bbox=(left, top, left+width, top+height)).save(target)
            if not target.is_file() or target.stat().st_size < 10000:
                raise RuntimeError("Frozen visual screenshot missing or implausibly small")
        print("LAUNCHER_200_FROZEN_UI_PASS")
    finally:
        root.destroy()


def _probe_frozen_launcher_ui():
    """Real Windows/Tk integration gate. Never reads or modifies user Data.

    Verifies the embedded 1.8.4 identity at runtime (not file basename in a
    random nested directory) and the actual host-only UI widgets. This test
    catches the broken 1.8.3 release where EXE VERSIONINFO was correct but
    launcher metadata was packaged to the wrong PyInstaller destination.
    """
    version = _launcher_183_identity()
    if version != "1.8.4":
        raise RuntimeError("Frozen Launcher identity missing or wrong: " + str(version))
    root = tk.Tk()
    root.withdraw()
    try:
        root.title("AI Race Engineer — Launcher v1.8.0")
        old = tk.Label(root, text="Launcher v1.8.0   •   Основная версия приложения — общее хранилище")
        old.pack()
        _enhance_signed_manager_ui(root)
        expected = "Launcher v" + version + "   •   Основная версия приложения — общее хранилище"
        if root.title() != "AI Race Engineer — Launcher" or old.cget("text") != expected:
            raise RuntimeError("Frozen Launcher title or caption remains obsolete")
        buttons = [widget for widget in root.winfo_children()
                   if isinstance(widget, tk.Button)]
        if len(buttons) != 1 or buttons[0].cget("text") != "Проверить обновления Launcher":
            raise RuntimeError("Frozen Launcher manual update button is absent")
        print("LAUNCHER_184_FROZEN_UI_PASS")
    finally:
        root.destroy()


def main():
    args=sys.argv[1:]
    if args == ['--probe-transition-identity']:
        if _launcher_183_identity() != "1.8.5":
            raise RuntimeError("Missing embedded Launcher 1.8.5 identity")
        return
    if args == ['--install-transition']:
        if _launcher_183_identity() != "1.8.5":
            raise RuntimeError("The transition command requires Launcher 1.8.5")
        from launcher_binary_update import activate_desktop_shortcut, healthcheck
        root = tk.Tk()
        root.withdraw()
        try:
            if messagebox.askyesno(
                "AI Race Launcher 1.8.5",
                "Переключить ярлык на переходную версию 1.8.5? "
                "Предыдущий ярлык будет сохранён.",
                parent=root,
            ):
                healthcheck(sys.executable)
                activate_desktop_shortcut(sys.executable)
                messagebox.showinfo("AI Race Launcher 1.8.5", "Ярлык обновлён.", parent=root)
        finally:
            root.destroy()
        return
    if args==['--probe-frozen-signed-manager-v2']:
        _probe_frozen_launcher_signed_manager_v2()
        return
    if args==['--probe-frozen-launcher-ui-v2']:
        _probe_frozen_launcher_ui_v2()
        return
    if args==['--probe-frozen-launcher-ui']:
        _probe_frozen_launcher_ui()
        return
    if args==['--probe-frozen-launcher-identity']:
        version = _launcher_183_identity()
        if version != "1.8.4":
            raise RuntimeError("Invalid or missing frozen 1.8.4 launcher identity")
        print("LAUNCHER_184_FROZEN_IDENTITY_PASS")
        return
    if args==['--healthcheck']:
        for name in ('release-public.json',):
            if not packaged_source(name).is_file():
                raise RuntimeError('Missing trusted bootstrap asset: '+name)
        from update_crypto import MANAGER_VERSION
        if not MANAGER_VERSION:
            raise RuntimeError('Missing update validator')
        print('LAUNCHER_HOST_HEALTH_OK')
        return
    if args==['--check-launcher-update']:
        _check_launcher_binary_update()
        return
    if args==['--check-launcher-update-manual']:
        _check_launcher_binary_update(manual=True)
        return
    if args[:1]==['--run-version'] and (
            len(args)==2 or (len(args)==3 and args[2] in (
                '--healthcheck','--probe-startup-imports','--probe-host',
                '--probe-ui','--probe-imports','--probe-profiles'))):
        flag=args[2] if len(args)==3 else None
        return _run_version_core(args[1],healthcheck=flag=='--healthcheck',
                                 probe=flag if flag!='--healthcheck' else None)
    if args[:1]==['--manager-healthcheck']:
        return _run_manager(['--healthcheck'])
    if args[:1]==['--update-worker']:
        _installed_modules()
        return _execute(BASE/'update_worker.py',args[1:])
    if args:
        raise RuntimeError('Недопустимый параметр Launcher')
    if not (BASE/'manager.py').is_file() or not (BASE/'active-version.txt').is_file():
        _bootstrap()
    _repair_legacy_manager()
    if _launcher_183_identity() in ('2.0.0', '2.0.1'):
        return _run_manager_v2()
    _spawn_launcher_update_check()
    return _run_manager([])


if __name__=='__main__':
    try:
        main()
    except Exception as exc:
        # Healthchecks are noninteractive CI/CLI entry points. A tkinter
        # messagebox on failure can block Start-Process -Wait indefinitely.
        # Fail closed with status 1, preserving the real exception in the
        # explicit test output file only when authorized by the environment.
        if (any(x in sys.argv for x in ('--probe-frozen-signed-manager-v2',
                '--probe-frozen-launcher-ui-v2',
                '--probe-frozen-launcher-ui',
                '--probe-frozen-launcher-identity',
                '--healthcheck','--manager-healthcheck',
                '--probe-startup-imports','--probe-host','--probe-ui',
                '--probe-imports','--probe-profiles'))):
            diagnostic=os.environ.get('ARE_HEALTHCHECK_ERROR_PATH')
            if diagnostic:
                try:
                    pathlib.Path(diagnostic).write_text(
                        type(exc).__name__+': '+str(exc),encoding='utf-8')
                except OSError:
                    pass
            sys.exit(1)
        # Never reveal private source contents, OAuth credentials or telemetry.
        root=tk.Tk()
        root.withdraw()
        messagebox.showerror('AI Race Engineer Launcher',
                             type(exc).__name__+': '+str(exc)+'\n\n'
                             'Ошибка при запуске или обновлении приложения. '
                             'Вход в GitHub не требуется для запуска '
                             'уже установленной версии. '
                             'Личные данные не изменены.')
        root.destroy()
        sys.exit(1)
