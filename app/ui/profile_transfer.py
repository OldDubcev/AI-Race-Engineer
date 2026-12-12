"""Profile data actions: explicit ownership and portable archive controls."""
import pathlib
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from profile_portability import (PortabilityError, export_profile_archive,
                                 import_profile_archive, inspect_profile_archive)
from profiles import ProfileError
from ui.theme import COLORS


def export_pilot(parent, store, profile_id):
    who = store.get(profile_id)
    if who is None:
        messagebox.showerror('Экспорт профиля', 'Профиль не найден', parent=parent)
        return
    path = filedialog.asksaveasfilename(
        parent=parent, defaultextension='.zip',
        initialfile='AI_Race_Engineer_'+who.pilot_name+'.zip',
        filetypes=[('Архив профиля AI Race Engineer', '*.zip')])
    if not path:
        return
    try:
        count = export_profile_archive(store, profile_id, path)
        messagebox.showinfo('Профиль экспортирован',
                            f'Пилот: {who.pilot_name}\nИнженер: {who.engineer_name}\n'
                            f'Записей в архиве: {count}\n\n'
                            'Архив включает личные данные и не зашифрован. '
                            'Храните его в безопасном месте.',
                            parent=parent)
    except (OSError, PortabilityError, ValueError) as exc:
        messagebox.showerror('Экспорт профиля', str(exc), parent=parent)


def import_pilot(parent, store):
    """Offer three explicit identity policies; never infer by pilot display name."""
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
            result = import_profile_archive(
                store, path, mode=mode.get(),
                target_profile_id=person.profile_id if mode.get() == 'merge' else None)
            choice['result'] = result
            dialog.destroy()
            messagebox.showinfo(
                'Импорт завершён',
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
