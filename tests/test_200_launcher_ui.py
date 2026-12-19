"""First launcher 2.0 design and backend contracts; no network/customer data."""
import hashlib
import json
from pathlib import Path
import sys
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"client"))
sys.path.insert(0, str(ROOT/"ci"))
import launcher_v2_ui as ui
import launcher_v2_bridge as bridge


class Launcher200VisualTests(unittest.TestCase):
    def test_fixed_width_drawer_heights(self):
        self.assertEqual(ui.window_sizes(2560, 1392), (1040, 660, 900))
        for w, h in ((1024, 728), (1366, 728), (800, 560)):
            width, closed, opened = ui.window_sizes(w, h)
            self.assertLess(width, w)
            self.assertLessEqual(closed, opened)
            self.assertLessEqual(opened, h - 60)
            self.assertEqual(ui.layout_scale(width, closed), ui.layout_scale(width, opened))

    def test_original_imagegen_assets_are_real_files_and_integrity_pinned(self):
        path = ui.asset_paths(ROOT / "assets")
        self.assertEqual(path, ROOT/"assets"/"launcher2"/"visuals.zip")
        import zipfile
        with zipfile.ZipFile(path) as art:
            self.assertEqual(set(art.namelist()), set(ui.EXPECTED_ASSETS))
            self.assertTrue(art.read("logo_are.png").startswith(b"\x89PNG\r\n\x1a\n"))
            self.assertTrue(art.read("hero.png").startswith(b"\x89PNG"))
        meta = json.loads((ROOT/"release"/"launcher-200.json").read_text("utf-8"))
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),
                         meta["visuals_archive_sha256"])
        icons = ROOT/"assets"/"launcher2"/"icons.png"
        self.assertEqual(hashlib.sha256(icons.read_bytes()).hexdigest(),
                         meta["icons_sprite_sha256"])
        from PIL import Image
        with Image.open(icons) as sprite:
            self.assertEqual(sprite.size,(1254,1254))
            sprite.verify()

    def test_scale_caps_large_displays_and_fits_short_windows(self):
        self.assertEqual(ui.layout_scale(2560, 1390), 1)
        for width, height in ((760, 500), (1280, 575), (1040, 660)):
            scale = ui.layout_scale(width, height)
            self.assertLessEqual(round(scale*1040), width)
            self.assertLessEqual(round(scale*660), height)

    def test_never_show_current_when_one_check_failed_or_unknown(self):
        current = ui.UpdateState("current")
        unknown = ui.UpdateState()
        failed = ui.UpdateState("error")
        available = ui.UpdateState("available", "2.0.1")
        self.assertIn("актуальные версии", ui.overall_status(current, current)[0])
        self.assertNotIn("актуальные версии", ui.overall_status(unknown, current)[0])
        self.assertNotIn("актуальные версии", ui.overall_status(failed, current)[0])
        self.assertIn("Доступны обновления", ui.overall_status(current, available)[0])
        self.assertEqual(ui.display_binary_version("2.0.0"), "2.0")
        self.assertEqual(ui.display_binary_version("2.0.1"), "2.0.1")

    def test_separate_check_providers_keep_independent_errors(self):
        fake = object.__new__(bridge.SignedManagerBridge)
        fake._cache_version = None
        fake._app_offer = None
        fake._launcher_offer = None
        fake.host = mock.Mock()
        fake.host.packaged_source.return_value = Path("/no-private-files")
        fake.current_app_version = lambda: "v0.9.0"
        fake.current_launcher_version = lambda: "2.0.0"
        def app_available(name):
            if name == "find_update":
                return lambda *a: {"tag":"v0.9.1"}
            raise AssertionError(name)
        fake._fn = app_available
        with mock.patch.object(bridge, "embedded_trust", side_effect=RuntimeError("offline")):
            app, launcher = fake.check_both()
        self.assertEqual(app.state, "available")
        self.assertEqual(app.version, "0.9.1")
        self.assertEqual(launcher.state, "error")

    def test_installed_manager_bridge_never_rewrites_signed_manager_source(self):
        source = (ROOT/"client"/"launcher_v2_bridge.py").read_text("utf-8")
        self.assertIn('runpy.run_path(str(path), run_name="are_launcher_v2_signed_backend")', source)
        self.assertIn("self._fn(\"verify\")", source)
        self.assertIn('self._fn("stage_download")', source)
        self.assertIn('prepare_user_update(', source)
        self.assertIn("confirm=lambda version, notes: version == approved", source)
        self.assertIn("activate_app_update", source)
        self.assertNotIn("write_bytes(", source)
        self.assertNotIn("manager.py').write_text", source)

    def test_host_has_version_gated_separate_ui_with_real_frozen_probe(self):
        source = (ROOT/"client"/"launcher_host.py").read_text("utf-8")
        self.assertIn('("2.0.0", "ARE-LAUNCHER-200-v1", "launcher-200.json")', source)
        self.assertIn("if _launcher_183_identity() in ('2.0.0', '2.0.1'):", source)
        self.assertIn("return _run_manager_v2()", source)
        self.assertIn("return _run_manager([])", source)
        self.assertIn("--probe-frozen-launcher-ui-v2", source)
        self.assertIn("LAUNCHER_200_FROZEN_UI_PASS", source)
        actual = (ROOT/"client"/"launcher_v2_ui.py").read_text(encoding="utf-8")
        # Exact placement derived from real frozen Windows screenshot: no
        # sprite must overlap the centered button text.
        self.assertIn('"play" if primary else "refresh"', actual)
        self.assertNotIn('self._icon("settings"', actual)
        self.assertIn('self._worker("diagnostics", self.bridge.diagnostics)', actual)

    def test_builder_requires_actual_pinned_assets_and_compat_runtime(self):
        from build_windows_launcher_200 import VERSION, META, ART
        self.assertEqual(VERSION, "2.0.0")
        self.assertTrue(META.is_file())
        self.assertTrue(ART.is_file())
        code = (ROOT/"ci"/"build_windows_launcher_200.py").read_text("utf-8")
        self.assertIn('str(metadata_file) + os.pathsep + "bootstrap"', code)
        self.assertIn('str(ART) + os.pathsep + "assets/launcher2"', code)
        self.assertIn('str(ICONS) + os.pathsep + "assets/launcher2"', code)
        self.assertIn('launcher_v2_ui', code)
        self.assertIn('launcher_v2_bridge', code)
        self.assertIn("verify_race_visuals(ROOT)", code)
        self.assertIn("verify_assets(ROOT)", code)
        self.assertIn("hashlib.file_digest", code)

if __name__ == "__main__":
    unittest.main()
