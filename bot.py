
import asyncio
import inspect
import random
import time

from vkbottle import Bot, Message

from config import (
    VK_TOKEN,
    ALLOWED_PEER_IDS,
    BOT_NAME,
    MAX_MESSAGE_LENGTH,
    MIN_REPLY_DELAY,
    MAX_REPLY_DELAY,
    DUPLICATE_PROTECTION,
    IGNORE_OWN_MESSAGES if False else BOT_NAME
)

from core.dialogue import generate_response
from core.memory import memory
from core.learning import learn_from_message
from core.context import add_context_message
from core.personality import personality_engine
from core.reactions import reaction_engine


# ==========================================
# ИНИЦИАЛИЗАЦИЯ
# ==========================================

if not VK_TOKEN or VK_TOKEN == "YOUR_VK_GROUP_TOKEN":
    raise RuntimeError(
        "Не указан VK_TOKEN в config.py!"
    )

bot = Bot(token=VK_TOKEN)

print("[FLUTTERSHY] Инициализация завершена.")

# Кэш имён пользователей
username_cache = {}

# Защита от повторной обработки сообщений
processed_messages = set()

# Максимальный размер кэша
MAX_PROCESSED_MESSAGES = 5000


# ==========================================
# ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ
# ==========================================

def log(message):
    print(f"[FLUTTERSHY] {message}")


def remember_processed(message_id):
    if not DUPLICATE_PROTECTION:
        return False

    if message_id is None:
        return False

    message_id = str(message_id)

    if message_id in processed_messages:
        return True

    processed_messages.add(message_id)

    if len(processed_messages) > MAX_PROCESSED_MESSAGES:
        processed_messages.clear()
        processed_messages.add(message_id)

    return False


async def get_username(user_id):
    user_id = int(user_id)

    if user_id in username_cache:
        return username_cache[user_id]

    try:
        users = await bot.api.users.get(
            user_ids=[user_id]
        )

        if users:
            user = users[0]

            username = (
                f"{user.first_name} {user.last_name}"
            ).strip()

            username_cache[user_id] = username
            return username

    except Exception as error:
        log(f"Не удалось получить имя пользователя: {error}")

    username_cache[user_id] = str(user_id)
    return str(user_id)


# ==========================================
# СОВМЕСТИМЫЙ ВЫЗОВ МОДУЛЕЙ
# ==========================================

def call_compatible(function, values, fallback_args=None):
    """
    Передаёт аргументы функции по названиям параметров.

    Это позволяет подключать модули с разными вариантами
    названий аргументов без изменения их исходного кода.
    """

    aliases = {
        "peer_id": ("peer_id", "chat_id", "conversation_id"),
        "user_id": ("user_id", "uid", "vk_user_id"),
        "username": ("username", "name", "user_name"),
        "role": ("role", "speaker", "message_role"),
        "text": ("text", "content", "message"),
    }

    try:
        signature = inspect.signature(function)
        parameters = signature.parameters

        kwargs = {}

        for key, value in values.items():
            possible_names = aliases.get(key, (key,))

            for name in possible_names:
                if name in parameters:
                    kwargs[name] = value
                    break

        required = [
            parameter
            for parameter in parameters.values()
            if parameter.default is inspect.Parameter.empty
            and parameter.kind in (
                inspect.Parameter.POSITIONAL_ONLY,
                inspect.Parameter.POSITIONAL_OR_KEYWORD
            )
        ]

        if all(
            parameter.name in kwargs
            or parameter.kind == inspect.Parameter.POSITIONAL_ONLY
            for parameter in required
        ):
            return function(**kwargs)

    except (TypeError, ValueError):
        pass

    if fallback_args is not None:
        return function(*fallback_args)

    return function()


# ==========================================
# ПАМЯТЬ
# ==========================================

def save_user_message(
    user_id,
    peer_id,
    username,
    text,
    intent="unknown",
    emotion="neutral"
):
    try:
        memory.save_user(
            user_id,
            username
        )

        memory.update_username(
            user_id,
            username
        )

        memory.increment_interactions(
            user_id
        )

        memory.save_message(
            user_id,
            "user",
            text,
            peer_id=str(peer_id),
            intent=intent,
            emotion=emotion
        )

    except Exception as error:
        log(f"Ошибка сохранения сообщения: {error}")


def save_bot_message(
    user_id,
    peer_id,
    text,
    intent="unknown",
    emotion="neutral"
):
    try:
        memory.save_message(
            user_id,
            "assistant",
            text,
            peer_id=str(peer_id),
            intent=intent,
            emotion=emotion
        )

    except Exception as error:
        log(f"Ошибка сохранения ответа: {error}")


# ==========================================
# ОБУЧЕНИЕ НА СООБЩЕНИЯХ
# ==========================================

def learn_from_user_message(text, user_id, username):
    try:
        call_compatible(
            learn_from_message,
            {
                "text": text,
                "user_id": user_id,
                "username": username
            },
            fallback_args=[text, user_id]
        )

    except Exception as error:
        log(f"Ошибка обучения: {error}")


# ==========================================
# КОНТЕКСТ РАЗГОВОРА
# ==========================================

def add_user_context(peer_id, user_id, text):
    try:
        call_compatible(
            add_context_message,
            {
                "peer_id": peer_id,
                "user_id": user_id,
                "role": "user",
                "text": text
            },
            fallback_args=[
                peer_id,
                user_id,
                "user",
                text
            ]
        )

    except Exception as error:
        log(f"Ошибка сохранения контекста: {error}")


def add_bot_context(peer_id, user_id, text):
    try:
        call_compatible(
            add_context_message,
            {
                "peer_id": peer_id,
                "user_id": user_id,
                "role": "assistant",
                "text": text
            },
            fallback_args=[
                peer_id,
                user_id,
                "assistant",
                text
            ]
        )

    except Exception as error:
        log(f"Ошибка сохранения контекста бота: {error}")


# ==========================================
# ОБРАБОТКА СООБЩЕНИЙ
# ==========================================

@bot.on.message()
async def handle_message(message: Message):

    try:
        user_id = getattr(message, "from_id", None)
        peer_id = getattr(message, "peer_id", None)
        text = getattr(message, "text", "") or ""

        # Неизвестный отправитель
        if user_id is None or peer_id is None:
            return

        user_id = int(user_id)
        peer_id = int(peer_id)

        # Игнорирование сообщений самого сообщества
        if user_id < 0:
            return

        # Разрешённые беседы
        if ALLOWED_PEER_IDS and peer_id not in ALLOWED_PEER_IDS:
            return

        # Игнорирование собственных сообщений
        if IGNORE_OWN_MESSAGES and user_id == getattr(
            bot.api,
            "group_id",
            -999999999
        ):
            return

        # Защита от повторной обработки
        message_id = getattr(message, "id", None)

        if remember_processed(message_id):
            return

        # Пустые сообщения
        if not text.strip():
            return

        # Слишком длинные сообщения
        if len(text) > MAX_MESSAGE_LENGTH:
            return

        username = await get_username(user_id)

        # ======================================
        # АНАЛИЗ РЕАКЦИИ
        # ======================================

        is_private = peer_id == user_id

        decision = reaction_engine.evaluate(
            text=text,
            user_id=user_id,
            peer_id=peer_id,
            is_own_message=False,
            is_direct_message=is_private
        )

        # ======================================
        # СОХРАНЕНИЕ И ОБУЧЕНИЕ
        # ======================================

        save_user_message(
            user_id,
            peer_id,
            username,
            text,
            decision.intent,
            decision.emotion
        )

        learn_from_user_message(
            text,
            user_id,
            username
        )

        # Настроение и отношения обновляются
        personality_engine.update_from_interaction(
            user_id=user_id,
            text=text,
            intent=decision.intent,
            emotion=decision.emotion
        )

        # Сохраняем контекст даже тогда,
        # когда Флаттершай решила промолчать
        add_user_context(
            peer_id,
            user_id,
            text
        )

        log(
            f"{username}: {text[:80]} "
            f"| intent={decision.intent} "
            f"| emotion={decision.emotion} "
            f"| reply={decision.should_reply}"
        )

        # ======================================
        # РЕШЕНИЕ НЕ ОТВЕЧАТЬ
        # ======================================

        if not decision.should_reply:
            return

        # ======================================
        # ГЕНЕРАЦИЯ ОТВЕТА
        # ======================================

        response = generate_response(
            text=text,
            user_id=str(user_id),
            username=username
        )

        if not response:
            return

        response = str(response).strip()

        if not response:
            return

        if len(response) > MAX_MESSAGE_LENGTH:
            response = response[:MAX_MESSAGE_LENGTH]

        # ======================================
        # ЗАДЕРЖКА
        # ======================================

        delay = decision.delay

        delay = max(
            MIN_REPLY_DELAY,
            min(MAX_REPLY_DELAY, delay)
        )

        await asyncio.sleep(delay)

        # ======================================
        # ОТПРАВКА
        # ======================================

        await message.answer(response)

        # ======================================
        # СОХРАНЕНИЕ ОТВЕТА
        # ======================================

        save_bot_message(
            user_id,
            peer_id,
            response,
            decision.intent,
            decision.emotion
        )

        add_bot_context(
            peer_id,
            user_id,
            response
        )

        log(
            f"{BOT_NAME}: {response[:100]}"
        )

    except Exception as error:
        log(f"Критическая ошибка обработки сообщения: {error}")


# ==========================================
# ИНФОРМАЦИЯ О БОТЕ
# ==========================================

def get_bot_statistics():
    try:
        return {
            "reactions": reaction_engine.get_statistics(),
            "personality": personality_engine.get_debug_info(),
            "database": memory.get_statistics()
        }

    except Exception as error:
        log(f"Ошибка получения статистики: {error}")
        return {}


log("Обработчик сообщений зарегистрирован.")
