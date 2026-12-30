"""Память между диалогами: «помнишь ту задачу?» в новом чате."""
from datetime import timedelta

import pytest

from learning import past
from tests.test_app import client, post, register
from tests.test_recall import ask, chat, sent_text

pytestmark = pytest.mark.django_db(transaction=True)


def user():
    from accounts.models import User
    return User.objects.get(email="amir@example.com")


def old_chat(title, *turns, days=3, owner=None):
    from django.utils import timezone
    from learning.models import Conversation, Message
    conv = Conversation.objects.create(user=owner or user(), title=title)
    at = timezone.now() - timedelta(days=days)
    for i, text in enumerate(turns):
        m = Message.objects.create(conversation=conv, role="assistant" if i % 2 else "user", content=text)
        Message.objects.filter(pk=m.pk).update(created_at=at)
    Conversation.objects.filter(pk=conv.pk).update(created_at=at, updated_at=at)
    return conv


def fill_chats():
    old_chat("Реши задачу", "У Амира 37 яблок, он отдал 12. Сколько осталось?", "37 − 12 = 25. **Ответ: 25 яблок.**", days=5)
    old_chat("Что такое JOIN", "Что такое LEFT JOIN в SQL?", "LEFT JOIN берёт все строки левой таблицы.", days=4)
    old_chat("Экзамен", "У меня 14 января экзамен по физике, боюсь оптику", "Начнём с законов отражения.", days=2)
    old_chat("Теоремаи Пифагор", "Теоремаи Пифагорро фаҳмон", "c² = a² + b²", days=1)


def system(main):
    return main[-1]["messages"][0]["content"]


@pytest.mark.parametrize("question, expected, absent", [
    ("Помнишь задачу про яблоки?", ["37 яблок", "Ответ: 25"], "LEFT JOIN берёт"),
    ("Напомни, что я говорил про экзамен", ["14 января", "оптику"], "37 яблок, он"),
    ("В прошлый раз мы разбирали left join, продолжим", ["LEFT JOIN берёт все строки"], "37 яблок, он"),
    ("Теоремаи Пифагор дар ёдат ҳаст?", ["c² = a² + b²"], "37 яблок, он"),
    ("пифагорро дар едат хаст?", ["c² = a² + b²"], "37 яблок, он"),
    ("помниш задачу про яблоки", ["37 яблок"], "LEFT JOIN берёт"),
    ("Do you remember the join question?", ["LEFT JOIN берёт"], "37 яблок, он"),
])
def test_new_chat_recalls_the_right_old_one(settings, monkeypatch, question, expected, absent):
    c, cid, main, side = chat(settings, monkeypatch)
    fill_chats()
    ask(c, cid, question)
    text = system(main)
    assert "ПРОШЛЫЕ ДИАЛОГИ" in text and all(e in text for e in expected) and absent not in text
    assert len(main) == 1 and not any("конспект" in b["messages"][0]["content"] for b in side)  # поиск не тратит запросы к модели


def test_vague_question_gets_recent_chats(settings, monkeypatch):
    c, cid, main, _ = chat(settings, monkeypatch)
    fill_chats()
    ask(c, cid, "Помнишь ли ты это?")
    text = system(main)
    assert "Последнее, о чём вы говорили" in text
    assert all(t in text for t in ("Реши задачу", "Что такое JOIN", "Экзамен", "Теоремаи Пифагор"))
    assert "вчера: Теоремаи Пифагор" in text


def test_yesterday(settings, monkeypatch):
    c, cid, main, _ = chat(settings, monkeypatch)
    fill_chats()
    ask(c, cid, "Что мы разбирали вчера?")
    found = system(main).split("Список последних")[0]
    assert "Пифагор" in found and "37 яблок" not in found


def test_follow_up_still_sees_the_past(settings, monkeypatch):
    c, cid, main, _ = chat(settings, monkeypatch)
    fill_chats()
    ask(c, cid, "Помнишь задачу про яблоки?")
    ask(c, cid, "Да, она. А если отдал 20?")
    assert "37 яблок" in system(main)
    for q in ("Что такое индекс?", "А ключ?", "Спасибо"):
        ask(c, cid, q)
    assert "ПРОШЛЫЕ ДИАЛОГИ" not in system(main)  # разговор ушёл дальше — лишнего не отправляем


@pytest.mark.parametrize("question", ["Что такое индекс?", "Реши: 2x + 3 = 7", "Привет", "Масъаларо ҳал кун", "Масъалаи дигар деҳ", "Как запомнить формулы?", "Explain recursion"])
def test_ordinary_questions_do_not_carry_old_chats(settings, monkeypatch, question):
    c, cid, main, _ = chat(settings, monkeypatch)
    fill_chats()
    ask(c, cid, question)
    assert "ПРОШЛЫЕ ДИАЛОГИ" not in sent_text(main[-1]) and "37 яблок" not in sent_text(main[-1])


def test_only_own_chats(settings, monkeypatch):
    from accounts.models import User
    c, cid, main, _ = chat(settings, monkeypatch)
    other = User.objects.create_user(email="other@example.com", password="Str0ng-pass-1", name="Чужой")
    old_chat("Чужая тайна", "Секретные яблоки: 99", "Хорошо", owner=other)
    ask(c, cid, "Помнишь про яблоки?")
    assert "99" not in system(main) and "Чужая" not in system(main) and "Прошлых диалогов нет" in system(main)


def test_deleted_forgotten_and_switched_off(settings, monkeypatch):
    from learning.models import Conversation
    c, cid, main, _ = chat(settings, monkeypatch)
    fill_chats()
    Conversation.objects.filter(title="Реши задачу").delete()
    ask(c, cid, "Помнишь задачу про яблоки?")
    assert "37 яблок" not in system(main)

    type(user()).objects.filter(pk=user().pk).update(auto_memory=False)
    ask(c, cid, "Помнишь про экзамен?")
    assert "14 января" not in system(main) and "память выключена" in system(main)
    type(user()).objects.filter(pk=user().pk).update(auto_memory=True)

    assert c.delete("/api/memory/", HTTP_X_CSRFTOKEN=c.cookies["csrftoken"].value if "csrftoken" in c.cookies else "").status_code == 204
    ask(c, cid, "Помнишь про экзамен?")
    assert "14 января" not in system(main) and "Прошлых диалогов нет" in system(main)
    assert Conversation.objects.filter(title="Экзамен").exists()  # сами диалоги остались


def test_size_is_limited_and_long_answers_are_cut_around_the_match(settings, monkeypatch):
    c, cid, main, _ = chat(settings, monkeypatch)
    for i in range(12):
        old_chat(f"Диалог {i}", "вода " * 700 + f"баобаб номер {i} " + "вода " * 300, "ответ " * 1500)
    ask(c, cid, "Помнишь про баобаб?")
    extra = system(main).split("ПРОШЛЫЕ ДИАЛОГИ")[1]
    assert "баобаб номер" in extra and len(extra) < 6500


def test_search_failure_does_not_break_the_answer(settings, monkeypatch):
    c, cid, main, _ = chat(settings, monkeypatch)
    monkeypatch.setattr(past, "context", lambda *a, **k: 1 / 0)
    events = ask(c, cid, "Помнишь?")
    assert any(e["type"] == "done" and not e["demo"] for e in events)


def test_answer_without_stream(settings, monkeypatch):
    from learning import ai
    c, cid, main, _ = chat(settings, monkeypatch)
    fill_chats()
    seen = []
    monkeypatch.setattr(ai, "ask_in_language", lambda system, history, lang: (seen.append(system), ("Помню", "m"))[1])
    post(c, f"/api/conversations/{cid}/messages/", {"content": "Помнишь задачу про яблоки?"})
    assert "37 яблок" in seen[0]
