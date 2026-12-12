from session_metadata import from_packet, SESSION_TYPES, TRACKS
import pathlib, sqlite3, time, json, zlib, struct, contextlib

def header(b): return struct.unpack_from('<fII',b,15)
def rewind(b):
 if len(b)>=41 and b[6]==3 and b[29:33]==b'FLBK': return struct.unpack_from('<If',b,33)
def unpack(b): return b if b[:2]==b'\xea\x07' else zlib.decompress(b)

def merge_participant_names(previous, incoming):
 """Keep the last known name for each session-local car index.

 F1 may transmit a shorter participant list after retirements, while the
 remaining cars (including the player) still use their original indices.
 Never overwrite a known name with a blank or a missing entry.
 """
 merged={}
 for source in (previous, incoming):
  if not isinstance(source, dict):continue
  for raw_index, name in source.items():
   try:
    if isinstance(raw_index, bool):continue
    index=int(raw_index)
   except (TypeError, ValueError, OverflowError):continue
   if 0<=index<24 and isinstance(name,str) and name.strip():
    merged[index]=name.strip()
 return merged

def restore_participant_names(rows):
 """Enrich only the retained Replay timeline, never discarded Flashbacks.

 Each clean Replay frame carries the names known up to that frame. Replay
 seek can then move in either direction without losing a retired driver's
 label. No driver-specific name or team is hard-coded.
 """
 known={}
 for _, state in rows:
  if not isinstance(state,dict):continue
  field=state.get('field')
  if not isinstance(field,dict):
   field={};state['field']=field
  known=merge_participant_names(known,field.get('names'))
  field['names']=dict(known)
 return rows
class Archive:
 def __init__(self,root):
  self.root=pathlib.Path(root); self.root.mkdir(exist_ok=True); self.db=None; self.uid=None; self.paths={}
 def add(self,b,now):
  uid=b[7:15].hex()
  if not int(uid,16):return
  if uid!=self.uid:
   self.close(); self.uid=uid
   if uid not in self.paths:self.paths[uid]=(self.root/f'{time.time_ns()}_{uid}.sqlite',now)
   self.path,self.start=self.paths[uid]; self.db=sqlite3.connect(self.path)
   self.db.execute('create table if not exists packets(t real,b blob)'); self.db.execute('create table if not exists snapshots(t real,state text)'); self.commit=now
  self.db.execute('insert into packets values (?,?)',(now-self.start,zlib.compress(b,1)))
  if now-self.commit>=1:self.db.commit();self.commit=now
 def snapshot(self,now,state):
  if self.db:self.db.execute('insert into snapshots values (?,?)',(now-self.start,json.dumps(state)))
 def close(self):
  if self.db:self.db.commit();self.db.close();self.db=None
  self.uid=None

def load(path,clean=False, *,readonly=False):
 # 0.9 owned Replay analytics uses SQLite's URI read-only mode.
 # The legacy playback API keeps its historical default unchanged.
 # A missing path cannot create a new database when readonly=True.
 if readonly:
  candidate=pathlib.Path(path)
  db_conn=sqlite3.connect(candidate.resolve(strict=True).as_uri()+'?mode=ro',uri=True)
 else:
  db_conn=sqlite3.connect(path)
 with contextlib.closing(db_conn) as db:
  rows=[(t,json.loads(s)) for t,s in db.execute('select t,state from snapshots order by t,rowid')]
  if not clean:return rows
  # Match snapshots to the last received packet in each capture batch.
  out=[]; j=0; last=None; pending=None; safety=0
  for t,blob in db.execute('select t,b from packets order by rowid'):
   while j<len(rows) and rows[j][0]<t:
    if last is not None and pending is None and (not out or last>=out[-1][0]):
     state=rows[j][1];state["data"]["safety"]=safety;out.append((last,rows[j]))
    j+=1
   b=unpack(blob); clock,frame,overall=header(b); event=rewind(b)
   if event:
    target=event[1];out=[x for x in out if x[0]<target];pending=target;safety=out[-1][1][1]["data"].get("safety",0) if out else 0
   elif pending is not None and clock<=pending+1:pending=None
   if b[6]==3 and b[29:33]==b"SCAR" and len(b)>34: safety=0 if b[34]==3 else b[33]
   last=clock
  while j<len(rows):
   if last is not None and pending is None and (not out or last>=out[-1][0]):out.append((last,rows[j]))
   j+=1
  return restore_participant_names([(clock, row[1]) for clock,row in out])

def library(root):
 result=[]
 for p in pathlib.Path(root).glob('*.sqlite'):
  try:
   with contextlib.closing(sqlite3.connect(p)) as db:
    n=db.execute('select count(*) from snapshots').fetchone()[0]
    if not n:continue
    t=db.execute('select max(t) from snapshots').fetchone()[0];name='Пилот неизвестен'
    for (raw,) in db.execute('select state from snapshots order by t desc,rowid desc'):
     s=json.loads(raw); candidate=s.get('field',{}).get('names',{}).get(str(s.get('idx')))
     if isinstance(candidate,str) and candidate.strip():name=candidate;break
    result.append((p,f'{name} | {n} кадров | {int(t)//60}:{int(t)%60:02} | {time.strftime("%d.%m %H:%M",time.localtime(p.stat().st_mtime))}'))
  except (sqlite3.Error,ValueError,KeyError):continue
 return sorted(result,key=lambda x:x[0].stat().st_mtime,reverse=True)

def recording_info(path):
 """Small verified library metadata read; never scan full packet history.

 Session type/circuit ID cannot be proven from current stored snapshots,
 so label them unknown rather than inferring from file name.
 """
 p=pathlib.Path(path)
 if p.suffix.lower()!='.sqlite' or p.is_symlink() or not p.is_file():
  raise ValueError('Запись недоступна')
 try:
  with contextlib.closing(sqlite3.connect(p.resolve().as_uri()+'?mode=ro',uri=True)) as db:
   count=db.execute('select count(*) from snapshots').fetchone()[0]
   row=db.execute('select state from snapshots order by t desc,rowid desc limit 1').fetchone()
   state=json.loads(row[0]) if row else {}
  data=state.get('data',{}) if isinstance(state,dict) else {}
  lap=data.get('lap')
  context = {'session':'Неизвестно','circuit':'Неизвестно'}
  t = data.get('session_type_id')
  track = data.get('circuit_id')
  if type(t) is int and t in SESSION_TYPES:
   context['session'] = SESSION_TYPES[t]
  if type(track) is int and track in TRACKS:
   context['circuit'] = TRACKS[track]
  if context['session']=='Неизвестно' or context['circuit']=='Неизвестно':
   # Older snapshots lack these fields. Read only first 256 raw packets.
   with contextlib.closing(sqlite3.connect(p.resolve().as_uri()+'?mode=ro',uri=True)) as raw_db:
    for (blob,) in raw_db.execute('select b from packets order by rowid limit 256'):
     parsed=from_packet(unpack(blob))
     if parsed:
      context['session']=parsed['session_type']
      context['circuit']=parsed['circuit']
      break
  return {'session':context['session'],'circuit':context['circuit'],
          'date':time.strftime('%d.%m.%Y %H:%M',time.localtime(p.stat().st_mtime)),
          'frames':count,'current_lap':lap if type(lap) is int and lap>0 else None}
 except (OSError,sqlite3.Error,ValueError,KeyError,TypeError) as exc:
  raise ValueError('Невозможно прочитать сведения записи') from exc
