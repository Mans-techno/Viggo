"""Память внутри одного диалога: длинная переписка, фото, слишком большой запрос."""
import json

import pytest

from tests.test_app import client, mock_stream, post, read_events, register, sse

pytestmark = pytest.mark.django_db(transaction=True)
API, MODEL = "https://api.example.com/v1", "openai/gpt-oss-20b"


def chat(settings, monkeypatch, summary="Конспект: задача про 37 яблок", summary_status=200, vision="На фото: 5x + 2 = 17"):
    """Возвращает (клиент, диалог, вопрос модели, служебные запросы). Модель поддельная."""
    import httpx
    from learning import ai
    settings.MODEL_API_URL, settings.MODEL_ID = API, MODEL
    monkeypatch.setattr(ai, "available_models", lambda p: [])
    main, side = [], []

    def handler(request):
        body = json.loads(request.content)
        if body.get("stream"):
            main.append(body)
            return httpx.Response(200, content=sse(["Ответ ", "готов."]))
        side.append(body)
        if "конспект" in body["messages"][0]["content"]:
            return httpx.Response(summary_status, json={"choices": [{"message": {"content": summary}}]})
        if "Опиши фото" in body["messages"][0]["content"]:
            return httpx.Response(200, json={"choices": [{"message": {"content": vision}}]})
        return httpx.Response(200, json={"choices": [{"message": {"content": "{}"}}]})

    mock_stream(monkeypatch, handler)
    c = client(); register(c)
    conv = post(c, "/api/conversations/").json()["conversation"]
    return c, conv["id"], main, side


def ask(c, cid, text, **extra):
    return read_events(post(c, f"/api/conversations/{cid}/messages/?stream=1", {"content": text, **extra}))


def sent_text(body):
    return json.dumps(body["messages"], ensure_ascii=False)


def fill(cid, n, first="У Амира 37 яблок, условие задачи", size=20):
    from learning.models import Message
    for i in range(n):
        Message.objects.create(conversation_id=cid, role="user" if i % 2 == 0 else "assistant",
                               content=first if i == 0 else f"сообщение {i} " + "а" * size)


def test_long_chat_is_summarised_and_nothing_disappears(settings, monkeypatch):
    from learning.models import Conversation, Message
    c, cid, main, side = chat(settings, monkeypatch)
    fill(cid, 24)
    ask(c, cid, "Продолжим?")
    assert "37 яблок" in sent_text(main[-1])  # раньше 21-е сообщение с конца уже терялось
    conv = Conversation.objects.get(pk=cid)
    assert conv.summary.startswith("Конспект") and conv.summary_upto
    assert Message.objects.filter(conversation=conv, id__gt=conv.summary_upto).count() == 12
    folded = next(b for b in side if "конспект" in b["messages"][0]["content"])
    assert "37 яблок" in folded["messages"][1]["content"]
    ask(c, cid, "Сколько было яблок?")
    system = main[-1]["messages"][0]["content"]
    assert "Конспект: задача про 37 яблок" in system
    assert len(main[-1]["messages"]) == 1 + 12 + 1
    assert "сообщение 23" in sent_text(main[-1]) and "сообщение 5 " not in sent_text(main[-1])


def test_failed_summary_keeps_messages(settings, monkeypatch):
    from learning.models import Conversation
    c, cid, main, _ = chat(settings, monkeypatch, summary_status=500)
    fill(cid, 24)
    events = ask(c, cid, "Продолжим?")
    assert any(e["type"] == "done" and not e["demo"] for e in events)
    assert Conversation.objects.get(pk=cid).summary_upto == 0
    ask(c, cid, "Сколько было яблок?")
    assert "37 яблок" in sent_text(main[-1])


def test_short_chat_makes_no_summary(settings, monkeypatch):
    c, cid, main, side = chat(settings, monkeypatch)
    fill(cid, 6)
    ask(c, cid, "Продолжим?")
    assert not any("конспект" in b["messages"][0]["content"] for b in side)
    assert "КОНСПЕКТ" not in sent_text(main[-1])


def test_huge_messages_do_not_overflow_request(settings, monkeypatch):
    from learning import recall
    from learning.models import Conversation
    c, cid, main, _ = chat(settings, monkeypatch, summary_status=500)
    fill(cid, 30, size=3000)
    window = recall.window(Conversation.objects.get(pk=cid))
    assert len(window) >= recall.MIN_KEEP and sum(map(recall.size, window)) <= recall.MAX_CHARS
    assert window[-1].content.startswith("сообщение 29")


def photo(c, cid):
    from accounts.models import User
    from learning.models import Attachment
    return Attachment.objects.create(user=User.objects.get(email="amir@example.com"), kind="image", name="task.jpg",
                                     mime="image/jpeg", size=3, data=b"abc")


def test_photo_is_remembered_after_first_question(settings, monkeypatch):
    c, cid, main, _ = chat(settings, monkeypatch)
    a = photo(c, cid)
    ask(c, cid, "Реши", attachments=[a.id])
    assert "image_url" in sent_text(main[-1])
    a.refresh_from_db()
    assert a.text == "На фото: 5x + 2 = 17"
    ask(c, cid, "Объясни второй шаг")
    assert "5x + 2 = 17" in sent_text(main[-1]) and "image_url" not in sent_text(main[-1])


def test_photo_without_description_is_shown_again(settings, monkeypatch):
    c, cid, main, _ = chat(settings, monkeypatch, vision="")
    a = photo(c, cid)
    ask(c, cid, "Реши", attachments=[a.id])
    ask(c, cid, "Объясни второй шаг")
    assert "image_url" in sent_text(main[-1])


def test_too_long_request_is_shortened_not_failed(settings, monkeypatch):
    import httpx
    settings.MODEL_API_URL, settings.MODEL_ID = API, MODEL
    sizes = []

    def handler(request):
        body = json.loads(request.content)
        if body.get("stream"):
            sizes.append(len(body["messages"]))
            if len(body["messages"]) > 6:
                return httpx.Response(413, json={"error": {"message": "Request too large"}})
            return httpx.Response(200, content=sse(["Ок"]))
        return httpx.Response(500)

    mock_stream(monkeypatch, handler)
    c = client(); register(c)
    cid = post(c, "/api/conversations/").json()["conversation"]["id"]
    fill(cid, 15)
    done = next(e for e in ask(c, cid, "Продолжим?") if e["type"] == "done")
    assert done["demo"] is False and sizes == [17, 9, 5]


def test_yes_after_question_gets_thinking():
    from learning import ai
    hist = [{"role": "assistant", "content": "Дать ещё пример?"}, {"role": "user", "content": "хорошо"}]
    assert ai.reasoning_effort(hist) == "medium"
    assert ai.reasoning_effort([{"role": "assistant", "content": "Готово."}, {"role": "user", "content": "хорошо"}]) == "low"


def test_waits_when_provider_is_busy(settings, monkeypatch):
    """Один общий лимит Groq в минуту: ждём несколько секунд и отвечаем, а не теряем ответ."""
    import httpx
    from learning import ai
    settings.MODEL_API_URL, settings.MODEL_ID = API, MODEL
    slept, calls = [], []

    async def sleep(s):
        slept.append(s)

    monkeypatch.setattr(ai.asyncio, "sleep", sleep)

    def handler(request):
        if not json.loads(request.content).get("stream"):
            return httpx.Response(500)
        calls.append(1)
        if len(calls) == 1:
            return httpx.Response(429, headers={"retry-after": "7"}, json={"error": {"code": "rate_limit_exceeded"}})
        return httpx.Response(200, content=sse(["Ок"]))

    mock_stream(monkeypatch, handler)
    c = client(); register(c)
    cid = post(c, "/api/conversations/").json()["conversation"]["id"]
    done = next(e for e in ask(c, cid, "Что такое SQL?") if e["type"] == "done")
    assert done["demo"] is False and 7.5 in slept and len(calls) == 2


def test_retry_wait_rules():
    from learning.ai import retry_wait
    assert retry_wait(500, {}, "") is None
    assert retry_wait(429, {"retry-after": "3"}, "") == 3.5
    assert retry_wait(429, {"retry-after": "600"}, "") is None  # лимит на день: ждать бесполезно
    assert retry_wait(429, {}, "Rate limit (TPM): Limit 8000, Used 7900. Please try again in 6.25s.") == 6.75
    assert retry_wait(429, {}, "Please try again in 2m1.5s.") is None
