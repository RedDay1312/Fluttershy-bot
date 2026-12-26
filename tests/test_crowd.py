import unittest
from unittest.mock import patch

from core.reactions import ReactionEngine


class CrowdTests(unittest.TestCase):

    def engine(self):
        return ReactionEngine()

    def flood(self, engine, peer="2000000009", count=12):
        import time
        now = time.time()
        for index in range(count):
            engine.peer_traffic[peer].append(now - index)

    def test_private_and_mention_still_answer_in_a_crowd(self):
        engine = self.engine()
        self.flood(engine)
        private = engine.evaluate("просто сижу", user_id=1, peer_id=1, is_direct_message=True)
        mentioned = engine.evaluate(
            "Флаттершай, ты тут?",
            user_id=2,
            peer_id="2000000009",
            is_direct_message=False,
        )
        self.assertTrue(private.should_reply)
        self.assertTrue(mentioned.should_reply)
        self.assertEqual(mentioned.reason, "direct_address")

    def test_crowd_small_talk_stays_quiet_even_when_dice_is_low(self):
        engine = self.engine()
        peer = "2000000009"
        self.flood(engine, peer)
        with patch("core.reactions.random.random", return_value=0.12):
            decision = engine.evaluate(
                "люблю котиков",
                user_id=3,
                peer_id=peer,
            )
        self.assertFalse(decision.should_reply)
        self.assertEqual(decision.intent, "animal")

    def test_after_speaking_she_waits_before_joining_again(self):
        engine = self.engine()
        peer = "2000000008"
        engine.peer_last_reply[peer] = engine_now = __import__("time").time()
        decision = engine.evaluate(
            "мне очень грустно и одиноко",
            user_id=4,
            peer_id=peer,
        )
        self.assertFalse(decision.should_reply)
        self.assertEqual(decision.reason, "peer_just_spoke")
        self.assertTrue(engine_now)

    def test_sadness_can_still_draw_her_in_when_the_room_is_quiet(self):
        engine = self.engine()
        with patch("core.reactions.random.random", return_value=0.0):
            decision = engine.evaluate(
                "мне грустно и одиноко",
                user_id=5,
                peer_id="slow-room",
            )
        self.assertTrue(decision.should_reply)
        self.assertEqual(decision.intent, "sadness")


if __name__ == "__main__":
    unittest.main()
