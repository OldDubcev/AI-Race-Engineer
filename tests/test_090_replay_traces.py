"""G3.3: bounded verified clean chronology charts, no synthetic metrics."""
from array import array
from pathlib import Path
import math
import struct
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from replay_flashback_090 import CleanPacketReference090
from replay_stream_090 import ReplayRawFrame090, ReplayTimelineError090
from replay_traces_090 import (
    sample_indices_090, decode_trace_090, MAX_SAMPLES)
from ui.replay_charts_090 import segments_090


def car_packet(*, speed=243, throttle=.75, brake=.25, game=0.):
    packet = bytearray(1448)
    struct.pack_into("<H", packet, 0, 2026)
    packet[5], packet[6], packet[27] = 1, 6, 4
    packet[7:15] = b"RACEUID1"
    struct.pack_into("<fII", packet, 15, game, 4, 4)
    off = 29 + 4 * 59
    struct.pack_into("<H", packet, off, speed)
    struct.pack_into("<f", packet, off + 2, throttle)
    struct.pack_into("<f", packet, off + 10, brake)
    return bytes(packet)


class VerifiedReplayTracesTests(unittest.TestCase):
    def test_strict_window_and_bounded_density(self):
        times = array("d", [i * .025 for i in range(120_000)])
        ids = array("B", [6 if i % 8 == 0 else 16
                          for i in range(len(times))])
        start, end, indices = sample_indices_090(
            memoryview(times), ids, origin=0, seconds=1000, duration=2999.975)
        self.assertAlmostEqual(start, 976)
        self.assertAlmostEqual(end, 1012)
        self.assertLessEqual(len(indices), MAX_SAMPLES)
        self.assertTrue(indices)
        self.assertEqual(list(indices), sorted(set(indices)))
        self.assertTrue(all(ids[i] == 6 for i in indices))
        self.assertTrue(all(start - .65 <= times[i] <= end
                            for i in indices))

    def test_no_fake_speed_when_only_other_packet_types_present(self):
        times = array("d", (i * .1 for i in range(1000)))
        ids = array("B", [16] * 1000)
        start, end, selected = sample_indices_090(
            times, ids, origin=0, seconds=20, duration=99.9)
        self.assertEqual(selected, ())
        self.assertEqual(decode_trace_090(
            (), (), origin=0, start=start, end=end)["points"], ())

    def test_actual_packet_values_are_decoded_not_guessed(self):
        rows = [CleanPacketReference090(2, 1.0, 10.0, 6)]
        frames = [ReplayRawFrame090(2, 1.0, car_packet(game=10))]
        model = decode_trace_090(
            rows, frames, origin=9.0, start=0.0, end=2.0)
        point, = model["points"]
        self.assertEqual(point["speed"], 243)
        self.assertAlmostEqual(point["throttle"], 75)
        self.assertAlmostEqual(point["brake"], 25)
        self.assertEqual(point["seconds"], 1.0)
        self.assertEqual(point["sequence"], 2)

    def test_malformed_channels_are_missing_not_clamped(self):
        row = CleanPacketReference090(1, .0, 2.0, 6)
        model = decode_trace_090(
            [row], [ReplayRawFrame090(
                1, .0, car_packet(speed=700, throttle=math.nan, brake=3, game=2))],
            origin=1.0, start=0, end=2.0)
        p, = model["points"]
        self.assertIsNone(p["speed"])
        self.assertIsNone(p["throttle"])
        self.assertIsNone(p["brake"])

    def test_flashback_branch_seam_breaks_chart_line(self):
        rows = [CleanPacketReference090(2, .2, 1., 6),
                CleanPacketReference090(10, .9, 1.5, 6)]
        frames = [ReplayRawFrame090(2, .2, car_packet(game=1.)),
                  ReplayRawFrame090(10, .9, car_packet(game=1.5))]
        chart = decode_trace_090(rows, frames, origin=1., start=0.,
                                  end=2., seams=(False, True))
        lines = segments_090(chart["points"], "speed")
        self.assertEqual([len(x) for x in lines], [1, 1])

    def test_modified_source_rejected_and_never_drawn(self):
        row = CleanPacketReference090(4, .4, 9.0, 6)
        frame = ReplayRawFrame090(5, .4, car_packet())
        with self.assertRaises(ReplayTimelineError090):
            decode_trace_090([row], [frame], origin=8, start=0, end=2)
        with self.assertRaises(ReplayTimelineError090):
            decode_trace_090([row] * 97, [frame] * 97,
                             origin=8, start=0, end=2)

    def test_gap_and_discarded_chronology_seam_never_connected(self):
        points = (
            {"seconds": 0.0, "sequence": 1, "speed": 120},
            {"seconds": .1, "sequence": 2, "speed": 121},
            {"seconds": .2, "sequence": 8000, "speed": 122},
            {"seconds": .3, "sequence": 8001, "speed": None},
            {"seconds": 3.0, "sequence": 8002, "speed": 130},
        )
        lines = segments_090(points, "speed")
        self.assertEqual([len(x) for x in lines], [2, 1, 1])

    def test_invalid_time_or_cache_inputs_rejected(self):
        with self.assertRaises(ValueError):
            sample_indices_090([], [], origin=0, seconds=math.nan,
                               duration=120)
        with self.assertRaises(ValueError):
            sample_indices_090([1], [], origin=0, seconds=0,
                               duration=120)
        with self.assertRaises(ValueError):
            sample_indices_090([], [], origin=0, seconds=130,
                               duration=120)


if __name__ == "__main__":
    unittest.main()
