"""Запасная модель: когда основной провайдер занят."""
import json

import pytest

from tests.test_app import client, mock_stream, post, read_events, register, sse
from tests.test_recall import photo

pytestmark = pytest.mark.django_db(transaction=True)
BUSY = {"error": {"code": "rate_limit_exceeded"}}


def go(settings, monkeypatch, main, spare, **body):
    """main и spare: функции (номер вызова, запрос) → ответ. Возвращает (итог, кого спрашивали, сколько ждали)."""
    import httpx
    from learning import ai
    settings.MODEL_API_URL, settings.MODEL_ID = "https://main.com/v1", "openai/gpt-oss-20b"
    settings.FALLBACK_API_URL, settings.FALLBACK_API_KEY, settings.FALLBACK_MODEL_ID = "https://spare.com/v1", "k", "openai/gpt-oss-20b:free"
    monkeypatch.setattr(ai, "available_models", lambda p: [])
    calls, slept, sent = [], [], []

    async def sleep(s):
        slept.append(s)

    monkeypatch.setattr(ai.asyncio, "sleep", sleep)

    def handler(request):
        data = json.loads(request.content)
        if not data.get("stream"):
            return httpx.Response(500)
        who = request.url.host.split(".")[0]
        calls.append(who); sent.append(data)
        return (main if who == "main" else spare)(calls.count(who), data)

    mock_stream(monkeypatch, handler)
    c = client(); register(c)
    cid = post(c, "/api/conversations/").json()["conversation"]["id"]
    if body.pop("with_photo", False):
        body["attachments"] = [photo(c, cid).id]
    events = read_events(post(c, f"/api/conversations/{cid}/messages/?stream=1", {"content": "Что такое SQL?", **body}))
    return next(e for e in events if e["type"] == "done"), calls, slept, sent


def ok(text="Ок"):
    import httpx
    return httpx.Response(200, content=sse([text]))


def busy(seconds):
    import httpx
    return httpx.Response(429, headers={"retry-after": str(seconds)}, json=BUSY)


def test_spare_answers_at_once_when_main_is_busy(settings, monkeypatch):
    done, calls, slept, sent = go(settings, monkeypatch, lambda n, d: busy(6), lambda n, d: ok("Запасной"), plugins=["web"])
    assert done["assistant_message"]["content"] == "Запасной" and calls == ["main", "spare"] and not slept
    assert "tools" in sent[0] and "tools" not in sent[1] and sent[1]["model"].endswith(":free")


def test_returns_to_main_when_spare_is_exhausted(settings, monkeypatch):
    done, calls, slept, _ = go(settings, monkeypatch, lambda n, d: busy(6) if n == 1 else ok("Основной"), lambda n, d: busy(40000))
    assert done["assistant_message"]["content"] == "Основной" and calls == ["main", "spare", "main"]
    assert len(slept) == 1 and 5 < slept[0] <= 6.5


def test_photo_waits_for_main_that_can_see(settings, monkeypatch):
    done, calls, slept, sent = go(settings, monkeypatch, lambda n, d: busy(3) if n == 1 else ok("Вижу"), lambda n, d: ok("Не вижу"), with_photo=True)
    assert done["assistant_message"]["content"] == "Вижу" and calls == ["main", "main"] and slept[0] == 3.5


def test_all_busy_for_long_gives_demo(settings, monkeypatch):
    done, calls, slept, _ = go(settings, monkeypatch, lambda n, d: busy(9999), lambda n, d: busy(9999))
    assert done["demo"] is True and calls == ["main", "spare"] and not slept


def test_free_model_is_never_replaced_by_paid(monkeypatch):
    from learning import ai
    p = {"base": "https://spare.com/v1", "key": "k", "name": "fallback", "model": "openai/gpt-oss-20b:free"}
    monkeypatch.setattr(ai, "available_models", lambda p: ["openai/gpt-oss-20b", "x/paid", "openai/gpt-oss-120b:free"])
    assert ai.pick_model(p) == "openai/gpt-oss-120b:free"
    monkeypatch.setattr(ai, "available_models", lambda p: ["openai/gpt-oss-20b", "x/paid"])
    assert ai.pick_model(p) is None


def test_openrouter_is_told_not_to_collect_data():
    from learning import ai
    assert ai.private({"base": "https://openrouter.ai/api/v1"}, {})["provider"] == {"data_collection": "deny"}
    assert "provider" not in ai.private({"base": "https://api.groq.com/openai/v1"}, {})


def test_empty_balance_does_not_hurt(settings, monkeypatch):
    """На счёте запасного провайдера ноль: просто ждём основного, как раньше."""
    import httpx
    broke = lambda n, d: httpx.Response(402, json={"error": {"code": 402, "message": "Insufficient credits"}})
    done, calls, slept, _ = go(settings, monkeypatch, lambda n, d: busy(6) if n == 1 else ok("Основной"), broke)
    assert done["assistant_message"]["content"] == "Основной" and calls == ["main", "spare", "main"]


def test_background_work_uses_spare_when_daily_limit_is_over(settings, monkeypatch):
    """Дневной лимит основного кончился: конспект и темы делает запасной, иначе память чата перестала бы работать."""
    import asyncio
    import httpx
    from learning import ai
    settings.MODEL_API_URL, settings.MODEL_ID = "https://main.com/v1", "openai/gpt-oss-20b"
    settings.FALLBACK_API_URL, settings.FALLBACK_API_KEY, settings.FALLBACK_MODEL_ID = "https://spare.com/v1", "k", "openai/gpt-oss-20b"
    asked = []

    def handler(request):
        asked.append(request.url.host)
        if request.url.host == "main.com":
            return busy(864)
        content = '{"items": [{"topic": "JOIN", "subject": "sql", "signal": "asked", "mistake": ""}]}'
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

    mock_stream(monkeypatch, handler)
    assert "JOIN" in asyncio.run(ai.complete("конспект", "текст"))
    assert asyncio.run(ai.analyze_turns([("Что такое JOIN?", "…")], []))[0]["topic"] == "JOIN"
    assert asked == ["main.com", "spare.com"] * 2
    # Описание фото умеет только основной: запасного зря не спрашиваем
    asked.clear()
    assert asyncio.run(ai.complete("фото", "текст", model="vision")) is None and asked == ["main.com"]


def test_second_model_on_same_key(settings, monkeypatch):
    """У Groq лимит отдельный на каждую модель: когда у первой он кончился, сразу отвечает вторая."""
    import httpx
    from learning import ai
    settings.MODEL_API_URL, settings.MODEL_API_KEY, settings.MODEL_ID = "https://main.com/v1", "k", "openai/gpt-oss-20b"
    settings.SECOND_MODEL_ID = "openai/gpt-oss-120b"
    settings.FALLBACK_API_URL = settings.FALLBACK_MODEL_ID = ""
    seen = []

    def handler(request):
        data = json.loads(request.content)
        if data.get("stream"):
            seen.append((data["model"], request.headers["authorization"]))
            return busy(864) if data["model"].endswith("-20b") else ok("Вторая")
        return httpx.Response(500)

    mock_stream(monkeypatch, handler)
    c = client(); register(c)
    cid = post(c, "/api/conversations/").json()["conversation"]["id"]
    events = read_events(post(c, f"/api/conversations/{cid}/messages/?stream=1", {"content": "Что такое SQL?"}))
    done = next(e for e in events if e["type"] == "done")
    assert done["assistant_message"]["content"] == "Вторая" and done["demo"] is False
    assert seen == [("openai/gpt-oss-20b", "Bearer k"), ("openai/gpt-oss-120b", "Bearer k")]
    a, b = ai.providers()
    assert ai.override_key(a) != ai.override_key(b)
