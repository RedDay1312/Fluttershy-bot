
import random
import re
import time

from collections import defaultdict, deque
from dataclasses import dataclass

from config import (
    BOT_NAME,
    BOT_ALIASES,
    QUIET_HOURS,
    PERSONALITY
)

from core.intents import classify_intent
from core.nlp import analyze_sentiment
from core.events import GROUP_CHANCES, GROUP_GAP, classify_event
from core.interjections import InterjectionEngine, has_interjection_opportunity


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
        self.peer_traffic = defaultdict(lambda: deque(maxlen=80))
        self.peer_last_reply = {}
        self.peer_event_reply = {}
        self.peer_interjection_time = {}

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

        return now - last_time < 90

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
        is_direct_message=False,
        chat_history=None,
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
        traffic = self.peer_traffic[peer_id]
        traffic.append(now)
        while traffic and now - traffic[0] > 40:
            traffic.popleft()
        # Много сообщений за полминуты — она в толпе, а не в диалоге.
        crowded = len(traffic) >= 8

        # Личные сообщения обрабатываются отдельно: они всегда адресованы боту.
        # Проверяем их до общего флага addressed, иначе ветка private_message
        # недостижима, поскольку is_direct_message уже включён в addressed.
        if is_direct_message:
            self.set_cooldown(peer_id, user_id)
            return ReactionDecision(
                True,
                "private_message",
                intent,
                emotion,
                priority=1.0,
                delay=random.uniform(1.0, 2.0),
            )

        # Прямое упоминание в групповой беседе имеет высший приоритет.
        if addressed:
            self.peer_last_reply[peer_id] = now
            self.set_cooldown(peer_id, user_id)
            return ReactionDecision(
                True,
                "direct_address",
                intent,
                emotion,
                priority=1.0,
                delay=random.uniform(1.0, 2.0),
            )

        event = classify_event(text)
        event_chance = GROUP_CHANCES.get(event or "")
        if event_chance:
            quiet_gap = GROUP_GAP.get(event, 40)
            since_event = now - self.peer_event_reply.get(peer_id, 0)
            if since_event >= quiet_gap:
                room, busy = event_chance
                chance = busy if crowded else room
                if self.is_quiet_hours():
                    chance *= 0.35
                if random.random() < chance:
                    self.peer_event_reply[peer_id] = now
                    self.peer_last_reply[peer_id] = now
                    self.set_cooldown(peer_id, user_id)
                    return ReactionDecision(
                        True,
                        "sharp_event",
                        intent,
                        emotion,
                        priority=chance,
                        delay=random.uniform(1.2, 2.8),
                    )

        # Не отвечаем слишком часто одному участнику
        if self.is_on_cooldown(peer_id, user_id):
            return ReactionDecision(
                False,
                "user_cooldown",
                intent,
                emotion
            )

        # После своей реплики она молчит, пока её снова не позовут.
        since_reply = now - self.peer_last_reply.get(peer_id, 0)
        if since_reply < (50 if crowded else 25):
            return ReactionDecision(
                False,
                "peer_just_spoke",
                intent,
                emotion
            )

        # Отдельный повод для содержательного вклинивания в разговор
        # нескольких участников: поправка, полезная деталь или помощь в споре.
        # Это не общий шанс на болтовню — нужен конкретный распознанный повод.
        if (
            has_interjection_opportunity(text)
            and InterjectionEngine.is_active_discussion(chat_history, text)
        ):
            since_interjection = now - self.peer_interjection_time.get(peer_id, 0)
            if since_interjection >= 180:
                interjection_chance = 0.36 if not crowded else 0.18
                if self.is_quiet_hours():
                    interjection_chance *= 0.35

                if random.random() < interjection_chance:
                    self.peer_interjection_time[peer_id] = now
                    self.peer_last_reply[peer_id] = now
                    self.set_cooldown(peer_id, user_id)
                    return ReactionDecision(
                        True,
                        "group_interjection",
                        intent,
                        emotion,
                        priority=interjection_chance,
                        delay=random.uniform(1.8, 3.2),
                    )

        # В тихие часы вмешиваемся реже.
        # В толпе базовая вероятность маленькая: участник, а не ведущий.
        quiet_multiplier = 0.35 if self.is_quiet_hours() else 1.0
        # В обычном темпе Флаттершай заметнее участвует в разговоре,
        # но в быстром потоке сообщений всё ещё не перебивает людей.
        chance = (0.045 if crowded else 0.15) * quiet_multiplier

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
            "animal": 2.2,
            "sadness": 2.4,
            "help": 2.0,
            "question": 0.65,
            "joke": 0.65,
            "invitation": 0.9,
            "greeting": 0.55,
            "unknown": 0.7,
            "agreement": 0.55,
            "positive_statement": 0.65,
            "gaming": 0.95,
            "anime": 0.9,
            "music": 0.85,
            "creative": 0.9,
            "technology": 0.9,
            "work_study": 0.9,
            "weather": 0.8,
            "travel": 0.85,
            "internet": 0.8,
            "boredom": 1.15,
            "hypothetical": 1.0,
            "equestria": 1.1,
            "adult_topic": 1.0,
        }

        chance *= interesting_intents.get(intent, 0.55)

        # Чувствительность к чужим переживаниям
        if emotion == "negative":
            chance *= 1.35

        elif emotion == "positive":
            chance *= 0.85

        # Чужой вопрос в общей беседе почти никогда не к ней.
        if self.is_question(text):
            chance *= 0.6

        # Уверенность классификатора
        if confidence < 0.25:
            chance *= 0.8

        chance = max(0.0, min(0.16 if crowded else 0.28, chance))

        # Случайное решение
        if random.random() < chance:
            self.set_cooldown(peer_id, user_id)
            self.peer_last_reply[peer_id] = now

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
    is_direct_message=False,
    chat_history=None,
):
    return reaction_engine.evaluate(
        text=text,
        user_id=user_id,
        peer_id=peer_id,
        is_own_message=is_own_message,
        is_direct_message=is_direct_message,
        chat_history=chat_history,
    )
