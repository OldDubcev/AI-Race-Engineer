"""Managed AI Engine qualification: source pins, cache repair and lifecycle."""
import hashlib
import io
import json
from pathlib import Path
import tempfile
import sys
from threading import Event
import unittest
from unittest.mock import patch, Mock
import zipfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"app"))

from ai_component import (AIComponentError, ManagedBackend, MODEL_MANIFEST, MODEL_SHA,
    RUNTIME_SHA, RUNTIME_VERSION, default_enabled, download, install_model,
    install_runtime, runtime_environment, _approved_url)
from local_engineer_ai import MODEL_DIGEST, OllamaBackend


def sha(data):
    return hashlib.sha256(data).hexdigest()


def zip_bytes(members):
    data=io.BytesIO()
    with zipfile.ZipFile(data,"w") as z:
        for name,body in members.items():
            z.writestr(name,body)
    return data.getvalue()


def fake_fetch(data):
    def fetch(url,target,digest,cancel,progress,**kwargs):
        value=data[url]
        Path(target).write_bytes(value)
        progress(len(value),len(value))
        return target
    return fetch


class Response(io.BytesIO):
    def __init__(self,body,*,status=200,headers=None):
        super().__init__(body)
        self.status=status
        self.headers=headers or {"Content-Length":str(len(body))}
    def geturl(self):
        return "https://github.com/example"


class AIComponentTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.cancel=Event()
        self.preview=[]
        self.notify=lambda *a:self.preview.append(a)

    def test_exact_official_source_and_redirect_guards(self):
        self.assertEqual(sha(MODEL_MANIFEST),MODEL_SHA)
        self.assertEqual(MODEL_SHA,MODEL_DIGEST)
        self.assertEqual(RUNTIME_VERSION,"0.40.25")
        self.assertEqual(len(RUNTIME_SHA),64)
        self.assertTrue(_approved_url("https://release-assets.githubusercontent.com/a"))
        self.assertTrue(_approved_url("https://example.r2.cloudflarestorage.com/a"))
        for url in ("http://github.com/a","file:///file","https://github.com.evil.test/a",
                    "https://127.0.0.1/a","https://user@github.com/a","https://github.com:8080/"):
            self.assertFalse(_approved_url(url),url)

    def test_runtime_verified_reuse_and_damaged_dll_repaired(self):
        raw=zip_bytes({"ollama.exe":b"not an executable; synthetic fixture",
                       "lib/native.dll":b"trusted"})
        url="https://github.com/example"
        kwargs=dict(fetch=fake_fetch({url:raw}),url=url,digest=sha(raw))
        exe=install_runtime(self.root,self.cancel,self.notify,**kwargs)
        self.assertEqual(exe.read_bytes(),b"not an executable; synthetic fixture")
        path=exe.parent/"lib/native.dll"
        self.assertEqual(path.read_bytes(),b"trusted")
        path.write_bytes(b"altered")
        again=install_runtime(self.root,self.cancel,self.notify,**kwargs)
        self.assertEqual(again,exe)
        self.assertEqual(path.read_bytes(),b"trusted")
        (exe.parent/"unexpected.dll").write_bytes(b"unexpected")
        install_runtime(self.root,self.cancel,self.notify,**kwargs)
        self.assertFalse((exe.parent/"unexpected.dll").exists())

    def test_archive_digest_and_path_traversal_rejected(self):
        url="https://github.com/example"
        raw=zip_bytes({"ollama.exe":b"bad","../escape.dll":b"bad"})
        with self.assertRaises(AIComponentError):
            install_runtime(self.root,self.cancel,self.notify,fetch=fake_fetch({url:raw}),
                            url=url,digest=sha(raw))
        with self.assertRaises(AIComponentError):
            install_runtime(self.root,self.cancel,self.notify,fetch=fake_fetch({url:raw}),
                            url=url,digest="0"*64)
        self.assertFalse((self.root/"escape.dll").exists())

    def test_resume_uses_exact_range_and_full_sha256(self):
        data=b"abcdef"
        target=self.root/"artifact.zip"
        (self.root/"artifact.zip.part").write_bytes(data[:3])
        opener=Mock()
        opener.open.return_value=Response(data[3:],status=206,
            headers={"Content-Range":"bytes 3-5/6"})
        self.assertEqual(download("https://github.com/example",target,sha(data),self.cancel,
                                  lambda *_:None,size=6,maximum=6,opener=opener),target)
        self.assertEqual(target.read_bytes(),data)
        self.assertEqual(opener.open.call_args.args[0].get_header("Range"),"bytes=3-")
        opener.reset_mock()
        download("https://github.com/example",target,sha(data),self.cancel,
                 lambda *_:None,size=6,maximum=6,opener=opener)
        opener.open.assert_not_called()

    def test_wrong_bytes_never_published_and_cancelled_partial(self):
        target=self.root/"artifact.zip"
        opener=Mock()
        opener.open.return_value=Response(b"BAD")
        with self.assertRaises(AIComponentError) as ex:
            download("https://github.com/example",target,sha(b"yes"),self.cancel,
                     lambda *_:None,size=3,maximum=3,opener=opener)
        self.assertEqual(ex.exception.status,"integrity_error")
        self.assertFalse(target.exists())
        opener.open.return_value=Response(b"yes")
        def stop_when_progress(done,total):
            if done:
                self.cancel.set()
        with self.assertRaises(AIComponentError):
            download("https://github.com/example",target,sha(b"yes"),self.cancel,
                     stop_when_progress,size=3,maximum=3,opener=opener)
        self.assertFalse(target.exists())
        self.assertTrue((self.root/"artifact.zip.part").exists())

    def test_model_manifest_and_blob_verified_before_publishing(self):
        from ai_component import REGISTRY
        values=[b"config",b"synthetic-model"]
        entries=[{"digest":"sha256:"+sha(v),"size":len(v)} for v in values]
        manifest=json.dumps({"schemaVersion":2,"config":entries[0],"layers":entries[1:]}).encode()
        downloads={REGISTRY+e["digest"]:v for e,v in zip(entries,values)}
        path=install_model(self.root,self.cancel,self.notify,fetch=fake_fetch(downloads),
                           manifest=manifest,digest=sha(manifest))
        self.assertEqual((path/"manifests/registry.ollama.ai/library/qwen3/4b-instruct").read_bytes(),manifest)
        self.assertEqual((path/"blobs"/("sha256-"+sha(values[1]))).read_bytes(),values[1])
        downloads[REGISTRY+entries[1]["digest"]]=b"invalid"
        with self.assertRaises(AIComponentError):
            install_model(self.root,self.cancel,self.notify,fetch=fake_fetch(downloads),
                          manifest=manifest,digest=sha(manifest))

    def test_managed_server_owns_port_and_toggle_does_not_kill_external(self):
        executable=self.root/"ollama.exe"
        executable.write_bytes(b"fixture")
        models=self.root/"models"
        models.mkdir()
        installer=Mock(return_value=(executable,models))
        process=Mock()
        process.poll.return_value=None
        spawn=Mock(return_value=process)
        job=Mock()
        jobs=Mock(return_value=job)
        client=Mock()
        client._request.return_value={"version":RUNTIME_VERSION}
        client.model_status.return_value="installed"
        with patch("local_engineer_ai.OllamaBackend",return_value=client) as api:
            backend=ManagedBackend(self.root,installer=installer,spawn=spawn,job_factory=jobs,
                                   port_factory=lambda:43111)
            self.addCleanup(backend.close)
            self.assertEqual(backend.model_status(),"installed")
            self.assertEqual(backend.decision_status(),"installed")
            installer.assert_called_once()
            api.assert_called_once()
            self.assertEqual(api.call_args.kwargs["port"],43111)
            self.assertEqual(api.call_args.kwargs["digest"],MODEL_SHA)
            command=spawn.call_args.args[0]
            env=spawn.call_args.kwargs["env"]
            self.assertEqual(command,[str(executable),"serve"])
            self.assertEqual(env["OLLAMA_HOST"],"127.0.0.1:43111")
            self.assertEqual(env["OLLAMA_NO_CLOUD"],"1")
            self.assertEqual(env["OLLAMA_MODELS"],str(models))
            self.assertFalse(spawn.call_args.kwargs["shell"])
            backend.set_enabled(False)
            job.close.assert_called_once()
            self.assertFalse(default_enabled(self.root))
            self.assertEqual(backend.decision_status(),"runtime_missing")
            self.assertFalse(process.terminate.called)  # job owns child tree
            backend.set_enabled(True)
            self.assertTrue(default_enabled(self.root))
            backend.close()
            self.assertTrue(default_enabled(self.root))  # shutdown isn't opt-out

    def test_environment_does_not_inherit_cloud_or_shared_model_directory(self):
        with patch.dict("os.environ",{"OLLAMA_HOST":"0.0.0.0:11434",
                                      "OLLAMA_NO_CLOUD":"0","OLLAMA_MODELS":"foreign",
                                      "OLLAMA_REMOTES":"remote.example"}):
            env=runtime_environment(self.root/"models",43212,self.root/"home")
        self.assertEqual(env["OLLAMA_HOST"],"127.0.0.1:43212")
        self.assertEqual(env["OLLAMA_NO_CLOUD"],"1")
        self.assertNotIn("OLLAMA_REMOTES",env)

if __name__=="__main__":
    unittest.main()
