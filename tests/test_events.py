import unittest
from unittest.mock import patch

from core.dialogue import generate_response
from core.events import classify_event, is_hard_swearing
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
