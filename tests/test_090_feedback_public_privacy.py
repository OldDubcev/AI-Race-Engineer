"""No report text or screenshot can reach a public GitHub repository in 0.9."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"app"))
import bug_reports
from ui import bug_report
from ui.feedback_privacy_090 import enforce_local_only_feedback, refuse_public_transmission


class PublicFeedbackTransportTests(unittest.TestCase):
    def setUp(self):
        self.original_service=bug_reports.submit_report
        self.original_dialog=bug_report.submit_report
        self.addCleanup(self.restore)

    def restore(self):
        bug_reports.submit_report=self.original_service
        bug_report.submit_report=self.original_dialog

    def test_public_transport_is_blocked_before_any_gh_cli_or_upload(self):
        with patch.object(bug_reports, "_attach_private_images") as upload:
            with patch.object(bug_reports.subprocess, "run") as git:
                enforce_local_only_feedback()
                self.assertIs(bug_reports.submit_report,refuse_public_transmission)
                self.assertIs(bug_report.submit_report,refuse_public_transmission)
                for call in (bug_reports.submit_report,bug_report.submit_report):
                    with self.assertRaisesRegex(bug_reports.ReportError,"публичный"):
                        call("REPORT-123456789ABC")
                upload.assert_not_called()
                git.assert_not_called()

    def test_local_report_and_queue_still_work_after_guard(self):
        with tempfile.TemporaryDirectory() as td:
            enforce_local_only_feedback()
            created=bug_reports.create_report(
                "Тест приватности","Локально сохранён","Шаг один",
                "v0.9.0",base=td)
            self.assertEqual(created["status"],"pending")
            self.assertEqual(len(bug_reports.list_reports(td,status="pending")),1)
            self.assertFalse(any(x.get("issue_url") for x in bug_reports.list_reports(td)))
            with self.assertRaises(bug_reports.ReportError):
                bug_reports.submit_report(created["receipt_id"],base=td)
            self.assertEqual(bug_reports.read_report(created["receipt_id"],td)["status"],"pending")

    def test_double_install_is_idempotent(self):
        self.assertTrue(enforce_local_only_feedback())
        self.assertTrue(enforce_local_only_feedback())
        self.assertIs(bug_report.submit_report,refuse_public_transmission)


if __name__=="__main__":
    unittest.main()
