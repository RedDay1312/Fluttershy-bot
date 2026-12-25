import unittest

from core.dialogue import generate_response
from core.learning import learn_from_message
from core.personality import personality_engine
from core.reactions import reaction_engine


class BrainTests(unittest.TestCase):

    def test_direct_greeting_is_recognized(self):
        decision = reaction_engine.evaluate(
            "Привет, Флаттершай!",
            user_id="1",
            peer_id="1",
            is_direct_message=True,
        )

        self.assertTrue(decision.should_reply)
        self.assertEqual(decision.intent, "greeting")

        reply = generate_response(
            "Привет, Флаттершай!",
            "1",
            "Аня",
            peer_id="1",
        )

        self.assertTrue(reply.strip())

    def test_sadness_does_not_crash_personality(self):
        personality_engine.update_from_interaction(
            "9",
            "мне грустно",
            "sadness",
            "negative",
        )

        reply = generate_response(
            "мне очень грустно",
            "9",
            "друг",
            peer_id="9",
        )

        self.assertTrue(reply.strip())

    def test_name_is_learned_and_recalled(self):
        facts = learn_from_message("42", "меня зовут Маша")

        self.assertTrue(any(fact["category"] == "name" for fact in facts))

        reply = generate_response(
            "как меня зовут?",
            "42",
            "друг",
            peer_id="42",
        )

        self.assertIn("Маша", reply)

    def test_animal_intent_is_not_unknown(self):
        decision = reaction_engine.evaluate(
            "люблю котиков",
            user_id="3",
            peer_id="2000000001",
            is_direct_message=False,
        )

        self.assertEqual(decision.intent, "animal")

    def test_how_are_you_is_mood_not_a_bare_question(self):
        decision = reaction_engine.evaluate(
            "Как дела?",
            user_id="1",
            peer_id="1",
            is_direct_message=True,
        )

        self.assertEqual(decision.intent, "mood")

    def test_group_message_can_stay_quiet(self):
        decision = reaction_engine.evaluate(
            "сегодня просто сижу",
            user_id="3",
            peer_id="2000000001",
            is_direct_message=False,
        )

        self.assertIn(decision.intent, ("unknown", "positive_statement", "negative_statement"))
        self.assertIsInstance(decision.should_reply, bool)
        decision = reaction_engine.evaluate(
            "сегодня просто сижу",
            user_id="3",
            peer_id="2000000001",
            is_direct_message=False,
        )

        self.assertIn(decision.intent, ("unknown", "positive_statement", "negative_statement"))
        self.assertIsInstance(decision.should_reply, bool)


if __name__ == "__main__":
    unittest.main()
