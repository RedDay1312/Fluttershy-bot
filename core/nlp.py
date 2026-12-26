# =====================================================
# FLUTTERSHY AI — NATURAL LANGUAGE PROCESSING
# =====================================================

import re

from functools import lru_cache
from difflib import SequenceMatcher

try:
    from config import USE_MORPHOLOGY
except ImportError:
    USE_MORPHOLOGY = True

# Ленивая инициализация: MorphAnalyzer тяжёлый и блокировал импорт.
_morph = None


def _get_morph():
    global _morph

    if _morph is None:
        import pymorphy3

        _morph = pymorphy3.MorphAnalyzer()

    return _morph


# =====================================================
# ОЧИСТКА ТЕКСТА
# =====================================================

def clean_text(text: str) -> str:
    """
    Удаляет лишние символы и нормализует пробелы.
    """

    if not text:
        return ""

    text = text.lower().strip()

    text = re.sub(r"https?://\S+", " URL ", text)
    text = re.sub(r"@\w+", " USER ", text)
    text = re.sub(r"\s+", " ", text)

    return text


# =====================================================
# РАЗБИЕНИЕ НА СЛОВА
# =====================================================

def tokenize(text: str) -> list[str]:
    """
    Разбивает текст на слова.
    Сохраняет русские и английские буквы.
    """

    text = clean_text(text)

    return re.findall(
        r"[а-яёa-z0-9]+",
        text,
        flags=re.IGNORECASE,
    )


# =====================================================
# ЛЕММАТИЗАЦИЯ
# =====================================================

@lru_cache(maxsize=20000)
def get_lemma(word: str) -> str:
    """
    Приводит слово к начальной форме.
    """

    word = word.lower()

    if not USE_MORPHOLOGY:
        return word

    try:
        parsed = _get_morph().parse(word)[0]
        return parsed.normal_form

    except Exception:
        return word


def lemmatize(text: str) -> list[str]:
    """
    Преобразует все слова предложения
    в начальные формы.
    """

    words = tokenize(text)

    return [
        get_lemma(word)
        for word in words
    ]


# =====================================================
# ЧАСТИ РЕЧИ
# =====================================================

def get_part_of_speech(word: str) -> str:
    """
    Определяет часть речи.
    """

    if not USE_MORPHOLOGY:
        return "UNKNOWN"

    try:
        parsed = _get_morph().parse(word)[0]
        return parsed.tag.POS or "UNKNOWN"

    except Exception:
        return "UNKNOWN"


def analyze_words(text: str) -> list[dict]:
    """
    Возвращает подробный анализ каждого слова.
    """

    result = []

    if not USE_MORPHOLOGY:
        for word in tokenize(text):
            result.append({
                "word": word,
                "lemma": word,
                "pos": "UNKNOWN",
                "score": 1.0,
            })
        return result

    morph = _get_morph()

    for word in tokenize(text):
        parsed = morph.parse(word)[0]

        result.append({
            "word": word,
            "lemma": parsed.normal_form,
            "pos": parsed.tag.POS or "UNKNOWN",
            "score": parsed.score,
        })

    return result


# =====================================================
# ПОИСК КЛЮЧЕВЫХ СЛОВ
# =====================================================

def extract_keywords(text: str) -> list[str]:
    """
    Извлекает существительные, прилагательные
    и значимые глаголы.
    """

    keywords = []

    for item in analyze_words(text):
        if item["pos"] in ("NOUN", "ADJF", "VERB", "INFN"):
            keywords.append(item["lemma"])

    return keywords


# =====================================================
# СРАВНЕНИЕ СЛОВ
# =====================================================

def similarity(a: str, b: str) -> float:
    """
    Возвращает сходство двух строк от 0 до 1.
    """

    return SequenceMatcher(
        None,
        a.lower(),
        b.lower(),
    ).ratio()


def find_similar_word(
    word: str,
    vocabulary: list[str],
    threshold: float = 0.84,
) -> str | None:
    """
    Ищет наиболее похожее слово в словаре.
    """

    best_word = None
    best_score = 0.0

    for candidate in vocabulary:
        score = similarity(word, candidate)

        if score > best_score:
            best_score = score
            best_word = candidate

    if best_score >= threshold:
        return best_word

    return None


# =====================================================
# ПОИСК ФРАЗ
# =====================================================

def contains_phrase(text: str, phrase: str) -> bool:
    """
    Проверяет наличие фразы с учётом
    начальных форм слов.
    """

    text_words = lemmatize(text)
    phrase_words = lemmatize(phrase)

    if not phrase_words:
        return False

    for i in range(len(text_words) - len(phrase_words) + 1):
        fragment = text_words[
            i:i + len(phrase_words)
        ]

        if fragment == phrase_words:
            return True

    return False


# =====================================================
# ОПРЕДЕЛЕНИЕ ТОНАЛЬНОСТИ
# =====================================================

POSITIVE_WORDS = {
    "хороший",
    "прекрасный",
    "милый",
    "добрый",
    "радостный",
    "счастливый",
    "весёлый",
    "любить",
    "обожать",
    "спасибо",
    "красивый",
    "замечательный",
}

NEGATIVE_WORDS = {
    "плохой",
    "ужасный",
    "грустный",
    "печальный",
    "злой",
    "ненавидеть",
    "страшный",
    "отвратительный",
    "одинокий",
    "устать",
    "обидеть",
    "раздражать",
}


def analyze_sentiment(text: str) -> dict:
    """
    Простейшая оценка эмоциональной окраски.
    """

    words = set(lemmatize(text))

    positive = len(words & POSITIVE_WORDS)
    negative = len(words & NEGATIVE_WORDS)

    score = positive - negative

    if score > 0:
        emotion = "positive"

    elif score < 0:
        emotion = "negative"

    else:
        emotion = "neutral"

    return {
        "score": score,
        "emotion": emotion,
        "positive_words": positive,
        "negative_words": negative,
    }


# =====================================================
# ПОЛНЫЙ АНАЛИЗ СООБЩЕНИЯ
# =====================================================

def analyze_text(text: str) -> dict:
    """
    Единая точка входа для NLP-движка.
    """

    return {
        "original": text,
        "cleaned": clean_text(text),
        "tokens": tokenize(text),
        "lemmas": lemmatize(text),
        "keywords": extract_keywords(text),
        "sentiment": analyze_sentiment(text),
        "words_analysis": analyze_words(text),
    }
