import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import bot
from core.mlp_conversations import mlp_conversation_engine


def test_no_monologue_about_self_without_question():
    mlp_conversation_engine.reset()
    assert mlp_conversation_engine.respond("Флатти классная", user_id="spam-no-q") is None


def test_question_about_self_is_answered():
    mlp_conversation_engine.reset()
    assert mlp_conversation_engine.respond("Флатти, расскажи о себе", user_id="spam-q") is not None


class _FakeMessages:
    def __init__(self, payload):
        self._payload = payload

    async def get_by_id(self, message_ids):
        return self._payload


class _FakeAPI:
    def __init__(self, payload):
        self.messages = _FakeMessages(payload)


class _FakeMessage:
    def __init__(self, payload, msg_id=7):
        self.id = msg_id
        self.ctx_api = _FakeAPI(payload)


def test_fetch_reply_payload_reads_quoted_message():
    payload = {"items": [{"reply_message": {"from_id": -5, "text": "привет"}}]}
    reply = asyncio.run(bot.fetch_reply_payload(_FakeMessage(payload)))
    assert reply == {"from_id": -5, "text": "привет"}


def test_reply_to_community_is_detected_after_fetch():
    reply = {"from_id": -5, "text": "привет"}
    holder = bot._ReplyHolder(reply)
    assert bot.replied_to_bot(holder, bot_group_id=5) is True
    assert bot.replied_to_bot(holder, bot_group_id=6) is False


def test_fetch_returns_none_without_reply():
    payload = {"items": [{"text": "без цитаты"}]}
    assert asyncio.run(bot.fetch_reply_payload(_FakeMessage(payload))) is None
