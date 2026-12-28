"""Темы разбираются пачкой: меньше запросов к модели, а счётчики те же."""
import json

import pytest

from tests.test_app import client, mock_stream, post, read_events, register, sse

pytestmark = pytest.mark.django_db(transaction=True)


def setup_chat(settings, monkeypatch, reply):
    import httpx
    settings.MODEL_API_URL, settings.MODEL_ID = "https://api.example.com/v1", "openai/gpt-oss-20b"
    side = []

    def handler(request):
        body = json.loads(request.content)
        if body.get("stream"):
            return httpx.Response(200, content=sse(["Ответ"]))
        side.append(body["messages"][1]["content"])
        return reply(len(side))

    mock_stream(monkeypatch, handler)
    c = client(); register(c)
    cid = post(c, "/api/conversations/").json()["conversation"]["id"]
    return c, cid, side, lambda q, i=None: read_events(post(c, f"/api/conversations/{i or cid}/messages/?stream=1", {"content": q}))


def items(*signals):
    import httpx
    data = {"items": [{"topic": "Дроби", "subject": "math", "signal": s, "mistake": "знаменатели" if s == "mistake" else ""} for s in signals]}
    return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(data, ensure_ascii=False)}}]})


def test_four_questions_make_one_request(settings, monkeypatch):
    from learning.models import TopicProgress
    c, cid, side, ask = setup_chat(settings, monkeypatch, lambda n: items("asked", "mistake", "asked", "understood"))
    other = post(c, "/api/conversations/").json()["conversation"]["id"]
    ask("Что такое дробь?"); ask("1/2 + 1/3 = 2/5?"); ask("спасибо"); ask("А умножение?", other)
    assert side == []  # «спасибо» не считается
    events = ask("1/2 * 1/3 = 1/6")
    assert len(side) == 1 and [e["type"] for e in events][-4:] == ["topic"] * 4
    assert all(q in side[0] for q in ("Что такое дробь?", "2/5", "А умножение?", "1/6")) and "спасибо" not in side[0]
    t = TopicProgress.objects.get()
    assert (t.asked, t.mistakes, t.understood, t.last_mistake) == (2, 1, 1, "знаменатели")
    ask("Пятый вопрос про дроби")
    assert len(side) == 1  # разобранное второй раз не считаем


def test_failed_batch_is_retried(settings, monkeypatch):
    import httpx
    from learning.models import TopicProgress
    c, cid, side, ask = setup_chat(settings, monkeypatch, lambda n: httpx.Response(429) if n == 1 else items(*["asked"] * 5))
    for i in range(4):
        ask(f"Вопрос номер {i}")
    assert len(side) == 1 and not TopicProgress.objects.exists()
    ask("Вопрос номер 4")
    assert len(side) == 2 and "Вопрос номер 0" in side[1] and TopicProgress.objects.get().asked == 5


def test_cleared_memory_forgets_pending_questions(settings, monkeypatch):
    c, cid, side, ask = setup_chat(settings, monkeypatch, lambda n: items("asked"))
    for i in range(3):
        ask(f"Старый вопрос {i}")
    assert c.delete("/api/memory/", HTTP_X_CSRFTOKEN=c.cookies["csrftoken"].value).status_code == 204
    for i in range(3):
        ask(f"Новый вопрос {i}")
    assert side == []
