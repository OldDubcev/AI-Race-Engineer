"""ARE 0.9.3 C: headless notification/TTL/profile safety regression."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from engineer_preferences import EngineerPreferences, select_messages
from live_engineer_feed import EngineerMessage, LiveEngineerFeed
from verified_facts import VerifiedFact


def message(code, priority, created=10, expiry=70):
    return EngineerMessage(code, priority, code, "test", "session",
                           ("fuel",), created, expiry)


class InterventionModeTests(unittest.TestCase):
    def test_silent_important_all_and_priority_order(self):
        items = [message("note", 2), message("urgent", 0), message("warn", 1)]
        self.assertEqual(select_messages(items, mode="silent"), ())
        self.assertEqual([x.code for x in select_messages(items, mode="important")],
                         ["urgent", "warn"])
        self.assertEqual([x.code for x in select_messages(items, mode="all")],
                         ["urgent", "warn", "note"])
        self.assertEqual([x.code for x in select_messages(items, mode="all", now=71)], [])

    def test_profile_modes_are_isolated_and_survive_restart(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "settings.json"
            store = EngineerPreferences(path)
            self.assertEqual(store.get("profile-one"), "important")
            self.assertFalse(store.set("", "all"))
            self.assertFalse(store.set("profile-one", "invalid"))
            self.assertTrue(store.set("profile-one", "all"))
            self.assertTrue(store.set("profile-two", "silent"))
            second = EngineerPreferences(path)
            self.assertEqual(second.get("profile-one"), "all")
            self.assertEqual(second.get("profile-two"), "silent")
            self.assertEqual(second.get("profile-three"), "important")
            raw = path.read_text(encoding="utf-8")
            self.assertNotIn("profile-one", raw)
            self.assertEqual(len(json.loads(raw)), 2)

    def test_corrupt_settings_fail_closed(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "settings.json"
            path.write_text("{bad", encoding="utf-8")
            store = EngineerPreferences(path)
            self.assertEqual(store.get("profile-one"), "important")
            self.assertTrue(store.set("profile-one", "silent"))
            self.assertEqual(store.get("profile-one"), "silent")


class LiveAdviceLifecycleTests(unittest.TestCase):
    @staticmethod
    def facts(*, fuel=1.5, t=10.0, session="race"):
        return (VerifiedFact(channel="fuel", value=fuel, unit="kg",
                             source="LIVE", session_key=session,
                             profile_key="pilot", observed_at=t,
                             age_seconds=0.1, provenance="synthetic-unit-test", confidence="measured"),)

    def test_recovery_withdraws_old_advice_before_ttl(self):
        feed = LiveEngineerFeed(ttl_s=20)
        result = feed.update(self.facts(), now=10)
        self.assertEqual([m.code for m in result], ["LOW_FUEL"])
        self.assertEqual(len(feed.messages), 1)
        self.assertEqual(feed.update(self.facts(fuel=10, t=11), now=11), ())
        self.assertEqual(len(feed.messages), 0)

    def test_signal_loss_and_session_switch_remove_historical_cards(self):
        feed = LiveEngineerFeed(ttl_s=20)
        feed.update(self.facts(), now=10)
        feed.update((), now=11)
        self.assertEqual(len(feed.messages), 0)
        feed.update(self.facts(session="new", t=12), now=12)
        self.assertEqual(len(feed.messages), 1)
        self.assertEqual(feed.messages[0].session_key, "new")

    def test_ttl_expires_even_when_condition_persists_without_rearming(self):
        feed = LiveEngineerFeed(ttl_s=3, cooldown_s=1)
        feed.update(self.facts(), now=10)
        self.assertEqual(len(feed.messages), 1)
        self.assertEqual(feed.update(self.facts(t=14), now=14), ())
        self.assertEqual(len(feed.messages), 0)
        self.assertEqual(feed.update(self.facts(t=15), now=15), ())


if __name__ == "__main__":
    unittest.main()
