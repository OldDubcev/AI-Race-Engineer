"""ARE 0.9.1 profile chooser; new pilots choose their own engineer name.

This explicit versioned copy preserves the immutable signed 0.8.4
ui/onboarding.py. Consolidate only during separately reviewed v1.0 migration.
"""
import datetime
import tkinter as tk
from tkinter import ttk, messagebox

from profiles import (PERSONAS, PERSONA_DESCRIPTIONS, PERSONA_EXAMPLES,
                      ProfileError)
from ui.theme import COLORS
from ui.profile_transfer_095 import export_pilot, import_pilot


def initial_engineer_name(existing):
    """New pilot: explicitly named engineer; edit: retain saved engineer name."""
    return existing.engineer_name if existing is not None else ''


def choose_profile(root, store, initial=False, protected_profile_id=None):
    """Choose one pilot. Deletion is reversible and never touches race files.

    protected_profile_id is the owner currently loaded in the running race
    window; this identity cannot be deleted until that window is closed.
    """
    c = COLORS
    answer = {'value': None}
    dialog = tk.Toplevel(root)
    dialog.title('AI Race Engineer / Профили')
    dialog.geometry('700x585')
    dialog.minsize(630, 525)
    dialog.configure(bg=c['background'])
    dialog.protocol('WM_DELETE_WINDOW', dialog.destroy)

    tk.Label(dialog, text='ВАШ ГАРАЖ', bg=c['background'], fg=c['blue'],
             font=('Segoe UI', 11, 'bold')).pack(anchor='w', padx=30, pady=(20, 3))
    tk.Label(dialog, text='Выберите пилота', bg=c['background'], fg=c['text'],
             font=('Segoe UI', 23, 'bold')).pack(anchor='w', padx=30)
    tk.Label(dialog,
             text='У каждого пилота свой инженер и своя история. '
                  'Удалённый профиль можно восстановить: записи гонок не стираются.',
             bg=c['background'], fg=c['muted'], font=('Segoe UI', 10),
             wraplength=625, justify='left').pack(anchor='w', padx=30, pady=(4, 14))

    names = tk.Listbox(dialog, bg=c['surface'], fg=c['text'],
                       selectbackground='#294f88', activestyle='none', height=6,
                       font=('Segoe UI', 12), highlightthickness=1,
                       highlightbackground=c['border'], bd=0, exportselection=False)
    names.pack(fill='both', expand=True, padx=30, pady=5)
    dates_label = tk.Label(dialog, text='Выберите профиль, чтобы увидеть его даты.',
                           bg=c['background'], fg=c['muted'],
                           font=('Segoe UI', 9), justify='left', anchor='w',
                           wraplength=630)
    dates_label.pack(fill='x', padx=30, pady=(0, 3))
    profiles = []

    def format_date(value):
        if not value:
            return 'нет данных'
        try:
            return datetime.datetime.fromisoformat(value).astimezone().strftime('%d.%m.%Y %H:%M')
        except (ValueError, TypeError):
            return 'нет данных'

    def show_details(_event=None):
        indices = names.curselection()
        if not indices:
            dates_label.configure(text='Нет выбранного профиля.')
            return
        person = profiles[indices[0]]
        dates = store.profile_dates(person.profile_id)
        parts = [
            'Профиль: ' + store.profile_title(person.profile_id),
            'Пилот: ' + person.pilot_name,
            'ID: ' + person.profile_id[:8],
            'Создан: ' + format_date(dates['created_at']),
            'Изменён: ' + format_date(dates['updated_at']),
        ]
        if dates['imported_at']:
            parts.append('Импортирован: ' + format_date(dates['imported_at']))
        if dates['source_created_at']:
            parts.append('Источник создан: ' + format_date(dates['source_created_at']))
        dates_label.configure(text='   ·   '.join(parts))


    def reload(selected_id=None):
        nonlocal profiles
        profiles = store.list_profiles()
        names.delete(0, 'end')
        active = store.active()
        for person in profiles:
            marker = '●  ' if active and person.profile_id == active.profile_id else '   '
            names.insert('end',
                         f'{marker}{store.profile_title(person.profile_id)}     •     пилот: {person.pilot_name}     •     инженер: '
                         f'{person.engineer_name}  [{person.persona}]')
        if profiles:
            index = next((i for i, p in enumerate(profiles)
                          if p.profile_id == selected_id), None)
            if index is None:
                index = next((i for i, p in enumerate(profiles)
                              if active and p.profile_id == active.profile_id), 0)
            names.selection_set(index)
            names.see(index)
        show_details()

    def selected():
        indices = names.curselection()
        if not indices:
            messagebox.showwarning('Выбор пилота',
                                   'Сначала выберите профиль.', parent=dialog)
            return None
        return profiles[indices[0]]

    def select():
        person = selected()
        if person is None:
            return
        try:
            answer['value'] = store.choose(person.profile_id)
            dialog.destroy()
        except ProfileError as exc:
            messagebox.showerror('Профиль', str(exc), parent=dialog)

    def restore_grab(modal):
        modal.grab_set()
        modal.focus_force()

    def create_or_edit(edit=False):
        existing = selected() if edit else None
        if edit and existing is None:
            return
        win = tk.Toplevel(dialog)
        win.title('Инженер / Настройка')
        win.geometry('515x530')
        win.resizable(False, False)
        win.transient(dialog)
        win.configure(bg=c['background'])
        form = tk.Frame(win, bg=c['background'])
        form.pack(fill='both', expand=True, padx=25, pady=16)

        tk.Label(form, text='НОВЫЙ ПРОФИЛЬ' if not edit else 'НАСТРОЙКИ ИНЖЕНЕРА',
                 bg=c['background'], fg=c['blue'],
                 font=('Segoe UI', 10, 'bold')).pack(anchor='w')
        tk.Label(form, text='Название профиля (например, TOP F1 Career)',
                 bg=c['background'], fg=c['muted']).pack(anchor='w', pady=(10, 2))
        profile_title = tk.Entry(form, font=('Segoe UI', 12),
                                 bg=c['surface'], fg=c['text'],
                                 insertbackground=c['text'], relief='flat', bd=8)
        profile_title.insert(0, store.profile_title(existing.profile_id) if existing else '')
        profile_title.pack(fill='x')

        tk.Label(form, text='Имя пилота (не название профиля)',
                 bg=c['background'], fg=c['muted']).pack(
            anchor='w', pady=(9, 2))
        pilot = tk.Entry(form, font=('Segoe UI', 12),
                         bg=c['surface'], fg=c['text'],
                         insertbackground=c['text'], relief='flat', bd=8)
        pilot.insert(0, existing.pilot_name if existing else '')
        # A visible name can be changed without touching the immutable UUID.
        pilot.configure(state='normal')
        pilot.pack(fill='x')

        tk.Label(form, text='Имя персонального инженера',
                 bg=c['background'], fg=c['muted']).pack(anchor='w', pady=(9, 2))
        eng = tk.Entry(form, font=('Segoe UI', 12),
                       bg=c['surface'], fg=c['text'],
                       insertbackground=c['text'], relief='flat', bd=8)
        # BUGARE-0068: never silently assign a name when creating a pilot.
        eng.insert(0, initial_engineer_name(existing))
        eng.pack(fill='x')

        tk.Label(form, text='Характер инженера', bg=c['background'],
                 fg=c['muted']).pack(anchor='w', pady=(9, 2))
        style = ttk.Combobox(form, values=list(PERSONAS),
                             state='readonly', font=('Segoe UI', 11))
        style.set(existing.persona if existing else 'живой')
        style.pack(fill='x')

        description = tk.Label(form, bg=c['background'], fg=c['text'],
                               font=('Segoe UI', 10), wraplength=460,
                               justify='left', anchor='nw', height=3)
        description.pack(fill='x', pady=(9, 2))
        preview = tk.Label(form, bg=c['background'], fg=c['muted'],
                           font=('Segoe UI', 9, 'italic'), wraplength=460,
                           justify='left', anchor='nw', height=2)
        preview.pack(fill='x', pady=(0, 3))

        def describe(*_):
            persona = style.get()
            description.config(text=PERSONA_DESCRIPTIONS.get(persona, ''))
            preview.config(text='Пример будущей реплики: «' +
                           PERSONA_EXAMPLES.get(persona, '') + '»')
        style.bind('<<ComboboxSelected>>', describe)
        describe()

        def save():
            try:
                if edit:
                    item = store.update_profile_details(
                        existing.profile_id, pilot.get(), eng.get(), style.get(),
                        profile_title.get())
                else:
                    item = store.create(pilot.get(), eng.get(), style.get(),
                                        profile_title.get() or pilot.get())
                reload(item.profile_id)
                win.destroy()
            except (ProfileError, ValueError) as exc:
                messagebox.showerror('Профиль', str(exc), parent=win)
        ttk.Button(form, text='Сохранить', style='Primary.TButton',
                   command=save).pack(fill='x', pady=(12, 0))

        win.grab_set()
        win.focus_force()
        dialog.wait_window(win)
        if dialog.winfo_exists():
            restore_grab(dialog)

    def delete_selected():
        person = selected()
        if person is None:
            return
        if protected_profile_id == person.profile_id:
            messagebox.showwarning(
                'Профиль используется',
                'Этот профиль сейчас открыт в Race Engineer. '
                'Завершите приложение и удалите его в стартовом меню, '
                'чтобы не потерять владельца текущей сессии.',
                parent=dialog)
            return
        win = tk.Toplevel(dialog)
        win.title('Подтверждение удаления профиля')
        win.geometry('525x305')
        win.resizable(False, False)
        win.transient(dialog)
        win.configure(bg=c['background'])
        form = tk.Frame(win, bg=c['background'])
        form.pack(fill='both', expand=True, padx=25, pady=17)
        tk.Label(form, text='УДАЛИТЬ ПРОФИЛЬ',
                 bg=c['background'], fg=c['danger'],
                 font=('Segoe UI', 13, 'bold')).pack(anchor='w', pady=(0, 8))
        tk.Label(form,
                 text=f'Пилот: {person.pilot_name}\n'
                      f'Инженер: {person.engineer_name}\n'
                      'Профиль исчезнет из списка. Все записи гонок и '
                      'его настройки сохранятся для восстановления.',
                 bg=c['background'], fg=c['text'],
                 justify='left', wraplength=466,
                 font=('Segoe UI', 10)).pack(anchor='w', pady=(0, 9))
        tk.Label(form, text='Чтобы подтвердить удаление, введите имя пилота точно:',
                 bg=c['background'], fg=c['muted'],
                 font=('Segoe UI', 10)).pack(anchor='w', pady=(3, 5))
        typed = tk.StringVar()
        entry = tk.Entry(form, textvariable=typed, font=('Segoe UI', 12),
                         bg=c['surface'], fg=c['text'],
                         insertbackground=c['text'], relief='flat', bd=8)
        entry.pack(fill='x')
        bottom = tk.Frame(form, bg=c['background'])
        bottom.pack(fill='x', pady=(15, 0))
        button = ttk.Button(bottom, text='Удалить профиль',
                            state='disabled')
        button.pack(side='right', padx=(10, 0))
        ttk.Button(bottom, text='Отмена', style='Ghost.TButton',
                   command=win.destroy).pack(side='right')
        typed.trace_add('write', lambda *_: button.configure(
            state='normal' if typed.get() == person.pilot_name else 'disabled'))

        def confirm():
            if typed.get() != person.pilot_name:
                return
            try:
                deleted = store.delete_profile(person.profile_id, typed.get())
                win.destroy()
                reload()
                messagebox.showinfo(
                    'Профиль удалён',
                    f'Профиль «{deleted.pilot_name}» скрыт из списка.\n'
                    f'Сохранено записей: {deleted.sessions_count}.\n'
                    'Для отмены удаления нажмите «Восстановить удалённые».',
                    parent=dialog)
            except ProfileError as exc:
                messagebox.showerror('Профиль', str(exc), parent=win)
        button.configure(command=confirm)
        win.grab_set()
        entry.focus_force()
        dialog.wait_window(win)
        if dialog.winfo_exists():
            restore_grab(dialog)

    def show_deleted():
        try:
            deleted = store.list_deleted()
        except ProfileError as exc:
            messagebox.showerror('Профили', str(exc), parent=dialog)
            return
        if not deleted:
            messagebox.showinfo('Восстановление',
                                'Удалённых профилей пока нет.', parent=dialog)
            return
        win = tk.Toplevel(dialog)
        win.title('Восстановление профиля')
        win.geometry('535x350')
        win.resizable(False, False)
        win.transient(dialog)
        win.configure(bg=c['background'])
        form = tk.Frame(win, bg=c['background'])
        form.pack(fill='both', expand=True, padx=25, pady=20)
        tk.Label(form, text='ВОССТАНОВИТЬ ПРОФИЛЬ',
                 bg=c['background'], fg=c['blue'],
                 font=('Segoe UI', 13, 'bold')).pack(anchor='w')
        tk.Label(form, text='Восстанавливаются прежние идентификаторы '
                            'пилота и инженера, история и все записи.',
                 bg=c['background'], fg=c['muted'],
                 wraplength=470, justify='left').pack(anchor='w', pady=8)
        rows = tk.Listbox(form, bg=c['surface'], fg=c['text'],
                          selectbackground='#294f88', height=7,
                          font=('Segoe UI', 10),
                          highlightthickness=1,
                          highlightbackground=c['border'], bd=0,
                          exportselection=False)
        rows.pack(fill='both', expand=True)
        for person in deleted:
            rows.insert('end', f'{person.pilot_name} / {person.engineer_name} '
                               f'· записей {person.sessions_count}')
        rows.selection_set(0)
        def restore():
            selected_indices = rows.curselection()
            if not selected_indices:
                return
            item = deleted[selected_indices[0]]
            try:
                restored = store.restore_profile(item.profile_id)
                win.destroy()
                reload(restored.profile_id)
                messagebox.showinfo(
                    'Профиль восстановлен',
                    f'Профиль «{restored.pilot_name}» вернулся в гараж. '
                    'История сохранена.', parent=dialog)
            except ProfileError as exc:
                messagebox.showerror('Восстановление', str(exc), parent=win)
        bottom = tk.Frame(form, bg=c['background'])
        bottom.pack(fill='x', pady=(12, 0))
        ttk.Button(bottom, text='Восстановить', style='Primary.TButton',
                   command=restore).pack(side='right')
        ttk.Button(bottom, text='Закрыть', style='Ghost.TButton',
                   command=win.destroy).pack(side='right', padx=(0, 8))
        win.grab_set()
        win.focus_force()
        dialog.wait_window(win)
        if dialog.winfo_exists():
            restore_grab(dialog)

    row1 = tk.Frame(dialog, bg=c['background'])
    row1.pack(fill='x', padx=30, pady=(8, 2))
    ttk.Button(row1, text='Создать пилота и инженера',
               style='Primary.TButton', command=create_or_edit).pack(
                   side='left', padx=(0, 8))
    ttk.Button(row1, text='Изменить профиль / инженера',
               style='Ghost.TButton', command=lambda: create_or_edit(True)).pack(
                   side='left', padx=(0, 8))
    ttk.Button(row1, text='Удалить профиль',
               style='Ghost.TButton', command=delete_selected).pack(side='right')

    def export_archive():
        person = selected()
        if person is not None:
            export_pilot(dialog, store, person.profile_id)

    def import_archive():
        result = import_pilot(dialog, store)
        if result:
            reload(result['profile_id'])

    transfer_row = tk.Frame(dialog, bg=c['background'])
    transfer_row.pack(fill='x', padx=30, pady=(3, 2))
    ttk.Button(transfer_row, text='Экспорт выбранного профиля ZIP',
               style='Ghost.TButton', command=export_archive).pack(side='left')
    ttk.Button(transfer_row, text='Импорт профиля ZIP',
               style='Ghost.TButton', command=import_archive).pack(side='left', padx=8)

    row2 = tk.Frame(dialog, bg=c['background'])
    row2.pack(fill='x', padx=30, pady=(3, 13))
    ttk.Button(row2, text='Восстановить удалённые',
               style='Ghost.TButton', command=show_deleted).pack(side='left')
    ttk.Button(row2, text='Продолжить', style='Primary.TButton',
               command=select).pack(side='right')
    names.bind('<Double-Button-1>', lambda e: select())
    names.bind('<<ListboxSelect>>', show_details)

    reload()
    dialog.grab_set()
    dialog.focus_force()
    root.wait_window(dialog)
    return answer['value']

