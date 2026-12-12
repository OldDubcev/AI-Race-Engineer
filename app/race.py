import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from replay import Archive, load, library, recording_info, rewind, merge_participant_names
from session_metadata import from_packet as session_from_packet
from storage import RECORDINGS, export_profile, import_profile
from strategy import analyse
from profiles import ProfileStore, ProfileError
from ui.theme import configure_theme, header, identity_text, COLORS
from ui.onboarding import choose_profile
from ui.profile_transfer import run_operation
from ui.bug_report import show_report_dialog
from diagnostics import record_event
from qol import PacketHealth, completed_lap_index, next_completed_lap, lap_text
from bookmarks import read as read_bookmarks, add as add_bookmark, delete as delete_bookmark, rename as rename_bookmark, BookmarkError
import bisect,socket,struct,time,json,pathlib,sys,csv,os,threading,queue,re
ROOT=pathlib.Path(__file__).resolve().parent

def read_app_version(root=ROOT):
    """Display version from the installed package, never from a hard-coded UI label."""
    try:
        data=json.loads((root/'version.json').read_text(encoding='utf-8'))
        value=data['version']
        if data.get('product')!='AI Race Engineer' or not isinstance(value,str):
            raise ValueError('incorrect product/version')
        if not re.fullmatch(r'(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)',value):
            raise ValueError('invalid version string')
        return 'v'+value
    except (OSError,ValueError,TypeError,KeyError):
        return 'версия не определена'

APP_VERSION=read_app_version()
SIZES={1:926,2:1399,6:1448,7:1445,10:1133}
def decode(b):
 if len(b)<29 or b[:2]!=b'\xea\x07' or b[5]!=1:return {}
 p,i=b[6],b[27]
 if i>=24 or len(b)!=SIZES.get(p):return {}
 u=lambda f,o:struct.unpack_from('<'+f,b,o)[0]
 if p==1:
  session=session_from_packet(b)
  result=dict(track=u('b',30),air=u('b',31),total=b[32])
  if session:
   result.update(session_type_id=session['session_type_id'],
                 circuit_id=session['circuit_id'])
  return result
 o=29+i*{2:57,6:59,7:59,10:46}[p]
 if p==6:return dict(speed=u('H',o),gear=u('b',o+15),rpm=u('H',o+16),surface=list(b[o+30:o+34]),inner=list(b[o+34:o+38]),throttle=u('f',o+2),brake=u('f',o+10))
 if p==10:return dict(wear=list(struct.unpack_from('<4f',b,o)))
 if p==7:return dict(fuel=u('f',o+5),reserve=u('f',o+13),compound=b[o+26],age=b[o+27],ers=u('f',o+37)/40000)
 if p==2:return dict(position=b[o+32],lap=b[o+33],lastlap=u('I',o),current=u('I',o+4))
 return {}
def field_packet(b):
 if len(b)<29 or b[:2]!=b'\xea\x07' or b[5]!=1:return {}
 p=b[6];u=lambda f,o:struct.unpack_from('<'+f,b,o)[0]
 if p==4 and len(b)==1470:
  return {'names':{i:b[40+i*60:72+i*60].split(b'\0')[0].decode('utf-8','replace') for i in range(min(b[29],24))}}
 if p==2 and len(b)==1399:
  return {'laps':{i:dict(pos=b[o+32],lap=b[o+33],last=u('I',o),gap=u('H',o+14)+60000*b[o+16],leader=u('H',o+17)+60000*b[o+19]) for i in range(24) for o in [29+i*57] if 1<=b[o+32]<=24}}
 if p==7 and len(b)==1445:
  return {'tyres':{i:(b[29+i*59+26],b[29+i*59+27]) for i in range(24)}}
 if p==10 and len(b)==1133 and b[27]<24:
  o=29+b[27]*46
  return {'damage':list(b[o+24:o+30]),'engine':list(b[o+38:o+44])}
 return {}
if '--healthcheck' in sys.argv:
 # Standalone portable EXE smoke check: no Tk windows, UDP sockets or user profiles.
 assert APP_VERSION.startswith('v') and APP_VERSION!='версия не определена', 'Version metadata missing'
 assert callable(decode) and callable(analyse) and callable(load) and callable(ProfileStore)
 sys.exit(0)

if '--test' in sys.argv:
 for path in sys.argv[2:]:
  for line in open(path,encoding='utf-8'):
   a=json.loads(line);d=decode(bytes.fromhex(a['hex']));print(a['key'],d,field_packet(bytes.fromhex(a['hex'])))
 assert decode(b'')=={}
 sys.exit()
BG=COLORS['background'];P=COLORS['surface'];FG=COLORS['text'];M=COLORS['muted'];B=COLORS['blue'];G=COLORS['success']
r=tk.Tk();r.title(f'AI Race Engineer | {APP_VERSION}');r.geometry(f'{min(1220,r.winfo_screenwidth()-80)}x{min(780,r.winfo_screenheight()-90)}');r.minsize(940,630);r.configure(bg=BG)
style=configure_theme(r)
try:
 profile_store=ProfileStore()
 r.withdraw()
 identity=choose_profile(r,profile_store,initial=True)
except (ProfileError,OSError) as exc:
 r.deiconify()
 messagebox.showerror('Профили','Безопасное открытие профилей невозможно. Данные не изменены.\n'+str(exc))
 r.destroy()
 sys.exit(1)
if identity is None:
 r.destroy()
 sys.exit(0)
r.deiconify()

def select_identity():
 global identity,archive,replay_active,playing,replay_state,replay_rows,replay_times,replay_lap_summaries,uid,idx,registered_paths,analysis_cache,baseline,delta,safety,last,logged,count
 if archive.db:
  messagebox.showwarning('Смена профиля','Сначала завершите приложение и текущую запись. Владелец начатой сессии не меняется.')
  return
 # A long ZIP backup must not compete with Replay playback/analysis.
 playing=False
 if replay_active:render_player()
 chosen=choose_profile(r,profile_store,protected_profile_id=identity.profile_id)
 if chosen is None:return
 previous=identity.profile_id
 identity=chosen
 identity_label.configure(text=identity_text(identity))
 if chosen.profile_id != previous:
  replay_active=False;playing=False;replay_state=None;replay_rows=[];replay_times=[];replay_lap_summaries=[]
  archive=Archive(profile_store.recording_dir(identity.profile_id,create=True))
  registered_paths=set()
  uid=None;idx=None;baseline=None;delta=None;safety=0;last=0;logged=0;count=0;analysis_cache=None
  data.clear();stamps.clear();field.clear();fieldstamps.clear();captured.clear()
  live_rows.clear();live_lap_summaries.clear()
  refresh()
  render_player()
 status.configure(text='ОЖИДАНИЕ',fg=B)

def lab(f,t='',size=11,color=FG,bg=P):
 return tk.Label(f,text=t,font=('Segoe UI',size),fg=color,bg=bg,anchor='w')

status,identity_label=header(r,APP_VERSION,identity,select_identity)
feedback_row=tk.Frame(r,bg=BG)
feedback_row.pack(fill='x',padx=18,pady=(0,2))
ttk.Button(feedback_row,text='Сообщить об ошибке',
           command=lambda:show_report_dialog(r,APP_VERSION),
           style='Ghost.TButton').pack(side='right',padx=2)
playerbar=tk.Frame(r,bg=P);playerbar.pack(side='bottom',fill='x',padx=18,pady=8)
nb=ttk.Notebook(r);nb.pack(fill='both',expand=True,padx=18,pady=8)
body=tk.Frame(nb,bg=BG);nb.add(body,text='01  /  RACE CONTROL')
wall=tk.Frame(nb,bg=BG);nb.add(wall,text='02  /  ПЕЛОТОН')
lab(wall,'LIVE TIMING   /   ПЕЛОТОН',19,B,BG).pack(fill='x',padx=12,pady=8)
cols=('pos','name','lap','gap','leader','last','tyre','age');tree=ttk.Treeview(wall,columns=cols,show='headings',height=22)
for k,t,w in zip(cols,['P','ПИЛОТ','КРУГ','ДО ВПЕРЕДИ*','ДО ЛИДЕРА*','КРУГ, ВРЕМЯ','ШИНЫ*','ВОЗРАСТ*'],[45,170,65,125,125,130,100,85]):tree.heading(k,text=t);tree.column(k,width=w,anchor='center',stretch=True)
scroll=ttk.Scrollbar(wall,orient='vertical',command=tree.yview);tree.configure(yscrollcommand=scroll.set);scroll.pack(side='right',fill='y');tree.pack(fill='both',expand=True);tree.tag_configure('player',background='#294778',foreground=FG);tree.tag_configure('odd',background='#192536')
health=tk.Frame(nb,bg=BG);nb.add(health,text='03  /  СОСТОЯНИЕ И АНАЛИТИКА')
lab(health,'СОСТОЯНИЕ БОЛИДА  /  предварительные поля',18,B,BG).pack(fill='x',padx=18,pady=12)
healthtext=lab(health,'—',15,FG,BG);healthtext.pack(fill='x',padx=18,pady=8)
analysistext=lab(health,'Ожидание полного круга',15,FG,BG);analysistext.pack(fill='x',padx=18,pady=12)
lap_summary_label=lab(health,'ПОСЛЕДНИЙ ЗАВЕРШЁННЫЙ КРУГ: нет данных',12,B,BG)
lap_summary_label.pack(fill='x',padx=18,pady=8)
field={};fieldstamps={};baseline=None;delta=None; live_rows=[]; live_lap_summaries=[]; live_clock=0; pending_rewind=None; analysis_cache=None; safety=0
packet_health=PacketHealth()
packet_state=None
archive=Archive(profile_store.recording_dir(identity.profile_id,create=True)); replay_rows=[]; replay_lap_summaries=[]; replay_active=False; replay_state=None
registered_paths=set()
replay_tab=tk.Frame(nb,bg=BG);nb.add(replay_tab,text='04 / RACE REPLAY')
lab(replay_tab,'RACE REPLAY  /  МОИ ЗАЕЗДЫ И LEGACY',20,B,BG).pack(fill='x',padx=20,pady=16)
replay_label=lab(replay_tab,'Личные записи и закреплённые Legacy доступны сразу. Непривязанные — отдельно.',12,FG,BG);replay_label.pack(fill='x',padx=20,pady=10)
playing=False; replay_path=None; replay_clock=0; replay_last=0; replay_times=[]; replay_index=0
mode=tk.StringVar(value='clean'); rate=tk.StringVar(value='1')
style.configure('TButton',background='#294778',foreground=FG,padding=8,borderwidth=0);style.map('TButton',background=[('active','#36578d')]);style.configure('TCombobox',padding=5)
choices=[]; legacy_visible=False; selection=ttk.Combobox(replay_tab,state='readonly',width=80);selection.pack(fill='x',padx=20,pady=8)
library_info_label=lab(replay_tab,'Выберите запись для просмотра сведений.',10,M,BG)
library_info_label.pack(fill='x',padx=20,pady=(0,6))
def update_library_info(_event=None):
 i=selection.current()
 if not 0<=i<len(choices):
  library_info_label.config(text='Архив пуст — записей нет.');return
 try:
  details=recording_info(choices[i][0])
  library_info_label.config(text=(f"Сессия: {details['session']}  •  Трасса: {details['circuit']}  •  "
      f"Дата файла: {details['date']}  •  Последний записанный круг: {details['current_lap'] or '—'}  •  "
      f"Кадры: {details['frames']}"))
 except (OSError,ValueError) as exc:
  library_info_label.config(text='Сведения недоступны: '+str(exc))

def refresh():
 global choices
 owned=library(archive.root)
 choices=[(path,'МОЙ ПРОФИЛЬ  /  '+label) for path,label in owned]
 legacy_index={p for p in profile_store.owned_legacy(identity.profile_id)}
 unassigned={p for p in profile_store.unassigned_legacy()}
 for path,label in library(RECORDINGS):
  if path in legacy_index:
   choices.append((path,'МОЙ ПРОФИЛЬ / LEGACY  /  '+label))
  elif legacy_visible and path in unassigned:
   choices.append((path,'НЕ ПРИВЯЗАНО  /  '+label))
 selection['values']=[x[1] for x in choices]
 if choices:selection.current(0)
 else:selection.set('')
 update_replay_export_state()
 update_library_info()
def refresh_bookmarks():
 bookmarks_list.delete(0, 'end')
 if not replay_active or replay_path is None:return
 try:
  for item in read_bookmarks(replay_path):
   bookmarks_list.insert('end', f"{fmt_time(item['clock']-replay_times[0])}  /  {item['label']}")
 except BookmarkError as exc:
  messagebox.showwarning('Закладки Replay',str(exc))

def add_replay_bookmark():
 if not replay_active or replay_path is None:
  messagebox.showinfo('Закладки Replay','Сначала откройте запись Replay.');return
 from tkinter.simpledialog import askstring
 title=askstring('Закладка Replay','Название момента (до 80 символов):',parent=r)
 if title is None:return
 try:add_bookmark(replay_path,replay_clock,title);record_event('REPLAY_BOOKMARK')
 except (BookmarkError,OSError) as exc:messagebox.showerror('Закладка',str(exc));return
 refresh_bookmarks()

def go_replay_bookmark():
 if not replay_active or replay_path is None:return
 i=bookmarks_list.curselection()
 if not i:return
 try:marks=read_bookmarks(replay_path)
 except BookmarkError as exc:messagebox.showerror('Закладки',str(exc));return
 if i[0]<len(marks):
  clock=marks[i[0]]['clock']
  seek(clock-replay_times[0]);slider.set(replay_clock-replay_times[0])

def rename_replay_bookmark():
 if not replay_active or replay_path is None:return
 selected=bookmarks_list.curselection()
 if not selected:return
 from tkinter.simpledialog import askstring
 try:marks=read_bookmarks(replay_path)
 except BookmarkError as exc:messagebox.showerror('Закладки',str(exc));return
 if selected[0]>=len(marks):return
 item=marks[selected[0]]
 new=askstring('Название закладки','Новое название:',initialvalue=item['label'],parent=r)
 if new is None:return
 try:rename_bookmark(replay_path,item['id'],new)
 except (BookmarkError,OSError) as exc:messagebox.showerror('Закладки',str(exc));return
 refresh_bookmarks()

def remove_replay_bookmark():
 if not replay_active or replay_path is None:return
 i=bookmarks_list.curselection()
 if not i:return
 try:
  marks=read_bookmarks(replay_path)
  if i[0]<len(marks):delete_bookmark(replay_path,marks[i[0]]['id'])
 except (BookmarkError,OSError) as exc:messagebox.showerror('Закладки',str(exc));return
 refresh_bookmarks()

def fmt_time(t):
 t=max(0,int(t));return f'{t//60:02}:{t%60:02}'
def render_player():
 if not replay_active:
  player_info.config(text='LIVE / Ожидание телеметрии');play_button.config(text='▶',state='disabled');slider.config(state='disabled');return
 d=replay_state['data']; elapsed=replay_clock-replay_times[0];duration=replay_times[-1]-replay_times[0]
 player_info.config(text=f'{replay_name}  |  Круг {d.get("lap","—")} / {d.get("total","—")}  |  {fmt_time(elapsed)} / {fmt_time(duration)}  |  '+('Воспроизведение' if playing else 'Пауза'))
 play_button.config(text='⏸' if playing else '▶',state='normal')
 for v,button in speed_buttons.items():button.configure(style='Active.TButton' if rate.get()==v else 'TButton')
def seek(v):
 global replay_state,replay_clock,replay_index,replay_last
 if replay_active and replay_rows:
  replay_clock=max(replay_times[0],min(replay_times[-1],float(v)+replay_times[0]));replay_index=max(0,bisect.bisect_right(replay_times,replay_clock)-1);replay_state=replay_rows[replay_index][1];replay_last=time.monotonic();render_player()
def open_replay(path=None):
 global replay_rows,replay_active,replay_path,playing,replay_times,replay_name,replay_lap_summaries
 if path is None:
  i=selection.current()
  if i<0:messagebox.showinfo('Replay','Выберите запись');return
  path=choices[i][0]
 if archive.db and pathlib.Path(path)==archive.path:messagebox.showinfo('Replay','Дождитесь завершения записи текущей сессии.');return
 path=pathlib.Path(path)
 allowed={archive.root.resolve(),RECORDINGS.resolve()}
 if path.is_symlink() or path.resolve().parent not in allowed:
  messagebox.showerror('Replay','Можно открывать записи текущего профиля и разрешённый Legacy-архив.');return
 if path.resolve().parent==RECORDINGS.resolve():
  permitted={p.resolve() for p in profile_store.owned_legacy(identity.profile_id)}
  permitted.update(p.resolve() for p in profile_store.unassigned_legacy())
  if path.resolve() not in permitted:
   messagebox.showerror('Replay','Эта Legacy-запись принадлежит другому профилю.');return
 try:
  rows=run_operation(r,'Загрузка гонки Replay',lambda progress: (
   progress('Чтение и очистка временной шкалы, обработка Flashback…'),
   load(path,True))[1])
 except Exception as e:messagebox.showerror('Race Replay',str(e));return
 if not rows:messagebox.showinfo('Race Replay','В записи нет кадров');return
 record_event('REPLAY_OPEN')
 replay_path=path;replay_rows=rows;replay_lap_summaries=completed_lap_index(rows);replay_times=[x[0] for x in rows];replay_name=next((x[1].split(' | ')[0] for x in choices if x[0]==pathlib.Path(path)),pathlib.Path(path).stem);replay_active=True;playing=True
 slider.config(state='normal',to=max(.001,replay_times[-1]-replay_times[0]));slider.set(0);seek(0);refresh_bookmarks();nb.select(body)
def browse():
 p=filedialog.askopenfilename(initialdir=RECORDINGS,filetypes=[('Запись гонки SQLite','*.sqlite')])
 if p:open_replay(p)
def live():
 global replay_active,playing
 replay_active=False;playing=False;record_event('REPLAY_CLOSE');refresh_bookmarks();render_player()
def play():
 global playing,replay_last
 if not replay_active:return
 if not playing and replay_clock>=replay_times[-1]:slider.set(0);seek(0)
 playing=not playing;replay_last=time.monotonic();render_player()
def jump(seconds):
 if replay_active:
  v=max(0,min(replay_times[-1]-replay_times[0],replay_clock-replay_times[0]+seconds));slider.set(v);seek(v)
def advance():
 global replay_last,replay_clock,playing,replay_index,replay_state
 if playing and replay_rows:
  now=time.monotonic();target=min(replay_times[-1],replay_clock+(now-replay_last)*float(rate.get()));replay_last=now
  slider.set(target-replay_times[0]);seek(target-replay_times[0]);replay_clock=target
  if target>=replay_times[-1]:playing=False
  render_player()
 r.after(100,advance)
def selected_replay_path():
 # Export what is selected in the Replay library, not the last opened race.
 i=selection.current()
 if not 0 <= i < len(choices):return None
 return pathlib.Path(choices[i][0])
def update_replay_export_state(_event=None):
 if 'replay_export_button' in globals():
  replay_export_button.configure(state='normal' if selected_replay_path() else 'disabled')
def export():
 global playing,replay_last
 import zipfile
 chosen=selected_replay_path()
 if chosen is None:
  messagebox.showinfo('Экспорт Replay','Сначала выберите гонку в списке.');return
 if archive.db and chosen == archive.path:
  messagebox.showwarning('Экспорт Replay','Текущая сессия ещё записывается. Завершите её перед экспортом.');return
 allowed={archive.root.resolve(),RECORDINGS.resolve()}
 if chosen.is_symlink() or chosen.resolve().parent not in allowed:
  messagebox.showerror('Экспорт Replay','Запись находится за пределами разрешённого архива.');return
 if chosen.resolve().parent==RECORDINGS.resolve():
  permitted={p.resolve() for p in profile_store.owned_legacy(identity.profile_id)}
  permitted.update(p.resolve() for p in profile_store.unassigned_legacy())
  if chosen.resolve() not in permitted:
   messagebox.showerror('Экспорт Replay','Legacy-запись принадлежит другому профилю.');return
 p=filedialog.asksaveasfilename(defaultextension='.zip',initialfile=chosen.stem+'.zip',filetypes=[('ZIP','*.zip')])
 if p:
  previous_playing=playing
  try:
   # The renderer must not repeatedly traverse a large Replay during compression.
   playing=False
   if replay_active:render_player()
   def make_zip(progress):
    progress('Проверка выбранной гонки…')
    if not chosen.is_file():raise FileNotFoundError('Запись Replay не найдена')
    progress('Сжатие выбранной гонки в ZIP…')
    target=pathlib.Path(p)
    temporary=target.with_name(target.name+'.part-'+os.urandom(8).hex())
    try:
     with zipfile.ZipFile(temporary,'w',zipfile.ZIP_DEFLATED,compresslevel=1) as z:
      size=chosen.stat().st_size
      copied=0
      with chosen.open('rb') as source, z.open(chosen.name,'w',force_zip64=True) as entry:
       while True:
        chunk=source.read(8*1024*1024)
        if not chunk:break
        entry.write(chunk);copied+=len(chunk)
        if copied==size or copied//(64*1024*1024)!=(copied-len(chunk))//(64*1024*1024):
         progress(f'Сжатие Replay: {copied/(1024*1024):.1f} из {size/(1024*1024):.1f} МиБ…')
     os.replace(temporary,target)
    finally:
     if temporary.exists():temporary.unlink()
    progress('ZIP сохранён')
   run_operation(r,'Экспорт записи Replay',make_zip)
  except Exception as exc:messagebox.showerror('Экспорт Replay',str(exc))
  finally:
   # Resume explicitly only if the user was already playing Replay.
   playing=previous_playing
   if replay_active:
    replay_last=time.monotonic()
    render_player()
ttk.Button(replay_tab,text='▶ Смотреть гонку',command=open_replay).pack(fill='x',padx=20,pady=12)
selection.bind('<Return>',lambda e:open_replay())
buttons=tk.Frame(replay_tab,bg=BG);buttons.pack(fill='x',padx=20)
def toggle_legacy():
 global legacy_visible
 legacy_visible=not legacy_visible
 legacy_button.config(text='Скрыть непривязанные' if legacy_visible else 'Показать непривязанные')
 refresh()
legacy_button=ttk.Button(buttons,text='Показать непривязанные',command=toggle_legacy)
legacy_button.pack(side='left',padx=3)
for title,cmd in [('Обновить архив',refresh),('Открыть SQLite',browse),('Папка моих записей',lambda:os.startfile(str(archive.root)))]:ttk.Button(buttons,text=title,command=cmd).pack(side='left',padx=3)
replay_export_button=ttk.Button(buttons,text='Экспорт выбранной гонки ZIP',command=export,state='disabled')
replay_export_button.pack(side='left',padx=3)
selection.bind('<<ComboboxSelected>>',update_replay_export_state)
selection.bind('<<ComboboxSelected>>',update_library_info,add='+')
update_replay_export_state()
def profile_export():
 p=filedialog.asksaveasfilename(defaultextension='.zip',filetypes=[('ZIP','*.zip')])
 if p:
  try:
   def make_legacy(progress):
    progress('Подготовка ZIP архива Legacy…')
    result=export_profile(p)
    progress('Экспорт Legacy завершён')
    return result
   run_operation(r,'Экспорт Legacy',make_legacy)
   messagebox.showinfo('Legacy-архив','Старые непривязанные записи экспортированы. Это ещё не экспорт профиля.')
  except Exception as e:messagebox.showerror('Профиль',str(e))
def profile_import():
 p=filedialog.askopenfilename(filetypes=[('ZIP','*.zip')])
 if p:
  try:
   count=run_operation(r,'Импорт Legacy',lambda progress:(
    progress('Проверка и распаковка архива Legacy…'),
    import_profile(p))[1])
   messagebox.showinfo('Legacy-архив',f'Добавлено непривязанных записей: {count}');refresh()
  except Exception as e:messagebox.showerror('Профиль',str(e))
def assign_selected_legacy():
 if archive.db:
  messagebox.showwarning('Закрепление записи','Сначала завершите текущую запись.');return
 i=selection.current()
 if i<0:messagebox.showinfo('Закрепление записи','Выберите непривязанную запись.');return
 path,label=choices[i]
 if not label.startswith('НЕ ПРИВЯЗАНО'):
  messagebox.showinfo('Закрепление записи','Выберите запись из списка «НЕ ПРИВЯЗАНО».');return
 if not messagebox.askyesno('Закрепить гонку за пилотом',
   f'Пилот: {identity.pilot_name}\nИнженер: {identity.engineer_name}\n\n'
   f'Закрепить файл {path.name} за этим профилем?\n'
   'Исходная SQLite останется на своём месте и не будет переписана.'):
  return
 try:
  profile_store.assign_legacy(identity.profile_id,path.name)
  refresh()
  messagebox.showinfo('Готово','Гонка закреплена. Она теперь находится в личном Replay.')
 except (ProfileError,OSError) as exc:messagebox.showerror('Закрепление записи',str(exc))
def unassign_selected_legacy():
 if archive.db:
  messagebox.showwarning('Открепить Legacy','Сначала завершите текущую запись.');return
 i=selection.current()
 if i<0:messagebox.showinfo('Открепить Legacy','Выберите закреплённую запись Legacy.');return
 path,label=choices[i]
 if not label.startswith('МОЙ ПРОФИЛЬ / LEGACY'):
  messagebox.showinfo('Открепить Legacy','Выберите запись «МОЙ ПРОФИЛЬ / LEGACY».');return
 if not messagebox.askyesno('Открепить гонку',
   f'Вернуть {path.name} в общий непривязанный архив?\n'
   'Исходный файл останется на месте без изменений.'):
  return
 try:
  profile_store.unassign_legacy(identity.profile_id,path.name)
  refresh()
 except (ProfileError,OSError) as exc:messagebox.showerror('Открепить Legacy',str(exc))
profile=tk.Frame(replay_tab,bg=BG);profile.pack(fill='x',padx=20,pady=(8,0))
for title,cmd in [('Закрепить Legacy за пилотом',assign_selected_legacy),
                  ('Открепить Legacy',unassign_selected_legacy)]:
 ttk.Button(profile,text=title,command=cmd).pack(side='left',padx=3)
bookmarks_panel=tk.Frame(replay_tab,bg=BG);bookmarks_panel.pack(fill='x',padx=20,pady=(8,0))
lab(bookmarks_panel,'ЗАКЛАДКИ  /  ОТМЕЧЕННЫЕ МОМЕНТЫ',11,B,BG).pack(anchor='w')
bookmarks_list=tk.Listbox(bookmarks_panel,bg=P,fg=FG,height=3,selectbackground=COLORS['surface_high'])
bookmarks_list.pack(side='left',fill='x',expand=True,pady=4)
for title,command in [('＋',add_replay_bookmark),('Перейти',go_replay_bookmark),('Изменить',rename_replay_bookmark),('Удалить',remove_replay_bookmark)]:
 ttk.Button(bookmarks_panel,text=title,command=command,style='Ghost.TButton').pack(side='left',padx=3)
bookmarks_list.bind('<Double-Button-1>',lambda _e:go_replay_bookmark())
legacytools=tk.Frame(replay_tab,bg=BG);legacytools.pack(fill='x',padx=20,pady=(4,0))
for title,cmd in [('Экспорт только Legacy',profile_export),('Импорт только в Legacy',profile_import)]:
 ttk.Button(legacytools,text=title,command=cmd).pack(side='left',padx=3)
lab(legacytools,'Legacy остаётся неизменным при закреплении.',9,M,BG).pack(side='left',padx=8)
player_info=lab(playerbar,'LIVE / Ожидание телеметрии',12,FG,P);player_info.pack(fill='x',padx=10,pady=4)
slider=tk.Scale(playerbar,from_=0,to=0,resolution=.01,orient='horizontal',command=seek,bg=P,fg=FG,highlightthickness=0,showvalue=False,troughcolor='#294778');slider.pack(fill='x',padx=10)
controls=tk.Frame(playerbar,bg=P);controls.pack(fill='x',padx=10,pady=4)
for text,cmd in [('⏮',lambda:jump(-1e9)),('−10 с',lambda:jump(-10))]:ttk.Button(controls,text=text,command=cmd).pack(side='left',padx=2)
play_button=ttk.Button(controls,text='▶',command=play);play_button.pack(side='left',padx=2)
for text,cmd in [('+10 с',lambda:jump(10)),('⏭',lambda:jump(1e9))]:ttk.Button(controls,text=text,command=cmd).pack(side='left',padx=2)
style.configure('Active.TButton',background='#527bc1',foreground='white');speed_buttons={}
for v in ('1','2','5','10'):
 button=ttk.Button(controls,text='×'+v,command=lambda v=v:(rate.set(v),render_player()));button.pack(side='left',padx=2);speed_buttons[v]=button
 ttk.Style().map('Active.TButton',background=[('active','#638cd2')])
ttk.Button(controls,text='Вернуться LIVE',command=live).pack(side='right')
render_player();refresh();r.after(100,advance)


for j in range(4):body.columnconfigure(j,weight=1,uniform='x')
body.rowconfigure(2,weight=1);body.rowconfigure(3,weight=1)
control_header=tk.Frame(body,bg=COLORS['surface_header'],height=62)
control_header.grid(row=0,column=0,columnspan=4,sticky='ew',padx=5,pady=(5,10))
control_header.grid_propagate(False)
control_title=lab(control_header,'RACE CONTROL  /  ПАНЕЛЬ ПИЛОТА',16,FG,COLORS['surface_header'])
control_title.pack(side='left',padx=14,pady=14)
source_indicator=lab(control_header,'F1 25  •  UDP 20777  •  ожидание сигнала',10,M,COLORS['surface_header'])
source_indicator.pack(side='right',padx=14)
values={}
def panel(row,col,span=1,rs=1):
 f=tk.Frame(body,bg=P);f.grid(row=row,column=col,columnspan=span,rowspan=rs,sticky='nsew',padx=5,pady=5);return f
def metric(f,k,t,fmt,size=23):
 lab(f,t,10,M).pack(fill='x',padx=14,pady=(8,0));v=lab(f,'—',size);v.pack(fill='x',padx=14,pady=(0,7));values[k]=(v,fmt)
for j,(k,t,fmt) in enumerate([('speed','СКОРОСТЬ',lambda x:f'{x} км/ч'),('gear','ПЕРЕДАЧА',str),('rpm','ОБОРОТЫ',lambda x:f'{x:,} об/мин'.replace(',',' ')),('position','ПОЗИЦИЯ*',lambda x:f'P{x}' if x else '—')]):metric(panel(1,j),k,t,fmt)
f=panel(2,0,2,2);lab(f,'01   /   ШИНЫ',13,B).pack(fill='x',padx=14,pady=8);c=tk.Canvas(f,bg=P,highlightthickness=0);c.pack(fill='both',expand=True)
compound=lab(f,'—',12,B);compound.pack(fill='x',padx=14,pady=8)
f=panel(2,2);lab(f,'02   /   ЭНЕРГИЯ*',13,B).pack(fill='x',padx=14,pady=6)
metric(f,'ers','ЗАРЯД ERS',lambda x:f'{x:.0f}%',20);metric(f,'fuel','ТОПЛИВО',lambda x:f'{x:.2f} кг',20);metric(f,'reserve','ЗАПАС',lambda x:f'{x:+.2f} кр.',18)
f=panel(2,3);lab(f,'03   /   СЕССИЯ',13,B).pack(fill='x',padx=14,pady=6)
metric(f,'track','ТРАССА',lambda x:f'{x} °C',20);metric(f,'air','ВОЗДУХ',lambda x:f'{x} °C',20);metric(f,'lap','ТЕКУЩИЙ КРУГ*',str,18)
f=panel(3,2,2);lab(f,'04   /   ХРОНОМЕТРАЖ*',13,B).pack(fill='x',padx=14,pady=6)
def ms(x):return f'{x//60000}:{x//1000%60:02}.{x%1000:03}' if x else '—'
metric(f,'current','ТЕКУЩЕЕ ВРЕМЯ',ms,23);metric(f,'lastlap','ПРЕДЫДУЩИЙ КРУГ',ms,23)
foot=lab(r,'* Новые поля проверяются. Стратегия: оценка • голос отключён.',10,M,BG);foot.pack(fill='x',padx=24,pady=(0,10))
def draw(d):
 c.delete('all');w=c.winfo_width();h=c.winfo_height();x=w/2;y=h/2;s=min(w/440,h/330);s=max(.1,s)
 def poly(points,fill,outline=B):c.create_polygon(*[v for a,b in points for v in (x+a*s,y+b*s)],fill=fill,outline=outline,width=1)
 def rect(a,b,e,g,fill,outline=B):c.create_rectangle(x+a*s,y+b*s,x+e*s,y+g*s,fill=fill,outline=outline)
 poly([(-13,-142),(13,-142),(20,-65),(37,-28),(45,38),(25,86),(20,133),(-20,133),(-25,86),(-45,38),(-37,-28),(-20,-65)],'#36578d')
 rect(-66,-137,66,-123,'#739aff');rect(-57,-119,57,-113,'#253c63');rect(-52,113,52,133,'#739aff');rect(-48,107,48,113,'#253c63')
 poly([(-18,-45),(18,-45),(28,22),(19,75),(-19,75),(-28,22)],'#e4eaf5');c.create_oval(x-14*s,y-35*s,x+14*s,y+23*s,fill=BG,outline=B);poly([(-7,-15),(7,-15),(10,32),(-10,32)],'#263d63')
 for i,a,b,n in [(2,-64,-80,'ПЛ'),(3,64,-80,'ПП'),(0,-64,78,'ЗЛ'),(1,64,78,'ЗП')]:
  wear=d.get('wear');v=wear[i] if wear else None;col=G if v is not None and v<35 else '#e9bc54' if v is not None and v<60 else '#ef7373' if v is not None else M
  rect(a-19,b-31,a+19,b+31,'#080d15',col)
  for z in [-10,0,10]:c.create_line(x+(a+z)*s,y+(b-27)*s,x+(a+z)*s,y+(b+27)*s,fill='#293548')
  tx=x+(a+(-83 if a<0 else 83))*s;ty=y+b*s
  c.create_text(tx,ty-31*s,text=n,fill=M,font=('Segoe UI',10));c.create_text(tx,ty-8*s,text=f'{v:.1f}%' if v is not None else '—',fill=col,font=('Segoe UI',18,'bold'))
  for j,k in enumerate(['surface','inner']):c.create_text(tx,ty+(15+j*19)*s,text=('Пов. ' if j==0 else 'Внутр. ')+(f'{d[k][i]}°' if k in d else '—'),fill=FG,font=('Segoe UI',10))
data={};stamps={};captured={};count=0;last=0;uid=None;idx=None;sock=None;start=time.monotonic();logged=0
log=None;writer=None
try:
 sock=socket.socket(socket.AF_INET,socket.SOCK_DGRAM);sock.bind(('0.0.0.0',20777));sock.setblocking(False)
except OSError as e:status.config(text='ОШИБКА UDP');foot.config(text=str(e));sock=None;record_event('UDP_ERROR')
def tick():
 global count,last,uid,idx,logged,baseline,delta,log,writer,live_clock,pending_rewind,analysis_cache,safety,sock,packet_state
 now=time.monotonic()
 if sock:
  for _ in range(2000):
   try:b,_=sock.recvfrom(65535)
   except (BlockingIOError,OSError):break
   if len(b)<29 or b[:2]!=b'\xea\x07':continue
   if not any(b[7:15]):continue
   archive.add(b,now)
   if archive.db and archive.path not in registered_paths:
    try:
     profile_store.register_recording(identity.profile_id,archive.path,b[7:15].hex(),int.from_bytes(b[:2],'little'),b[27])
     registered_paths.add(archive.path)
    except Exception as e:
     archive.close()
     sock.close();sock=None
     status.config(text='ОШИБКА ЗАПИСИ',fg=COLORS['danger'])
     messagebox.showerror('Защита профиля','Не удалось закрепить запись за выбранным пилотом. Приём UDP остановлен.\n'+str(e))
     break
   if (uid,idx)!=(b[7:15],b[27]):live_rows.clear();live_lap_summaries.clear();pending_rewind=None;safety=0;data.clear();stamps.clear();field.clear();fieldstamps.clear();captured.clear();baseline=None;delta=None;tick.boundary=False;uid,idx=b[7:15],b[27];logged=0
   live_clock=struct.unpack_from("<f",b,15)[0]
   event=rewind(b)
   if event:
    pending_rewind=event[1];live_rows[:]=[x for x in live_rows if x[0]<pending_rewind];live_lap_summaries[:]=completed_lap_index(live_rows);safety=live_rows[-1][1]["data"].get("safety",0) if live_rows else 0;data.clear();stamps.clear();baseline=None;delta=None;tick.boundary=False
   elif pending_rewind is not None and live_clock<=pending_rewind+1:pending_rewind=None
   if b[6]==3 and b[29:33]==b"SCAR" and len(b)>34:safety=0 if b[34]==3 else b[33]
   count+=1;last=now;d=decode(b)
   if d:packet_health.record(now)
   data.update(d);stamps.update({k:now for k in d});captured[b[6]]=b.hex();fd=field_packet(b)
   if 'names' in fd:fd['names']=merge_participant_names(field.get('names'),fd['names'])
   field.update(fd);fieldstamps.update({k:now for k in fd})
  status.config(text='LIVE  •  2026' if now-last<2 else 'НЕТ СИГНАЛА',fg=G if now-last<2 else M)
  health_state=packet_health.status(now)
  if health_state['state'] != packet_state:
   kind={'LIVE':'UDP_LIVE','СИГНАЛ ПОТЕРЯН':'UDP_LOST',
         'ОЖИДАНИЕ UDP':'UDP_WAITING'}.get(health_state['state'])
   if kind:record_event(kind)
   packet_state=health_state['state']
  source_indicator.config(
   text=('F1 25  •  UDP 20777  •  '+health_state['state']
         + (f"  •  {health_state['rate']:.0f} пак/с  •  {health_state['age']:.1f} с"
            if health_state['state']=='LIVE' else '')),
   fg=G if health_state['state']=='LIVE' else M)
  foot.config(text=f'Болид {idx}   •   Пакеты {count:,}   •   * Новые поля предварительные   •   Стратегия: оценка • голос отключён')
 fresh=dict(data) if now-last>=2 else {k:v for k,v in data.items() if now-stamps[k]<3}
 if now-last>=2 and data:status.config(text='ПАУЗА / НЕТ ПОТОКА',fg=M)
 fresh["safety"]=safety
 livefield=dict(field) if now-last>=2 else {k:v for k,v in field.items() if now-fieldstamps[k]<(float('inf') if k=='names' else 3)}
 if fresh and now-last<2 and now-logged>=1 and archive.db and pending_rewind is None:
  state=dict(data=fresh,field=livefield,idx=idx,delta=delta);archive.snapshot(now,state);live_lap_summaries.append(next_completed_lap(live_rows[-1][1] if live_rows else None,state,live_lap_summaries[-1] if live_lap_summaries else None));live_rows.append((live_clock,state));logged=now
 live_data=fresh

 if replay_active and replay_state:
  fresh=replay_state['data'];livefield=replay_state['field'];status.config(text='REPLAY',fg='#e9bc54');foot.config(text='REPLAY • Записанные данные, не текущая гонка')
  source_indicator.config(text='REPLAY  •  ЗАПИСАННЫЕ ДАННЫЕ',fg=COLORS['warning'])
  for k in ('names','laps','tyres'):
   if k in livefield:livefield[k]={int(i):v for i,v in livefield[k].items()}
 display_idx=replay_state['idx'] if replay_active and replay_state else idx
 for k,(v,fmt) in values.items():v.config(text=fmt(fresh[k]) if k in fresh else '—')
 comp={16:'Soft',17:'Medium',18:'Hard',7:'Intermediate',8:'Wet'}.get(fresh.get('compound'),'—');compound.config(text=f'Состав*: {comp}    /    Возраст*: {fresh.get("age","—")} кр.')
 draw(fresh)
 if nb.index(nb.select())==1:
  tree.delete(*tree.get_children())
  for i,a in sorted(livefield.get('laps',{}).items(),key=lambda z:z[1]['pos']):
   t,age=livefield.get('tyres',{}).get(i,(0,None));name=livefield.get('names',{}).get(i,f'Болид {i}')
   gap=lambda x:f'+{x/1000:.3f}' if x else '—'
   tree.insert('', 'end',values=(a['pos'],name+('  • ВЫ' if i==display_idx else ''),a['lap'],gap(a['gap']),gap(a['leader']),ms(a['lastlap'] if 'lastlap' in a else a['last']),{16:'Soft',17:'Medium',18:'Hard',7:'Inter',8:'Wet'}.get(t,'—'),age if age is not None and t in (16,17,18,7,8) else '—'),tags=('player' if i==display_idx else 'odd' if a['pos']%2 else '',))
 damage=livefield.get('damage');engine=livefield.get('engine')
 healthtext.config(text='\n'.join(f'{n}: {v}%' for n,v in zip(['Переднее крыло Л','Переднее крыло П','Заднее крыло','Днище','Диффузор','Боковые понтоны'],damage)) if damage else 'Нет актуальных данных повреждений')
 if now-last<2 and all(k in live_data for k in ('lap','wear','fuel','age','compound')):
  cur=(live_data['lap'],live_data['wear'][:],live_data['fuel'],live_data['age'],live_data['compound'])
  if baseline is None:baseline=cur
  elif cur[0]!=baseline[0]:
   if cur[0]==baseline[0]+1 and cur[4]==baseline[4] and cur[3]==baseline[3]+1 and all(a>=b for a,b in zip(cur[1],baseline[1])) and cur[2]<=baseline[2]:
    if delta is not None or getattr(tick,'boundary',False):delta=([a-b for a,b in zip(cur[1],baseline[1])],baseline[2]-cur[2])
    tick.boundary=True
   else:delta=None;tick.boundary=False
   baseline=cur
 shown_delta=replay_state.get('delta') if replay_active and replay_state else delta
 current_lap=(replay_lap_summaries[replay_index] if replay_active and replay_lap_summaries else
              live_lap_summaries[-1] if live_lap_summaries else None)
 lap_summary_label.config(text=lap_text(current_lap,ms))


 key=(replay_active,id(replay_rows),replay_index) if replay_active else (False,len(live_rows),live_clock if pending_rewind is not None else 0)
 if key!=analysis_cache:
  analysis_cache=key;analysistext.config(text=analyse(replay_rows[:replay_index+1] if replay_active else live_rows,identity.engineer_name))
 r.after(100,tick)
def close():
 archive.close()
 if sock:sock.close()
 r.destroy()
r.protocol('WM_DELETE_WINDOW',close);tick();r.mainloop()
