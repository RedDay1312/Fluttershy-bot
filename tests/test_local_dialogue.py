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

    assert description in __import__("core.lore", fromlist=["ANSWERS"]).ANSWERS["spoiler"]["identity"]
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
    assert "чужие мотивы" in reply or "не хочу додумывать" in reply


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


def test_sglypa_has_many_topic_specific_answers():
    from core.lore import KNOWLEDGE_BASE

    assert len(KNOWLEDGE_BASE["sglypa"]["facts"]) >= 8
    checks = [
        ("Почему Сглыпа такой шумный?", ("шум", "эмоциональный", "увлекается", "общительный")),
        ("Почему Сглыпа квакает?", ("квак",)),
        ("Что Сглыпа любит делать?", ("мош", "дожд", "истори")),
        ("Как вы со Сглыпой познакомились?", ("тропин", "домик")),
        ("Расскажи историю про Сглыпу", ("зайчон", "искать")),
        ("Сглыпа правда чат-бот?", ("чат-бот", "бот")),
    ]
    for question, expected in checks:
        answer = lore_reply(question)
        assert answer
        if question == "Можно ли рассказать секрет в Спойлерной?":
            assert answer in __import__("core.lore", fromlist=["ANSWERS"]).ANSWERS["spoiler"]["privacy"]
        else:
            assert any(token in answer.lower() for token in expected), (question, answer)


def test_sglypa_unknown_personal_facts_are_not_invented():
    for question, marker in [
        ("Сколько Сглыпе лет?", "не рассказывала"),
        ("Какого цвета Сглыпа?", "не описывала"),
        ("Кто родители Сглыпы?", "не рассказывала"),
    ]:
        answer = lore_reply(question)
        assert answer and marker in answer.lower(), (question, answer)


def test_spoilerna_has_answers_for_purpose_rules_and_privacy():
    checks = [
        ("Для чего нужна Спойлерная?", ("поддерж", "пережив")),
        ("Какие правила в Спойлерной?", ("официальн", "уваж")),
        ("Можно ли рассказать секрет в Спойлерной?", ("конфиденциальность", "личн")),
        ("Спойлерная — это настоящая лечебница?", ("больниц", "медицин")),
        ("Кто создал Спойлерную?", ("не рассказывали", "не знаю")),
        ("Кто администратор Спойлерной?", ("не знаю", "неизвест")),
    ]
    for question, expected in checks:
        answer = lore_reply(question)
        assert answer
        assert any(token in answer.lower() for token in expected), (question, answer)


def test_lore_understands_followup_about_sglypa():
    history = [
        {"role": "user", "text": "Расскажи про Сглыпу."},
        {"role": "assistant", "text": "Сглыпа — мой давний друг-лягушка."},
    ]
    answer = lore_reply("А почему он такой шумный?", history=history)
    assert answer and any(token in answer.lower() for token in ("шум", "эмоциональный", "увлекается", "общительный"))


def test_lore_understands_followup_about_spoilerna():
    history = [
        {"role": "user", "text": "Что такое Спойлерная?"},
        {"role": "assistant", "text": "Это наша общая беседа, где можно поддерживать друг друга."},
    ]
    answer = lore_reply("А кто там обычно общается?", history=history)
    assert answer in __import__("core.lore", fromlist=["ANSWERS"]).ANSWERS["spoiler"]["members"]


def test_lore_does_not_attach_unrelated_message_to_old_topic():
    history = [{"role": "assistant", "text": "Сглыпа — мой друг-лягушка."}]
    assert lore_reply("Сегодня я купил новый компьютер.", history=history) is None


def test_lore_switches_to_the_latest_explicit_entity():
    history = [
        {"role": "assistant", "text": "Сглыпа — мой друг."},
        {"role": "assistant", "text": "Спойлерная — наша общая беседа."},
    ]
    answer = lore_reply("А что там происходит?", history=history)
    assert answer in __import__("core.lore", fromlist=["ANSWERS"]).ANSWERS["spoiler"]["atmosphere"]


def test_dialogue_engine_carries_sglypa_topic_into_followup():
    engine = DialogueEngine()
    engine.respond("Расскажи про Сглыпу.", user_id="lore-followup-sglypa", username="Аня")
    answer = engine.respond("А почему он такой шумный?", user_id="lore-followup-sglypa", username="Аня")
    assert any(word in answer.lower() for word in ("шум", "эмоциональный", "увлекается", "общительный"))


def test_dialogue_engine_carries_spoilerna_topic_into_followup():
    engine = DialogueEngine()
    engine.respond("Что такое Спойлерная?", user_id="lore-followup-spoiler", username="Аня")
    answer = engine.respond("А кто там обычно общается?", user_id="lore-followup-spoiler", username="Аня")
    assert answer in __import__("core.lore", fromlist=["ANSWERS"]).ANSWERS["spoiler"]["members"]


def test_sglypa_question_paraphrases_are_understood():
    cases = [
        ("Сглыпа, почему ты так громко квакаешь?", ("эмоциональный", "шум", "громче", "увлекается", "общительный")),
        ("Чем Сглыпа обычно занят вечером?", ("мош", "закат", "занят", "рассказ")),
        ("Где находится дом Сглыпы?", ("пруд", "дом")),
        ("Сглыпа тебе близкий друг?", ("друж", "друг")),
        ("Сглыпа когда-нибудь помогал тебе?", ("зайч", "помог")),
        ("У Сглыпы есть братья?", ("семье", "семьи", "не рассказывала")),
        ("Кто написал Сглыпу?", ("техническ", "не знаю", "не берусь")),
    ]
    for question, fragments in cases:
        answer = lore_reply(question)
        assert answer and any(item in answer.lower() for item in fragments), (question, answer)


def test_spoilerna_question_paraphrases_are_understood():
    cases = [
        ("Почему в Спойлерной такая атмосфера?", ("атмосфер", "спокой", "тихое место")),
        ("Что обычно обсуждают в Спойлерной?", ("закрытого списка", "разные вещи", "повседнев")),
        ("Можно ли вступить в Спойлерную?", ("присоедин", "можно")),
        ("Что делать, если участники Спойлерной поссорились?", ("спор", "ссор", "тон")),
        ("Кто там обычно общается в Спойлерной?", ("участник", "люди", "список")),
        ("Спойлерная лечит людей?", ("не больниц", "не заменяет", "неправильно")),
    ]
    for question, fragments in cases:
        answer = lore_reply(question)
        assert answer and any(item in answer.lower() for item in fragments), (question, answer)


def test_lore_understands_followup_about_sglypa_without_repeating_name():
    history = [
        {"role": "user", "text": "Расскажи о Сглыпе."},
        {"role": "assistant", "text": "Сглыпа — мой давний друг."},
    ]
    answer = lore_reply("А он добрый?", history=history)
    assert answer in __import__("core.lore", fromlist=["ANSWERS"]).ANSWERS["sglypa"]["kindness"]


def test_lore_understands_followup_about_spoilerna_without_repeating_name():
    history = [
        {"role": "user", "text": "Что такое Спойлерная?"},
        {"role": "assistant", "text": "Спойлерная — наша общая беседа."},
    ]
    answer = lore_reply("А какая там атмосфера?", history=history)
    assert answer in __import__("core.lore", fromlist=["ANSWERS"]).ANSWERS["spoiler"]["atmosphere"]


def test_lore_does_not_attach_unrelated_message_to_old_topic():
    history = [{"role": "assistant", "text": "Сглыпа — мой друг-лягушка."}]
    assert lore_reply("Сегодня я купил новый компьютер.", history=history) is None
