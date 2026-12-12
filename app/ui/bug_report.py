"""Shared bug-report dialog for Race Control.

Offline save is always available. Submission is a separate, explicit action
that requires existing local GitHub CLI authentication for the private repo.
"""
import tkinter as tk
from tkinter import ttk, messagebox
from bug_reports import ReportError, create_report, submit_report
from ui.theme import COLORS


def show_report_dialog(parent, version):
    c = COLORS
    dialog = tk.Toplevel(parent)
    dialog.title('AI Race Engineer — Сообщить об ошибке')
    dialog.geometry('680x655')
    dialog.minsize(630, 590)
    dialog.configure(bg=c['background'])
    dialog.transient(parent)
    frame = tk.Frame(dialog, bg=c['background'])
    frame.pack(fill='both', expand=True, padx=24, pady=18)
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
        return field

    details = body_field('Что произошло *', 5)
    steps = body_field('Как воспроизвести *', 4)
    tk.Label(frame,
             text='Не вставляйте пароли, токены, личные данные или приватную '
                  'телеметрию. Никакие файлы и логи не прикрепляются автоматически.',
             bg=c['background'], fg=c['warning'],
             wraplength=600, justify='left',
             font=('Segoe UI', 9)).pack(anchor='w', pady=(12, 4))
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
                                 steps.get('1.0', 'end-1c'), version)
        except (ReportError, OSError) as exc:
            messagebox.showerror('Отчёт', str(exc), parent=dialog)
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
                'Отправить явно введённый текст в приватный GitHub Issues?\n'
                'Профили, SQLite и телеметрия не отправляются.\n\n'
                'Отправка требует авторизации GitHub CLI на этом компьютере.',
                parent=dialog):
            return
        try:
            item = submit_report(receipt)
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

    save_button = ttk.Button(actions, text='Сохранить локально',
                             command=save, style='Ghost.TButton')
    save_button.pack(side='left')
    send_button = ttk.Button(actions, text='Сохранить и отправить',
                             command=send, style='Primary.TButton')
    send_button.pack(side='left', padx=8)
    ttk.Button(actions, text='Закрыть',
               command=dialog.destroy).pack(side='right')
    title.focus_set()
    dialog.grab_set()
    parent.wait_window(dialog)
