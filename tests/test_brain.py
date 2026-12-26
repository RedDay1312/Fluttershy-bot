import unittest
from unittest.mock import patch

from core.dialogue import generate_response
from core.actions import ActionEngine, handle_action_command
from core.learning import learn_from_message
from core.personality import personality_engine
from core.reactions import reaction_engine
from core.voice import VoiceEngine
from core.pony_lore import PonyLoreEngine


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



    def test_voice_engine_changes_repeated_replies(self):
        voice = VoiceEngine()
        with patch("core.voice.random.random", return_value=1.0):
            first = voice.enhance(
                response="Хм, я тебя слушаю.",
                text="Расскажу тебе одну историю.",
                intent="unknown",
                user_id="voice-test",
            )
            second = voice.enhance(
                response="Хм, я тебя слушаю.",
                text="Расскажу тебе одну историю.",
                intent="unknown",
                user_id="voice-test",
            )
        self.assertNotEqual(first, second)

    def test_voice_engine_has_topic_specific_followups(self):
        voice = VoiceEngine()
        voice._topic_question = lambda _text: ("Как его зовут?",)
        with patch("core.voice.random.random", return_value=0.0):
            reply = voice.enhance(
                response="Они такие замечательные.",
                text="У меня дома живёт кот.",
                intent="animal",
                user_id="topic-test",
            )
        self.assertIn("Как его зовут?", reply)

    def test_action_commands_return_fluttershy_replies(self):
        action_engine = ActionEngine()
        hug = handle_action_command("!обнять Флаттершай", user_id="action-test")
        kiss = handle_action_command("!поцеловать флаттершай", user_id="action-test")

        self.assertIsNotNone(hug)
        self.assertIsNotNone(kiss)
        self.assertTrue(hug.strip())
        self.assertTrue(kiss.strip())

    def test_action_engine_avoids_recent_repeats(self):
        action_engine = ActionEngine()
        replies = [action_engine.respond("hug", "repeat-test") for _ in range(5)]

        self.assertEqual(len(set(replies)), 5)


    def test_action_commands_require_fluttershy_name(self):
        missing_name = handle_action_command("!чай", user_id="name-required")
        self.assertIsNotNone(missing_name)
        self.assertIn("Флаттершай", missing_name)

        help_without_name = handle_action_command("!команды", user_id="name-required")
        self.assertIsNotNone(help_without_name)
        self.assertIn("Флаттершай", help_without_name)

        self.assertTrue(handle_action_command("!чай Флаттершай", user_id="name-required"))
        self.assertIn(
            "Флаттершай",
            handle_action_command("!команды Флаттершай", user_id="name-required"),
        )

    def test_action_commands_reject_another_character_name(self):
        reply = handle_action_command("!обнять Пинки Пай", user_id="wrong-target")
        self.assertIsNotNone(reply)
        self.assertIn("Флаттершай", reply)

    def test_pony_character_question_gets_lore_response(self):
        engine = PonyLoreEngine(cooldown_seconds=0)
        reply = engine.respond(
            "Расскажи о Твайлайт Спаркл?",
            user_id="pony-question",
            force=True,
        )

        self.assertIsNotNone(reply)
        self.assertIn("Твайлайт", reply)

    def test_pony_followup_uses_recent_character_context(self):
        engine = PonyLoreEngine(cooldown_seconds=0)
        history = [
            {"role": "user", "text": "Мне нравится Пинки Пай"},
            {"role": "assistant", "text": "Пинки умеет поднимать настроение."},
        ]

        reply = engine.respond(
            "А почему она такая весёлая?",
            user_id="pony-followup",
            history=history,
            force=True,
        )

        self.assertIsNotNone(reply)
        self.assertIn("Пинки", reply)

    def test_unrelated_message_does_not_trigger_pony_lore(self):
        engine = PonyLoreEngine(cooldown_seconds=0)
        self.assertIsNone(
            engine.respond("Сегодня пил чай и смотрел фильм.", user_id="not-pony", force=True)
        )

    def test_pony_context_does_not_use_stale_character_after_topic_change(self):
        engine = PonyLoreEngine(cooldown_seconds=0)
        history = [
            {"role": "user", "text": "Мне нравится Твайлайт"},
            {"role": "assistant", "text": "Она очень любознательная."},
            {"role": "user", "text": "На улице сегодня сильный дождь."},
        ]

        self.assertIsNone(
            engine.respond(
                "А почему она такая?",
                user_id="stale-context",
                history=history,
                force=True,
            )
        )

    def test_two_pony_characters_can_be_compared(self):
        engine = PonyLoreEngine(cooldown_seconds=0)
        reply = engine.respond(
            "Сравни Твайлайт и Рэрити, как они дружат?",
            user_id="pony-compare",
            force=True,
        )

        self.assertIn("Твайлайт", reply)
        self.assertIn("Рэрити", reply)

    def test_unknown_action_is_not_consumed(self):
        self.assertIsNone(handle_action_command("!несуществующаякоманда", user_id="x"))


if __name__ == "__main__":
    unittest.main()
