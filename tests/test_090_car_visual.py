"""Car-centric live dashboard integration and wheel-order safeguards."""
from pathlib import Path
import sys
import tkinter as tk
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from ui.car_schematic_090 import CarSchematic090, wheel_fields
from ui.live_screens_090 import RaceControl090


class CarWheelMappingTests(unittest.TestCase):
    def test_f1_packet_order_rearranged_into_visual_front_rear(self):
        car = {"compound": "Soft", "age": 2,
               "wear": (13.1, 13.6, 12.1, 12.6),
               "surface": (81, 83, 82, 85),
               "inner": (89, 91, 90, 92)}
        mapped = wheel_fields(car)
        self.assertEqual([x["label"] for x in mapped], ["ПЛ", "ПП", "ЗЛ", "ЗП"])
        self.assertEqual([x["wear"] for x in mapped], [12.1, 12.6, 13.1, 13.6])
        self.assertEqual([x["surface"] for x in mapped], [82, 85, 81, 83])
        self.assertEqual([x["inner"] for x in mapped], [90, 92, 89, 91])
        self.assertTrue(all(x["compound"] == "Soft" for x in mapped))

    def test_missing_fields_never_invent_wheel_values(self):
        rows = wheel_fields({"wear": (5, 6), "age": None})
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(x["wear"] is None for x in rows))
        self.assertTrue(all(x["surface"] is None for x in rows))


class CarTkTests(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
            self.root.withdraw()
        except tk.TclError:
            self.skipTest("Desktop display unavailable")
        self.addCleanup(self.root.destroy)

    def test_resize_bursts_coalesce_and_latest_telemetry_survives(self):
        view = CarSchematic090(self.root)
        with patch.object(view, "_draw") as redraw:
            view._queue_resize()
            first = view._resize_after
            view._queue_resize()
            self.assertNotEqual(view._resize_after, first)
            self.assertIsNotNone(view._resize_after)
            view.render({"speed": 260})
            view.render({"speed": 267})
            view.select_wheel("ПЛ")
            redraw.assert_not_called()
            self.assertEqual(view.car["speed"], 267)
            self.assertEqual(view.focused_wheel, "ПЛ")
            view._cancel_resize()
            self.assertIsNone(view._resize_after)
            view._queue_resize()
            view._flush_resize()
            redraw.assert_called_once()
            view._cancel_resize()

    def test_resize_preview_updates_before_final_quality_render(self):
        view = CarSchematic090(self.root)
        with patch.object(view, "_draw") as redraw:
            view._queue_resize()
            pending = view._preview_after
            self.assertIsNotNone(pending)
            view._queue_resize()
            # Preview timer survives a storm of Configure events.
            self.assertEqual(view._preview_after, pending)
            view._flush_preview()
            redraw.assert_called_once_with(preview=True)
            self.assertIsNone(view._preview_after)
            view._flush_resize()
            self.assertIsNone(view._resize_after)
            self.assertIsNone(view._preview_after)
            self.assertEqual(redraw.call_count, 2)
            redraw.assert_called_with()
        view._cancel_resize()

    def test_alpha_asset_cropping_removes_asymmetric_transparent_margins(self):
        if getattr(self, "root", None) is None:
            self.skipTest("Desktop display unavailable")
        view = CarSchematic090(self.root)
        if view._car_asset is None:
            self.skipTest("Approved car PNG is not present")
        # Artwork bounds should be centered inside resized output, not left
        # stranded by ImageGen's off-center transparent canvas.
        bounds = view._car_asset.getchannel("A").point(
            lambda a: 255 if a > 24 else 0).getbbox()
        self.assertIsNotNone(bounds)
        margin_left = bounds[0]
        margin_right = view._car_asset.width - bounds[2]
        self.assertLessEqual(abs(margin_left - margin_right),
                             max(14, int(view._car_asset.width * 0.1)))

    def test_pending_resize_timer_is_cancelled_at_destroy(self):
        view = CarSchematic090(self.root)
        view._queue_resize()
        self.assertIsNotNone(view._resize_after)
        view.destroy()
        self.assertIsNone(view._resize_after)
        self.assertIsNone(view._preview_after)

    def test_four_independent_clickable_wheel_regions_and_focus(self):
        view = CarSchematic090(self.root)
        view.configure(width=800, height=770)
        view.pack()
        self.root.geometry("840x820")
        self.root.deiconify()
        self.root.update()
        view._draw()
        self.assertEqual(set(view._hit_regions), {"ПЛ", "ПП", "ЗЛ", "ЗП"})
        self.assertEqual(set(view._wheel_regions), {"ПЛ", "ПП", "ЗЛ", "ЗП"})
        for label, (left, top, right, bottom) in view._wheel_regions.items():
            view._click_wheel(type("Event", (), {
                "x": (left+right)/2, "y": (top+bottom)/2})())
            self.assertEqual(view.focused_wheel, label)
        for label, (left, top, right, bottom) in view._hit_regions.items():
            view._click_wheel(type("Event", (), {
                "x": (left + right)/2, "y": (top + bottom)/2})())
            self.assertEqual(view.focused_wheel, label)
        with self.assertRaises(ValueError):
            view.select_wheel("not-a-wheel")
        view.render({})
        self.assertEqual(view.focused_wheel, "ЗП")

    def test_screen_updates_real_widgets_and_car_without_fake_fallback(self):
        view = RaceControl090(self.root)
        view.pack(fill="both", expand=True)
        self.assertIsInstance(view.car_view, CarSchematic090)
        state = {"source": "live-f1-25",
                 "car": {"speed": 269, "gear": 6, "rpm": 11918,
                         "compound": "Soft", "age": 2,
                         "wear": (13.1, 13.6, 12.1, 12.6)}}
        view.render(state, simulated=True)
        self.assertIn("269", view.values["speed"][0].cget("text"))
        self.assertEqual(view.car_view.car["wear"], (13.1, 13.6, 12.1, 12.6))
        self.assertIn("12.1", view.tyre_rows["ПЛ"][1].cget("text"))
        self.assertIn("12.6", view.tyre_rows["ПП"][1].cget("text"))
        view._on_wheel_focus("ПЛ")
        self.assertEqual(view.car_view.focused_wheel, "ПЛ")
        self.assertIn("СИМУЛЯЦИЯ", view.state.cget("text"))
        view.render({"source":"unavailable"}, simulated=True)
        self.assertEqual(view.values["speed"][0].cget("text"), "—")
        self.assertEqual(view.car_view.car, {})
        self.assertEqual(view.tyre_rows["ПЛ"][1].cget("text"), "—")


if __name__ == "__main__":
    unittest.main()
