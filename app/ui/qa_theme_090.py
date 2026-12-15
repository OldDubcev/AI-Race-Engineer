"""G2 QA-only ttk color adapter. Never modify signed v0.8.4 ui/theme.py.

The legacy ProfileStore onboarding owns ttk style names Primary/Ghost.
Call its original configure_theme, then refine only the *QA root* styles.
"""
from ui.theme import configure_theme as configure_legacy_theme, COLORS
from tkinter import ttk


def configure_qa_theme(root):
    style=configure_legacy_theme(root)
    c=COLORS
    style.configure('TCombobox', padding=(9,7),
                    fieldbackground=c['surface'], foreground=c['text'],
                    background=c['surface_high'], arrowcolor=c['muted'],
                    selectbackground=c['surface_high'],
                    selectforeground=c['text'], borderwidth=0)
    style.map('TCombobox',
              fieldbackground=[('readonly',c['surface']),
                               ('disabled',c['surface'])],
              foreground=[('readonly',c['text']),
                          ('disabled',c['muted'])],
              background=[('readonly',c['surface_high']),
                          ('active',c['surface_high'])])
    root.option_add('*TCombobox*Listbox.background',c['surface'])
    root.option_add('*TCombobox*Listbox.foreground',c['text'])
    root.option_add('*TCombobox*Listbox.selectBackground','#335d9b')
    root.option_add('*TCombobox*Listbox.selectForeground','#ffffff')
    return style
