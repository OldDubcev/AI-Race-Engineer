"""Shared bug-report dialog for Race Control.

Offline save is always available. Submission is a separate, explicit action
that requires existing local GitHub CLI authentication for the private repo.
"""
import tkinter as tk
from tkinter import ttk, messagebox
from PIL import Image, ImageTk
from bug_reports import ReportError, create_report, submit_report, list_reports, attach_screenshots, remove_pending_screenshots
from diagnostics import preview as diagnostic_preview
from screenshots import from_clipboard, ScreenshotError, MAX_SCREENSHOTS
from ui.profile_transfer import run_operation
from ui.theme import COLORS


def paste_text_from_clipboard(widget):
    """Paste text into Entry/Text without depending on keyboard layout.

    In particular, Tk's virtual <<Paste>> is not always mapped to Ctrl+V
    when Windows uses a Cyrillic keyboard layout. Never paste an image as
    text here; image attachment handling is a separate, opt-in feature.
    """
    if str(widget.cget('state')) != 'normal':
        return 'break'
    try:
        text = widget.clipboard_get()
    except tk.TclError:
        # Empty clipboard or clipboard holds a bitmap rather than text.
        return 'break'
    if not isinstance(text, str) or not text:
        return 'break'
    try:
        widget.delete('sel.first', 'sel.last')
    except tk.TclError:
        pass
    if isinstance(widget, tk.Text):
        widget.insert('insert', text)
        widget.see('insert')
    else:
        widget.insert('insert', text)
    return 'break'


def select_all_text(widget):
    """Select all editable report text on Windows with any keyboard layout."""
    if str(widget.cget('state')) != 'normal':
        return 'break'
    widget.focus_set()
    if isinstance(widget, tk.Text):
        widget.tag_add('sel', '1.0', 'end-1c')
        widget.mark_set('insert', '1.0')
        widget.see('1.0')
    else:
        widget.selection_range(0, 'end')
        widget.icursor('end')
    return 'break'


def wire_text_clipboard(widget):
    """Explicit paste shortcut and context-menu, per editable widget."""
    def ctrl_key(event):
        # Windows physical V key = keycode 86, even on Russian layout.
        # Keysym fallback also handles other Tk implementations.
        is_v = (event.keycode == 86 or
                event.keysym.lower() in ('v', 'cyrillic_em'))
        if not (event.state & 0x4):
            return None
        if is_v:
            try:
                value = widget.clipboard_get()
            except tk.TclError:
                on_image = getattr(widget, '_are_on_image', None)
                if on_image is not None:
                    on_image()
                return 'break'
            return paste_text_from_clipboard(widget)
        # Ctrl+A must use the physical key on RU keyboard layouts as well.
        is_a = (event.keycode == 65 or
                event.keysym.lower() in ('a', 'cyrillic_ef'))
        if is_a:
            return select_all_text(widget)
        return None

    widget.bind('<Control-KeyPress>', ctrl_key)
    widget.bind('<Shift-Insert>',
                lambda event: paste_text_from_clipboard(widget))

    menu = tk.Menu(widget, tearoff=False)
    menu.add_command(label='Вставить', command=lambda: paste_text_from_clipboard(widget))
    menu.add_command(label='Выделить всё',
                     command=lambda: select_all_text(widget))

    def popup(event):
        if str(widget.cget('state')) == 'normal':
            widget.focus_set()
            menu.tk_popup(event.x_root, event.y_root)
            menu.grab_release()
        return 'break'
    widget.bind('<Button-3>', popup)
    return widget


def show_report_dialog(parent, version):
    c = COLORS
    dialog = tk.Toplevel(parent)
    dialog.title('AI Race Engineer — Сообщить об ошибке')
    dialog.geometry(f"{min(760, parent.winfo_screenwidth()-60)}x"
                    f"{min(700, parent.winfo_screenheight()-130)}")
    dialog.minsize(620, 500)
    dialog.configure(bg=c['background'])
    dialog.transient(parent)
    # The original notebook can be 1366x768 / 125% scaling. Allow the
    # report to scroll rather than clipping attachment and Submit controls.
    scroller=tk.Frame(dialog,bg=c['background'])
    scroller.pack(fill='both',expand=True)
    canvas=tk.Canvas(scroller,bg=c['background'],highlightthickness=0)
    scrollbar=ttk.Scrollbar(scroller,orient='vertical',command=canvas.yview)
    scrollbar.pack(side='right',fill='y')
    canvas.pack(side='left',fill='both',expand=True)
    canvas.configure(yscrollcommand=scrollbar.set)
    frame=tk.Frame(canvas,bg=c['background'],padx=24,pady=18)
    window=canvas.create_window((0,0),window=frame,anchor='nw')
    frame.bind('<Configure>',lambda _e:canvas.configure(scrollregion=canvas.bbox('all')))
    canvas.bind('<Configure>',lambda e:canvas.itemconfig(window,width=e.width))
    canvas.bind('<MouseWheel>',lambda e:canvas.yview_scroll(-1 if e.delta>0 else 1,'units'))
    tk.Label(frame, text='СООБЩИТЬ ОБ ОШИБКЕ',
             bg=c['background'], fg=c['blue'],
             font=('Segoe UI', 15, 'bold')).pack(anchor='w')
    tk.Label(frame,
             text='Отчёт сначала сохраняется только на вашем ПК. '
                  'Отправка в закрытый GitHub выполняется отдельно, '
                  'только с вашего согласия.',
             bg=c['background'], fg=c['muted'], font=('Segoe UI', 9),
             wraplength=600, justify='left').pack(anchor='w', pady=(6, 12))

    def entry(label):
        tk.Label(frame, text=label, bg=c['background'], fg=c['text'],
                 font=('Segoe UI', 10, 'bold')).pack(anchor='w', pady=(8, 4))
        field = tk.Entry(frame, font=('Segoe UI', 10),
                         bg=c['surface'], fg=c['text'],
                         insertbackground=c['text'], relief='flat')
        field.pack(fill='x', ipady=8)
        field._are_on_image = lambda: paste_screenshot()
        wire_text_clipboard(field)
        return field

    title = entry('Краткое описание *')

    def body_field(label, height):
        tk.Label(frame, text=label, bg=c['background'], fg=c['text'],
                 font=('Segoe UI', 10, 'bold')).pack(anchor='w', pady=(8, 4))
        field = tk.Text(frame, height=height, wrap='word',
                        bg=c['surface'], fg=c['text'],
                        insertbackground=c['text'], relief='flat',
                        font=('Segoe UI', 10))
        field.pack(fill='x')
        field._are_on_image = lambda: paste_screenshot()
        wire_text_clipboard(field)
        return field

    details = body_field('Что произошло *', 5)
    steps = body_field('Как воспроизвести *', 4)
    # Capture a tiny allowlisted diagnostic snapshot once per report dialog.
    # This never touches SQLite, UUIDs, game packets or network resources.
    diagnostic_text = diagnostic_preview(version)
    include_diagnostics = tk.BooleanVar(value=True)
    diagnostics_row = tk.Frame(frame, bg=c['background'])
    diagnostics_row.pack(fill='x', pady=(8, 0))
    ttk.Checkbutton(
        diagnostics_row, variable=include_diagnostics,
        text='Добавить техническую сводку (версия, Windows, среда запуска)'
    ).pack(side='left')
    ttk.Button(
        diagnostics_row, text='Предпросмотр',
        command=lambda: messagebox.showinfo(
            'Техническая сводка — без личных данных',
            diagnostic_text, parent=dialog),
        style='Ghost.TButton'
    ).pack(side='right')
    tk.Label(frame,
             text='Без профилей, UUID, SQLite, записей гонок и сырых UDP. '
                  'Состав сводки можно посмотреть и исключить до отправки.',
             bg=c['background'], fg=c['muted'],
             wraplength=600, justify='left',
             font=('Segoe UI', 9)).pack(anchor='w', pady=(5, 2))
    shots = []
    screenshot_status = tk.StringVar(value='Скриншоты: нет (Win + Shift + S → Ctrl + V)')
    preview_image = tk.Label(frame, bg=c['background'], fg=c['muted'])
    preview_image.pack(anchor='w')
    tk.Label(frame, textvariable=screenshot_status, bg=c['background'],
             fg=c['muted'], font=('Segoe UI', 9)).pack(anchor='w')

    def update_shot_preview():
        if not shots:
            preview_image.config(image='', text='')
            preview_image.image = None
            screenshot_status.set('Скриншоты: нет (Win + Shift + S → Ctrl + V)')
            return
        from io import BytesIO
        image = Image.open(BytesIO(shots[-1][0]))
        image.thumbnail((175, 85))
        thumb = ImageTk.PhotoImage(image)
        preview_image.config(image=thumb)
        preview_image.image = thumb
        screenshot_status.set(f'Скриншоты: {len(shots)}/{MAX_SCREENSHOTS} • '
                              f'последний {len(shots[-1][0])//1024} КиБ')

    def paste_screenshot():
        if state['receipt_id'] is not None:
            return
        if len(shots) >= MAX_SCREENSHOTS:
            messagebox.showinfo('Скриншот', 'Максимум три изображения', parent=dialog)
            return
        try:
            shots.append(from_clipboard())
        except (ScreenshotError, OSError) as exc:
            messagebox.showwarning('Буфер обмена', str(exc), parent=dialog)
            return
        update_shot_preview()

    def delete_screenshot():
        if state['receipt_id'] is not None or not shots:
            return
        shots.pop()
        update_shot_preview()

    shot_row = tk.Frame(frame, bg=c['background'])
    shot_row.pack(fill='x', pady=(3, 0))
    ttk.Button(shot_row, text='Вставить скриншот (Ctrl + V)',
               command=paste_screenshot, style='Ghost.TButton').pack(side='left')
    ttk.Button(shot_row, text='Удалить последний', command=delete_screenshot,
               style='Ghost.TButton').pack(side='left', padx=8)
    # Ctrl+V on the dialog background; text widgets handle text and bitmap
    # separately, preserving the already accepted keyboard shortcuts.
    dialog.bind('<Control-KeyPress>', lambda e:
                paste_screenshot() if e.keycode == 86
                and not isinstance(e.widget, (tk.Entry, tk.Text)) else None)

    receipt_info = tk.StringVar(value='Отчёт ещё не сохранён')
    tk.Label(frame, textvariable=receipt_info,
             bg=c['background'], fg=c['muted'],
             font=('Segoe UI', 10)).pack(anchor='w', pady=(6, 8))
    actions = tk.Frame(frame, bg=c['background'])
    actions.pack(fill='x', pady=(4, 0))
    state = {'receipt_id': None}

    def save():
        if state['receipt_id'] is not None:
            return state['receipt_id']
        try:
            item = create_report(title.get(), details.get('1.0', 'end-1c'),
                                 steps.get('1.0', 'end-1c'), version,
                                 diagnostics=(diagnostic_text
                                              if include_diagnostics.get()
                                              else None))
        except (ReportError, OSError) as exc:
            messagebox.showerror('Отчёт', str(exc), parent=dialog)
            return None
        try:
            if shots:
                item = attach_screenshots(item['receipt_id'], list(shots))
        except (ReportError, OSError) as exc:
            messagebox.showerror('Скриншоты',str(exc),parent=dialog)
            return None
        state['receipt_id'] = item['receipt_id']
        receipt_info.set('Сохранено локально: ' + item['receipt_id'])
        for widget in (title, details, steps):
            widget.configure(state='disabled')
        save_button.configure(state='disabled')
        return item['receipt_id']

    def send():
        receipt = save()
        if receipt is None:
            return
        if not messagebox.askyesno(
                'Отправить отчёт',
                'Отправить введённый текст и выбранные вложения в приватный GitHub?\n'
                f'Скриншотов: {len(shots)}. Файлы попадут в приватную ветку GitHub, '
                'где сохраняются в истории репозитория.\n'
                'Профили, SQLite и телеметрия не отправляются.\n\n'
                'Отправка требует авторизации GitHub CLI на этом компьютере.',
                parent=dialog):
            return
        try:
            item = run_operation(dialog, 'Отправка отчёта об ошибке',
                                 lambda progress: (
                                     progress('Создание приватной GitHub Issue…'),
                                     submit_report(receipt))[1])
        except (ReportError, OSError) as exc:
            messagebox.showwarning('Отправка не завершена', str(exc),
                                   parent=dialog)
            return
        receipt_info.set('Отправлено: ' + receipt)
        messagebox.showinfo('Отчёт отправлен',
                            'Задача создана в приватном GitHub:\n' +
                            item['issue_url'] + '\n\n'
                            'Постоянный BUG-код будет присвоен при разборе.',
                            parent=dialog)
        send_button.configure(state='disabled')

    def queued():
        pending = list_reports(status='pending')
        if not pending:
            messagebox.showinfo('Очередь отчётов',
                                'Нет отложенных отчётов для отправки.',
                                parent=dialog)
            return
        win = tk.Toplevel(dialog)
        win.title('Отложенные отчёты')
        win.geometry('600x340')
        win.minsize(540, 300)
        win.configure(bg=c['background'])
        win.transient(dialog)
        tk.Label(win, text='СОХРАНЁННЫЕ ОТЧЁТЫ',
                 bg=c['background'], fg=c['blue'],
                 font=('Segoe UI', 12, 'bold')).pack(anchor='w', padx=20, pady=12)
        items = tk.Listbox(win, bg=c['surface'], fg=c['text'],
                           selectbackground=c['surface_high'],
                           font=('Segoe UI', 10), height=9)
        items.pack(fill='both', expand=True, padx=20, pady=6)
        for report in pending:
            items.insert('end', report['receipt_id'] + ' — ' + report['title'])

        def selected_report():
            selected = items.curselection()
            if not selected:
                messagebox.showinfo('Отчёт', 'Выберите сохранённый отчёт.', parent=win)
                return None
            return pending[selected[0]]

        def preview_stored():
            report = selected_report()
            if report is None:return
            shots = report.get('screenshots') or []
            if not shots:
                messagebox.showinfo('Скриншоты', 'У этого отчёта нет вложений.', parent=win)
                return
            from io import BytesIO
            from bug_reports import data_folder
            pop = tk.Toplevel(win)
            pop.title('Скриншоты отчёта')
            pop.configure(bg=c['background'])
            pop.geometry('640x500')
            tk.Label(pop, text=f'Снимки: {len(shots)} • приватно, после согласия',
                     bg=c['background'], fg=c['text']).pack(padx=12, pady=8)
            gallery = tk.Frame(pop, bg=c['background'])
            gallery.pack(fill='both', expand=True)
            for shot in shots:
                image_bytes = (data_folder() / report['receipt_id'] / shot['name']).read_bytes()
                picture = Image.open(BytesIO(image_bytes))
                picture.thumbnail((500, 120))
                thumb = ImageTk.PhotoImage(picture)
                view = tk.Label(gallery, image=thumb, bg=c['background'])
                view.image = thumb
                view.pack(pady=5)
            ttk.Button(pop, text='Закрыть', command=pop.destroy).pack(pady=8)

        def remove_stored():
            report = selected_report()
            if report is None:return
            if not messagebox.askyesno('Удалить скриншоты',
                   'Удалить все локальные, ещё не отправленные скриншоты? '
                   'Текст отчёта сохранится.', parent=win):
                return
            try:
                changed = remove_pending_screenshots(report['receipt_id'])
            except (OSError, ReportError) as exc:
                messagebox.showerror('Скриншоты',str(exc),parent=win)
                return
            pending[items.curselection()[0]] = changed
            messagebox.showinfo('Скриншоты', 'Вложения удалены из локального отчёта.',
                                parent=win)

        def retry():
            selected = items.curselection()
            if not selected:
                messagebox.showinfo('Отчёт', 'Выберите сохранённый отчёт.',
                                    parent=win)
                return
            report = pending[selected[0]]
            count = len(report.get('screenshots') or [])
            body = ('Отправить сохранённый отчёт ' + report['receipt_id'] +
                    f' в приватный GitHub Issues?\nСкриншотов: {count}. '
                    'Подтверждённые изображения сохраняются в приватной ветке '
                    'GitHub и истории репозитория.\nНикакой скрытой отправки.')
            if not messagebox.askyesno('Подтвердите отправку', body, parent=win):
                return
            try:
                sent = run_operation(
                    win, 'Отправка сохранённого отчёта',
                    lambda progress: (
                        progress('Отправка в закрытый GitHub…'),
                        submit_report(report['receipt_id']))[1])
            except (ReportError, OSError) as exc:
                messagebox.showwarning('Не отправлено', str(exc), parent=win)
                return
            messagebox.showinfo('Отчёт отправлен', sent['issue_url'],
                                parent=win)
            win.destroy()

        row = tk.Frame(win, bg=c['background'])
        row.pack(fill='x', padx=20, pady=12)
        ttk.Button(row, text='Отправить выбранный',
                   command=retry, style='Primary.TButton').pack(side='left')
        ttk.Button(row,text='Просмотр снимков',command=preview_stored).pack(side='left',padx=4)
        ttk.Button(row,text='Удалить снимки',command=remove_stored).pack(side='left',padx=4)
        ttk.Button(row, text='Закрыть',
                   command=win.destroy).pack(side='right')
        win.grab_set()
        dialog.wait_window(win)
        if dialog.winfo_exists():
            dialog.grab_set()

    save_button = ttk.Button(actions, text='Сохранить локально',
                             command=save, style='Ghost.TButton')
    save_button.pack(side='left')
    send_button = ttk.Button(actions, text='Сохранить и отправить',
                             command=send, style='Primary.TButton')
    send_button.pack(side='left', padx=8)
    ttk.Button(actions, text='Отложенные отчёты',
               command=queued, style='Ghost.TButton').pack(side='left', padx=3)
    ttk.Button(actions, text='Закрыть',
               command=dialog.destroy).pack(side='right')
    title.focus_set()
    dialog.grab_set()
    parent.wait_window(dialog)
