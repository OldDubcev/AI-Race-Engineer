import unittest, json
from types import SimpleNamespace
from updater import private_releases as m
class Tests(unittest.TestCase):
 def test_missing_gh(self):
  with self.assertRaises(m.ReleaseError):m.private_releases('OldDubcev/AI-Race-Engineer',which=lambda _:None)
 def test_bad_repo(self):
  for x in ('a','a/b/c','a/..','../etc'):
   with self.subTest(x=x),self.assertRaises(ValueError):m.validate_repo(x)
 def test_mock_private_read(self):
  def runner(args,**kw):
   self.assertEqual(args[1:4],['api','--method','GET'])
   return SimpleNamespace(returncode=0,stdout=json.dumps([{'tag_name':'v0.5.0'}]).encode(),stderr=b'')
  self.assertEqual(m.check_private('OldDubcev/AI-Race-Engineer','v0.4.0',runner=runner,which=lambda _:'gh')['tag_name'],'v0.5.0')
 def test_no_secret_leak(self):
  def runner(*a,**kw):return SimpleNamespace(returncode=1,stdout=b'',stderr=b'SECRET_TOKEN')
  with self.assertRaises(m.ReleaseError) as e:m.private_releases('a/b',runner=runner,which=lambda _:'gh')
  self.assertNotIn('SECRET_TOKEN',str(e.exception))
 def test_channels(self):
  r=[{'tag_name':'v0.4.1'},{'tag_name':'v0.5.0','prerelease':True},{'tag_name':'v0.6.0','draft':True}]
  self.assertEqual(m.select_release(r,'v0.4.0')['tag_name'],'v0.4.1')
  self.assertEqual(m.select_release(r,'v0.4.0','preview')['tag_name'],'v0.5.0')
 def test_bad_version(self):
  with self.assertRaises(ValueError):m.parse_version('0.4.0.exe')
