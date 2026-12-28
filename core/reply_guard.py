# ============================================================
# FLUTTERSHY — ФИЛЬТР ОТВЕТОВ И ПРОСТЫЕ ТОЧНЫЕ ФАКТЫ
# 1) simple_math_reply: «сколько будет 2+2» отвечаем точно, а не отговоркой.
# 2) guard_reply: последний контрольный пункт перед отправкой. Ловит
#    шаблоны-отговорки и вставки случайного слова из вопроса
#    («Про франции отвечу прямо…», «Голубое… Расскажи, что именно…»).
# ============================================================

import random
import re
from collections import deque
from fractions import Fraction

# Только явные арифметические знаки. Дефис и двоеточие не берём: это даты и время.
_MATH = re.compile(
    r"(?<![\w.:-])(\d+(?:[.,]\d+)?)\s*([+*/x×])\s*(\d+(?:[.,]\d+)?)(?![\w.:-])",
    re.IGNORECASE,
)
_MATH_ASK = re.compile(r"сколько\s+(будет|получится|равно|составит)|посчита|чему\s+равно|=\s*\?")

_BAD = re.compile(
    r"отвечу прямо|не стану отделываться|что именно ты хочешь о этом узнать"
    r"|держу в голове|нет готового ответа|понимаешь\.{3}|если вопрос про"
    r"|«\s*(такое|этом|это|этого|этим|этой|том|такой|этих)\s*»"
    r"|\b(про|насчёт|насчет)\s+(такое|этом|этих|этого|этим)\b"
    r"|голубое\.{3}|не буду выдумывать|я обычно тихо сижу"
    r"|непросто с «|тебе непросто с «",
    re.IGNORECASE,
)

_SAFE = [
    "Хм, я, честно говоря, не уверена. Может, подскажешь чуть подробнее?",
    "Ой, про это я, кажется, не знаю. Но мне интересно, что ты об этом думаешь.",
    "Я не хочу говорить наугад. Если расскажешь подробнее, попробую помочь.",
    "Тут я могу ошибиться, поэтому не буду гадать. Расскажешь, что ты уже знаешь?",
    "Про это мне нужно подумать. А что для тебя здесь самое важное?",
    "Не могу сказать точно. Но если объяснишь, с чем это связано, будем разбираться вместе.",
    "Хм, это не моя сильная сторона. Что ты сам об этом думаешь?",
    "Я бы хотела помочь, но пока не знаю ответа. Что тебе самому кажется?",
]

# Память на последние фразы: не выдаём одну и ту же отговорку подряд.
_recent_safe = deque(maxlen=5)


def _to_number(raw: str) -> Fraction:
    return Fraction(raw.replace(",", "."))


def simple_math_reply(text: str) -> str | None:
    """Точный ответ на простой пример: «сколько будет 2+2?»."""

    low = (text or "").lower()
    match = _MATH.search(low)
    if not match:
        return None

    a, op, b = match.groups()
    try:
        x, y = _to_number(a), _to_number(b)
    except (ValueError, ZeroDivisionError):
        return None

    if op == "+":
        result = x + y
    elif op == "-":
        result = x - y
    elif op in ("*", "x", "×"):
        result = x * y
    else:  # деление
        if y == 0:
            return "На ноль делить нельзя, это я точно знаю. Проверь, пожалуйста, пример."
        result = x / y

    if result.denominator == 1:
        shown = str(result.numerator)
        try:
            from num2words import num2words
            if abs(result.numerator) < 1000:
                shown = num2words(result.numerator, lang="ru")
        except ImportError:
            pass
    else:
        shown = f"{float(result):.4g}".replace(".", ",")

    # Отвечаем только на явный вопрос про сумму или на пример со знаком «=».
    # Одного «?» мало: «версия 3-2?» не должна давать «Будет один».
    if not _MATH_ASK.search(low) and "=" not in low:
        return None

    return random.choice([
        f"Будет {shown}.",
        f"Ой, это же просто! Получится {shown}.",
    ])


def guard_reply(reply: str, intent: str = "unknown") -> str:
    """Заменяет отговорки и нелепые подстановки на нейтральную реплику."""

    if not reply:
        return reply

    if _BAD.search(reply):
        choices = [line for line in _SAFE if line not in _recent_safe] or _SAFE
        line = random.choice(choices)
        _recent_safe.append(line)
        return line

    return reply
