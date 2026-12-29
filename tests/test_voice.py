import unittest
from unittest.mock import patch

from core.voice import SPECIAL_REPLIES, VoiceEngine


class FluttershyVoiceTests(unittest.TestCase):
    def setUp(self):
        self.engine = VoiceEngine()

    def test_personal_question_gets_a_personal_fluttershy_reply(self):
        response = self.engine.enhance(
            response="Я слушаю.",
            text="А ты?",
            intent="question",
            user_id="test-user",
        )
        self.assertIn(response, SPECIAL_REPLIES["а ты"])
        self.assertTrue(any(word in response.lower() for word in ("живот", "лес", "энджел", "сад")))

    def test_personal_intro_question_is_recognized(self):
        self.assertTrue(self.engine._is_personal_question("Расскажи о себе"))
        self.assertTrue(self.engine._is_personal_question("А ты как?"))

    def test_animal_cruelty_triggers_fluttershys_firm_side(self):
        note = self.engine._contextual_character_note(
            "Кто-то издевается над собакой",
            "Это звучит очень печально.",
        )
        self.assertIn("беззащитных животных", note)

    def test_character_note_is_not_added_to_unrelated_topics(self):
        note = self.engine._contextual_character_note(
            "Я сегодня обновлял проект на Python",
            "Здорово, что получилось!",
        )
        self.assertEqual(note, "")

    def test_existing_strong_animal_response_is_not_repeated(self):
        note = self.engine._contextual_character_note(
            "Кто-то издевается над собакой",
            "Это жестоко и неправильно.",
        )
        self.assertEqual(note, "")


if __name__ == "__main__":
    unittest.main()
