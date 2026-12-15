"""ARE 0.9 owned Replay loader; strict read-only SQLite on disk.

Legacy app/replay.py is signed by the published release manifest and MUST
remain byte-for-byte unchanged. This narrowly scoped adapter mirrors its
timeline/Flashback processing while opening SQLite exclusively with mode=ro.

Copy/parity risk is addressed by contract tests for clean and raw timelines.
Do not import into the old app; only the 0.9 opt-in worker calls it.
"""
import contextlib
import json
from pathlib import Path
import sqlite3

from replay import header, rewind, unpack, restore_participant_names


def load_readonly(path, clean=False):
 with contextlib.closing(sqlite3.connect(Path(path).resolve(strict=True).as_uri() + '?mode=ro', uri=True)) as db:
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

