import base64, hashlib, io, json, pathlib, tempfile, unittest, zipfile
from types import SimpleNamespace
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from updater import staged_download as m
class Tests(unittest.TestCase):
 def setUp(self):
  self.key=Ed25519PrivateKey.generate()
  self.pub={'test':self.key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw)}
  self.blob=self.pack()
  self.signed={'product':'AI Race Engineer','tag':'v0.5.0','filename':m.PACKAGE,'sha256':hashlib.sha256(self.blob).hexdigest(),'size':len(self.blob),'key_id':'test','data_schema':1}
  self.manifest=self.sign()
 def pack(self,evil=False):
  files={name:b'file' for name in m.EXPECTED-{'version.json'}}
  if evil:files['../evil.py']=b'bad'
  meta={'product':'AI Race Engineer','version':'0.5.0','data_schema':1,'sha256':{k:hashlib.sha256(v).hexdigest() for k,v in files.items()}}
  f=io.BytesIO()
  with zipfile.ZipFile(f,'w') as z:
   for n,b in files.items():z.writestr(n,b)
   z.writestr('version.json',json.dumps(meta))
  return f.getvalue()
 def sign(self):
  sig=base64.b64encode(self.key.sign(m.canonical(self.signed))).decode()
  return json.dumps({'signed':self.signed,'signature':sig}).encode()
 def run_gh(self,cmd,**kw):
  folder=pathlib.Path(cmd[cmd.index('--dir')+1]);asset=cmd[cmd.index('--pattern')+1]
  (folder/asset).write_bytes(self.manifest if asset==m.MANIFEST else self.blob)
  return SimpleNamespace(returncode=0)
 def stage(self,folder,keys=None):
  return m.stage_verified_release('OldDubcev/AI-Race-Engineer','v0.5.0',folder,self.pub if keys is None else keys,runner=self.run_gh,which=lambda _:'gh')
 def test_valid(self):
  with tempfile.TemporaryDirectory() as d:self.assertEqual(self.stage(d).read_bytes(),self.blob)
 def test_tampered_signature(self):
  obj=json.loads(self.manifest);obj['signed']['size']+=1;self.manifest=json.dumps(obj).encode()
  with tempfile.TemporaryDirectory() as d:
   with self.assertRaises(m.UpdateSecurityError):self.stage(d)
   self.assertEqual(list(pathlib.Path(d).iterdir()),[])
 def test_tampered_binary(self):
  self.blob+=b'bad'
  with tempfile.TemporaryDirectory() as d:
   with self.assertRaises(m.UpdateSecurityError):self.stage(d)
 def test_unknown_key(self):
  with tempfile.TemporaryDirectory() as d:
   with self.assertRaises(m.UpdateSecurityError):self.stage(d,{})
 def test_zip_traversal(self):
  self.blob=self.pack(evil=True);self.signed['size']=len(self.blob);self.signed['sha256']=hashlib.sha256(self.blob).hexdigest();self.manifest=self.sign()
  with tempfile.TemporaryDirectory() as d:
   with self.assertRaises(m.UpdateSecurityError):self.stage(d)
 def test_missing_gh(self):
  with tempfile.TemporaryDirectory() as d:
   with self.assertRaises(m.UpdateSecurityError):m.stage_verified_release('a/b','v0.5.0',d,self.pub,which=lambda _:None)
 def test_wrong_version(self):
  with tempfile.TemporaryDirectory() as d:
   with self.assertRaises(m.UpdateSecurityError):m.stage_verified_release('a/b','v0.4.0',d,self.pub,runner=self.run_gh,which=lambda _:'gh')
