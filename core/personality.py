
import json
import random
import time
import threading

from config import PERSONALITY
from core.memory import memory


class RelationshipState:
    """Отношение Флаттершай к конкретному пользователю."""

    def __init__(self):
        self.trust = 0.0
        self.affection = 0.0
        self.comfort = 0.0
        self.fear = 0.0
        self.annoyance = 0.0
        self.interactions = 0
        self.last_interaction = time.time()

    def to_dict(self):
        return {
            "trust": self.trust,
            "affection": self.affection,
            "comfort": self.comfort,
            "fear": self.fear,
            "annoyance": self.annoyance,
            "interactions": self.interactions,
            "last_interaction": self.last_interaction
        }

    @classmethod
    def from_dict(cls, data):
        state = cls()

        for key in (
            "trust",
            "affection",
            "comfort",
            "fear",
            "annoyance",
            "interactions",
            "last_interaction"
        ):
            if key in data:
                setattr(state, key, data[key])

        return state


class PersonalityEngine:
    """
    Модель личности Флаттершай.

    Глобальное настроение относится к персонажу целиком.
    Отношения хранятся отдельно для каждого пользователя.
    """

    RELATIONSHIP_KEY = "fluttershy_relationship"

    def __init__(self):
        self.lock = threading.RLock()

        self.base = {
            "shyness": PERSONALITY.get("shyness", 0.75),
            "kindness": PERSONALITY.get("kindness", 0.95),
            "confidence": PERSONALITY.get("confidence", 0.35),
            "curiosity": PERSONALITY.get("curiosity", 0.80),
            "sociability": PERSONALITY.get("sociability", 0.75),
            "sensitivity": PERSONALITY.get("sensitivity", 0.90),
            "playfulness": PERSONALITY.get("playfulness", 0.45)
        }

        self.mood = {
            "happiness": 0.55,
            "calmness": 0.75,
            "anxiety": 0.20,
            "energy": 0.75,
            "loneliness": 0.15,
            "confidence": self.base["confidence"]
        }

        self.relationships = {}

        self.last_update = time.time()
        self.last_global_interaction = time.time()

    # ==========================================
    # ВСПОМОГАТЕЛЬНЫЕ МЕТОДЫ
    # ==========================================

    @staticmethod
    def clamp(value, minimum=0.0, maximum=1.0):
        return max(minimum, min(maximum, float(value)))

    def change(self, target, key, amount):
        if isinstance(target, dict):
            if key not in target:
                return

            target[key] = self.clamp(target[key] + amount)
            return

        if not hasattr(target, key):
            return

        setattr(
            target,
            key,
            self.clamp(getattr(target, key) + amount)
        )

    def get_relationship_object(self, user_id):
        user_id = str(user_id)

        if user_id not in self.relationships:
            self.relationships[user_id] = self.load_relationship(user_id)

        return self.relationships[user_id]

    # ==========================================
    # СОХРАНЕНИЕ ОТНОШЕНИЙ
    # ==========================================

    def load_relationship(self, user_id):
        try:
            raw = memory.get_preference(
                user_id,
                self.RELATIONSHIP_KEY
            )

            if not raw:
                return RelationshipState()

            if isinstance(raw, str):
                data = json.loads(raw)
            else:
                data = raw

            if isinstance(data, dict):
                return RelationshipState.from_dict(data)

        except (ValueError, TypeError, json.JSONDecodeError):
            pass
        except Exception as error:
            print(f"[PERSONALITY] Ошибка загрузки отношений: {error}")

        return RelationshipState()

    def save_relationship(self, user_id):
        try:
            state = self.get_relationship_object(user_id)

            memory.set_preference(
                user_id,
                self.RELATIONSHIP_KEY,
                json.dumps(state.to_dict(), ensure_ascii=False)
            )

        except Exception as error:
            print(f"[PERSONALITY] Ошибка сохранения отношений: {error}")

    # ==========================================
    # ОБНОВЛЕНИЕ ЭМОЦИЙ
    # ==========================================

    def update_mood(self, emotion=None, intent=None):
        """
        Изменяет общее настроение персонажа.
        emotion — результат анализа тональности.
        intent — название распознанного намерения.
        """

        with self.lock:
            if emotion in ("positive", "pos"):
                self.change(self.mood, "happiness", 0.035)
                self.change(self.mood, "anxiety", -0.025)
                self.change(self.mood, "calmness", 0.015)

            elif emotion in ("negative", "neg"):
                self.change(self.mood, "happiness", -0.025)
                self.change(self.mood, "anxiety", 0.035)
                self.change(self.mood, "calmness", -0.015)

            if intent == "compliment":
                self.change(self.mood, "happiness", 0.06)
                self.change(self.mood, "confidence", 0.025)
                self.change(self.mood, "anxiety", -0.035)

            elif intent == "thanks":
                self.change(self.mood, "happiness", 0.025)

            elif intent == "anger":
                self.change(self.mood, "anxiety", 0.045)
                self.change(self.mood, "calmness", -0.04)

            elif intent == "sadness":
                self.change(self.mood, "happiness", -0.015)
                self.change(self.mood, "anxiety", 0.02)

            elif intent == "joke":
                self.change(self.mood, "happiness", 0.025)

            self.last_global_interaction = time.time()

    # ==========================================
    # ОТНОШЕНИЕ К ПОЛЬЗОВАТЕЛЮ
    # ==========================================

    def update_relationship(self, user_id, intent=None, emotion=None):
        with self.lock:
            relation = self.get_relationship_object(user_id)

            relation.interactions += 1
            relation.last_interaction = time.time()

            # Постепенное привыкание
            self.change(relation, "comfort", 0.006)
            self.change(relation, "trust", 0.003)

            if intent == "greeting":
                self.change(relation, "affection", 0.008)
                self.change(relation, "comfort", 0.012)

            elif intent == "compliment":
                self.change(relation, "affection", 0.025)
                self.change(relation, "trust", 0.015)
                self.change(relation, "fear", -0.025)

            elif intent == "thanks":
                self.change(relation, "affection", 0.012)
                self.change(relation, "trust", 0.01)

            elif intent == "apology":
                self.change(relation, "trust", 0.012)
                self.change(relation, "annoyance", -0.04)

            elif intent == "sadness":
                self.change(relation, "affection", 0.012)

            elif intent == "anger":
                self.change(relation, "comfort", -0.025)
                self.change(relation, "fear", 0.035)
                self.change(relation, "annoyance", 0.025)

            elif intent == "joke":
                self.change(relation, "comfort", 0.008)

            elif intent == "farewell":
                self.change(relation, "affection", 0.005)

            if emotion in ("positive", "pos"):
                self.change(relation, "trust", 0.006)
                self.change(relation, "affection", 0.004)

            elif emotion in ("negative", "neg"):
                self.change(relation, "comfort", -0.004)

            # Раздражение постепенно проходит
            self.change(relation, "annoyance", -0.003)

            self.save_relationship(user_id)

    # ==========================================
    # ОБЩЕЕ ОБНОВЛЕНИЕ
    # ==========================================

    def update_from_interaction(
        self,
        user_id,
        text="",
        intent=None,
        emotion=None
    ):
        self.update_mood(emotion, intent)
        self.update_relationship(user_id, intent, emotion)

        with self.lock:
            self.change(self.mood, "energy", -0.002)
            self.change(self.mood, "loneliness", -0.008)

    # ==========================================
    # ЕСТЕСТВЕННОЕ ИЗМЕНЕНИЕ СОСТОЯНИЯ
    # ==========================================

    def decay(self):
        """
        Постепенно возвращает эмоции к базовому состоянию.
        Вызывается периодически, а не при каждом сообщении.
        """

        with self.lock:
            now = time.time()
            elapsed = max(0, now - self.last_update)

            # Не более одного часа за одно обновление
            elapsed = min(elapsed, 3600)
            factor = elapsed / 3600

            def approach(value, target, speed):
                return value + (target - value) * min(1.0, speed * factor)

            self.mood["happiness"] = approach(
                self.mood["happiness"], 0.55, 0.12
            )

            self.mood["calmness"] = approach(
                self.mood["calmness"], 0.75, 0.10
            )

            self.mood["anxiety"] = approach(
                self.mood["anxiety"], 0.20, 0.16
            )

            self.mood["energy"] = approach(
                self.mood["energy"], 0.75, 0.08
            )

            self.mood["loneliness"] = approach(
                self.mood["loneliness"], 0.15, 0.06
            )

            self.mood["confidence"] = approach(
                self.mood["confidence"],
                self.base["confidence"],
                0.08
            )

            # Без общения одиночество постепенно увеличивается
            if now - self.last_global_interaction > 1800:
                self.change(self.mood, "loneliness", 0.01 * factor)

            self.last_update = now

    # ==========================================
    # СТИЛЬ ОБЩЕНИЯ
    # ==========================================

    def get_response_style(self, user_id):
        with self.lock:
            relation = self.get_relationship_object(user_id)

            shyness = self.clamp(
                self.base["shyness"]
                + self.mood["anxiety"] * 0.25
                - relation.comfort * 0.30
                - relation.trust * 0.10
            )

            confidence = self.clamp(
                self.mood["confidence"]
                + relation.trust * 0.20
                - relation.fear * 0.15
            )

            warmth = self.clamp(
                self.base["kindness"] * 0.65
                + relation.affection * 0.25
                + relation.trust * 0.10
            )

            playfulness = self.clamp(
                self.base["playfulness"]
                + self.mood["happiness"] * 0.15
                + relation.comfort * 0.10
            )

            return {
                "shyness": shyness,
                "confidence": confidence,
                "warmth": warmth,
                "playfulness": playfulness,
                "happiness": self.mood["happiness"],
                "anxiety": self.mood["anxiety"],
                "energy": self.mood["energy"],
                "loneliness": self.mood["loneliness"]
            }

    # ==========================================
    # САМОСТОЯТЕЛЬНАЯ ИНИЦИАТИВА
    # ==========================================

    def get_initiative_modifier(self, user_id=None):
        """
        Возвращает коэффициент инициативности.
        Чем выше значение, тем охотнее Флаттершай
        начинает разговор.
        """

        with self.lock:
            modifier = 1.0

            modifier += self.base["sociability"] * 0.30
            modifier += self.mood["happiness"] * 0.20
            modifier += self.mood["loneliness"] * 0.25
            modifier += self.mood["energy"] * 0.15

            modifier -= self.base["shyness"] * 0.20
            modifier -= self.mood["anxiety"] * 0.25

            if user_id is not None:
                relation = self.get_relationship_object(user_id)

                modifier += relation.comfort * 0.20
                modifier += relation.affection * 0.15
                modifier += relation.trust * 0.15
                modifier -= relation.fear * 0.20

            return max(0.25, min(2.0, modifier))

    # ==========================================
    # ИНФОРМАЦИЯ О ПЕРСОНАЖЕ
    # ==========================================

    def get_relationship(self, user_id):
        with self.lock:
            relation = self.get_relationship_object(user_id)

            return relation.to_dict()

    def get_mood_description(self):
        with self.lock:
            happiness = self.mood["happiness"]
            anxiety = self.mood["anxiety"]
            energy = self.mood["energy"]

            if anxiety > 0.65:
                return "тревожное"

            if happiness > 0.75:
                return "радостное"

            if happiness < 0.30:
                return "грустное"

            if energy < 0.25:
                return "уставшее"

            return "спокойное"

    def get_debug_info(self):
        with self.lock:
            return {
                "mood": dict(self.mood),
                "mood_description": self.get_mood_description(),
                "relationships_count": len(self.relationships),
                "base_personality": dict(self.base)
            }


# ==========================================
# ГЛОБАЛЬНЫЙ ЭКЗЕМПЛЯР
# ==========================================

personality_engine = PersonalityEngine()


def update_from_interaction(user_id, text="", intent=None, emotion=None):
    personality_engine.update_from_interaction(
        user_id, text, intent, emotion
    )


def get_response_style(user_id):
    return personality_engine.get_response_style(user_id)


def get_initiative_modifier(user_id=None):
    return personality_engine.get_initiative_modifier(user_id)


def get_relationship(user_id):
    return personality_engine.get_relationship(user_id)
