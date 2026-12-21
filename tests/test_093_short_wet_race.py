"""Regression for a real owner's silent five-lap wet-race report.

Synthetic verified measurements only: does NOT claim real wet race conditions
or fabricate a suggestion when readings are stable.
"""
import unittest
from test_093_live_coaching import verified
from live_race_context import LiveRaceContext
from live_engineer_feed import LiveEngineerFeed
from engineer_preferences import select_messages


class ShortRaceTests(unittest.TestCase):
    def test_early_ers_drop_is_visible_in_two_laps_in_default_mode(self):
        context = LiveRaceContext(max_gap_s=20)
        feed = LiveEngineerFeed()
        found = []
        for lap, ers in ((1, .68), (2, .31)):
            now = lap * 10.0
            facts = verified(lap, t=now, ers=ers, fuel=14, wear=20, age=lap - 1)
            state = context.update(facts, now=now)
            found.extend(feed.update(facts, now=now, context_state=state))
        self.assertEqual([m.code for m in found], ["EARLY_ERS_DROP"])
        self.assertEqual([m.code for m in select_messages(feed.messages, mode="all", now=20)],
                         ["EARLY_ERS_DROP"])
        self.assertEqual(select_messages(feed.messages, mode="important"), ())
        self.assertIn("кругами 1 и 2", found[0].text)

    def test_early_tyre_wear_without_pit_forecast(self):
        context, feed = LiveRaceContext(max_gap_s=20), LiveEngineerFeed()
        for lap, wear in ((1, 25), (2, 40)):
            now = lap * 10.0
            facts = verified(lap, t=now, ers=.6, fuel=14, wear=wear, age=lap - 1)
            state = context.update(facts, now=now)
            alerts = feed.update(facts, now=now, context_state=state)
        self.assertEqual([m.code for m in alerts], ["EARLY_TYRE_WEAR"])
        self.assertIn("пит-окно не рассчитано", alerts[0].text.lower())

    def test_stable_five_lap_race_is_legitimately_silent(self):
        context, feed = LiveRaceContext(max_gap_s=20), LiveEngineerFeed()
        for lap in range(1, 6):
            now = lap * 10.0
            facts = verified(lap, t=now, ers=.72, fuel=15, wear=25, age=lap - 1)
            state = context.update(facts, now=now)
            self.assertEqual(feed.update(facts, now=now, context_state=state), ())
        self.assertEqual(len(state.boundaries), 5)
        self.assertEqual(tuple(feed.messages), ())

    def test_tyreset_and_gap_never_produce_early_cross_stint_advice(self):
        context, feed = LiveRaceContext(max_gap_s=12), LiveEngineerFeed()
        first = verified(1, t=10, ers=.8, wear=20, age=1)
        context.update(first, now=10)
        context.update((), now=11)
        second = verified(2, t=20, ers=.2, wear=44, age=0)
        state = context.update(second, now=20)
        self.assertEqual(feed.update(second, now=20, context_state=state), ())
        self.assertEqual(len(state.boundaries), 1)


if __name__ == "__main__":
    unittest.main()
