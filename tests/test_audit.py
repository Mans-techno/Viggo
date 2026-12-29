"""Ошибки, найденные при проверке перед выпуском 30 декабря 2026."""
import json

import pytest
from django.test import Client

from accounts.models import User
from learning import ai
from learning.models import Conversation, MemoryFact, Message

pytestmark = pytest.mark.django_db
APP = {"HTTP_X_VIGGO_CLIENT": "app"}


def sign_in(email="audit@example.com"):
    u = User.objects.create_user(email=email, password="Str0ng-pass-1", name="Амир")
    r = Client().post("/api/auth/login/", json.dumps({"email": email, "password": "Str0ng-pass-1"}),
                      content_type="application/json", **APP).json()
    return u, r


def call(method, url, token, body=None):
    return getattr(Client(), method)(url, json.dumps(body or {}), content_type="application/json",
                                     HTTP_AUTHORIZATION="Bearer " + token, **APP)


def test_long_dialog_shows_newest_messages():
    u, t = sign_in()
    conv = Conversation.objects.create(user=u, title="длинный")
    Message.objects.bulk_create([Message(conversation=conv, role="user", content=str(i)) for i in range(510)])
    got = Client().get(f"/api/conversations/{conv.id}/messages/", HTTP_AUTHORIZATION="Bearer " + t["access"]).json()["messages"]
    assert got[-1]["content"] == "509" and len(got) == 500


def test_failed_regenerate_keeps_old_answer(monkeypatch):
    u, t = sign_in()
    conv = Conversation.objects.create(user=u, title="диалог")
    Message.objects.create(conversation=conv, role="user", content="Что такое SQL?")
    old = Message.objects.create(conversation=conv, role="assistant", content="Хороший ответ", rating=1, model="m")
    monkeypatch.setattr(ai, "ask_model", lambda *a, **k: (None, ""))
    r = call("post", f"/api/conversations/{conv.id}/regenerate/", t["access"])
    assert r.status_code == 503 and r.json()["error"]
    last = conv.messages.order_by("-created_at", "-id").first()
    assert (last.content, last.rating, last.id) == ("Хороший ответ", 1, old.id)


def test_failed_stream_regenerate_keeps_old_answer(monkeypatch):
    u, t = sign_in()
    conv = Conversation.objects.create(user=u, title="диалог")
    Message.objects.create(conversation=conv, role="user", content="Что такое SQL?")
    old = Message.objects.create(conversation=conv, role="assistant", content="Хороший ответ", model="m")

    async def nothing(*a, **k):
        return
        yield
    monkeypatch.setattr(ai, "astream_in_language", nothing)
    r = call("post", f"/api/conversations/{conv.id}/regenerate/?stream=1", t["access"])
    events = [json.loads(x) for x in b"".join(r).decode().splitlines()]
    assert events[-1]["type"] == "error" and conv.messages.get(role="assistant").id == old.id


def test_title_is_saved_before_answer(monkeypatch):
    u, t = sign_in()
    conv = Conversation.objects.create(user=u, subject="sql")

    async def broken(*a, **k):
        yield "Нач"
    monkeypatch.setattr(ai, "astream_in_language", broken)
    r = call("post", f"/api/conversations/{conv.id}/messages/?stream=1", t["access"], {"content": "Что такое JOIN?"})
    r.close()  # связь оборвалась до ответа
    conv.refresh_from_db()
    assert conv.title == "Что такое JOIN?"


def test_name_is_not_taken_from_question():
    assert ai.extract_facts("ты помнишь как меня зовут или нет") == []
    assert ai.extract_facts("меня зовут али") == [("Имя", "Имя: али")]
    assert ai.extract_facts("Меня зовут Фаррух") == [("Имя", "Имя: Фаррух")]


def test_memory_drops_null_bytes():
    u, t = sign_in()
    assert call("post", "/api/memory/", t["access"], {"text": "учу\x00 SQL"}).status_code == 201
    assert MemoryFact.objects.get(user=u).text == "учу SQL"


def test_logout_others_closes_refreshed_sessions():
    u, first = sign_in()
    again = call("post", "/api/auth/refresh/", first["access"], {"refresh": first["refresh"]}).json()
    mine = Client().post("/api/auth/login/", json.dumps({"email": u.email, "password": "Str0ng-pass-1"}),
                         content_type="application/json", **APP).json()
    assert call("post", "/api/auth/logout-others/", mine["access"]).status_code == 200
    r = Client().post("/api/auth/refresh/", json.dumps({"refresh": again["refresh"]}), content_type="application/json", **APP)
    assert r.status_code == 401


def test_download_links_survive_github_failure(monkeypatch):
    from django.core.cache import cache
    from pages import views

    class Good:
        ok = True

        def json(self):
            return {"tag_name": "app-v34", "assets": [{"name": "Viggo.apk", "browser_download_url": "https://x/Viggo.apk", "size": 1}]}

    class Limited:
        ok = False
        status_code = 403
    cache.clear()
    monkeypatch.setattr(views.requests, "get", lambda *a, **k: Good())
    assert views.latest_release()["android"]["url"]
    cache.delete("viggo:release:v3")
    monkeypatch.setattr(views.requests, "get", lambda *a, **k: Limited())
    assert views.latest_release()["android"]["url"] == "https://x/Viggo.apk"
