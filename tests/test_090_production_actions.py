"""0.9 production-toolbar contract regression.

The new shell is passive: it never opens or changes ProfileStore, sends a
report, or edits Data/. The production host must inject both REAL commands.
"""
from pathlib import Path
import sys
import tkinter as tk
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from ui.app_shell_090 import AppShell090


class ProductionToolbarTests(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
            self.root.withdraw()
        except tk.TclError:
            self.skipTest("Desktop display unavailable")
        self.addCleanup(self.root.destroy)
        self.shell = AppShell090(self.root)
        self.shell.pack(fill="both", expand=True)

    def test_preview_has_no_fake_profile_or_bug_report_buttons(self):
        self.assertIsNone(self.shell.identity_bar)
        self.assertIsNone(self.shell.profile_button)
        self.assertIsNone(self.shell.report_button)
        with self.assertRaises(RuntimeError):
            self.shell.update_production_identity(pilot="N", engineer="E")

    def test_production_header_dispatches_real_injected_host_callbacks(self):
        calls = []
        self.shell.install_production_actions(
            pilot="Пилот А", engineer="Инженер А",
            on_change_profile=lambda: calls.append("switch"),
            on_report_bug=lambda: calls.append("bug"))
        self.assertIsNotNone(self.shell.identity_bar)
        self.assertIn("Пилот А", self.shell.identity_text.cget("text"))
        self.assertIn("Инженер А", self.shell.identity_text.cget("text"))
        self.shell.profile_button.invoke()
        self.shell.report_button.invoke()
        self.assertEqual(calls, ["switch", "bug"])
        self.shell.update_production_identity(pilot="Пилот Б",
                                              engineer="Инженер Б")
        self.assertIn("Пилот Б", self.shell.identity_text.cget("text"))
        self.assertEqual(calls, ["switch", "bug"])

    def test_toolbar_rejects_noncallable_or_missing_identity(self):
        with self.assertRaises(TypeError):
            self.shell.install_production_actions(
                pilot="П", engineer="И",
                on_change_profile=lambda: None,
                on_report_bug=None)
        with self.assertRaises(ValueError):
            self.shell.install_production_actions(
                pilot="  ", engineer="И",
                on_change_profile=lambda: None,
                on_report_bug=lambda: None)
        self.assertIsNone(self.shell.identity_bar)

    def test_installation_is_single_shot(self):
        kw = {"pilot":"П", "engineer":"И",
              "on_change_profile":lambda: None,
              "on_report_bug":lambda: None}
        self.shell.install_production_actions(**kw)
        with self.assertRaises(RuntimeError):
            self.shell.install_production_actions(**kw)
        self.assertEqual(len([w for w in self.shell.winfo_children()
                              if w is self.shell.identity_bar]), 1)


if __name__ == "__main__":
    unittest.main()
