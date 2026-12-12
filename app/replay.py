import pathlib, sqlite3, time, json, zlib, struct

def header(b): return struct.unpack_from('<fII',b,15)
def rewind(b):
 if len(b)>=41 and b[6]==3 and b[29:33]==b'FLBK': return struct.unpack_from('<If',b,33)
def unpack(b): return b if b[:2]==b'\xea\x07' else zlib.decompress(b)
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

def load(path,clean=False):
 with sqlite3.connect(path) as db:
  rows=[(t,json.loads(s)) for t,s in db.execute('select t,state from snapshots order by t,rowid')]
  if not clean:return rows
  # Match snapshots to the last received packet in each capture batch.
  out=[]; j=0; last=None; pending=None; names={}; safety=0
  for t,blob in db.execute('select t,b from packets order by rowid'):
   while j<len(rows) and rows[j][0]<t:
    if last is not None and pending is None and (not out or last>=out[-1][0]):
     state=rows[j][1];state["data"]["safety"]=safety; names.update(state.get("field",{}).get("names",{}));state.setdefault("field",{}).setdefault("names",dict(names));out.append((last,rows[j]))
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
  return [(clock, row[1]) for clock,row in out]

def library(root):
 result=[]
 for p in pathlib.Path(root).glob('*.sqlite'):
  try:
   with sqlite3.connect(p) as db:
    n=db.execute('select count(*) from snapshots').fetchone()[0]
    if not n:continue
    t=db.execute('select max(t) from snapshots').fetchone()[0];name='Пилот неизвестен'
    for (raw,) in db.execute('select state from snapshots order by t desc,rowid desc'):
     s=json.loads(raw); candidate=s.get('field',{}).get('names',{}).get(str(s.get('idx')))
     if isinstance(candidate,str) and candidate.strip():name=candidate;break
    result.append((p,f'{name} | {n} кадров | {int(t)//60}:{int(t)%60:02} | {time.strftime("%d.%m %H:%M",time.localtime(p.stat().st_mtime))}'))
  except (sqlite3.Error,ValueError,KeyError):continue
 return sorted(result,key=lambda x:x[0].stat().st_mtime,reverse=True)
