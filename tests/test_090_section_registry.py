"""ARE 0.9 extensible navigation registry: pure contracts and real Tk."""
from pathlib import Path
import sys
import tkinter as tk
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from ui.app_shell_090 import AppShell090
from ui.section_registry_090 import (
    Section090, SectionRegistry090, screen_factory, validate_section,
)


class SectionRegistryTests(unittest.TestCase):
    def test_feature_module_registered_once_by_manifest(self):
        factory = lambda parent: parent
        item = Section090("peloton", "Пелотон", "overview", factory,
                          required_capabilities=("verified-live",))
        reg = SectionRegistry090((item,))
        self.assertEqual(reg.keys(), ("peloton",))
        self.assertIs(reg.get("peloton"), item)
        self.assertIsNone(screen_factory(item))
        self.assertIs(screen_factory(item, ("verified-live",)), factory)
        with self.assertRaises(ValueError):
            reg.add(item)

    def test_capability_gate_does_not_elevate_unavailable(self):
        factory = lambda parent: parent
        spec = Section090("diagnostics", "Диагностика", "pace", factory,
                          status="unavailable",
                          required_capabilities=("verified-live",))
        self.assertIsNone(screen_factory(spec, ("verified-live",)))

    def test_invalid_module_is_rejected_before_registration(self):
        bad = [
            Section090("bad/path", "X", "overview"),
            Section090("peloton", "X", "missing"),
            Section090("peloton", " ", "overview"),
            Section090("peloton", "X", "overview", object()),
            Section090("peloton", "X", "overview", status="connected"),
            Section090("peloton", "X", "overview",
                       required_capabilities=["live"]),
        ]
        for spec in bad:
            with self.subTest(spec=spec), self.assertRaises((ValueError, TypeError)):
                validate_section(spec)

    def test_feature_registration_has_no_tk_or_udp_side_effect(self):
        source = (Path(__file__).resolve().parents[1] / "app" / "ui" /
                  "section_registry_090.py").read_text(encoding="utf-8")
        self.assertNotIn("import tkinter", source)
        self.assertNotIn("socket.socket(", source)
        self.assertNotIn("sqlite3.connect(", source)


class SectionRegistryTkTests(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
            self.root.withdraw()
        except tk.TclError:
            self.skipTest("Desktop display unavailable")
        self.addCleanup(self.root.destroy)

    def test_runtime_peloton_module_mount_without_shell_changes(self):
        shell = AppShell090(self.root)
        shell.pack(fill="both", expand=True)
        before = len(shell._nav_buttons)
        called = []
        def feature(parent):
            called.append("mounted")
            return tk.Label(parent, text="Пелотон: нет подтверждённых LIVE данных")
        shell.add_section(
            Section090("peloton", "Пелотон", "overview", feature,
                       required_capabilities=("verified-live",)),
            capabilities=("verified-live",))
        self.assertEqual(len(shell._nav_buttons), before + 1)
        shell.select("peloton")
        self.assertEqual(called, ["mounted"])
        self.assertEqual(shell.current_section, "peloton")

    def test_missing_capability_displays_truthful_placeholder(self):
        shell = AppShell090(self.root)
        called = []
        shell.add_section(Section090(
            "peloton", "Пелотон", "overview",
            lambda parent: called.append("unexpected"),
            required_capabilities=("verified-live",)))
        shell.select("peloton")
        self.assertEqual(called, [])
        self.assertEqual(shell.current_section, "peloton")
        content = [c.cget("text") for c in shell.content.winfo_children()
                   if isinstance(c, tk.Label)]
        self.assertTrue(any("после внедрения" in text for text in content))

    def test_duplicate_section_does_not_modify_existing_sidebar(self):
        shell = AppShell090(self.root)
        before = len(shell._nav_buttons)
        with self.assertRaises(ValueError):
            shell.add_section(Section090("overview", "Duplicate", "overview"))
        self.assertEqual(len(shell._nav_buttons), before)
