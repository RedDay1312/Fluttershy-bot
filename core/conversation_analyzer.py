# -*- coding: utf-8 -*-
"""Детерминированный анализ контекста диалога без внешних API и нейросетей."""

import re
from collections import Counter


TOPIC_KEYWORDS = {
    "животные": {"животное", "животные", "питомец", "кот", "кошка", "собака", "пес", "щенок", "котенок", "кролик", "попугай", "лошадь", "зверек"},
    "игры": {"игра", "игры", "играть", "играю", "играл", "играла", "гейм", "геймплей", "прохождение", "сюжет", "персонаж", "террария", "майнкрафт", "скайрим"},
    "разработка": {"код", "кодить", "программирование", "программист", "скрипт", "unity", "юнити", "python", "питон", "ошибка", "баг", "бот", "разработка", "проект"},
    "творчество": {"рисую", "рисовать", "рисунок", "арт", "дизайн", "анимация", "монтаж", "видео", "эдит", "обложка"},
    "музыка": {"музыка", "песня", "песню", "трек", "фонк", "мелодия", "альбом", "исполнитель", "слушаю"},
    "учеба и работа": {"работа", "работаю", "учеба", "учусь", "школа", "универ", "экзамен", "задание", "коллега"},
    "самочувствие": {"устал", "устала", "усталость", "грустно", "плохо", "тревожно", "страшно", "одиноко", "рад", "рада", "счастлив"},
    "еда": {"еда", "есть", "ем", "поел", "поела", "готовить", "готовлю", "плов", "пицца", "чай", "кофе"},
}

YES = {"да", "ага", "угу", "конечно", "точно", "верно", "ладно", "хорошо", "ок", "окей", "давай"}
NO = {"нет", "неа", "не", "нельзя", "не хочу", "не надо"}
FOLLOWUP_MARKERS = (
    "а ты", "а у тебя", "а сам", "а сама", "почему", "зачем",
    "как именно", "что имеешь в виду", "что ты имеешь в виду",
    "расскажи подробнее", "и что дальше", "а потом", "и как",
)


def normalize(text):
    text = (text or "").lower().replace("ё", "е")
    return re.sub(r"[^a-zа-я0-9 ]+", " ", text).strip()


def words(text):
    return {word for word in normalize(text).split() if len(word) > 2}


def detect_topic(text):
    tokens = words(text)
    if not tokens:
        return None
    scores = {
        topic: len(tokens & keywords)
        for topic, keywords in TOPIC_KEYWORDS.items()
    }
    topic, score = max(scores.items(), key=lambda item: item[1])
    return topic if score else None


def last_message(history, role=None):
    for item in reversed(history or []):
        if role is None or item.get("role") == role:
            return item
    return None


def analyze_context(text, history):
    """Возвращает только факты, вычисленные из локальной истории."""
    normalized = normalize(text)
    tokens = words(text)
    previous_assistant = last_message(history, "assistant")
    previous_user = None

    for item in reversed(history or []):
        if item.get("role") == "user" and normalize(item.get("text", "")) != normalized:
            previous_user = item
            break

    recent_topics = []
    for item in reversed((history or [])[-8:]):
        if item.get("role") == "user":
            topic = detect_topic(item.get("text", ""))
            if topic and topic not in recent_topics:
                recent_topics.append(topic)

    topic = detect_topic(text)
    if not topic and any(marker in normalized for marker in FOLLOWUP_MARKERS):
        topic = recent_topics[0] if recent_topics else None

    return {
        "previous_assistant": previous_assistant,
        "previous_user": previous_user,
        "topic": topic,
        "recent_topics": recent_topics,
        "is_short": len(tokens) <= 5,
        "is_yes": normalized in YES,
        "is_no": normalized in NO,
        "is_followup": any(marker in normalized for marker in FOLLOWUP_MARKERS),
    }


def contextual_reply(text, history, username="", emotion="neutral"):
    """Точечные ответы на реплики, смысл которых зависит от предыдущего хода."""
    ctx = analyze_context(text, history)
    normalized = normalize(text)
    previous = ctx["previous_assistant"]
    previous_text = normalize(previous.get("text", "")) if previous else ""
    previous_raw = str(previous.get("text", "")).strip() if previous else ""

    if normalized in {"а ты", "а ты?", "а у тебя", "а у тебя?", "а сам", "а сама"}:
        return "Мне нравится спокойная обстановка, прогулки на природе и, конечно, заботиться о животных. А ещё я люблю, когда мои друзья чувствуют себя лучше."

    if any(phrase in normalized for phrase in ("что имеешь в виду", "что ты имеешь в виду", "не понял", "не поняла", "поясни")):
        if previous and previous.get("text"):
            return "Ой, прости, я, кажется, не очень понятно выразилась. Я хотела сказать, что мы можем спокойно разобраться в этом вместе. Какую часть мне объяснить?"
        return "Я попробую объяснить иначе. Скажи, какая именно часть показалась непонятной?"

    if normalized in {"почему", "зачем", "с чего", "с чего ты взяла", "с чего ты взял"}:
        if previous and previous.get("text"):
            return "Хм... Я так подумала из-за того, что ты написал чуть раньше. Но могу ошибаться — расскажешь, как ты сам это видишь?"
        return "Хороший вопрос... Можешь уточнить, о чём именно ты спрашиваешь?"

    if ctx["is_short"] and (ctx["is_yes"] or ctx["is_no"]) and previous_raw.endswith(("?", "？")):
        if ctx["is_no"]:
            return "Хорошо, я не буду настаивать. Спасибо, что ответил."
        return "Хорошо, тогда я тебя поняла. ♡"

    if normalized in {"и что дальше", "а потом", "расскажи подробнее"}:
        if ctx["topic"]:
            return "Я слушаю! Расскажи, что произошло дальше с " + ctx["topic"] + ". Мне правда интересно."
        return "Я вся внимание. Расскажи немного подробнее — не торопись."

    if ctx["is_short"] and ctx["topic"] and ctx["is_followup"]:
        return "Ты продолжаешь про " + ctx["topic"] + ", да? Я слушаю, рассказывай."

    if normalized in {"спасибо", "спс", "благодарю"} and previous and previous.get("role") == "assistant":
        return "Ой, пожалуйста! Мне приятно, если я смогла хоть немного помочь."

    return None
