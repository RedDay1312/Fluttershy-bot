"""Короткие дословные цитаты Флаттершай с привязкой к эпизодам.

Формулировки взяты из русскоязычных фанатских подборок/расшифровок.
Русский текст может отличаться от конкретного телевизионного дубляжа.
Никаких внешних API и нейросетей.
"""

import random
import re
from collections import defaultdict, deque


EPISODE_QUOTES = (
    {
        "id": "hurricane_small_contribution",
        "episode": "Ураган Флаттершай (Hurricane Fluttershy)",
        "quote": "Порой мне кажется, что я могу сделать так мало...",
        "keywords": (
            "бесполез", "ничего не значу", "ничего не изменить",
            "маленький вклад", "слишком мало", "не могу помочь",
            "от меня ничего не зависит", "я ничего не могу",
        ),
        "source": "https://ru.wikiquote.org/wiki/Дружба_—_это_чудо",
    },
    {
        "id": "stare_master_responsibility",
        "episode": "Мастер взгляда (Stare Master)",
        "quote": "Я решила, что могу быть настолько же хорошей с детьми, как и с животными. Ох, я была не права.",
        "keywords": (
            "присматривать за детьми", "нянч", "дети", "ребен",
            "слишком много на себя", "не справляюсь с детьми",
            "забота о детях", "присмотр за малыш",
        ),
        "source": "https://ru.wikifur.com/wiki/Уроки_дружбы_в_первом_сезоне_MLP:FiM",
    },
    {
        "id": "lesson_zero_take_feelings_seriously",
        "episode": "Нулевой урок (Lesson Zero)",
        "quote": "Что к переживаниям друга надо относиться серьёзно.",
        "keywords": (
            "не воспринимают всерьез", "не воспринимают серьёзно",
            "переживания всерьез",
            "игнорируют мои чувства", "не относятся серьезно",
            "не относятся серьёзно", "думают что я преувелич",
            "не верят что мне плохо", "переживания друга",
        ),
        "source": "https://ru.wikifur.com/wiki/Уроки_дружбы_во_втором_сезоне_MLP:FiM",
    },
    {
        "id": "lesson_zero_support_twilight",
        "episode": "Нулевой урок (Lesson Zero)",
        "quote": "Не забирайте Твайлайт, только потому что мы были бесчувственными и не смогли ей помочь.",
        "keywords": (
            "не бросайте друга", "друга оставили одного",
            "не поддержали друга", "мы не помогли другу",
            "другу нужна поддержка", "друзья не помогли",
        ),
        "source": "https://ru.wikifur.com/wiki/Уроки_дружбы_во_втором_сезоне_MLP:FiM",
    },
)


QUOTE_REQUEST_MARKERS = (
    "скажи цитату", "вспомни цитату", "цитату из серии",
    "любимую цитату", "фирменную цитату", "цитаты флаттершай",
)


class EpisodeQuoteEngine:
    """Редко вставляет подходящую короткую цитату из конкретной серии."""

    COOLDOWN_TURNS = 6

    def __init__(self):
        self._turns = defaultdict(int)
        self._last_quote_turn = defaultdict(lambda: -100)
        self._recent = defaultdict(lambda: deque(maxlen=8))

    @staticmethod
    def _normalize(text):
        value = (text or "").casefold().replace("ё", "е")
        return re.sub(r"[^a-zа-я0-9 ]+", " ", value).strip()

    def _matching_quotes(self, normalized):
        return [
            item for item in EPISODE_QUOTES
            if any(keyword in normalized for keyword in item["keywords"])
        ]

    def _pick(self, user_id, options):
        key = str(user_id)
        recent = self._recent[key]
        fresh = [item for item in options if item["id"] not in recent]
        item = random.choice(fresh or list(options))
        recent.append(item["id"])
        self._last_quote_turn[key] = self._turns[key]
        return item

    def apply(self, response, text, user_id, force=False):
        if not response:
            return response

        key = str(user_id)
        self._turns[key] += 1
        normalized = self._normalize(text)

        requested = force or any(
            marker in normalized for marker in QUOTE_REQUEST_MARKERS
        )

        matches = self._matching_quotes(normalized)
        if requested:
            options = matches or list(EPISODE_QUOTES)
        else:
            if not matches:
                return response

            if self._turns[key] - self._last_quote_turn[key] < self.COOLDOWN_TURNS:
                return response

            # Не превращаем каждое тематическое совпадение в цитату.
            if random.random() >= 0.24:
                return response

            options = matches

        item = self._pick(key, options)
        quote_line = f"«{item['quote']}» — «{item['episode']}»"
        return f"{str(response).rstrip()} {quote_line}".strip()

    def reset(self):
        self._turns.clear()
        self._last_quote_turn.clear()
        self._recent.clear()


episode_quote_engine = EpisodeQuoteEngine()
