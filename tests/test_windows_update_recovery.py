"""Regression tests for the Windows CP1251 updater failure and Tk shutdown crash.

No Tk window or GitHub credentials are required.
"""
import ast
import json
import pathlib
import queue
import unittest
from unittest import mock

from test_autoupdater import TestAutoUpdate, worker


ROOT=pathlib.Path(__file__).resolve().parents[1]


def nested_function(path,name,namespace):
    tree=ast.parse(path.read_text(encoding="utf-8"))
    fn=next(node for node in ast.walk(tree) if isinstance(node,ast.FunctionDef) and node.name==name)
    exec(compile(ast.Module(body=[fn],type_ignores=[]),str(path),"exec"),namespace)
    return namespace[name]


class WindowsUpdateRecoveryTests(TestAutoUpdate):
    # Reuse an actual, valid signed test package and an isolated Data/ database.
    def test_cp1251_undefined_byte_cannot_abort_update(self):
        old=pathlib.Path.read_text
        def strict_read_text(path,*args,**kwargs):
            if path.name=="version.json" and not args and not kwargs.get("encoding"):
                raise UnicodeDecodeError("charmap",b"\x98",0,1,"character maps to <undefined>")
            return old(path,*args,**kwargs)
        with mock.patch.object(pathlib.Path,"read_text",new=strict_read_text):
            result=worker.apply(self.base,self.pkpath,self.mfpath,
                                "v"+json.loads((ROOT/"app"/"version.json").read_text(encoding="utf-8"))["version"])
        self.assertTrue(result["tag"].startswith("v"))
        self.assert_data()

    def test_manager_uses_explicit_utf8_for_version_metadata(self):
        source=(ROOT/"client"/"manager.py").read_text(encoding="utf-8")
        self.assertIn("v=json.loads((p/'version.json').read_text(encoding='utf-8'))",source)
        self.assertIn("m=json.loads((p/'version.json').read_text(encoding='utf-8'))",source)

    def test_poll_callback_returns_when_worker_closes_root(self):
        events=queue.Queue()
        events.put(("prepared",("bundle.zip","manifest.json","v0.4.3")))
        closing={"value":False}
        recorded=[]
        class Status:
            def set(self,value):recorded.append(("status",value))
        def spawn(*args):
            closing["value"]=True
            recorded.append(("spawn",args))
        class FakeRoot:
            def after(self,*_):
                raise AssertionError("Destroyed Tk root was used after application exit")
            def winfo_exists(self):
                raise AssertionError("Destroyed Tk root was accessed")
        scope={"closing":closing,"online_events":events,"busy":{"value":True},
               "online_status":Status(),"spawn_worker":spawn,"queue":queue,
               "root":FakeRoot(),"poll_task":{"id":None},"BASE":ROOT}
        fn=nested_function(ROOT/"client"/"manager.py","poll_online",scope)
        fn()
        self.assertTrue(closing["value"])
        self.assertEqual(recorded[-1][0],"spawn")

    def test_shutdown_is_idempotent_and_cancels_pending_after(self):
        source=(ROOT/"client"/"manager.py").read_text(encoding="utf-8")
        self.assertIn("root.protocol('WM_DELETE_WINDOW',shutdown)",source)
        class Error(Exception):pass
        class FakeTk:
            TclError=Error
        class FakeRoot:
            def __init__(self):self.cancelled=[];self.destroyed=0
            def after_cancel(self,task):self.cancelled.append(task)
            def destroy(self):self.destroyed+=1
        root=FakeRoot()
        scope={"root":root,"tk":FakeTk,"closing":{"value":False},"poll_task":{"id":123}}
        fn=nested_function(ROOT/"client"/"manager.py","shutdown",scope)
        fn();fn()
        self.assertEqual(root.cancelled,[123])
        self.assertEqual(root.destroyed,1)


if __name__=="__main__":
    unittest.main()
