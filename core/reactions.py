
import random
import re
import time

from dataclasses import dataclass

from config import (
    BOT_NAME,
    BOT_ALIASES,
    PASSIVE_REPLY_CHANCE,
    QUIET_HOURS,
    PERSONALITY
)

from core.intents import classify_intent
from core.nlp import analyze_sentiment


@dataclass
class ReactionDecision:
    should_reply: bool
    reason: str
    intent: str = "unknown"
    emotion: str = "neutral"
    priority: float = 0.0
    delay: float = 0.0


class ReactionEngine:
    """
    Определяет, когда Флаттершай должна реагировать
    на сообщения других участников.

    Не отправляет сообщения самостоятельно.
    Не использует таймеры для начала разговоров.
    """

    def __init__(self):
        self.aliases = [
            BOT_NAME.lower(),
            *[alias.lower() for alias in BOT_ALIASES]
        ]

        self.last_reactions = {}
        self.user_cooldowns = {}

        self.last_message_time = 0
        self.message_count = 0

        self.personality = PERSONALITY

    # ==========================================
    # ПОДГОТОВКА ТЕКСТА
    # ==========================================

    @staticmethod
    def normalize(text):
        text = str(text or "").lower()
        text = text.replace("ё", "е")
        text = re.sub(r"\s+", " ", text)
        return text.strip()

    # ==========================================
    # ПРОВЕРКА ОБРАЩЕНИЯ
    # ==========================================

    def is_addressed(self, text):
        normalized = self.normalize(text)

        for alias in self.aliases:
            if not alias:
                continue

            pattern = (
                r"(?<!\w)"
                + re.escape(alias)
                + r"(?!\w)"
            )

            if re.search(pattern, normalized):
                return True

        return False

    # ==========================================
    # ПРОВЕРКА ВОПРОСА
    # ==========================================

    @staticmethod
    def is_question(text):
        text = text.strip()

        if "?" in text:
            return True

        question_words = (
            "кто",
            "что",
            "где",
            "когда",
            "почему",
            "зачем",
            "как",
            "какой",
            "какая",
            "какие",
            "сколько",
            "чей",
            "чья",
            "чье"
        )

        first_word = text.lower().split(" ")[0] if text else ""

        return first_word in question_words

    # ==========================================
    # ОПРЕДЕЛЕНИЕ НАМЕРЕНИЯ
    # ==========================================

    def detect_intent(self, text):
        try:
            result = classify_intent(text)

            intent = getattr(result, "name", None)

            if intent is None:
                intent = getattr(result, "intent", "unknown")

            if hasattr(intent, "value"):
                intent = intent.value

            if not isinstance(intent, str):
                intent = str(intent)

            confidence = getattr(result, "confidence", 0.0)

            try:
                confidence = float(confidence)
            except (TypeError, ValueError):
                confidence = 0.0

            return intent.lower(), confidence

        except Exception as error:
            print(f"[REACTIONS] Ошибка определения намерения: {error}")
            return "unknown", 0.0

    # ==========================================
    # ОПРЕДЕЛЕНИЕ ЭМОЦИЙ
    # ==========================================

    def detect_emotion(self, text):
        try:
            result = analyze_sentiment(text)

            if isinstance(result, dict):
                emotion = (
                    result.get("label")
                    or result.get("sentiment")
                    or result.get("emotion")
                    or "neutral"
                )

            elif isinstance(result, str):
                emotion = result

            else:
                emotion = getattr(
                    result,
                    "label",
                    "neutral"
                )

            emotion = str(emotion).lower()

            if emotion in ("positive", "pos", "позитивная"):
                return "positive"

            if emotion in ("negative", "neg", "негативная"):
                return "negative"

            return "neutral"

        except Exception as error:
            print(f"[REACTIONS] Ошибка анализа эмоций: {error}")
            return "neutral"

    # ==========================================
    # ТИХИЕ ЧАСЫ
    # ==========================================

    @staticmethod
    def is_quiet_hours():
        try:
            start, end = QUIET_HOURS
            current_hour = time.localtime().tm_hour

            if start < end:
                return start <= current_hour < end

            return current_hour >= start or current_hour < end

        except Exception:
            return False

    # ==========================================
    # ЗАЩИТА ОТ ПОВТОРНЫХ ОТВЕТОВ
    # ==========================================

    def is_on_cooldown(self, peer_id, user_id):
        key = (peer_id, user_id)
        now = time.time()

        last_time = self.user_cooldowns.get(key, 0)

        return now - last_time < 3

    def set_cooldown(self, peer_id, user_id):
        self.user_cooldowns[(peer_id, user_id)] = time.time()

    # ==========================================
    # АНАЛИЗ СООБЩЕНИЯ
    # ==========================================

    def evaluate(
        self,
        text,
        user_id,
        peer_id,
        is_own_message=False,
        is_direct_message=False
    ):
        """
        Принимает новое сообщение и решает,
        нужно ли Флаттершай на него отвечать.

        is_own_message:
            Сообщение отправлено самим ботом.

        is_direct_message:
            Личное сообщение боту или прямое обращение.
        """

        text = str(text or "").strip()

        if not text:
            return ReactionDecision(
                False,
                "empty_message"
            )

        if is_own_message:
            return ReactionDecision(
                False,
                "own_message"
            )

        if len(text) > 10000:
            return ReactionDecision(
                False,
                "message_too_long"
            )

        normalized = self.normalize(text)

        # Определяем, обращаются ли к Флаттершай
        addressed = (
            self.is_addressed(normalized)
            or is_direct_message
        )

        # Определяем намерение и эмоцию
        intent, confidence = self.detect_intent(text)
        emotion = self.detect_emotion(text)

        now = time.time()

        self.last_message_time = now
        self.message_count += 1

        # Прямое обращение имеет высший приоритет
        if addressed:
            self.set_cooldown(peer_id, user_id)

            return ReactionDecision(
                True,
                "direct_address",
                intent,
                emotion,
                priority=1.0,
                delay=random.uniform(1.0, 2.0)
            )

        # Личные сообщения обрабатываются отдельно
        if is_direct_message:
            self.set_cooldown(peer_id, user_id)

            return ReactionDecision(
                True,
                "private_message",
                intent,
                emotion,
                priority=1.0,
                delay=random.uniform(1.0, 2.0)
            )

        # Не отвечаем слишком часто одному участнику
        if self.is_on_cooldown(peer_id, user_id):
            return ReactionDecision(
                False,
                "user_cooldown",
                intent,
                emotion
            )

        # В тихие часы вмешиваемся реже
        quiet_multiplier = 0.35 if self.is_quiet_hours() else 1.0

        # Базовая вероятность
        chance = PASSIVE_REPLY_CHANCE * quiet_multiplier

        # Характер влияет на желание общаться
        sociability = self.personality.get(
            "sociability",
            0.75
        )

        shyness = self.personality.get(
            "shyness",
            0.75
        )

        chance *= 0.75 + sociability * 0.5
        chance *= 1.1 - shyness * 0.35

        # Интересные для Флаттершай темы
        interesting_intents = {
            "animal": 2.0,
            "sadness": 1.8,
            "help": 1.5,
            "question": 1.15,
            "joke": 1.1,
            "invitation": 1.2
        }

        chance *= interesting_intents.get(intent, 1.0)

        # Чувствительность к чужим переживаниям
        if emotion == "negative":
            chance *= 1.25

        elif emotion == "positive":
            chance *= 1.05

        # Если сообщение является вопросом,
        # шанс вмешательства немного повышается
        if self.is_question(text):
            chance *= 1.15

        # Уверенность классификатора
        if confidence < 0.25:
            chance *= 0.8

        chance = max(0.0, min(0.85, chance))

        # Случайное решение
        if random.random() < chance:
            self.set_cooldown(peer_id, user_id)

            return ReactionDecision(
                True,
                "interesting_message",
                intent,
                emotion,
                priority=chance,
                delay=random.uniform(1.5, 3.5)
            )

        return ReactionDecision(
            False,
            "no_reason_to_intervene",
            intent,
            emotion,
            priority=chance
        )

    # ==========================================
    # СТАТИСТИКА
    # ==========================================

    def get_statistics(self):
        return {
            "messages_seen": self.message_count,
            "active_cooldowns": len(self.user_cooldowns),
            "last_message_time": self.last_message_time
        }


# ==========================================
# ГЛОБАЛЬНЫЙ ЭКЗЕМПЛЯР
# ==========================================

reaction_engine = ReactionEngine()


def evaluate_message(
    text,
    user_id,
    peer_id,
    is_own_message=False,
    is_direct_message=False
):
    return reaction_engine.evaluate(
        text=text,
        user_id=user_id,
        peer_id=peer_id,
        is_own_message=is_own_message,
        is_direct_message=is_direct_message
    )
