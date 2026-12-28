import unittest
from unittest.mock import patch

from core.dialogue import generate_response
from core.events import classify_event, is_hard_swearing, is_insult, INSULT_LINES
from core.reactions import ReactionEngine


class EventTests(unittest.TestCase):

    def test_ordinary_words_are_not_swearing(self):
        for text in (
            "себе небо и хлеб",
            "учебник про вебинар",
            "сукно и чертеж",
            "блины с енотом",
            "ребро не болит",
        ):
            self.assertFalse(is_hard_swearing(text), text)
            self.assertNotEqual(classify_event(text), "hard_swear")

    def test_hard_swearing_is_noticed_but_not_always(self):
        engine = ReactionEngine()
        text = "да блять хватит уже"
        with patch("core.reactions.random.random", return_value=0.0):
            heard = engine.evaluate(text, user_id=1, peer_id="room-swear")
        self.assertTrue(heard.should_reply)
        self.assertEqual(heard.reason, "sharp_event")

        quiet = ReactionEngine()
        with patch("core.reactions.random.random", return_value=0.99):
            missed = quiet.evaluate(text, user_id=2, peer_id="room-swear-2")
        self.assertFalse(missed.should_reply)

    def test_hard_swearing_stays_occasional_in_a_crowd(self):
        engine = ReactionEngine()
        now = __import__("time").time()
        peer = "2000000099"
        for index in range(12):
            engine.peer_traffic[peer].append(now - index)
        text = "ну пиздец какой день"
        with patch("core.reactions.random.random", return_value=0.0):
            heard = engine.evaluate(text, user_id=3, peer_id=peer)
        self.assertTrue(heard.should_reply)
        self.assertEqual(heard.reason, "sharp_event")

        engine.peer_event_reply[peer] = 0
        with patch("core.reactions.random.random", return_value=0.35):
            missed = engine.evaluate(text, user_id=4, peer_id=peer)
        self.assertFalse(missed.should_reply)

    def test_mild_swearing_is_rarer_than_hard(self):
        text = "блин, ну сколько можно"
        engine = ReactionEngine()
        with patch("core.reactions.random.random", return_value=0.0):
            heard = engine.evaluate(text, user_id=5, peer_id="room-mild")
        self.assertTrue(heard.should_reply)

        skipped = ReactionEngine()
        with patch("core.reactions.random.random", return_value=0.5):
            missed = skipped.evaluate(text, user_id=6, peer_id="room-mild-2")
        self.assertFalse(missed.should_reply)

    def test_she_does_not_repeat_profanity(self):
        reply = generate_response(
            "да блять хватит",
            "event-reply",
            "Аня",
            peer_id="event-reply",
        ).lower()
        for stem in ("бля", "хуй", "пизд", "еба", "сука"):
            self.assertNotIn(stem, reply)
        self.assertTrue(any(piece in reply for piece in ("слов", "руг", "мат")))

    def test_shout_sneeze_and_tears_have_their_own_lines(self):
        shout = generate_response(
            "ДА ХВАТИТ УЖЕ!!!!",
            "event-shout",
            "Аня",
            peer_id="event-shout",
        ).lower()
        self.assertTrue(any(piece in shout for piece in ("громк", "тише", "крич")))

        sneeze = generate_response(
            "апчхи",
            "event-sneeze",
            "Аня",
            peer_id="event-sneeze",
        ).lower()
        self.assertIn("здоров", sneeze)

        tears = generate_response(
            "я просто плачу",
            "event-tears",
            "Аня",
            peer_id="event-tears",
        ).lower()
        self.assertTrue("плак" in tears or "рядом" in tears)

    def test_fear_illness_party_and_laugh_sometimes(self):
        fear = generate_response("мне страшно одной", "event-fear", "Аня", peer_id="event-fear").lower()
        sick = generate_response("голова болит с утра", "event-sick", "Аня", peer_id="event-sick").lower()
        party = generate_response("с днём рождения!", "event-party", "Аня", peer_id="event-party").lower()
        laugh = generate_response("ахахаха", "event-laugh", "Аня", peer_id="event-laugh").lower()

        self.assertTrue(any(piece in fear for piece in ("страш", "бо", "рядом")))
        self.assertTrue(any(piece in sick for piece in ("воды", "отдохн", "выздор", "боле")))
        self.assertTrue(any(piece in party for piece in ("поздрав", "праздн", "рада")))
        self.assertTrue(any(piece in laugh for piece in ("хи-хи", "сме", "улыб")))

        self.assertEqual(classify_event("ребро не болит"), None)
        self.assertEqual(classify_event("я не боюсь"), None)

        engine = ReactionEngine()
        with patch("core.reactions.random.random", return_value=0.99):
            missed = engine.evaluate("ахахаха", user_id=11, peer_id="room-laugh")
        self.assertFalse(missed.should_reply)

        heard = ReactionEngine()
        with patch("core.reactions.random.random", return_value=0.0):
            fear_hit = heard.evaluate("мне очень страшно", user_id=12, peer_id="room-fear")
        self.assertTrue(fear_hit.should_reply)
        self.assertEqual(fear_hit.reason, "sharp_event")

    def test_broader_insults_are_recognized_without_echoing_them(self):
        samples = (
            "ты тупица",
            "он настоящий балбес",
            "какой-то недоумок",
            "да он лох",
            "ну и позорник",
            "ссыкло",
            "ты неудачник",
            "этот человек просто гнида",
            "он ублюдок",
            "ты нубас",
        )
        for index, text in enumerate(samples):
            self.assertTrue(is_insult(text), text)
            self.assertEqual(classify_event(text), "insult", text)

        self.assertGreaterEqual(len(INSULT_LINES), 8)

    def test_negated_insults_are_not_treated_as_name_calling(self):
        for text in ("я не лох", "ты не идиот", "он не тупица"):
            self.assertFalse(is_insult(text), text)

    def test_second_burst_of_swearing_waits(self):
        engine = ReactionEngine()
        text = "да блять хватит"
        with patch("core.reactions.random.random", return_value=0.0):
            first = engine.evaluate(text, user_id=7, peer_id="room-gap")
            second = engine.evaluate(text, user_id=8, peer_id="room-gap")
        self.assertTrue(first.should_reply)
        self.assertFalse(second.should_reply)


if __name__ == "__main__":
    unittest.main()
