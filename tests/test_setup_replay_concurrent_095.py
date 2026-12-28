"""Archive publication must not hide a previous completed session."""
from pathlib import Path
from types import SimpleNamespace
import sqlite3
import sys
from contextlib import ExitStack, closing
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"app"))
from profiles import ProfileStore
from replay import Archive
from ui.replay_access_guard_090 import ReplayAccessGuard, recording_active_for_path


class ConcurrentReplayTests(unittest.TestCase):
    def test_fp1_accessible_while_fp2_is_pending_without_relaxing_ownership(self):
        with tempfile.TemporaryDirectory() as tmp, ExitStack() as stack:
            store=ProfileStore(Path(tmp)/"Data")
            identity=store.create("QA pilot","Engineer")
            home=store.recording_dir(identity.profile_id,create=True)
            archive=Archive(home)
            pending=Archive(home/".pending")
            completed=home/"Practice1_Test.sqlite"
            unregistered=home/"not_registered.sqlite"
            for path in (completed,unregistered):
                with closing(sqlite3.connect(path)) as db, db:
                    db.execute("CREATE TABLE packets(t REAL,b BLOB)")
            store.register_recording(identity.profile_id,completed,"0102030405060708",2026,0)
            # Actually open a writer under the pending directory.
            packet=bytearray(29)
            packet[7:15]=bytes(range(2,10))
            pending.add(bytes(packet),1.)
            stack.callback(pending.close)
            context=SimpleNamespace(_closed=False,_failed=False,archive=archive,
                identity=identity,is_recording=lambda:archive.db is not None or pending.db is not None)
            sink=SimpleNamespace(completed_only=True,archive=pending,identity=identity)
            proof=lambda path:recording_active_for_path(context,sink,store,path)
            guard=ReplayAccessGuard(store,is_recording_active=proof)
            self.assertTrue(context.is_recording())
            self.assertIs(proof(completed),False)
            self.assertTrue(guard(identity.profile_id,completed))
            self.assertFalse(guard(identity.profile_id,unregistered))
            self.assertFalse(guard(identity.profile_id,pending.path))
            sink.completed_only=False
            self.assertFalse(guard(identity.profile_id,completed))
            sink.completed_only=True
            sink.archive=archive
            self.assertFalse(guard(identity.profile_id,completed))
            sink.archive=pending
            context._failed=True
            self.assertFalse(guard(identity.profile_id,completed))
            context._failed=False
            pending.close()
            self.assertTrue(guard(identity.profile_id,completed))
