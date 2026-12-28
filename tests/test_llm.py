import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import core.llm as llm
from core import chat_log


def test_clean_reply_drops_memory_claims():
    reply = llm.clean_reply("Хорошо. Я это запомню. Столица Франции — Париж.")
    assert "запомн" not in reply.lower()
    assert "Париж" in reply


def test_clean_reply_drops_stalling_phrases():
    assert llm.clean_reply("Держусь за это слово, а не за паузу.") is None


def test_clean_reply_empty():
    assert llm.clean_reply("   ") is None
    assert llm.clean_reply(None) is None


def test_generate_reply_without_key_returns_none(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert llm.generate_reply("привет", "Настя", []) is None


def test_build_prompt_marks_bot_lines_and_speaker():
    transcript = [
        {"name": "Алексей", "text": "всем привет", "is_bot": False},
        {"name": "Флаттершай", "text": "Привет!", "is_bot": True},
    ]
    prompt = llm.build_user_prompt("как дела?", "Настя", transcript, ["name: Настя"])
    assert "Алексей: всем привет" in prompt
    assert "Флаттершай: Привет!" in prompt
    assert "Ответь Настя" in prompt
    assert "name: Настя" in prompt


def test_chat_log_shared_by_all_speakers():
    peer = "test-peer-shared"
    chat_log.clear(peer)
    chat_log.record(peer, "Алексей", "вопрос про котов")
    chat_log.record(peer, "Настя", "а что ты думаешь?")
    chat_log.record(peer, "Флаттершай", "Коты милые!", is_bot=True)
    items = chat_log.recent(peer)
    assert [i["name"] for i in items] == ["Алексей", "Настя", "Флаттершай"]
    assert items[-1]["is_bot"] is True
    chat_log.clear(peer)


def test_chat_log_ignores_empty():
    peer = "test-peer-empty"
    chat_log.clear(peer)
    chat_log.record(peer, "Настя", "   ")
    assert chat_log.recent(peer) == []
    chat_log.clear(peer)


def test_rule_replies_never_claim_to_remember(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    from core.dialogue import DialogueEngine
    engine = DialogueEngine()
    for intent in ("greeting", "unknown", "question", "animal", "mood"):
        for _ in range(20):
            line = engine.choose_response(intent, "42")
            assert "запомн" not in line.lower(), line
            assert "помню" not in line.lower(), line


def test_prompt_includes_reply_chain_and_last_bot_line():
    transcript = [
        {"name": "Флаттершай", "text": "Коты очень милые.", "is_bot": True},
        {"name": "Алексей", "text": "а собаки?", "is_bot": False},
    ]
    prompt = llm.build_user_prompt(
        "а ты?", "Настя", transcript, [],
        emotion="positive",
        reply_to={"text": "Коты очень милые.", "from_bot": True},
    )
    assert "ответ на твою реплику" in prompt
    assert "Твоя последняя реплика" in prompt
    assert "Коты очень милые." in prompt
    assert "Настроение Настя" in prompt


def test_prompt_reply_to_other_participant():
    prompt = llm.build_user_prompt(
        "ахах", "Настя", [], [],
        reply_to={"text": "я купил кота", "from_bot": False},
    )
    assert "реплику другого участника" in prompt


def test_prompt_without_extras_is_still_valid():
    prompt = llm.build_user_prompt("привет", "Настя", [], [])
    assert "Ответь Настя" in prompt
    assert "(лента пуста)" in prompt


def test_reply_info_extracts_community_reply():
    import bot
    class Msg:
        reply_message = {"text": "Привет!", "from_id": -123}
    info = bot.reply_info(Msg())
    assert info == {"text": "Привет!", "from_bot": True}


def test_reply_info_none_without_reply():
    import bot
    class Msg:
        reply_message = None
    assert bot.reply_info(Msg()) is None
