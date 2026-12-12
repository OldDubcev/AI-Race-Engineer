"""Offline pilot/engineer chooser. No racing driver identity is inferred."""
import tkinter as tk
from tkinter import ttk, messagebox

from profiles import PERSONAS, ProfileError
from ui.theme import COLORS


def choose_profile(root, store, initial=False):
    """Return chosen Identity or None. A modal dialog runs before UDP starts."""
    c=COLORS
    answer={'value':None}
    dialog=tk.Toplevel(root)
    dialog.title('AI Race Engineer / Профили')
    dialog.geometry('670x540')
    dialog.minsize(580,450)
    dialog.configure(bg=c['background'])
    dialog.protocol('WM_DELETE_WINDOW',dialog.destroy)

    tk.Label(dialog,text='ВАШ ГАРАЖ',bg=c['background'],fg=c['blue'],
             font=('Segoe UI',11,'bold')).pack(anchor='w',padx=30,pady=(23,3))
    tk.Label(dialog,text='Выберите пилота',bg=c['background'],fg=c['text'],
             font=('Segoe UI',23,'bold')).pack(anchor='w',padx=30)
    tk.Label(dialog,text='Каждый инженер хранит свою историю отдельно. Игровую команду и пилота выбирают уже в F1.',
             bg=c['background'],fg=c['muted'],font=('Segoe UI',10),
             wraplength=590,justify='left').pack(anchor='w',padx=30,pady=(4,16))

    names=tk.Listbox(dialog,bg=c['surface'],fg=c['text'],selectbackground='#294f88',
                     activestyle='none',height=6,font=('Segoe UI',12),
                     highlightthickness=1,highlightbackground=c['border'],
                     bd=0,exportselection=False)
    names.pack(fill='both',expand=True,padx=30,pady=5)
    profiles=[]
    def reload(selected_id=None):
        nonlocal profiles
        profiles=store.list_profiles()
        names.delete(0,'end')
        for person in profiles:
            names.insert('end',f'  {person.pilot_name}     •     инженер: {person.engineer_name}  [{person.persona}]')
        if profiles:
            index=next((i for i,p in enumerate(profiles) if p.profile_id==selected_id),None)
            if index is None:
                active=store.active()
                index=next((i for i,p in enumerate(profiles) if active and p.profile_id==active.profile_id),0)
            names.selection_set(index)
            names.see(index)
    reload()

    actions=tk.Frame(dialog,bg=c['background'])
    actions.pack(fill='x',padx=30,pady=(8,15))
    def select():
        i=names.curselection()
        if not i:return messagebox.showwarning('Выбор пилота','Сначала выберите профиль.',parent=dialog)
        answer['value']=store.choose(profiles[i[0]].profile_id)
        dialog.destroy()
    def create_or_edit(edit=False):
        selected=names.curselection()
        existing=profiles[selected[0]] if edit and selected else None
        if edit and not existing:
            messagebox.showinfo('Профиль','Выберите пилота для изменения инженера.',parent=dialog)
            return
        win=tk.Toplevel(dialog);win.title('Инженер / Настройка');win.geometry('475x355')
        win.resizable(False,False);win.configure(bg=c['background'])
        win.transient(dialog)
        form=tk.Frame(win,bg=c['background']);form.pack(fill='both',expand=True,padx=25,pady=18)
        tk.Label(form,text='НОВЫЙ ПРОФИЛЬ' if not edit else 'НАСТРОЙКИ ИНЖЕНЕРА',
                 bg=c['background'],fg=c['blue'],font=('Segoe UI',10,'bold')).pack(anchor='w')
        tk.Label(form,text='Имя пилота',bg=c['background'],fg=c['muted']).pack(anchor='w',pady=(15,2))
        pilot=tk.Entry(form,font=('Segoe UI',12),bg=c['surface'],fg=c['text'],
                       insertbackground=c['text'],relief='flat',bd=8)
        pilot.insert(0,existing.pilot_name if existing else '')
        pilot.configure(state='disabled' if edit else 'normal')
        pilot.pack(fill='x')
        tk.Label(form,text='Имя персонального инженера',bg=c['background'],fg=c['muted']).pack(anchor='w',pady=(10,2))
        eng=tk.Entry(form,font=('Segoe UI',12),bg=c['surface'],fg=c['text'],
                     insertbackground=c['text'],relief='flat',bd=8)
        eng.insert(0,existing.engineer_name if existing else ('Владимир' if not profiles else ''))
        eng.pack(fill='x')
        tk.Label(form,text='Характер (будущие реплики)',bg=c['background'],fg=c['muted']).pack(anchor='w',pady=(10,2))
        style=ttk.Combobox(form,values=list(PERSONAS),state='readonly',font=('Segoe UI',11))
        style.set(existing.persona if existing else 'живой')
        style.pack(fill='x')
        def save():
            try:
                if edit:
                    item=store.update_engineer(existing.profile_id,eng.get(),style.get())
                else:
                    item=store.create(pilot.get(),eng.get(),style.get())
                reload(item.profile_id)
                win.destroy()
            except (ProfileError,ValueError) as e:
                messagebox.showerror('Профиль',str(e),parent=win)
        ttk.Button(form,text='Сохранить',style='Primary.TButton',command=save).pack(fill='x',pady=(16,0))
        win.grab_set()
        win.focus_force()
    ttk.Button(actions,text='Создать пилота и инженера',style='Primary.TButton',
               command=create_or_edit).pack(side='left',padx=(0,8))
    ttk.Button(actions,text='Изменить инженера',style='Ghost.TButton',
               command=lambda:create_or_edit(True)).pack(side='left')
    ttk.Button(actions,text='Продолжить',command=select).pack(side='right')
    names.bind('<Double-Button-1>',lambda e:select())
    dialog.bind('<Return>',lambda e:select())
    dialog.grab_set()
    dialog.focus_force()
    root.wait_window(dialog)
    return answer['value']
