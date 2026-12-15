"""FEAT-012: new ARE shell contract is headless, testable and opt-in."""
import pathlib
import sys
import unittest
from dataclasses import FrozenInstanceError

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "app"))
from ui.design_system import PALETTE, RESPONSIVE, SPACE, BRAND, status_style
from ui.layout_contract import (PANELS, PanelSpec, SECTIONS, empty_state,
                                panels_for, validate_registry)


class ModularUISpecTests(unittest.TestCase):
    def test_tokens_are_immutable_and_flat(self):
        for color in PALETTE.values():
            self.assertRegex(color, r"^#[0-9a-f]{6}$")
        self.assertNotIn("glow", " ".join(PALETTE))
        self.assertEqual(BRAND["mark"], "ARE")
        self.assertEqual(SPACE, tuple(sorted(set(SPACE))))
        with self.assertRaises(TypeError):
            PALETTE["canvas"] = "#000000"

    def test_responsive_columns_on_small_laptop_and_desktop(self):
        self.assertEqual(RESPONSIVE.columns(940), 1)
        self.assertEqual(RESPONSIVE.columns(1149), 1)
        self.assertEqual(RESPONSIVE.columns(1150), 2)
        self.assertEqual(RESPONSIVE.columns(1499), 2)
        self.assertEqual(RESPONSIVE.columns(1500), 3)
        for width in (0, -1, True, None):
            with self.subTest(width=width), self.assertRaises(ValueError):
                RESPONSIVE.columns(width)

    def test_panel_registry_is_unique_and_has_valid_sections(self):
        self.assertTrue(validate_registry())
        self.assertTrue({"overview", "replay"} <=
                        {key for key, _ in SECTIONS})
        self.assertTrue({"pace", "debrief", "tyres", "compare"}.isdisjoint({key for key, _ in SECTIONS}))
        self.assertEqual(len(PANELS), len({panel.key for panel in PANELS}))

    def test_panel_spec_is_immutable(self):
        with self.assertRaises(FrozenInstanceError):
            PANELS[0].key = "changed"

    def test_new_panel_can_be_added_without_modifying_shell_registry(self):
        extension = PanelSpec("weather-conditions", "Условия", "overview",
                              15, "conditions", ("weather-verified",))
        extended = PANELS + (extension,)
        self.assertTrue(validate_registry(extended))
        hidden = panels_for("overview", (), panels=extended)
        self.assertNotIn(extension, hidden)
        visible = panels_for("overview", ("weather-verified",), panels=extended)
        self.assertIn(extension, visible)

    def test_unverified_analytics_not_visible(self):
        self.assertEqual(panels_for("overview"), ())
        enabled = panels_for("overview", ("measured-laps",))
        self.assertEqual([p.key for p in enabled], ["pace-trend"])
        both = panels_for("overview", ("measured-laps", "two-completed-laps"))
        self.assertEqual([p.key for p in both], ["pace-trend"])
        self.assertNotIn("two-lap-compare", [p.key for p in PANELS])
        self.assertNotIn("tyre-trend", [p.key for p in enabled])

    def test_invalid_component_registration_is_rejected(self):
        duplicates = PANELS + (PANELS[0],)
        with self.assertRaises(ValueError):
            validate_registry(duplicates)
        with self.assertRaises(ValueError):
            validate_registry((PanelSpec("bad", "Bad", "missing", 1, "bad"),))
        with self.assertRaises(ValueError):
            validate_registry((PanelSpec("bad", "Bad", "overview", -1, "bad"),))

    def test_empty_state_never_fabricates_readings(self):
        self.assertIsNone(empty_state("ready"))
        self.assertEqual(empty_state("unavailable"), "Нет подтверждённых данных")
        with self.assertRaises(ValueError):
            empty_state("unknown")
        self.assertEqual(status_style("lost")[0], "Нет сигнала")

    def test_existing_084_theme_is_left_unchanged(self):
        from ui.theme import COLORS
        self.assertEqual(COLORS["background"], "#0b1220")
        self.assertEqual(len(COLORS), 11)


if __name__ == "__main__":
    unittest.main()
