from contextlib import closing
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
import zlib

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"ci"))
from replay_setup_095 import audit
from test_data_core_replay import motion,setup,flashback


class ReplaySetupAudit095Tests(unittest.TestCase):
    def test_local_read_only_archive_audit_no_false_lap_or_identity(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"private-name.sqlite"
            packets=(setup(1),motion(2,.9),flashback(2,1.5),motion(1.5,.25),motion(3,-.5))
            with closing(sqlite3.connect(path)) as db:
                db.execute("CREATE TABLE snapshots(t REAL,state TEXT)")
                db.execute("CREATE TABLE packets(t REAL,b BLOB)")
                db.executemany("INSERT INTO packets VALUES (?,?)",
                      [(i*.1,zlib.compress(p)) for i,p in enumerate(packets)])
                db.commit()
            before=path.read_bytes()
            result=audit(path)
            self.assertEqual(result["retained_packets"],3)
            self.assertEqual(result["flashbacks"],1)
            self.assertEqual(result["completed_observations"],0)
            self.assertEqual(result["phase_windows"],0)
            self.assertTrue(result["source_stat_unchanged"])
            self.assertNotIn("private-name",str(result))
            self.assertEqual(path.read_bytes(),before)


if __name__=="__main__":
    unittest.main()
