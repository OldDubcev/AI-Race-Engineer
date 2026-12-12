"""Tests for private opt-in issue reporting and persistent offline receipts."""
import pathlib
import tempfile
import types
import unittest
from unittest import mock

import sys
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'app'))
from bug_reports import (ReportError, create_report, read_report,
                         submit_report, issue_body)


class BugReportTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.base=pathlib.Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def create(self):
        return create_report('Replay глючит','Загрузка зависла','Открыл Replay и выбрал гонку',
                             'v0.8.0',self.base)

    def test_receipt_saved_offline_without_network(self):
        item=self.create()
        self.assertRegex(item['receipt_id'],r'^REPORT-[A-F0-9]{12}$')
        self.assertEqual(read_report(item['receipt_id'],self.base)['status'],'pending')
        self.assertEqual(item['bug_code'],None)
        self.assertEqual(len(list(self.base.glob('*.json'))),1)

    def test_no_sensitive_automatic_attachments(self):
        item=self.create()
        body=issue_body(item)
        self.assertIn('Replay глючит',item['title'])
        self.assertIn('Загрузка зависла',body)
        self.assertNotIn('sqlite',str(item).lower())
        self.assertNotIn('profile_id',body)
        self.assertNotIn('password',body)

    def test_validation_prevents_empty_and_huge_payloads(self):
        with self.assertRaises(ReportError):
            create_report('', 'x','y','v0.8.0',self.base)
        with self.assertRaises(ReportError):
            create_report('x'*141,'y','z','v0.8.0',self.base)

    def test_no_cli_means_local_queue_kept(self):
        item=self.create()
        with mock.patch('bug_reports.shutil.which',return_value=None):
            with self.assertRaises(ReportError):
                submit_report(item['receipt_id'],self.base)
        self.assertEqual(read_report(item['receipt_id'],self.base)['status'],'pending')

    def test_successful_submission_stores_issue_once(self):
        item=self.create()
        calls=[]
        def runner(args,**kwargs):
            calls.append(args)
            return types.SimpleNamespace(returncode=0,
                                         stdout='https://github.com/OldDubcev/AI-Race-Engineer/issues/42\n')
        updated=submit_report(item['receipt_id'],self.base,gh='gh',runner=runner)
        self.assertEqual(updated['status'],'submitted')
        self.assertEqual(len(calls),1)
        self.assertNotIn('shell',str(calls[0]))
        self.assertIn('--body',calls[0])
        submit_report(item['receipt_id'],self.base,gh='gh',runner=runner)
        self.assertEqual(len(calls),1)

    def test_failed_github_call_does_not_consume_report(self):
        item=self.create()
        bad=lambda *a,**kw: types.SimpleNamespace(returncode=1,stdout='',stderr='PRIVATE')
        with self.assertRaises(ReportError) as ctx:
            submit_report(item['receipt_id'],self.base,gh='gh',runner=bad)
        self.assertNotIn('PRIVATE',str(ctx.exception))
        self.assertEqual(read_report(item['receipt_id'],self.base)['status'],'pending')

    def test_receipt_path_traversal_rejected(self):
        with self.assertRaises(ReportError):
            read_report('../Data/registry.sqlite',self.base)

    def test_launcher_checks_updates_on_start_nonblocking(self):
        src=(ROOT/'client/manager.py').read_text(encoding='utf-8')
        self.assertIn("root.after(1000,lambda:start_worker('check',automatic=True))",src)
        self.assertIn("threading.Thread(target=task,daemon=True).start()",src)
        self.assertIn("if kind=='error':messagebox.showerror",src)

    def test_gui_report_action_exists(self):
        race=(ROOT/'app/race.py').read_text(encoding='utf-8')
        self.assertIn("text='Сообщить об ошибке'",race)
        self.assertIn("show_report_dialog(r,APP_VERSION)",race)
        ui=(ROOT/'app/ui/bug_report.py').read_text(encoding='utf-8')
        self.assertIn("messagebox.askyesno",ui)
        self.assertIn("submit_report(receipt)",ui)


if __name__=='__main__':
    unittest.main()
