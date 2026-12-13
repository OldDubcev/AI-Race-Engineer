"""Shared premium dark pit-wall design foundation (Tk/ttk).

The v0.6.0 shell is new; internal telemetry panels are deliberately kept
compatible with the user-accepted v0.5.2 layouts until dedicated UI releases.
"""
import tkinter as tk
from tkinter import ttk

COLORS = {
    'background':'#0b1220',
    'surface':'#1a2232',
    'surface_high':'#2b3648',
    'surface_header':'#101b2a',
    'border':'#35475f',
    'text':'#f0f6ff',
    'muted':'#a8b9cf',
    'blue':'#4dc8ff',
    'success':'#55d6a0',
    'warning':'#f1c36d',
    'danger':'#ed8293',
}

def configure_theme(root):
    root.configure(background=COLORS['background'])
    style=ttk.Style(root)
    style.theme_use('clam')
    c=COLORS
    style.configure('.',font=('Segoe UI',10))
    style.configure('TNotebook',background=c['background'],borderwidth=0,tabmargins=(0,0,0,0))
    style.configure('TNotebook.Tab',background=c['surface'],foreground=c['muted'],
                    padding=(18,11),font=('Segoe UI',10,'bold'),borderwidth=0)
    style.map('TNotebook.Tab',background=[('selected',c['surface_high']),
                                         ('active','#243a60')],
              foreground=[('selected',c['text']),('active',c['text'])])
    style.configure('Treeview',background=c['surface'],fieldbackground=c['surface'],
                    foreground=c['text'],rowheight=29,borderwidth=0,
                    font=('Segoe UI',10))
    style.configure('Treeview.Heading',background=c['surface_high'],
                    foreground=c['text'],font=('Segoe UI',10,'bold'),
                    borderwidth=0,padding=(5,7))
    style.map('Treeview',background=[('selected','#335d9b')])
    style.configure('TButton',background='#244678',foreground=c['text'],
                    padding=(11,9),font=('Segoe UI',10,'bold'),borderwidth=0)
    style.map('TButton',background=[('active','#335c99'),('disabled','#273449')],
              foreground=[('disabled',c['muted'])])
    style.configure('Primary.TButton',background='#376dc0',
                    foreground='#ffffff',padding=(13,11))
    style.map('Primary.TButton',background=[('active','#4882d8')])
    style.configure('Ghost.TButton',background=c['surface'],
                    foreground=c['text'],padding=(11,9))
    style.map('Ghost.TButton',background=[('active',c['surface_high'])])
    # Explicit combobox palette: without it Windows opens the legacy
    # white OS-themed control in our otherwise dark profile form.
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

def header(root, version, identity, on_profiles):
    """Reusable semantic shell: brand, engineer identity and transport status."""
    c=COLORS
    top=tk.Frame(root,bg=c['background'])
    top.pack(fill='x',padx=20,pady=(13,4))
    left=tk.Frame(top,bg=c['background']);left.pack(side='left',fill='x',expand=True)
    tk.Label(left,text='ARE',bg=c['background'],
             fg=c['text'],font=('Segoe UI',23,'bold')).pack(side='left')
    tk.Label(left,text=' /  AI RACE ENGINEER',bg=c['background'],
             fg=c['muted'],font=('Segoe UI',17,'bold')).pack(side='left',pady=(5,0))
    tk.Label(left,text='   RACE CONTROL',bg=c['background'],
             fg=c['blue'],font=('Segoe UI',9,'bold')).pack(side='left',pady=(9,0))
    status=tk.Label(top,text='ОЖИДАНИЕ',bg=c['background'],fg=c['blue'],
                    font=('Segoe UI',11,'bold'))
    status.pack(side='right',padx=(12,0))
    ribbon=tk.Frame(root,bg=c['surface_header'],height=43)
    ribbon.pack(fill='x',padx=20,pady=(2,7))
    ribbon.pack_propagate(False)
    tk.Label(ribbon,text=f'F1 2026  /  {version}',bg=c['surface_header'],
             fg=c['muted'],font=('Segoe UI',9)).pack(side='left',padx=(13,7))
    tk.Frame(ribbon,bg=c['border'],width=1).pack(side='left',fill='y',pady=11)
    text=f'  ПИЛОТ  {identity.pilot_name}    /    ИНЖЕНЕР  {identity.engineer_name}'
    identity_label=tk.Label(ribbon,text=text,bg=c['surface_header'],
               fg=c['text'],font=('Segoe UI',10,'bold'))
    identity_label.pack(side='left',padx=(10,0))
    ttk.Button(ribbon,text='Сменить профиль',style='Ghost.TButton',
               command=on_profiles).pack(side='right',padx=5,pady=3)
    return status,identity_label

def identity_text(identity):
    return f'  ПИЛОТ  {identity.pilot_name}    /    ИНЖЕНЕР  {identity.engineer_name}'
