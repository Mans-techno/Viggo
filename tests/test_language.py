"""Язык ответа: определение, просьбы ученика и повтор, если модель сбилась."""
import asyncio

import pytest

from accounts.models import User
from learning import ai, language


@pytest.mark.parametrize("text,lang", [
    ("Объясни, что такое цикл while", "ru"),
    ("что такое JOIN", "ru"),
    ("Почему SELECT name FROM users WHERE id = 1 не работает?", "ru"),
    ("Реши: Given an array of numbers, return the sum of even numbers", "ru"),
    ("Напиши функцию суммы", "ru"),
    ("Explain what a primary key is", "en"),
    ("What does JOIN do?", "en"),
    ("Цикл while чӣ тавр кор мекунад?", "tg"),
    ("салом, ман python меомузам", "tg"),
    ("лутфан фахмон ки массив чист", "tg"),
    ("намефахмам", "tg"), ("ту кисти?", "tg"), ("чи хели?", "tg"),
    ("Чхел чура", "tg"), ("Чии?", "tg"), ("Нашиди короче", "tg"), ("Майлаш", "tg"), ("Как ты?", "ru"), ("Второй вопрос", "ru"), ("Циклы", "ru"), ("короче не понял", "ru"), ("Who are you?", "en"),
    ("Салом! Ба ман дар математика кӯмак кун", "tg"),
    ("menga massiv nima ekanini tushuntir", "uz"),
    ("Массив нима? Тушунтириб беринг, ўқиётган эдим", "uz"),
    ("ок", None), ("метод map", None), ("Эдит", None), ("SELECT * FROM users WHERE id = 1", None), ("```python\nfor i in range(5): print(i)\n```", None), ("42", None),
])
def test_detect(text, lang):
    assert language.detect(text) == lang


def chat(*texts):
    out = []
    for t in texts:
        out += [{"role": "user", "content": t}, {"role": "assistant", "content": "Ответ на русском языке, это пример"}]
    return out[:-1]


def test_follows_last_message_and_context():
    pick = language.reply_language
    assert pick(chat("Объясни циклы, пожалуйста", "What is a variable?")) == "en"
    assert pick(chat("What is a variable?", "Массив чист?")) == "tg"
    assert pick(chat("Массив чист?", "SELECT * FROM t")) == "tg"  # код языка не меняет
    assert pick(chat("42"), "tg") == "tg"  # не понять — берём настройку


def test_chosen_language_beats_message_language():
    pick = language.reply_language
    for code in ("ru", "en", "tg"):
        for text in ("Что такое массив?", "What is a variable?", "Массив чист?", "SELECT 1", "Бнгш крд"):
            assert pick(chat(text), code) == code
    # прямая просьба в чате сильнее настройки
    assert pick(chat("Отвечай на английском, что такое массив?"), "tg") == "en"
    # «Авто» — как пишет ученик
    assert pick(chat("What is a variable?"), "auto") == "en"


def test_unknown_words_are_left_to_model():
    lang = language.reply_language(chat("Бнгш крд"), "auto")
    assert lang == "auto-ru" and "по-таджикски" in language.rule(lang) and "русском" in language.rule(lang)
    assert not language.can_check(chat("Бнгш крд"), lang)
    assert language.with_note(chat("Бнгш крд"), lang)[-1]["content"].endswith(language.NOTES["other"])
    assert language.reply_language(chat("Массив чист?", "Бнгш крд")) == "tg"  # язык диалога уже известен


def test_small_talk_is_not_an_introduction():
    assert "НЕ вопрос «кто ты»" in ai.build_system_prompt(User(name="Амир"), [])


def test_explicit_request():
    pick = language.reply_language
    assert pick(chat("Отвечай на таджикском, что такое массив?")) == "tg"
    assert pick(chat("Говори со мной по-английски", "Что такое массив?")) == "en"  # просьба действует дальше
    assert pick(chat("Говори со мной по-английски", "Массив чист?")) == "tg"  # сам перешёл на третий язык
    assert pick(chat("Бо забони тоҷикӣ ҷавоб деҳ")) == "tg"
    assert pick(chat("Please answer in Russian")) == "ru"
    assert pick(chat("Как сказать «яблоко» по-английски?")) == "ru"  # это вопрос, а не просьба


def test_prompt_ends_with_language_rule():
    u = User(name="Амир", language="ru")
    assert "ТОҶИКӢ" not in ai.build_system_prompt(u, [])
    assert language.RULES["ru"] in ai.build_system_prompt(u, [])
    assert language.RULES["tg"] in ai.build_system_prompt(u, [], lang="tg")
    assert language.RULES["ru"] not in ai.build_system_prompt(u, [], lang="tg")


RU = "Массив — это упорядоченный набор значений, и к каждому значению можно обратиться по индексу. " * 4
TG = "Массив маҷмӯи тартибноки қиматҳо аст, ва ба ҳар қимат аз рӯи рақамаш муроҷиат кардан мумкин аст. " * 4
EN = "An array is an ordered list of values, and you can get each of them by its index in the list. " * 4


def test_is_wrong():
    for text, own in ((RU, "ru"), (TG, "tg"), (EN, "en")):
        for lang in ("ru", "tg", "en"):
            assert language.is_wrong(text, lang) == (lang != own), (own, lang)
    assert language.is_wrong("آرایه مجموعه ای از مقادیر مرتب است که هر مقدار", "tg")
    assert not language.is_wrong("Привет!", "tg")  # слишком коротко, чтобы судить


def run(answers, history, lang):
    calls = []

    async def fake(system, hist, result, images=None, tools=None):
        calls.append(hist[-1]["content"])
        text = answers[len(calls) - 1]
        for i in range(0, len(text), 20):
            yield text[i:i + 20]
        if text:
            result["model"] = f"m{len(calls)}"

    async def go():
        result, out = {}, []
        async for piece in ai.astream_in_language("s", history, result, lang):
            out.append(piece)
        return "".join(out), result
    real, ai.astream_model = ai.astream_model, fake
    try:
        return (*asyncio.run(go()), calls)
    finally:
        ai.astream_model = real


def test_stream_retries_in_right_language():
    text, result, calls = run([RU, TG], chat("Массив чист?"), "tg")
    assert text == TG and result["model"] == "m2" and len(calls) == 2 and "ТОҶИКӢ" in calls[1]
    text, result, calls = run([TG], chat("Массив чист?"), "tg")
    assert text == TG and len(calls) == 1 and "тоҷикӣ" in calls[0]


def test_stream_edge_cases():
    assert run(["Салом!"], chat("Салом"), "tg")[0] == "Салом!"  # короткий ответ не теряется
    assert run([RU, RU], chat("Массив чист?"), "tg")[0] == RU  # дважды не вышло — ответ всё равно есть
    text, result, _ = run([RU, ""], chat("Массив чист?"), "tg")
    assert text and result["cut"]  # повтор сорвался
    text, _, calls = run([EN], chat("Переведи на английский: массив — это список"), "ru")
    assert text == EN and len(calls) == 1  # перевод не перепроверяем
