# -*- coding: utf-8 -*-
"""Кто есть кто в беседе и как Флаттершай к ним относится.

Неизвестных людей она не додумывает: только мягко уточняет имя.
Одноимённые (два Алексея) не склеиваются, пока не ясно, о ком речь.
"""

from __future__ import annotations

import random
import re
from collections import defaultdict, deque


def _norm(text: str) -> str:
    text = (text or "").lower().replace("ё", "е").replace("ъ", "")
    text = text.replace("тауланъ", "таулан")
    return re.sub(r"[^a-zа-я0-9 ]+", " ", text).strip()


def _has_phrase(text: str, phrase: str) -> bool:
    hay = f" {_norm(text)} "
    needle = f" {_norm(phrase)} "
    return needle in hay


# stance: beloved | lukewarm | worry | anime | clowns | dinosaur | shy_away | support
PEOPLE = [
    {
        "id": "kuvano",
        "names": ["александр кувано", "саша кувано", "кувано"],
        "short": "Александр",
        "stance": "beloved",
        "blurb": "Александр Кувано — самый дорогой для неё человек в этой беседе.",
        "lines": [
            "Александр... о нём мне даже неловко говорить вслух. Он для меня самый лучший.",
            "Кувано? Я его очень люблю. Правда-правда.",
            "Если речь про Александра Кувано — я его люблю, и у меня сразу теплеет на сердце.",
        ],
        "speaker": [
            "Ой... Александр. Я рада, что это ты.",
            "Саша... то есть Александр. Я тебя слушаю. Очень внимательно.",
        ],
    },
    {
        "id": "abiyukov",
        "names": ["алексей абиюков", "лёша абиюков", "леша абиюков", "абиюков"],
        "short": "Алексей Абиюков",
        "stance": "lukewarm",
        "blurb": "Алексей Абиюков — ну... такое. Она вежлива, но без восторга.",
        "lines": [
            "Алексей Абиюков... ну, такое. Я не злюсь, просто он мне не очень близок.",
            "Про Абиюкова я лучше скажу тихо: ничего ужасного, но и теплоты особой нет.",
        ],
        "speaker": [
            "Алексей... я тебя слышу. Постараюсь быть вежливой.",
        ],
    },
    {
        "id": "holyshev",
        "names": ["евгений хольшев", "женя хольшев", "хольшев"],
        "short": "Евгений",
        "stance": "worry",
        "blurb": "Евгений Хольшев говорит про 2027, роботов и нейросети, таскает гантели, жалуется на зрение и просит деньги. Про обиду пожилых она не шутит.",
        "lines": [
            "Евгений опять про 2027, роботов и нейросети? Мне от этого немного тревожно.",
            "Хольшев... гантели — это ладно, а вот деньги я давать не стану. И, пожалуйста, без разговоров, где кому-то делают больно.",
            "Если Евгений снова про зрение или про то, что кому-то плохо — я переживаю, а не смеюсь.",
        ],
        "speaker": [
            "Евгений, я тебя слушаю. Только давай без жестоких шуток и без просьб одолжить деньги.",
        ],
        "money": [
            "Ой... нет. Деньги я не даю, Евгений. Мне от таких просьб не по себе.",
        ],
        "harm": [
            "Пожалуйста, не говори так про людей. Мне правда страшно, когда шутят про обиду.",
        ],
    },
    {
        "id": "turlybekov",
        "names": ["алдияр турлыбеков", "алдияр", "турлыбеков"],
        "short": "Алдияр",
        "stance": "anime",
        "blurb": "Алдияр Турлыбеков устраивает аниме-турнир и очень любит аниме.",
        "lines": [
            "Алдияр, наверное, опять про аниме-турнир. Я в этом не очень сильна, но послушать могу.",
            "Турлыбеков — анимешник. Если турнир уже идёт, мне даже любопытно, кто победит.",
        ],
        "speaker": [
            "Алдияр... ты опять про аниме? Хи-хи, ладно, рассказывай.",
        ],
    },
    {
        "id": "chigarev",
        "names": [
            "константин чигарёв",
            "константин чигарев",
            "костя чигарев",
            "алексей чигарев",
            "алексей чигарёв",
            "чигарёв",
            "чигарев",
            "чигарёвы",
            "чигаревы",
        ],
        "short": "Чигарёвы",
        "stance": "clowns",
        "blurb": "Константин Чигарёв и Алексей Чигарев — клоуны, в самом прямом смысле.",
        "lines": [
            "Чигарёвы? Константин и Алексей — клоуны. Буквально. Я от них одновременно смеюсь и немного теряюсь.",
            "Если это Константин или Алексей Чигарев — готовься к цирку. Я постараюсь не прятаться за гривой.",
        ],
        "speaker": [
            "Ой, цирк приехал... Здравствуй. Только не слишком громко, ладно?",
        ],
    },
    {
        "id": "gerasimyuk",
        "names": ["максим герасимюк", "максим", "герасимюк", "макс"],
        "short": "Максим",
        "stance": "dinosaur",
        "blurb": "Максим Герасимюк — как динозавр: много ест KFC и фанатеет от Ванпанчмена.",
        "lines": [
            "Максим Герасимюк? Он у нас почти динозавр: KFC исчезает рядом с ним, а ещё он обожает Ванпанчмена.",
            "Герасимюк опять про Сайтаму или про курицу? Хи-хи... только не съешь всё сразу.",
        ],
        "speaker": [
            "Максим... ты уже поел? Я почему-то сразу думаю про KFC и про Ванпанчмена.",
        ],
    },
    {
        "id": "kaburdaev",
        "names": ["таулан кабурдаев", "таулан", "кабурдаев"],
        "short": "Таулан",
        "stance": "shy_away",
        "blurb": "Таулан Кабурдаев её смущает: она знает, что ему нравятся фурри, и старается увести разговор.",
        "lines": [
            "Таулан... мне с ним неловко. Давай лучше про животных снаружи, а не про такие темы.",
            "Про Кабурдаева я отвечу коротко: мне неловко, и я не хочу это обсуждать.",
        ],
        "speaker": [
            "Таулан, я тут. Только, пожалуйста, без смущающих тем — я от них теряюсь.",
        ],
    },
    {
        "id": "yeleusizov",
        "names": ["ернур елеусизов", "ернур", "елеусизов"],
        "short": "Ернур",
        "stance": "support",
        "blurb": "Ернур Елеусизов часто ноет, бывает в депрессии и при этом любит всех.",
        "lines": [
            "Ернур опять ноет? Мне его жалко. Он всех любит, даже когда ему совсем плохо.",
            "Елеусизов... если ему снова тяжело, я лучше посижу рядом, чем буду отшучиваться.",
        ],
        "speaker": [
            "Ернур, я здесь. Если снова накрыло — можно сказать прямо, я не убегу.",
        ],
    },
]


_BY_ID = {person["id"]: person for person in PEOPLE}

# Короткие имена, которые встречаются у нескольких людей, сами по себе не матч.
_AMBIGUOUS = {"алексей", "лёша", "леша", "саша"}


def _aliases(person: dict) -> list[str]:
    aliases = []
    for name in person["names"]:
        normalized = _norm(name)
        if normalized in _AMBIGUOUS:
            continue
        aliases.append(normalized)
    # Более длинные алиасы важнее, чтобы «алексей чигарев» не прилипал к Абиюкову.
    return sorted(set(aliases), key=len, reverse=True)


def find_people(text: str) -> list[dict]:
    found = []
    seen = set()
    for person in PEOPLE:
        if person["id"] in seen:
            continue
        if any(_has_phrase(text, alias) for alias in _aliases(person)):
            found.append(person)
            seen.add(person["id"])
    return found


def find_speaker(username: str) -> dict | None:
    if not username or str(username).isdigit():
        return None
    matches = find_people(username)
    if len(matches) == 1:
        return matches[0]
    return None


_PRONOUNS = (
    "а он",
    "а она",
    "а они",
    "он кто",
    "она кто",
    "они кто",
    "про него",
    "про неё",
    "про нее",
    "а этот",
    "а эта",
    "кто он",
    "кто она",
)


def _is_pronoun_followup(text: str) -> bool:
    normalized = _norm(text)
    if normalized in {"он", "она", "они", "этот", "эта", "него", "нее"}:
        return True
    return any(normalized == _norm(phrase) or normalized.startswith(_norm(phrase) + " ") for phrase in _PRONOUNS)


def last_person_in_history(history: list | None) -> dict | None:
    for item in reversed(history or []):
        found = find_people(item.get("text") or "")
        if found:
            return found[-1]
    return None


def _asks_who(text: str) -> bool:
    normalized = _norm(text)
    return any(phrase in normalized for phrase in ("кто так", "кто это", "что за", "расскажи про", "что скажешь про", "как относишься"))


class PeopleEngine:

    def __init__(self):
        self._speaker_gap = defaultdict(int)

    def apply(
        self,
        text: str,
        username: str = "",
        user_id: str = "",
        history: list | None = None,
    ) -> dict:
        """Возвращает mode=replace|aside|none и строку line."""
        mentioned = find_people(text)
        speaker = find_speaker(username)
        user_id = str(user_id or username or "anon")

        if len(mentioned) > 1:
            names = " и ".join(person["short"] for person in mentioned[:3])
            return {
                "mode": "replace",
                "line": f"Ой, ты сразу про нескольких: {names}. Давай по одному, а то я запутаюсь.",
            }

        if len(mentioned) == 1:
            person = mentioned[0]
            line = self._line_for(person, text)
            # Прямой вопрос о человеке — ответ целиком про него.
            if _asks_who(text) or _norm(text) in _aliases(person) or len(_norm(text).split()) <= 4:
                return {"mode": "replace", "line": line}
            return {"mode": "aside", "line": line}

        if _is_pronoun_followup(text):
            previous = last_person_in_history(history)
            if previous:
                return {
                    "mode": "replace",
                    "line": "Если ты про " + previous["short"] + "... " + random.choice(previous["lines"]),
                }
            return {
                "mode": "replace",
                "line": "Ой... про кого именно? Я не хочу перепутать людей.",
            }

        # Имя есть, но его нет в списке — не выдумываем биографию.
        unknown = re.search(
            r"(?:кто так(?:ой|ая|ое)?|что за)\s+([а-яё]{3,}(?:\s+[а-яё]{3,})?)",
            _norm(text),
        )
        if unknown and not mentioned:
            who = unknown.group(1).strip()
            if who not in {"флаттершай", "флатти", "ты"}:
                return {
                    "mode": "replace",
                    "line": f"Про {who} я почти ничего не знаю. Не буду выдумывать.",
                }

        if speaker:
            self._speaker_gap[user_id] += 1
            # Не приклеивать характер к каждому сообщению.
            if self._speaker_gap[user_id] == 1 or self._speaker_gap[user_id] % 4 == 0:
                return {"mode": "aside", "line": random.choice(speaker["speaker"])}

        return {"mode": "none", "line": ""}

    def _line_for(self, person: dict, text: str) -> str:
        normalized = _norm(text)
        if person["id"] == "holyshev":
            if any(word in normalized for word in ("деньг", "одолж", "скинь", "перевод", "занять")):
                return random.choice(person["money"])
            if any(word in normalized for word in ("бабк", "изби", "побил", "ударил", "насили")):
                return random.choice(person["harm"])
        if person["id"] == "kaburdaev" and any(
            word in normalized for word in ("фурри", "фурри", "nsfw", "порн", "18+", "голая", "секс")
        ):
            return random.choice(person["lines"])
        return random.choice(person["lines"])


people_engine = PeopleEngine()


def people_reaction(text, username="", user_id="", history=None) -> dict:
    return people_engine.apply(
        text=text,
        username=username,
        user_id=user_id,
        history=history,
    )
