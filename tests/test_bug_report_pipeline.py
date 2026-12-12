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
                         submit_report, issue_body, list_reports,
                         attach_screenshots, remove_pending_screenshots)


class BugReportTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.base=pathlib.Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def create(self):
        return create_report('Replay глючит','Загрузка зависла','Открыл Replay и выбрал гонку',
                             'v0.8.0',self.base)

    def test_bug012_private_github_submission_hides_windows_console(self):
        item=self.create()
        calls=[]
        def runner(args, **kwargs):
            calls.append(kwargs)
            return types.SimpleNamespace(
                returncode=0,
                stdout='https://github.com/OldDubcev/AI-Race-Engineer/issues/42')
        with mock.patch('bug_reports.os',types.SimpleNamespace(name='nt',replace=__import__('os').replace)), \
             mock.patch.object(__import__('bug_reports').subprocess,
                               'CREATE_NO_WINDOW',0x08000000,create=True):
            submit_report(item['receipt_id'],self.base,gh='gh',runner=runner)
        self.assertEqual(calls[0]['creationflags'],0x08000000)

    def test_bug012_update_cli_uses_hidden_console(self):
        sys.path.insert(0,str(ROOT/'client'))
        import update_center
        output=types.SimpleNamespace(returncode=0,stdout=b'[]')
        with mock.patch.object(update_center,'os',types.SimpleNamespace(name='nt')), \
             mock.patch.object(update_center.subprocess,'CREATE_NO_WINDOW',
                               0x08000000,create=True), \
             mock.patch.object(update_center,'gh_exe',return_value='gh.exe'), \
             mock.patch.object(update_center.subprocess,'run',return_value=output) as run:
            self.assertEqual(update_center.run_gh(['api','test']),b'[]')
            self.assertEqual(run.call_args.kwargs['creationflags'],0x08000000)

    def test_feat004_safe_diagnostic_preview_is_small_and_allowlisted(self):
        import diagnostics
        text=diagnostics.preview('0.8.3')
        self.assertLess(len(text.encode('utf-8')),1024)
        snapshot=__import__('json').loads(text)
        self.assertEqual(snapshot['schema'],'are-diagnostics-v1')
        self.assertEqual(set(snapshot['context']),set(diagnostics.ALLOWED_FIELDS))
        self.assertNotIn('UUID',text)
        self.assertNotIn('sqlite',text.lower())
        self.assertNotIn('home',text.lower())
        self.assertNotIn('USERPROFILE',text)
        self.assertRaises(ValueError,diagnostics.format_snapshot,{
            **snapshot['context'],'secret':'token'})

    def test_feat004_diagnostics_opt_in_and_explicit_disable(self):
        import diagnostics
        snippet=diagnostics.preview('0.8.3')
        with_diagnostics=create_report('Crash','App exited','Open Replay','0.8.3',
                                       self.base,diagnostics=snippet)
        without=create_report('Slow','No packet','Start game','0.8.3',
                              self.base,diagnostics=None)
        self.assertIn('schema',issue_body(with_diagnostics))
        self.assertNotIn('Техническая сводка',issue_body(without))
        self.assertEqual(read_report(with_diagnostics['receipt_id'],
                                     self.base)['diagnostics'],snippet)
        with self.assertRaises(ReportError):
            create_report('x','y','z','0.8.3',self.base,
                          diagnostics='{"schema":"invalid"}')

    def test_feat003_clipboard_image_normalization_is_small(self):
        from PIL import Image
        from screenshots import normalize, ScreenshotError
        image = Image.new('RGB', (2400, 1200), 'navy')
        payload, extension = normalize(image)
        self.assertIn(extension, ('png','jpg'))
        self.assertLessEqual(len(payload), 850*1024)
        self.assertIn(payload[:2], (bytes.fromhex('8950'),bytes.fromhex('ffd8')))
        with self.assertRaises(ScreenshotError):
            normalize('not an image')

    def test_feat003_offline_image_delete_before_send(self):
        item=self.create()
        screenshot=(bytes.fromhex('89504e470d0a1a0a')+b'0001', 'png')
        attached=attach_screenshots(item['receipt_id'],[screenshot],self.base)
        self.assertEqual(len(attached['screenshots']),1)
        self.assertTrue((self.base/item['receipt_id']/'01.png').is_file())
        deleted=remove_pending_screenshots(item['receipt_id'],self.base)
        self.assertFalse(deleted['screenshots'])
        self.assertFalse((self.base/item['receipt_id']/'01.png').exists())
        self.assertEqual(read_report(item['receipt_id'],self.base)['status'],'pending')

    def test_feat003_private_upload_and_idempotent_issue(self):
        item=self.create()
        screenshot=(bytes.fromhex('89504e470d0a1a0a')+b'0002','png')
        attach_screenshots(item['receipt_id'],[screenshot],self.base)
        calls=[]
        def runner(args,**kwargs):
            calls.append((args,kwargs))
            if args[1]=='api' and '--method' not in args:
                return types.SimpleNamespace(returncode=1,stdout='',stderr='404')
            if args[1]=='api':
                self.assertIn('feedback-attachments',kwargs['input'])
                return types.SimpleNamespace(returncode=0,stdout=(
                    '{"content":{"path":"report-attachments/'+item['receipt_id']+
                    '/01.png"}}'),stderr='')
            return types.SimpleNamespace(
                returncode=0,stdout='https://github.com/OldDubcev/AI-Race-Engineer/issues/44',
                stderr='')
        sent=submit_report(item['receipt_id'],self.base,gh='gh',runner=runner)
        self.assertEqual(sent['status'],'submitted')
        self.assertTrue(sent['screenshots'][0]['uploaded'])
        self.assertIn('blob/feedback-attachments',issue_body(sent))
        with self.assertRaises(ReportError):
            remove_pending_screenshots(item['receipt_id'],self.base)
        self.assertEqual(submit_report(item['receipt_id'],self.base,gh='gh',runner=runner),
                         sent)
        self.assertEqual(len(calls),3)  # GET, private PUT, issue create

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

    def test_queue_keeps_unsent_reports_until_explicit_submission(self):
        first=self.create()
        second=create_report('Нет UDP','Пакеты отсутствуют','Запустить игру',
                             'v0.8.1',self.base)
        self.assertEqual(len(list_reports(self.base,status='pending')),2)
        def runner(args,**kwargs):
            return types.SimpleNamespace(returncode=0,
                                         stdout='https://github.com/OldDubcev/AI-Race-Engineer/issues/99')
        submit_report(first['receipt_id'],self.base,gh='gh',runner=runner)
        left=list_reports(self.base,status='pending')
        self.assertEqual([x['receipt_id'] for x in left],[second['receipt_id']])
        self.assertEqual(len(list_reports(self.base,status='submitted')),1)

    def test_frozen_launcher_host_never_requires_python_executable(self):
        source=(ROOT/'client/launcher_host.py').read_text(encoding='utf-8')
        self.assertIn("def _run_version(key, healthcheck=False):",source)
        self.assertIn("from manager import verify,LIB",source)
        self.assertIn("def _bootstrap():",source)
        self.assertIn("validate_bundle(",source)
        self.assertIn("sys.modules.pop(module,None)",source)
        manager=(ROOT/'client/manager.py').read_text(encoding='utf-8')
        self.assertIn("LAUNCHER_VERSION='1.7.0'",manager)
        self.assertIn("env['ARE_LAUNCHER_BASE']=str(BASE)",manager)
        self.assertIn("[sys.executable,'--run-version',key]",manager)
        self.assertIn("[sys.executable,'--update-worker'",manager)
        workflow=(ROOT/'.github/workflows/tests.yml').read_text(encoding='utf-8')
        self.assertIn('ci/build_windows_launcher.py',workflow)
        self.assertIn('--manager-healthcheck',workflow)
        self.assertIn('--run-version $key --healthcheck',workflow)

    def test_receipt_path_traversal_rejected(self):
        with self.assertRaises(ReportError):
            read_report('../Data/registry.sqlite',self.base)

    def test_launcher_checks_updates_on_start_nonblocking(self):
        src=(ROOT/'client/manager.py').read_text(encoding='utf-8')
        self.assertIn("root.after(1000,lambda:start_worker('check',automatic=True))",src)
        self.assertIn("threading.Thread(target=task,daemon=True).start()",src)
        self.assertIn("if kind=='error':messagebox.showerror",src)

    def test_bug013_clipboard_shortcuts_support_russian_windows_layout(self):
        src=(ROOT/'app/ui/bug_report.py').read_text(encoding='utf-8')
        self.assertIn('def paste_text_from_clipboard(widget):',src)
        self.assertIn('def wire_text_clipboard(widget):',src)
        self.assertIn("event.keycode == 86",src)
        self.assertIn("'cyrillic_em'",src)
        self.assertIn("widget.bind('<Control-KeyPress>', ctrl_key)",src)
        self.assertIn("widget.bind('<Shift-Insert>'",src)
        self.assertIn("label='Вставить'",src)
        self.assertIn("widget.clipboard_get()",src)
        self.assertIn("widget.delete('sel.first', 'sel.last')",src)
        self.assertIn("if str(widget.cget('state')) != 'normal':",src)
        self.assertIn("wire_text_clipboard(field)",src)

    def test_bug014_ctrl_a_russian_and_english_shortcut_is_mapped(self):
        src=(ROOT/'app/ui/bug_report.py').read_text(encoding='utf-8')
        self.assertIn("event.keycode == 65",src)
        self.assertIn("'cyrillic_ef'",src)
        self.assertIn("return select_all_text(widget)",src)
        self.assertIn("widget.bind('<Control-KeyPress>', ctrl_key)",src)
        self.assertIn("command=lambda: select_all_text(widget)",src)

    def test_bug014_select_all_entry_and_text_without_display(self):
        from ui import bug_report
        class FakeEntry:
            def __init__(self,state='normal'):
                self.state=state
                self.events=[]
            def cget(self, key):
                self.events.append(('cget',key))
                return self.state
            def focus_set(self):
                self.events.append(('focus',))
            def selection_range(self,a,b):
                self.events.append(('selection',a,b))
            def icursor(self,index):
                self.events.append(('cursor',index))

        class FakeText(FakeEntry):
            def tag_add(self,*args):
                self.events.append(('tag_add',*args))
            def mark_set(self,*args):
                self.events.append(('mark_set',*args))
            def see(self,*args):
                self.events.append(('see',*args))

        entry=FakeEntry()
        with mock.patch.object(bug_report.tk,'Text',FakeText):
            self.assertEqual(bug_report.select_all_text(entry),'break')
            self.assertIn(('selection',0,'end'),entry.events)
            self.assertIn(('cursor','end'),entry.events)
            text=FakeText()
            self.assertEqual(bug_report.select_all_text(text),'break')
            self.assertIn(('tag_add','sel','1.0','end-1c'),text.events)
            self.assertIn(('mark_set','insert','1.0'),text.events)
            locked=FakeText('disabled')
            self.assertEqual(bug_report.select_all_text(locked),'break')
            self.assertFalse(any(x[0]=='tag_add' for x in locked.events))

    def test_gui_report_action_exists(self):
        race=(ROOT/'app/race.py').read_text(encoding='utf-8')
        self.assertIn("text='Сообщить об ошибке'",race)
        self.assertIn("show_report_dialog(r,APP_VERSION)",race)
        ui=(ROOT/'app/ui/bug_report.py').read_text(encoding='utf-8')
        self.assertIn("messagebox.askyesno",ui)
        self.assertIn("submit_report(receipt)",ui)


if __name__=='__main__':
    unittest.main()
