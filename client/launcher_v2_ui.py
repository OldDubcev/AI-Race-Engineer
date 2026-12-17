"""AI Race Launcher 2.0 visual shell.

Real image assets are artist-produced PNG/WEBP files; canvas only lays out
interactive controls. The historical signed application/manager remains
untouched. Network/update work runs outside Tk's event loop.
"""
from __future__ import annotations

import pathlib
import io
import zipfile
import queue
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from dataclasses import dataclass
from typing import Callable, Optional

from PIL import Image, ImageTk

CANVAS_WIDTH = 1040
COLORS = {
    "bg": "#080f1e", "header": "#0c1423", "panel": "#111d31",
    "panel_light": "#172943", "border": "#304967",
    "white": "#f5f8ff", "muted": "#aebdd2", "blue": "#126af4",
    "bright": "#1689ff", "green": "#4cef91", "amber": "#ffc46b",
    "red": "#ff738a",
}
EXPECTED_ASSETS = ("logo_are.png", "flag_art.webp", "circuit_art.webp")
ICON_ORDER = ("play","refresh","check","settings","wrench","archive",
              "diagnostics","journal","restore","export","promote",
              "archived","shortcut")


@dataclass(frozen=True)
class UpdateState:
    state: str = "unknown"  # checking/current/available/error/unknown
    version: str = ""
    detail: str = ""

    @property
    def label(self):
        return {
            "checking": "проверяется…", "current": "актуально",
            "available": "доступно v" + self.version,
            "error": "не удалось проверить", "unknown": "не проверено",
        }[self.state]


def overall_status(app: UpdateState, launcher: UpdateState):
    """Never say 'current' without TWO successful independent checks."""
    values = {app.state, launcher.state}
    if "available" in values:
        return "Доступны обновления", COLORS["amber"]
    if "checking" in values:
        return "Проверяем обновления…", COLORS["muted"]
    if values == {"current"}:
        return "Установлены актуальные версии", COLORS["green"]
    if "error" in values:
        return "Проверка обновлений недоступна", COLORS["amber"]
    return "Нажмите «Проверить все обновления»", COLORS["muted"]


def display_binary_version(raw: str):
    """The signed binary uses 2.0.0, branding uses friendly 2.0."""
    return "2.0" if raw == "2.0.0" else raw


def asset_paths(resource_root: pathlib.Path):
    """Verify actual artist-produced image assets, not code-generated art."""
    archive = pathlib.Path(resource_root) / "launcher2" / "visuals.zip"
    icons = pathlib.Path(resource_root) / "launcher2" / "icons.png"
    if not icons.is_file():
        raise RuntimeError("Launcher 2.0: отсутствует пакет оригинальных иконок")
    with Image.open(icons) as sprite:
        if sprite.size != (192,192):
            raise RuntimeError("Launcher 2.0: повреждён атлас иконок")
        sprite.verify()
    if not archive.is_file():
        raise RuntimeError("Launcher 2.0: отсутствует пакет графических ассетов")
    try:
        with zipfile.ZipFile(archive) as package:
            if set(package.namelist()) != set(EXPECTED_ASSETS):
                raise ValueError("incomplete image asset package")
            if any(not package.getinfo(name).file_size <= 160000
                   for name in EXPECTED_ASSETS):
                raise ValueError("oversized graphics")
            for name in EXPECTED_ASSETS:
                with Image.open(io.BytesIO(package.read(name))) as picture:
                    picture.verify()
    except (OSError, zipfile.BadZipFile, ValueError) as exc:
        raise RuntimeError("Launcher 2.0: графические ассеты повреждены") from exc
    return archive


class LauncherV2Window:
    """Retained-mode Canvas view. All operations are provided by a signed bridge.

    Bridge methods are: current_app_version(), current_launcher_version(),
    check_both(callback), install_app(), install_launcher(), launch_app(callback),
    archive_versions(), launch_archived(key,callback), promote(key),
    release_notes(key), diagnostics(), export_diagnostics(parent),
    restore_shortcut(), operations_log(), rollback_app(), import_update(path).
    """

    def __init__(self, root: tk.Tk, bridge, resource_root: pathlib.Path):
        self.root = root
        self.bridge = bridge
        self.resource_root = pathlib.Path(resource_root)
        self.assets = asset_paths(self.resource_root)
        self.icon_sheet = Image.open(self.resource_root / "launcher2" / "icons.png").convert("RGBA")
        self.app = UpdateState()
        self.binary = UpdateState()
        self.busy = False
        self.tools_open = False
        self.finished = False
        self.events: queue.Queue[tuple[str, object]] = queue.Queue()
        self.images: dict[str, Image.Image] = {}
        self.photos: list[ImageTk.PhotoImage] = []
        self.action_regions = []
        self.scale_factor = 1.0
        self.width = CANVAS_WIDTH
        self.root.title("AI Race Engineer — Launcher")
        self.root.configure(bg=COLORS["bg"])
        self.root.minsize(760, 575)
        # Native screen bounds first: 1024x768 CI desktop and high-DPI owner
        # screens should not clip the UI into the Windows taskbar.
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        w = max(760, min(1080, sw - 34))
        h = max(575, min(725, sh - 90))
        self.root.geometry(f"{w}x{h}+{max(0,(sw-w)//2)}+0")
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.canvas = tk.Canvas(
            root, bg=COLORS["bg"], highlightthickness=0,
            borderwidth=0, bd=0, takefocus=True,
        )
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", self._schedule_redraw)
        self.canvas.bind("<Button-1>", self._click)
        self.canvas.bind("<Motion>", self._hover)
        self.canvas.bind("<MouseWheel>", self._wheel)
        self.canvas.bind("<Button-4>", lambda e: self._wheel_delta(-1))
        self.canvas.bind("<Button-5>", lambda e: self._wheel_delta(1))
        self.root.bind("<Escape>", lambda e: self.close())
        self.root.bind("<Control-r>", lambda e: self.check_all())
        self.root.bind("<Return>", lambda e: self.launch())
        self._pending_draw = None
        self._draw()
        self.root.after(100, self._poll)
        self.root.after(800, self.check_all)

    def close(self):
        self.finished = True
        if self._pending_draw is not None:
            try:
                self.root.after_cancel(self._pending_draw)
            except tk.TclError:
                pass
        self.root.destroy()

    def _schedule_redraw(self, _=None):
        if self._pending_draw is None and not self.finished:
            self._pending_draw = self.root.after(40, self._draw)

    def _worker(self, name: str, fn: Callable):
        def task():
            try:
                value = fn()
                self.events.put((name, value))
            except Exception as exc:
                # No secrets or source paths shown in GUI; keep diagnostics local.
                self.events.put((name + "_error", str(exc)[:450]))
        threading.Thread(target=task, name="launcher2-" + name, daemon=True).start()

    def _poll(self):
        if self.finished:
            return
        try:
            while True:
                name, value = self.events.get_nowait()
                if name == "updates":
                    self.app, self.binary = value
                    self.busy = False
                elif name == "diagnostics":
                    self._modal("Диагностика файлов и записей", str(value))
                elif name == "diagnostics_error":
                    messagebox.showerror("Диагностика",
                        "Не удалось завершить диагностику. Данные не изменены.",
                        parent=self.root)
                elif name == "updates_error":
                    self.app = UpdateState("error")
                    self.binary = UpdateState("error")
                    self.busy = False
                elif name == "launched":
                    self.busy = False
                    self.root.deiconify()
                    if value:
                        messagebox.showwarning("AI Race Engineer", "Приложение завершилось с ошибкой.", parent=self.root)
                elif name == "launched_error":
                    self.busy = False
                    self.root.deiconify()
                    messagebox.showerror("Запуск", "Не удалось запустить приложение. Откройте диагностику.", parent=self.root)
                elif name == "app_install":
                    # Signed update_worker must outlive the window and manager
                    # lock. Exit the Tk app only after the detached process
                    # has been spawned; no in-place signed source replacement.
                    try:
                        self.bridge.activate_app_update(*value)
                    except Exception:
                        self.busy = False
                        messagebox.showerror("Обновление приложения",
                            "Не удалось запустить защищённый установщик. "
                            "Установленная версия не изменена.", parent=self.root)
                    else:
                        self.close()
                        return
                elif name == "launcher_installed":
                    self.busy = False
                    messagebox.showinfo("Обновление Launcher",
                        ("Подписанная версия подготовлена. Запустите Launcher из обновлённого ярлыка."
                         if value == "updated" else
                         "Новых версий Launcher нет. Установленная версия не изменена."),
                        parent=self.root)
                elif name == "launcher_installed_error":
                    self.busy = False
                    messagebox.showwarning("Обновление Launcher",
                        "Не удалось завершить обновление. Предыдущая версия сохранена.",
                        parent=self.root)
                elif name == "app_install_error":
                    self.busy = False
                    messagebox.showwarning("Обновление приложения",
                        "Не удалось подготовить обновление. Записи и предыдущая версия не изменены.",
                        parent=self.root)
                self._schedule_redraw()
        except queue.Empty:
            pass
        if not self.finished:
            self.root.after(160, self._poll)

    def check_all(self):
        if self.busy:
            return
        self.busy = True
        self.app = UpdateState("checking")
        self.binary = UpdateState("checking")
        self._schedule_redraw()
        self._worker("updates", self.bridge.check_both)

    def launch(self):
        if self.busy:
            return
        self.busy = True
        self.root.withdraw()
        self._worker("launched", self.bridge.launch_app)

    def _safe(self, fn, *, title="Дополнительные инструменты"):
        try:
            return fn()
        except Exception:
            messagebox.showerror(title,
                "Операция остановлена. Проверьте журнал операций или диагностику.",
                parent=self.root)

    def install_updates(self):
        if self.busy:
            return
        if self.app.state == "available":
            if messagebox.askyesno("Обновление AI Race Engineer",
                    "Установить подписанную версию приложения v" + self.app.version + "?\n"
                    "Текущая версия и записи сохраняются для отката.", parent=self.root):
                self.busy = True
                self._worker("app_install", self.bridge.install_app)
                return
        if self.binary.state == "available":
            if messagebox.askyesno("Обновление Launcher",
                    "Установить подписанную версию Launcher v" + self.binary.version + "?\n"
                    "Предыдущая версия сохранится для отката.", parent=self.root):
                self.busy = True
                self._worker("launcher_installed", self.bridge.install_launcher)
                return
        self.check_all()

    def _modal(self, title, text):
        dialog = tk.Toplevel(self.root)
        dialog.title(title)
        dialog.configure(bg=COLORS["bg"])
        dialog.geometry("740x480")
        dialog.transient(self.root)
        box = tk.Text(dialog, bg=COLORS["panel"], fg=COLORS["white"],
                      insertbackground=COLORS["white"], wrap="word",
                      font=("Segoe UI", 10), padx=20, pady=20, border=0)
        bar = ttk.Scrollbar(dialog, command=box.yview)
        box.configure(yscrollcommand=bar.set)
        box.pack(side="left", fill="both", expand=True)
        bar.pack(side="right", fill="y")
        box.insert("1.0", text)
        box.configure(state="disabled")
        dialog.grab_set()

    def _archive_dialog(self):
        entries = self._safe(self.bridge.archive_versions) or []
        win = tk.Toplevel(self.root)
        win.title("Архив версий AI Race Engineer")
        win.geometry("740x530")
        win.configure(bg=COLORS["bg"])
        win.transient(self.root)
        tk.Label(win, text="Архив версий", bg=COLORS["bg"],
                 fg=COLORS["white"], font=("Segoe UI Semibold", 18)).pack(pady=(20, 7))
        tk.Label(win, text="Старые версии запускаются в изолированном хранилище.",
                 bg=COLORS["bg"], fg=COLORS["muted"]).pack(pady=(0, 12))
        listing = tk.Listbox(win, bg=COLORS["panel"], fg=COLORS["white"],
                            selectbackground=COLORS["blue"], activestyle="none",
                            font=("Segoe UI", 11), border=0, height=13)
        listing.pack(fill="both", expand=True, padx=20)
        for item in entries:
            listing.insert("end", item["version"])
        def chosen():
            picked = listing.curselection()
            if not picked:
                raise ValueError("Выберите архивную версию")
            return entries[picked[0]]["key"]
        controls = tk.Frame(win, bg=COLORS["bg"])
        controls.pack(fill="x", padx=20, pady=16)
        def action(text, fn):
            tk.Button(controls, text=text, command=lambda:self._safe(fn),
                      bg=COLORS["panel_light"], fg=COLORS["white"],
                      activebackground=COLORS["blue"], relief="flat").pack(side="left", padx=4)
        action("История изменений", lambda: self._modal("История версии", self.bridge.release_notes(chosen())))
        action("Запустить отдельно", self._launch_archived_from_dialog)
        action("Назначить основной", lambda: self._confirm_promote(chosen()))
        win.grab_set()

    def _launch_archived_from_dialog(self):
        # Reuse the signed isolated-app launch on a worker thread so Tk does
        # not freeze during a game/replay session.
        dialog = self.root.focus_get()
        selection = None
        for window in self.root.winfo_children():
            if isinstance(window, tk.Toplevel) and window.title() == "Архив версий AI Race Engineer":
                selection = window
                break
        if selection is None:
            return
        boxes = [x for x in selection.winfo_children() if isinstance(x, tk.Listbox)]
        if not boxes or not boxes[0].curselection():
            messagebox.showwarning("Архив", "Выберите версию для запуска.", parent=selection)
            return
        idx = boxes[0].curselection()[0]
        rows = self.bridge.archive_versions()
        if idx >= len(rows):
            messagebox.showwarning("Архив", "Список архивных версий изменился.", parent=selection)
            return
        key = rows[idx]["key"]
        selection.destroy()
        self.busy = True
        self.root.withdraw()
        self._worker("launched", lambda: self.bridge.launch_archived(key))

    def _confirm_promote(self, key):
        if messagebox.askyesno("Совместимость и общие данные",
                "Назначить выбранную версию основной?\n\n"
                "Она будет использовать общее хранилище. "
                "Перед переключением проверяется совместимость схемы.",
                parent=self.root):
            self.bridge.promote(key)
            self._schedule_redraw()

    def _tool(self, name):
        actions = {
            "archive": self._archive_dialog,
            "diagnostics": lambda: self._worker("diagnostics", self.bridge.diagnostics),
            "journal": lambda: self._modal("Журнал операций", self.bridge.operations_log()),
            "shortcut": lambda: self._safe(self.bridge.restore_shortcut),
            "export": lambda: self._safe(lambda: self.bridge.export_diagnostics(self.root)),
            "rollback": self._confirm_rollback,
            "import": lambda: self._safe(self._import_update),
            "current_notes": lambda:self._modal("История основной версии", self.bridge.current_release_notes()),
        }
        if name in actions:
            actions[name]()

    def _confirm_rollback(self):
        if messagebox.askyesno("Откат приложения",
                "Откатить последнее обновление AI Race Engineer? "
                "Профили и записи не удаляются.", parent=self.root):
            if self._safe(self.bridge.rollback_app):
                self.close()

    def _import_update(self):
        path = filedialog.askopenfilename(parent=self.root,
                                          filetypes=[("Обновление ARE", "*.areupdate")])
        if path:
            self.bridge.import_update(path)
            self._schedule_redraw()

    def _rect(self, x0, y0, x1, y1, color, border=None, radius=0, width=1):
        c = self.canvas
        def cx(v): return self.offset_x + round(v * self.scale_factor)
        def cy(v): return round(v * self.scale_factor)
        # Geometry draws Tk control surfaces only, never branding assets.
        r = max(0, min(radius, (x1-x0)/2, (y1-y0)/2))
        points = [
            x0+r,y0,x1-r,y0,x1,y0,x1,y0+r,
            x1,y1-r,x1,y1,x1-r,y1,x0+r,y1,
            x0,y1,x0,y1-r,x0,y0+r,x0,y0,
        ]
        args = []
        for i in range(0,len(points),2):
            args.extend([cx(points[i]),cy(points[i+1])])
        c.create_polygon(args, fill=color, outline=border or color,
                         width=max(1,round(width*self.scale_factor)),
                         smooth=True, splinesteps=18)

    def _text(self, x, y, value, size=12, color=None, bold=False, anchor="center"):
        family = "Segoe UI Semibold" if bold else "Segoe UI"
        self.canvas.create_text(
            self.offset_x + round(x * self.scale_factor),
            round(y * self.scale_factor),
            text=value, anchor=anchor, fill=color or COLORS["white"],
            font=(family, max(8, round(size * self.scale_factor))),
        )

    def _image(self, key, x, y, width, height=None):
        picture = self.images.get(key)
        if picture is None:
            with zipfile.ZipFile(self.assets) as package:
                picture = Image.open(io.BytesIO(package.read(key))).convert("RGBA")
            self.images[key] = picture
        w = max(1, round(width * self.scale_factor))
        h = max(1, round((height if height else width * picture.height/picture.width) * self.scale_factor))
        photo = ImageTk.PhotoImage(picture.resize((w,h), Image.Resampling.LANCZOS))
        self.photos.append(photo)
        self.canvas.create_image(
            self.offset_x + round(x*self.scale_factor),
            round(y*self.scale_factor), image=photo, anchor="nw",
        )

    def _icon(self, name, x, y, size=28):
        if name not in ICON_ORDER:
            raise ValueError("Unknown graphic asset icon")
        index = ICON_ORDER.index(name)
        sx, sy = index%4*48, index//4*48
        crop = self.icon_sheet.crop((sx,sy,sx+48,sy+48))
        target = max(8,round(size*self.scale_factor))
        photo = ImageTk.PhotoImage(crop.resize((target,target),Image.Resampling.LANCZOS))
        self.photos.append(photo)
        self.canvas.create_image(self.offset_x + round(x*self.scale_factor),
                                 round(y*self.scale_factor),image=photo,anchor="nw")

    def _button(self, x0, y0, x1, y1, text, fn, primary=False):
        self._rect(x0,y0,x1,y1,
                   COLORS["blue"] if primary else COLORS["panel_light"],
                   COLORS["bright"] if primary else "#647eab",radius=17,width=2)
        self._text((x0+x1)/2, (y0+y1)/2, text, size=20, bold=True)
        self.action_regions.append((x0,y0,x1,y1,fn))

    def _tool_tile(self,x,y,w,h,name,label,desc,icon):
        self._rect(x,y,x+w,y+h,COLORS["panel_light"],COLORS["border"],radius=12)
        graphic = {"archive":"archive","diagnostics":"diagnostics",
                   "journal":"journal","shortcut":"shortcut",
                   "rollback":"restore","export":"export","import":"export",
                   "current_notes":"journal"}.get(name,"wrench")
        self._icon(graphic,x+17,y+13,38)
        self._text(x+65,y+25,label,size=14,bold=True,anchor="w")
        self._text(x+65,y+49,desc,size=10,color=COLORS["muted"],anchor="w")
        self.action_regions.append((x,y,x+w,y+h,lambda n=name:self._tool(n)))

    def _status_chip(self,x,y,w,label,status):
        self._rect(x,y,x+w,y+44,COLORS["panel"],COLORS["border"],radius=13)
        palette = {"current": COLORS["green"],"available": COLORS["amber"],
                   "error": COLORS["red"],"checking": COLORS["muted"],
                   "unknown":COLORS["muted"]}
        if status.state == "current":
            self._icon("check",x+17,y+8,27)
        else:
            self._text(x+20,y+22,"◉",size=18,color=palette[status.state],anchor="w")
        self._text(x+54,y+22,label + ": " + status.label,size=13,anchor="w")

    def _draw(self):
        self._pending_draw = None
        if self.finished:
            return
        c = self.canvas
        c.delete("all")
        self.action_regions.clear()
        self.photos.clear()
        width = max(760, c.winfo_width())
        self.scale_factor = max(.72, min(1.6, width / CANVAS_WIDTH))
        self.offset_x = max(0,(width-round(CANVAS_WIDTH*self.scale_factor))//2)
        content_height = 937 if self.tools_open else 715
        self.canvas.configure(scrollregion=(0,0,width,round(content_height*self.scale_factor)))
        self._rect(0,0,1040,content_height,COLORS["bg"])
        self._rect(0,0,1040,55,COLORS["header"])
        self._image("logo_are.png", 22, 12, 100, 33)
        self._text(129,29,"│  AI Race Engineer — Launcher",size=16,anchor="w")
        self._icon("settings",948,12,32)
        self._text(1007,29,"×",size=22,anchor="center")
        self.action_regions.append((981,0,1040,55,self.close))
        self.action_regions.append((943,0,981,55,self._toggle_tools))
        self._image("flag_art.webp",0,55,265,210)
        self._image("circuit_art.webp",793,75,247,206)
        self._image("logo_are.png",383,74,274,92)
        version = self.bridge.current_app_version()
        self._text(520,205,version,size=35,bold=True)
        self._text(520,239,"Launcher v"+display_binary_version(self.bridge.current_launcher_version()),
                   size=15,color=COLORS["muted"])
        status,color = overall_status(self.app,self.binary)
        self._text(520,277,status,size=18,bold=True,color=color)
        if color == COLORS["green"]:
            self._icon("check",285,260,30)
        self._button(210,319,830,383,"Запустить AI Race Engineer",self.launch,primary=True)
        self._icon("play",274,334,33)
        update_caption = ("Выполняется операция…" if self.busy else
                          "Установить доступные обновления"
                          if "available" in (self.app.state, self.binary.state) else
                          "Проверить все обновления")
        self._button(210,404,830,464,update_caption,self.install_updates)
        self._icon("refresh",274,418,32)
        self._status_chip(210,483,295,"Приложение",self.app)
        self._status_chip(535,483,295,"Launcher",self.binary)
        self._rect(45,565,995,656 if not self.tools_open else 902,
                   COLORS["panel"],COLORS["border"],radius=17)
        self._icon("wrench",74,576,35)
        self._text(130,594,"Дополнительные инструменты",size=20,bold=True,anchor="w")
        self._text(130,626,"Архив версий  ·  Диагностика  ·  Журнал  ·  Восстановление",
                   size=12,color=COLORS["muted"],anchor="w")
        self._text(954,605,"⌃" if self.tools_open else "⌄",size=28)
        self.action_regions.append((45,565,995,656,self._toggle_tools))
        if self.tools_open:
            cards = [
                ("archive","Архив версий","Установка и управление","▤"),
                ("diagnostics","Диагностика","Файлы и записи","♧"),
                ("journal","Журнал операций","Подробная история","☷"),
                ("shortcut","Восстановить ярлык","Актуальный Launcher","↺"),
                ("rollback","Откат приложения","Предыдущая версия","↶"),
                ("export","Экспорт отчёта","Диагностика в TXT","⇧"),
                ("import","Обновить из файла","Подписанный файл .areupdate","↓"),
                ("current_notes","История изменений","Основная версия ARE","▤"),
            ]
            for i,(code,label,desc,symbol) in enumerate(cards):
                x=63+(i%3)*313; y=668+(i//3)*75
                self._tool_tile(x,y,295,66,code,label,desc,symbol)
        self._text(520,content_height-27,"AI Race Engineer Launcher 2.0  •  Центр управления приложением",
                   size=11,color=COLORS["muted"])
        self._hover(None)

    def _toggle_tools(self):
        self.tools_open = not self.tools_open
        self._draw()

    def _pointer(self,event):
        x = (event.x-self.offset_x)/self.scale_factor
        y = self.canvas.canvasy(event.y)/self.scale_factor
        return x,y

    def _hit(self,x,y):
        return next((fn for x0,y0,x1,y1,fn in reversed(self.action_regions)
                     if x0<=x<=x1 and y0<=y<=y1),None)

    def _click(self,event):
        x,y = self._pointer(event)
        cb = self._hit(x,y)
        if cb is not None:
            cb()

    def _hover(self,event):
        cb = self._hit(*self._pointer(event)) if event else None
        self.canvas.configure(cursor="hand2" if cb else "")

    def _wheel_delta(self,amount):
        self.canvas.yview_scroll(amount,"units")

    def _wheel(self,event):
        self._wheel_delta(-1 if event.delta>0 else 1)


def open_launcher_v2(root: tk.Tk, bridge, resource_root: pathlib.Path):
    return LauncherV2Window(root, bridge, resource_root)
