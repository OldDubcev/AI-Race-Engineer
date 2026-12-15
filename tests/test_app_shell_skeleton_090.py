"""Headless guards for the opt-in v0.9 Tk AppShell.

No Tk root is created: rendering and DPI screenshots require real Windows QA.
"""
import pathlib
import sys
import types
import unittest

APP = pathlib.Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(APP))
from ui.app_shell_090 import AppShell090
from ui.layout_contract import SECTIONS
from ui.design_system import RESPONSIVE


class AppShellSkeletonTests(unittest.TestCase):
    def test_syntax_and_modular_import_do_not_start_tk(self):
        path = APP / "ui" / "app_shell_090.py"
        compile(path.read_text(encoding="utf-8"), str(path), "exec")
        self.assertTrue(callable(AppShell090.register_screen))
        self.assertTrue(callable(AppShell090.select))

    def test_navigation_has_key_user_sections(self):
        keys = [key for key, _ in SECTIONS]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertTrue({"overview", "peloton",
                         "replay", "profiles", "diagnostics"} <= set(keys))
        self.assertEqual(keys[:2], ["live_race","overview"])
        self.assertEqual(dict(SECTIONS)["live_race"], "LIVE RACE")
        self.assertEqual(dict(SECTIONS)["overview"], "Обзор")
        self.assertTrue({"pace", "debrief", "tyres", "compare"}.isdisjoint(keys))

    def test_new_renderer_can_register_without_changing_shell(self):
        selected = []
        fake = types.SimpleNamespace(
            _nav_buttons={"overview": object()},
            renderers={},
            current_section="overview",
            select=lambda section: selected.append(section))
        callback = lambda parent: parent
        AppShell090.register_screen(fake, "overview", callback)
        self.assertIs(fake.renderers["overview"], callback)
        self.assertEqual(selected, ["overview"])
        with self.assertRaises(ValueError):
            AppShell090.register_screen(fake, "missing", callback)
        with self.assertRaises(TypeError):
            AppShell090.register_screen(fake, "overview", None)

    def test_source_status_must_be_explicit_and_bounded(self):
        calls = []
        fake = types.SimpleNamespace(
            footer=types.SimpleNamespace(
                configure=lambda **kwargs: calls.append(kwargs)))
        AppShell090.set_source_status(fake, "REPLAY · локальная запись")
        self.assertEqual(calls, [{"text": "REPLAY · локальная запись"}])
        for bad in (None, "x" * 161, 17):
            with self.assertRaises(ValueError):
                AppShell090.set_source_status(fake, bad)

    def test_responsive_layout_stays_bounded(self):
        self.assertEqual(RESPONSIVE.columns(940), 1)
        self.assertEqual(RESPONSIVE.columns(1200), 2)
        self.assertEqual(RESPONSIVE.columns(1600), 3)


if __name__ == "__main__":
    unittest.main()
