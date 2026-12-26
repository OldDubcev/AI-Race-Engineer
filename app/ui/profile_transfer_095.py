"""Profile ZIP dialogs: run large SQLite operations off the Tk event thread."""
import pathlib
import queue
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from profile_portability_095 import (PortabilityError, export_profile_archive,
                                 import_profile_archive, inspect_profile_archive)
from profiles import ProfileError
from ui.theme import COLORS


def run_operation(parent, title, action):
    """Wait in Tk's responsive modal loop, never calling Tk from a worker.

    The progress bar is intentionally indeterminate: backup, checksum and zlib
    do not report a reliable overall percentage, especially for large races.
    """
    dialog = tk.Toplevel(parent)
    dialog.title(title)
    dialog.geometry('510x200')
    dialog.minsize(480, 190)
    dialog.resizable(False, False)
    dialog.configure(bg=COLORS['background'])
    dialog.transient(parent)
    dialog.protocol('WM_DELETE_WINDOW', lambda: None)
    tk.Label(dialog, text=title.upper(), bg=COLORS['background'],
             fg=COLORS['blue'], font=('Segoe UI', 12, 'bold')).pack(
                 anchor='w', padx=25, pady=(20, 8))
    stage = tk.StringVar(value='Подготовка операции…')
    tk.Label(dialog, textvariable=stage, bg=COLORS['background'],
             fg=COLORS['text'], font=('Segoe UI', 10),
             wraplength=450, justify='left').pack(
                 anchor='w', padx=25, pady=(0, 10))
    bar = ttk.Progressbar(dialog, mode='indeterminate')
    bar.pack(fill='x', padx=25, pady=(0, 12))
    bar.start(12)
    tk.Label(dialog, text='Исходные гонки не изменяются. Не закрывайте программу.',
             bg=COLORS['background'], fg=COLORS['muted'],
             font=('Segoe UI', 9)).pack(anchor='w', padx=25)
    messages = queue.Queue()
    result = {'value': None, 'error': None}

    def worker():
        try:
            value = action(lambda text: messages.put(('stage', str(text))))
            messages.put(('done', value))
        except Exception as exc:
            messages.put(('error', exc))

    def poll():
        finished = False
        while True:
            try:
                kind, value = messages.get_nowait()
            except queue.Empty:
                break
            if kind == 'stage':
                stage.set(value)
            elif kind == 'done':
                result['value'] = value
                finished = True
            elif kind == 'error':
                result['error'] = value
                finished = True
        if finished:
            bar.stop()
            dialog.destroy()
        elif dialog.winfo_exists():
            dialog.after(100, poll)

    previous_grab = parent.grab_current()
    dialog.grab_set()
    dialog.after(100, poll)
    threading.Thread(target=worker, daemon=True, name='ARE-profile-transfer').start()
    parent.wait_window(dialog)
    # Restore the actual previous modal grab, never capture the root window.
    if previous_grab is not None and previous_grab.winfo_exists():
        previous_grab.grab_set()
    if result['error'] is not None:
        raise result['error']
    return result['value']


def export_pilot(parent, store, profile_id):
    who = store.get(profile_id)
    if who is None:
        messagebox.showerror('Экспорт профиля', 'Профиль не найден', parent=parent)
        return
    path = filedialog.asksaveasfilename(
        parent=parent, defaultextension='.zip',
        initialfile='AI_Race_Engineer_'+store.profile_title(profile_id)+'.zip',
        filetypes=[('Архив профиля AI Race Engineer', '*.zip')])
    if not path:
        return
    try:
        count = run_operation(
            parent, 'Экспорт профиля',
            lambda progress: export_profile_archive(
                store, profile_id, path, progress=progress))
        messagebox.showinfo('Профиль экспортирован',
                            f'Профиль: {store.profile_title(profile_id)}\n'
                            f'Пилот: {who.pilot_name}\n'
                            f'Инженер: {who.engineer_name}\n'
                            f'Записей в архиве: {count}\n\n'
                            'Архив содержит записи и текущие настройки, '
                            'но не будущую AI-память инженера. ZIP не зашифрован.',
                            parent=parent)
    except (OSError, PortabilityError, ProfileError, ValueError) as exc:
        messagebox.showerror('Экспорт профиля', str(exc), parent=parent)


def import_pilot(parent, store):
    """Preview identity and offer preserve/copy/merge before a background transfer."""
    path = filedialog.askopenfilename(
        parent=parent, filetypes=[('Архив профиля AI Race Engineer', '*.zip')])
    if not path:
        return None
    try:
        person, count = inspect_profile_archive(path)
    except (OSError, PortabilityError, ValueError) as exc:
        messagebox.showerror('Импорт профиля', str(exc), parent=parent)
        return None
    current = store.get(person.profile_id)
    c = COLORS
    choice = {'result': None}
    dialog = tk.Toplevel(parent)
    dialog.title('Импорт персонального профиля')
    dialog.geometry('555x425')
    dialog.minsize(510,400)
    dialog.configure(bg=c['background'])
    dialog.transient(parent)
    form = tk.Frame(dialog, bg=c['background'])
    form.pack(fill='both', expand=True, padx=26, pady=20)
    tk.Label(form, text='ПЕРЕНОС ПРОФИЛЯ',
             bg=c['background'], fg=c['blue'],
             font=('Segoe UI', 13, 'bold')).pack(anchor='w')
    tk.Label(form,
             text=f'Пилот: {person.pilot_name}\nИнженер: {person.engineer_name}\n'
                  f'Записей: {count}\n'
                  f'Исходный UUID: {person.profile_id}',
             bg=c['background'], fg=c['text'],
             justify='left', wraplength=480).pack(anchor='w', pady=(10, 12))
    tk.Label(form,
             text='Выберите способ импорта. Совпадение имени пилота '
                  'не означает, что это тот же профиль.',
             bg=c['background'], fg=c['muted'],
             justify='left', wraplength=480).pack(anchor='w')
    mode = tk.StringVar(value='merge' if current else 'preserve')
    options = [
        ('preserve', 'Перенести исходный профиль с тем же UUID (новый ПК)'),
        ('copy', 'Создать отдельную копию с новым UUID'),
        ('merge', 'Объединить с уже существующим профилем этого UUID'),
    ]
    for key, label in options:
        state = 'normal' if ((current is None and key != 'merge') or
                             (current is not None and key != 'preserve')) else 'disabled'
        tk.Radiobutton(form, text=label, variable=mode, value=key,
                       state=state, bg=c['background'],
                       fg=c['text'], selectcolor=c['surface_high'],
                       activebackground=c['background'],
                       activeforeground=c['text'],
                       font=('Segoe UI', 10)).pack(anchor='w', pady=(7, 0))

    def apply():
        try:
            selected_mode = mode.get()
            result = run_operation(
                dialog, 'Импорт профиля',
                lambda progress: import_profile_archive(
                    store, path, mode=selected_mode,
                    target_profile_id=(person.profile_id if selected_mode == 'merge'
                                       else None), progress=progress))
            choice['result'] = result
            dialog.destroy()
            label = store.profile_title(result['profile_id'])
            messagebox.showinfo(
                'Импорт завершён',
                f'Профиль: {label}\n'
                f'Добавлено записей: {result["imported"]}\n'
                f'Повторов пропущено: {result["duplicates"]}\n'
                'Ни один существующий файл не заменён.',
                parent=parent)
        except (OSError, PortabilityError, ProfileError, ValueError) as exc:
            messagebox.showerror('Импорт профиля', str(exc), parent=dialog)

    tk.Label(form,
             text='Записи будут предварительно проверены. '
                  'Существующие файлы никогда не перезаписываются.',
             bg=c['background'], fg=c['muted'],
             justify='left', wraplength=480).pack(anchor='w', pady=(10, 5))
    controls = tk.Frame(form, bg=c['background'])
    controls.pack(fill='x', pady=(6, 0))
    ttk.Button(controls, text='Импортировать', style='Primary.TButton',
               command=apply).pack(side='right')
    ttk.Button(controls, text='Отмена', style='Ghost.TButton',
               command=dialog.destroy).pack(side='right', padx=(0, 9))
    dialog.grab_set()
    dialog.focus_force()
    parent.wait_window(dialog)
    return choice['result']

