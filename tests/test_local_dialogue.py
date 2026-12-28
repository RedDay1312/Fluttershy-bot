from core.chat_log import clear, record, recent
from core.dialogue import DialogueEngine
from core.lore import lore_reply


def test_sglypa_questions_get_specific_local_answers():
    identity = lore_reply("Кто такой Сглыпа?")
    home = lore_reply("Где живёт Сглыпа?")
    interests = lore_reply("Что любит Сглыпа?")

    assert identity and "чат-бот-лягушка" in identity
    assert home and "пруд" in home
    assert interests and "дожд" in interests


def test_spoilerna_has_a_local_description_and_health_caution():
    description = lore_reply("Что такое Спойлерная?")
    health = lore_reply("В Спойлерной у меня высокая температура")

    assert description and "общая беседа" in description
    assert health and "не заменяю врача" in health


def test_reply_to_fluttershy_is_used_by_local_dialogue():
    engine = DialogueEngine()
    reply = engine.respond(
        "почему?",
        user_id="quoted-bot-user",
        username="Аня",
        reply_to={"text": "Коты очень милые.", "from_bot": True},
    )

    assert "Коты очень милые." in reply


def test_reply_to_another_participant_is_not_attributed_to_fluttershy():
    engine = DialogueEngine()
    reply = engine.respond(
        "почему?",
        user_id="quoted-user-user",
        username="Аня",
        reply_to={"text": "Я считаю, что коты очень милые.", "from_bot": False},
    )

    assert "Я считаю, что коты очень милые." in reply
    assert "додумывать за другого собеседника" in reply


def test_chat_log_is_shared_by_all_speakers():
    peer = "test-peer-shared-local"
    clear(peer)
    record(peer, "Алексей", "вопрос про котов")
    record(peer, "Настя", "а что ты думаешь?")
    record(peer, "Флаттершай", "Коты милые!", is_bot=True)

    items = recent(peer)
    assert [item["name"] for item in items] == ["Алексей", "Настя", "Флаттершай"]
    assert items[-1]["is_bot"] is True
    clear(peer)


def test_chat_log_ignores_empty_messages():
    peer = "test-peer-empty-local"
    clear(peer)
    record(peer, "Настя", "   ")
    assert recent(peer) == []
    clear(peer)


def test_reply_info_extracts_vk_community_reply():
    import bot

    class Message:
        reply_message = {"text": "Привет!", "from_id": -123}

    assert bot.reply_info(Message()) == {"text": "Привет!", "from_bot": True}


def test_reply_info_handles_missing_reply():
    import bot

    class Message:
        reply_message = None

    assert bot.reply_info(Message()) is None
