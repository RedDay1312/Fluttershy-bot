import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import lore
from core.liveliness import liveliness_reply
import core.llm as llm


def test_sglypa_mention_gets_lore_reply():
    line = lore.lore_reply("как там сглыпа поживает?", rng=random.Random(3))
    assert line in lore.SGLYPA_LINES


def test_spoiler_chat_explained():
    line = lore.lore_reply("что такое спойлерная?", rng=random.Random(3))
    assert "помогут и вылечат" in line or "вылечат" in line


def test_medical_words_add_caution_in_spoiler_chat():
    line = lore.lore_reply("в спойлерной мне плохо, нужен врач", rng=random.Random(1))
    assert "не настоящий врач" in line


def test_no_lore_for_unrelated_text():
    assert lore.lore_reply("сколько будет 2+2?") is None


def test_lore_hits_feed_llm_prompt():
    prompt = llm.build_user_prompt("как сглыпа?", "Настя", [], [])
    assert "Сглыпа" in prompt
    assert "По теме сообщения" in prompt


def test_world_notes_in_system_prompt():
    assert "Сглыпа" in llm.SYSTEM_PROMPT
    assert "Спойлерная" in llm.SYSTEM_PROMPT


def test_liveliness_respects_cooldown():
    first = liveliness_reply("ахахаха", "t-key", random.Random(1), chance=1.0, now=1000)
    second = liveliness_reply("ахахаха", "t-key", random.Random(1), chance=1.0, now=1010)
    assert first is not None
    assert second is None


def test_liveliness_ignores_plain_text():
    assert liveliness_reply("какая погода завтра", "t-plain", random.Random(1), chance=1.0, now=1) is None
