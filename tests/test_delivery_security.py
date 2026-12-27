"""Fail-closed scanner contract and repository delivery policy."""
from io import BytesIO
from pathlib import Path
import re
import shlex
import sys
import tempfile
import unittest
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'ci'))
from scan_delivery import GateError, scan


class SecurityDeliveryTests(unittest.TestCase):
    def test_nested_update_is_unpacked_and_source_is_unchanged(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            bundle=root/'bundle.zip'
            inner=BytesIO()
            with zipfile.ZipFile(inner,'w') as z:
                z.writestr('app/engine.exe',b'MZ fake fixture')
            with zipfile.ZipFile(bundle,'w') as z:
                z.writestr('app.areupdate',inner.getvalue())
            before=bundle.read_bytes()
            def scanner(staging):
                self.assertTrue(any(p.name.endswith('engine.exe') and p.read_bytes()==b'MZ fake fixture'
                                    for p in staging.iterdir()))
                self.assertTrue(any(p.name.endswith('app.areupdate') for p in staging.iterdir()))
            scan([bundle],scanner)
            self.assertEqual(bundle.read_bytes(),before)

    def test_scan_failure_and_missing_path_block(self):
        with tempfile.TemporaryDirectory() as td:
            file=Path(td)/'app.exe'
            file.write_bytes(b'MZ fixture')
            def fail(_):
                raise GateError('detection or scanner error')
            with self.assertRaises(GateError):
                scan([file],fail)
            with self.assertRaises(OSError):
                scan([Path(td)/'missing.zip'],lambda _:self.fail('must not scan absent file'))
            with self.assertRaises(GateError):
                scan([],lambda _:self.fail('must not scan empty set'))

    def test_changed_bytes_and_new_files_are_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            folder=Path(td)/'package';folder.mkdir()
            app=folder/'app.exe';app.write_bytes(b'old')
            for change in (lambda:app.write_bytes(b'new'),lambda:(folder/'extra.dll').write_bytes(b'extra')):
                with self.subTest(change=change),self.assertRaises(GateError):
                    scan([folder],lambda _:change())

    def test_unsafe_or_corrupt_archive_fails_closed(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'bad.zip'
            for name in ('../escape.exe','/abs.exe',r'..\escape.exe','C:/afile.exe'):
                with zipfile.ZipFile(p,'w') as z:
                    z.writestr(name,b'fixture')
                with self.subTest(name=name),self.assertRaises(GateError):
                    scan([p],lambda _:self.fail('must not scan invalid archive'))
            p.write_bytes(b'not a zip')
            with self.assertRaises(GateError):
                scan([p],lambda _:self.fail('must not scan invalid archive'))

    def test_every_download_and_release_has_gate(self):
        """Conservative static check of the standard workflow step layout.

        Default-deny new upload steps unless their exact path is demonstrably
        covered by a prior nonconditional gate in that job, or is explicitly
        a non-executable report. No exemption for versioned binary names.
        """
        workflow_dir=ROOT/'.github/workflows'
        artifacts=0;releases=0
        for path in sorted(workflow_dir.glob('*.yml')):
            text=path.read_text(encoding='utf-8')
            if path.name=='publish-qualified-093.yml':
                # Immutable historical one-shot, not usable from today's main.
                self.assertIn("github.event.before == '0677567fc5a18430fa159eedc60c17d22cafe8ee'",text)
                continue
            jobs=re.split(r'(?m)^  [A-Za-z0-9_-]+:\s*$',text.split('\njobs:\n',1)[-1])
            for job in jobs:
                covered=[]
                steps=re.split(r'(?m)^      - ',job)[1:]
                for step in steps:
                    for line in step.splitlines():
                        cmd=line.strip()
                        if re.match(r'^python3? ci/scan_delivery\.py ',cmd):
                            self.assertNotRegex(step,r'(?m)^        (continue-on-error|if):',path.name)
                            covered.extend(shlex.split(cmd)[2:])
                        if re.match(r'^gh release (?:create|upload) ',cmd):
                            releases+=1
                            prev=step.splitlines()[:step.splitlines().index(line)]
                            self.assertTrue(any(re.match(r'^python3? ci/scan_delivery\.py ',x.strip()) for x in prev),
                                            f'{path}: release without direct antivirus gate')
                    if 'uses: actions/upload-artifact@' not in step:
                        continue
                    artifact=re.search(r'(?m)^          name: (.+)$',step)
                    self.assertIsNotNone(artifact,path.name)
                    artifact=artifact.group(1)
                    # Exact report-only outputs; validate their contents of path declaration.
                    if artifact=='launcher-200-real-windows-ui':
                        self.assertIn('path: ${{ runner.temp }}/launcher-v2-collapsed.png',step)
                        continue
                    if artifact=='ARE-093-Voice-Samples':
                        expected=('out/voice-pack-093/voice-qa.json','out/voice-pack-093/samples/**/*.wav',
                                  'out/voice-pack-093/samples/**/MODEL_CARD',
                                  'out/voice-pack-093/samples/**/RUSLAN-NOTICE.txt')
                        self.assertEqual(tuple(re.findall(r'(?m)^            (.+)$',step)),expected)
                        continue
                    match=re.search(r'(?m)^          path: (.+)$',step)
                    self.assertIsNotNone(match,f'{path}: missing explicit artifact path')
                    payloads=(re.findall(r'(?m)^            (.+)$',step) if match.group(1)=='|'
                              else [match.group(1)])
                    self.assertTrue(payloads)
                    self.assertNotRegex(step,r'(?m)^        if: (always|failure|cancelled)\(',path.name)
                    checked=0
                    for payload in payloads:
                        payload=payload.rstrip('/')
                        if payload.endswith(('.sha256','.json','.md','.wav','/MODEL_CARD','/RUSLAN-NOTICE.txt')):
                            continue
                        payload=payload.removesuffix('/*').removesuffix('/**').rstrip('/')
                        self.assertTrue(any(payload==p.rstrip('/') or payload.startswith(p.rstrip('/')+'/')
                                            for p in covered),
                                        f'{path}: {artifact} publishes unscanned {payload}')
                        checked+=1
                    self.assertGreater(checked,0,f'{path}: unknown report/artifact, review required')
                    artifacts+=1
        self.assertGreaterEqual(artifacts,20)
        self.assertGreaterEqual(releases,10)


if __name__=='__main__':
    unittest.main()
