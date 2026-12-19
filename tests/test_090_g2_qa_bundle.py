"""Regression gates for double-click Windows G4 QA, no user Data side effects."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/"ci"/"g2_qa_app_090.py"


class G2QABundleTests(unittest.TestCase):
    def test_isolated_qa_root_is_not_installed_data(self):
        with tempfile.TemporaryDirectory() as home:
            sys.path.insert(0,str(ROOT/"ci"))
            from g2_qa_app_090 import qa_root
            base=Path(home)
            qa=qa_root(base)
            self.assertEqual(qa,base.resolve()/"AI Race Engineer G2 QA"/"AI Race Engineer"/"Data")
            self.assertNotEqual(qa,base.resolve()/"AI Race Engineer"/"Data")
            self.assertFalse(qa.exists())

    def test_healthcheck_never_creates_any_user_storage(self):
        with tempfile.TemporaryDirectory() as home:
            root=Path(home)/"local"
            env=os.environ.copy()
            env["LOCALAPPDATA"]=str(root)
            result=subprocess.run(
                [sys.executable,str(SCRIPT),"--healthcheck"],
                cwd=ROOT,env=env,capture_output=True,text=True,timeout=20)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertIn("ARE_G4_QA_HEALTHCHECK_OK",result.stdout)
            self.assertFalse(root.exists())

    def test_ci_auto_profile_refused_outside_github_actions(self):
        with tempfile.TemporaryDirectory() as home:
            root=Path(home)/"local"
            env=os.environ.copy()
            env.pop("GITHUB_ACTIONS",None)
            env["LOCALAPPDATA"]=str(root)
            result=subprocess.run(
                [sys.executable,str(SCRIPT),"--ci-smoke"],
                cwd=ROOT,env=env,capture_output=True,text=True,timeout=20)
            self.assertNotEqual(result.returncode,0)
            self.assertIn("available only in GitHub Actions",result.stderr)
            self.assertFalse(root.exists())

    def test_qa_onboarding_uses_dark_ttk_controls(self):
        import tkinter as tk
        try:
            root=tk.Tk()
            root.withdraw()
        except tk.TclError:
            self.skipTest("Desktop display unavailable")
        try:
            sys.path.insert(0,str(ROOT/"app"))
            from ui.qa_theme_090 import configure_qa_theme
            from ui.theme import COLORS
            from tkinter import ttk
            configure_qa_theme(root)
            style=ttk.Style(root)
            self.assertEqual(style.theme_use(),"clam")
            self.assertEqual(style.lookup("Primary.TButton","background"),
                             "#376dc0")
            self.assertEqual(style.lookup("Ghost.TButton","background"),
                             COLORS["surface"])
            self.assertEqual(style.lookup("TCombobox","fieldbackground",
                                           ("readonly",)),COLORS["surface"])
        finally:
            root.destroy()

    def test_qa_folder_button_opens_active_profile_recordings(self):
        source=(ROOT/"app"/"entrypoint_090.py").read_text(encoding="utf-8")
        self.assertIn("store.recording_dir(active.profile_id, create=True)",source)
        self.assertNotIn("folder = _Path(args.data_root)",source)

    def test_g4_qa_display_name_without_legacy_data_migration(self):
        # User-facing executable/artifact/window says G3; the existing
        # isolated G2-QA data root remains stable for previous QA profiles.
        source=(ROOT/"ci"/"build_windows_g2_qa_090.py").read_text(
            encoding="utf-8")
        workflow=(ROOT/".github"/"workflows"/"are-090-g2-qa.yml").read_text(
            encoding="utf-8")
        gui=(ROOT/"app"/"entrypoint_090.py").read_text(encoding="utf-8")
        self.assertIn('NAME="AI Race Engineer G4 QA"',source)
        self.assertIn("AI-Race-Engineer-v0.9-G4-QA-Windows-unsigned",workflow)
        self.assertIn("AI Race Engineer G4 QA.exe",workflow)
        self.assertIn("G4 QA · НЕ РЕЛИЗ",gui)
        self.assertIn("G4 QA · АВТОЗАПИСЬ",gui)
        self.assertIn('"AI Race Engineer G2 QA"',SCRIPT.read_text(encoding="utf-8"))
        self.assertNotIn("AI Race Engineer G2 QA.exe",workflow)

    def test_g4_qa_first_profile_uses_blank_engineer_policy(self):
        source=(ROOT/"app"/"entrypoint_090.py").read_text(encoding="utf-8")
        self.assertIn("from ui.onboarding_091 import choose_profile", source)
        sys.path.insert(0,str(ROOT/"app"))
        from ui.onboarding_091 import initial_engineer_name
        self.assertEqual(initial_engineer_name(None),"")

    def test_build_command_requires_windows_and_does_not_modify_release(self):
        sys.path.insert(0,str(ROOT/"ci"))
        import build_windows_g2_qa_090 as build
        from unittest.mock import patch
        with patch.object(build.os,"name","posix"):
            with self.assertRaises(RuntimeError):
                build.command()
        buildsource=(ROOT/"ci"/"build_windows_g2_qa_090.py").read_text(
            encoding="utf-8")
        self.assertIn("--onedir",buildsource)
        self.assertIn("--windowed",buildsource)
        self.assertNotIn("ARE_RELEASE_SIGNING_KEY",buildsource)
        self.assertNotIn("build_release",buildsource)


if __name__=="__main__":
    unittest.main()
