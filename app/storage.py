import os,pathlib,zipfile,sqlite3,tempfile,shutil
ROOT=(pathlib.Path(os.environ['ARE_DATA_ROOT']) if os.environ.get('ARE_DATA_ROOT')\n      else pathlib.Path(os.environ.get('LOCALAPPDATA',str(pathlib.Path.home())))/'AI Race Engineer'/'Data')
RECORDINGS=ROOT/'recordings'  # Lazy: importing storage must not mutate user Data.
def export_profile(path):
 with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as z:
  for p in RECORDINGS.glob('*.sqlite'):
   q=pathlib.Path(tmp)/p.name
   with sqlite3.connect(p) as src,sqlite3.connect(q) as dst:src.backup(dst)
   z.write(q,'recordings/'+p.name)
def import_profile(path):
 count=0
 with tempfile.TemporaryDirectory() as tmp,zipfile.ZipFile(path) as z:
  staged=[]
  for item in z.infolist():
   p=pathlib.PurePosixPath(item.filename)
   if len(p.parts)!=2 or p.parts[0]!='recordings' or p.suffix!='.sqlite' or '\\' in p.name:continue
   q=pathlib.Path(tmp)/p.name
   with z.open(item) as src,q.open('wb') as dst:shutil.copyfileobj(src,dst)
   with sqlite3.connect(q) as db:
    if db.execute('pragma quick_check').fetchone()[0]!='ok':raise ValueError('Повреждённая база')
    db.execute('select t,state from snapshots limit 1');db.execute('select t,b from packets limit 1')
   staged.append(q)
  if staged:
   RECORDINGS.mkdir(parents=True,exist_ok=True)
  for q in staged:
   dest=RECORDINGS/q.name
   if not dest.exists():shutil.copy2(q,dest);count+=1
 return count
