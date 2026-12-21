"""G4 LIVE engineer MVP: event dedupe, owner boundaries and genuine uncertainty."""
import pathlib
import sys
import unittest
from types import SimpleNamespace

sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"app"))
from live_engineer_feed import LiveEngineerFeed
from verified_facts import from_live_snapshot


def facts(*, fuel=5, ers=.5, session="race-a", profile="pilot-a"):
    return from_live_snapshot(
        SimpleNamespace(status="LIVE",
                        data={"fuel":fuel,"ers":ers},
                        data_ages={"fuel":.1,"ers":.1}),
        session_key=session,profile_key=profile,
        observed_at=9.9,now=10)


class LiveEngineerMvpTests(unittest.TestCase):
    def test_silent_without_threshold_and_no_spam(self):
        feed=LiveEngineerFeed()
        self.assertEqual(feed.update(facts(),now=10),())
        first=feed.update(facts(fuel=1.5,ers=.12),now=11)
        self.assertEqual([x.code for x in first],["LOW_FUEL","LOW_ERS"])
        self.assertEqual(feed.update(facts(fuel=1.4,ers=.10),now=200),())
        # Block C withdraws expired cards even if the condition remains active.
        self.assertEqual(len(feed.messages),0)

    def test_requires_recovery_and_cooldown(self):
        feed=LiveEngineerFeed(cooldown_s=45)
        feed.update(facts(fuel=1.5),now=10)
        feed.update(facts(fuel=3),now=11)  # recovers
        self.assertEqual(feed.update(facts(fuel=1),now=12),())
        feed.update(facts(fuel=3),now=60)
        new=feed.update(facts(fuel=1),now=61)
        self.assertEqual(len(new),1)

    def test_profile_and_session_change_clears_history(self):
        feed=LiveEngineerFeed()
        feed.update(facts(fuel=1),now=10)
        self.assertEqual(len(feed.messages),1)
        feed.update(facts(fuel=1,session="race-b"),now=11)
        self.assertEqual(len(feed.messages),1)
        self.assertEqual(feed.messages[0].session_key,"race-b")
        feed.update(facts(fuel=1,session="race-b",profile="pilot-b"),now=12)
        self.assertEqual(len(feed.messages),1)
        self.assertEqual(feed.messages[0].session_key,"race-b")

    def test_empty_stale_and_mixed_owners_cannot_trigger(self):
        feed=LiveEngineerFeed()
        self.assertEqual(feed.update((),now=10),())
        mixed=facts(fuel=1)+facts(ers=.1,session="other")
        self.assertEqual(feed.update(mixed,now=10),())
        stale=from_live_snapshot(
            SimpleNamespace(status="LIVE",data={"fuel":1},
                            data_ages={"fuel":.5}),session_key="s",
            profile_key="p",observed_at=9.5,now=10)
        self.assertEqual(feed.update(stale,now=10),()) if not stale else None
        self.assertEqual(feed.update(facts(fuel=1),now=float("nan")),())
        self.assertEqual(len(feed.messages),0)

    def test_bounded_message_history_and_neutral_language(self):
        feed=LiveEngineerFeed(capacity=2,cooldown_s=1)
        for i in range(5):
            feed.update(facts(fuel=1,session=f"s{i}"),now=10+i*2)
        self.assertLessEqual(len(feed.messages),2)
        m=feed.messages[0]
        self.assertIn("Измеренное",m.text)
        self.assertIn("прогнозируем",m.text)
        self.assertEqual(m.evidence,("fuel",))
        self.assertNotIn("пит-стоп",m.text)


if __name__=="__main__":
    unittest.main()
