import json

import pytest
from django.test import Client

pytestmark = pytest.mark.django_db

PASSWORD = "Strong-pass-2026"


def client():
    c = Client(enforce_csrf_checks=True)
    c.get("/api/auth/csrf/")
    return c


def post(c, url, data=None, method="post"):
    return getattr(c, method)(url, data=json.dumps(data or {}), content_type="application/json",
                              HTTP_X_CSRFTOKEN=c.cookies["csrftoken"].value)


def register(c, email="amir@example.com", name="Амир"):
    return post(c, "/api/auth/register/", {"name": name, "email": email, "password": PASSWORD})


# ---------- Регистрация и вход ----------
def test_register_sets_httponly_jwt_cookies():
    c = client()
    r = register(c)
    assert r.status_code == 201
    assert c.cookies["viggo_access"]["httponly"] and c.cookies["viggo_refresh"]["httponly"]
    assert c.cookies["viggo_access"]["samesite"] == "Lax"
    assert c.get("/api/auth/me/").json()["user"]["email"] == "amir@example.com"


def test_csrf_required():
    c = client()
    r = c.post("/api/auth/register/", data=json.dumps({"name": "A", "email": "a@a.com", "password": PASSWORD}),
               content_type="application/json")  # без заголовка X-CSRFToken
    assert r.status_code == 403


def test_csrf_required_for_logged_in_actions():
    c = client(); register(c)
    r = c.post("/api/conversations/", data="{}", content_type="application/json")
    assert r.status_code == 403


def test_weak_password_and_duplicate_email():
    c = client()
    r = post(c, "/api/auth/register/", {"name": "Амир", "email": "x@example.com", "password": "12345678"})
    assert r.status_code == 400 and "password" in r.json()["fields"]
    register(c, "dup@example.com")
    c2 = client()
    r = register(c2, "DUP@example.com")
    assert r.status_code == 400 and "email" in r.json()["fields"]


def test_login_generic_error_and_success():
    c = client(); register(c, "l@example.com")
    c2 = client()
    bad = post(c2, "/api/auth/login/", {"email": "l@example.com", "password": "wrong-pass-1"})
    nouser = post(c2, "/api/auth/login/", {"email": "nobody@example.com", "password": "wrong-pass-1"})
    assert bad.status_code == nouser.status_code == 401
    assert bad.json()["error"] == nouser.json()["error"]
    ok = post(c2, "/api/auth/login/", {"email": "L@example.com", "password": PASSWORD})
    assert ok.status_code == 200 and "viggo_access" in ok.cookies


def test_login_throttled():
    c = client()
    codes = [post(c, "/api/auth/login/", {"email": "t@example.com", "password": "x-x-x-x-x"}).status_code for _ in range(12)]
    assert 429 in codes


# ---------- JWT: обновление, ротация, выход ----------
def test_expired_access_is_refreshed_on_page_open():
    c = client(); register(c)
    old_refresh = c.cookies["viggo_refresh"].value
    del c.cookies["viggo_access"]  # как будто access истёк
    assert c.get("/app/").status_code == 200  # страница открылась без повторного входа
    assert c.cookies["viggo_refresh"].value != old_refresh  # выдали новый refresh
    assert c.get("/api/auth/me/").status_code == 200


def test_parallel_api_calls_with_expired_access_do_not_log_out():
    """API не обновляет токены сам: параллельные запросы не стирают cookie друг другу."""
    c = client(); register(c)
    del c.cookies["viggo_access"]
    refresh = c.cookies["viggo_refresh"].value
    for url in ("/api/conversations/", "/api/memory/", "/api/model/"):
        r = c.get(url)
        assert r.status_code == 401
        assert "viggo_refresh" not in r.cookies or r.cookies["viggo_refresh"].value  # cookie не стёрта
    assert c.cookies["viggo_refresh"].value == refresh
    assert post(c, "/api/auth/refresh/").status_code == 200  # то, что делает api.js
    assert c.get("/api/memory/").status_code == 200


def test_healthz_reports_without_secrets(settings, monkeypatch):
    from learning import ai
    settings.MODEL_API_URL, settings.MODEL_ID, settings.MODEL_API_KEY = "https://api.example.com/v1", "m", "secret-key"
    monkeypatch.setattr(ai.requests, "get", lambda url, **kw: FakeResp(401))
    from django.core.cache import cache
    cache.delete("viggo:healthz")
    r = Client().get("/healthz")
    body = r.content.decode()
    assert r.json()["db"] is True and r.json()["model"][0]["http"] == 401
    assert "secret-key" not in body
    cache.delete("viggo:healthz")


def test_refresh_rotation_blacklists_old_token():
    c = client(); register(c)
    old = c.cookies["viggo_refresh"].value
    assert post(c, "/api/auth/refresh/").status_code == 200
    thief = client(); thief.cookies["viggo_refresh"] = old
    assert post(thief, "/api/auth/refresh/").status_code == 401


def test_logout_revokes_refresh():
    c = client(); register(c)
    refresh = c.cookies["viggo_refresh"].value
    assert post(c, "/api/auth/logout/").status_code == 200
    other = client(); other.cookies["viggo_refresh"] = refresh
    assert post(other, "/api/auth/refresh/").status_code == 401
    assert c.get("/api/auth/me/").status_code == 401


def test_password_change_logs_out_other_devices():
    phone = client(); register(phone, "p@example.com")
    laptop = client()
    post(laptop, "/api/auth/login/", {"email": "p@example.com", "password": PASSWORD})
    laptop_refresh = laptop.cookies["viggo_refresh"].value
    r = post(phone, "/api/auth/password/", {"current_password": PASSWORD, "new_password": "Another-pass-77"})
    assert r.status_code == 200
    del laptop.cookies["viggo_access"]
    laptop.cookies["viggo_refresh"] = laptop_refresh
    assert laptop.get("/api/auth/me/").status_code == 401
    assert phone.get("/api/auth/me/").status_code == 200


# ---------- Страницы ----------
def test_private_pages_redirect_and_public_pages_work():
    c = Client()
    r = c.get("/app/")
    assert r.status_code == 302 and r["Location"].startswith("/login/?next=")
    for url in ("/", "/login/", "/register/", "/help/", "/download/", "/privacy/", "/terms/"):
        assert c.get(url).status_code == 200
    assert c.get("/nope/").status_code == 404


def test_logged_in_user_sees_app_and_skips_login():
    c = client(); register(c)
    assert c.get("/app/").status_code == 200
    assert c.get("/settings/").status_code == 200
    assert c.get("/login/").status_code == 302


def test_security_headers():
    r = Client().get("/")
    assert "default-src 'self'" in r["Content-Security-Policy"]
    assert r["X-Frame-Options"] == "DENY"
    assert r["X-Content-Type-Options"] == "nosniff"
    assert "X-Request-ID" in r


# ---------- Диалоги, память, изоляция ----------
def test_chat_demo_mode_and_auto_memory():
    c = client(); register(c)
    conv = post(c, "/api/conversations/").json()["conversation"]
    r = post(c, f"/api/conversations/{conv['id']}/messages/", {"content": "Привет! Меня зовут Амир, я изучаю Python"})
    d = r.json()
    assert r.status_code == 201 and d["demo"] is True
    assert "Имя: Амир" in d["learned"] and any("Python" in f for f in d["learned"])
    assert d["conversation"]["title"].startswith("Привет")
    msgs = c.get(f"/api/conversations/{conv['id']}/messages/").json()["messages"]
    assert [m["role"] for m in msgs] == ["user", "assistant"]
    # Имя заменяется, а не дублируется
    post(c, f"/api/conversations/{conv['id']}/messages/", {"content": "Вообще меня зовут Амирхон"})
    facts = [f["text"] for f in c.get("/api/memory/").json()["facts"]]
    assert facts.count("Имя: Амирхон") == 1 and "Имя: Амир" not in facts


def test_users_cannot_see_each_others_data():
    a = client(); register(a, "a@example.com")
    b = client(); register(b, "b@example.com")
    conv = post(a, "/api/conversations/").json()["conversation"]
    post(a, f"/api/conversations/{conv['id']}/messages/", {"content": "секрет"})
    fact = post(a, "/api/memory/", {"text": "Любит алгебру"}).json()["fact"]
    assert b.get(f"/api/conversations/{conv['id']}/messages/").status_code == 404
    assert post(b, f"/api/conversations/{conv['id']}/", method="delete").status_code == 404
    assert post(b, f"/api/memory/{fact['id']}/", method="delete").status_code == 404
    assert b.get("/api/conversations/").json()["conversations"] == []
    assert b.get("/api/memory/").json()["facts"] == []


def test_message_validation_and_auth():
    c = client(); register(c)
    conv = post(c, "/api/conversations/").json()["conversation"]
    assert post(c, f"/api/conversations/{conv['id']}/messages/", {"content": "   "}).status_code == 400
    assert post(c, f"/api/conversations/{conv['id']}/messages/", {"content": "x" * 4001}).status_code == 400
    assert Client().get("/api/conversations/").status_code == 401


def test_settings_update_and_delete_account():
    c = client(); register(c, "s@example.com")
    r = post(c, "/api/auth/me/", {"level": "advanced", "goals": "Сдать SQL", "email": "hack@example.com"}, method="patch")
    u = r.json()["user"]
    assert u["level"] == "advanced" and u["goals"] == "Сдать SQL" and u["email"] == "s@example.com"
    assert post(c, "/api/auth/me/", {"level": "god"}, method="patch").status_code == 400
    assert post(c, "/api/auth/delete/", {"password": "wrong"}).status_code == 400
    assert post(c, "/api/auth/delete/", {"password": PASSWORD}).status_code == 200
    assert c.get("/api/auth/me/").status_code == 401


# ---------- Модель: провайдеры, демо, статус ----------
class FakeResp:
    text = ""

    def __init__(self, status=200, data=None):
        self.status_code, self._data = status, data or {}
        self.ok = status < 400

    def close(self):
        pass

    def json(self):
        return self._data

    def raise_for_status(self):
        if not self.ok:
            import requests
            raise requests.HTTPError(str(self.status_code))


def test_demo_replies_are_not_sent_to_model(settings, monkeypatch):
    from learning import ai
    c = client(); register(c)
    conv = post(c, "/api/conversations/").json()["conversation"]
    post(c, f"/api/conversations/{conv['id']}/messages/", {"content": "Первый вопрос"})  # модели нет → демо
    msgs = c.get(f"/api/conversations/{conv['id']}/messages/").json()["messages"]
    assert msgs[1]["is_demo"] is True

    settings.MODEL_API_URL, settings.MODEL_ID = "https://api.example.com/v1", "test-model"
    sent = {}

    def fake_post(url, json=None, headers=None, timeout=None, **kw):
        sent["url"], sent["messages"] = url, json["messages"]
        return FakeResp(200, {"choices": [{"message": {"content": "<think>скрыто</think>Ответ модели"}}]})

    monkeypatch.setattr(ai.requests, "post", fake_post)
    d = post(c, f"/api/conversations/{conv['id']}/messages/", {"content": "Второй вопрос"}).json()
    assert d["demo"] is False and d["assistant_message"]["content"] == "Ответ модели"
    assert sent["url"] == "https://api.example.com/v1/chat/completions"
    contents = [m["content"] for m in sent["messages"][1:]]
    # демо-ответа в контексте нет; к последнему вопросу добавлено напоминание о языке
    assert contents == ["Первый вопрос", "Второй вопрос\n\n(Ответь на русском языке.)"]


def test_fallback_provider_used_when_primary_fails(settings, monkeypatch):
    from learning import ai
    settings.MODEL_API_URL, settings.MODEL_ID = "https://primary.example.com", "viggo"
    settings.FALLBACK_API_URL, settings.FALLBACK_MODEL_ID = "https://fallback.example.com/v1", "open-model"
    calls = []

    def fake_post(url, json=None, headers=None, timeout=None, **kw):
        calls.append(url)
        if "primary" in url:
            return FakeResp(503)
        return FakeResp(200, {"choices": [{"message": {"content": "Запасной ответ"}}]})

    monkeypatch.setattr(ai.requests, "post", fake_post)
    text, model = ai.ask_model("system", [{"role": "user", "content": "привет"}])
    assert text == "Запасной ответ" and model == "open-model"
    assert calls == ["https://primary.example.com/v1/chat/completions",
                     "https://fallback.example.com/v1/chat/completions"]


def test_model_status_is_cached(settings, monkeypatch):
    from django.core.cache import cache
    from learning import ai
    cache.clear()
    settings.MODEL_API_URL, settings.MODEL_ID = "https://api.example.com/v1", "m"
    hits = []
    monkeypatch.setattr(ai.requests, "get", lambda url, **kw: hits.append(url) or FakeResp(200))
    assert ai.model_online() is True and ai.model_online() is True
    assert hits == ["https://api.example.com/v1/models"]  # второй раз из кэша
    cache.clear()


def test_manual_facts_survive_memory_overflow(monkeypatch):
    from learning import ai
    monkeypatch.setattr(ai, "MAX_FACTS", 2)
    c = client(); register(c)
    post(c, "/api/memory/", {"text": "Ручной факт"})
    conv = post(c, "/api/conversations/").json()["conversation"]
    post(c, f"/api/conversations/{conv['id']}/messages/", {"content": "я изучаю Python"})
    post(c, f"/api/conversations/{conv['id']}/messages/", {"content": "мне сложно циклы"})
    facts = [f["text"] for f in c.get("/api/memory/").json()["facts"]]
    assert "Ручной факт" in facts and len(facts) == 2


def test_robots_txt():
    r = Client().get("/robots.txt")
    assert r.status_code == 200 and "Disallow: /api/" in r.content.decode()


def test_ui_kit_only_for_staff():
    from accounts.models import User
    assert Client().get("/ui/").status_code == 404
    c = client(); register(c, "staff@example.com")
    assert c.get("/ui/").status_code == 404
    User.objects.filter(email="staff@example.com").update(is_staff=True)
    r = c.get("/ui/")
    assert r.status_code == 200 and "Design System" in r.content.decode()


# ---------- Приложения ----------
@pytest.fixture(autouse=True)
def no_github(monkeypatch):
    """Тесты не ходят в GitHub: по умолчанию выпусков нет."""
    from django.core.cache import cache
    cache.delete("viggo:release")
    from pages import views
    monkeypatch.setattr(views, "latest_release", lambda: {})


def test_pwa_files():
    c = Client()
    m = c.get("/manifest.webmanifest")
    assert m.status_code == 200 and m.json()["display"] == "standalone"
    sw = c.get("/sw.js")
    assert sw.status_code == 200 and sw["Content-Type"].startswith("application/javascript")
    al = c.get("/.well-known/assetlinks.json").json()
    assert al[0]["target"]["package_name"] == "com.viggo.app"
    assert c.get("/offline/").status_code == 200


def test_download_page_shows_release(monkeypatch):
    from pages import views
    assert "Готовится" in Client().get("/download/").content.decode()
    monkeypatch.setattr(views, "latest_release", lambda: {
        "android": {"url": "https://example.com/Viggo.apk", "size_mb": 1.2},
        "windows": {"url": "https://example.com/Viggo-Setup.exe", "size_mb": 3.4}, "version": "app-v1"})
    html = Client().get("/download/").content.decode()
    assert "https://example.com/Viggo.apk" in html and "Viggo-Setup.exe" in html and "Как установить" in html


def test_app_only_mode(settings):
    settings.APP_ONLY = True
    browser = Client()
    for path in ("/register/", "/login/", "/app/", "/settings/", "/app/?source=android"):
        r = browser.get(path)
        assert r.status_code == 302 and r["Location"] == "/download/", path
    assert browser.get("/").status_code == 200  # главная открыта всем


# ---------- Приложения: вход по токену, без cookie и без сайта ----------
APP_ORIGIN = "https://appassets.androidplatform.net"


def app_call(c, method, url, data=None, token=None, origin=APP_ORIGIN):
    headers = {"HTTP_ORIGIN": origin, "HTTP_X_VIGGO_CLIENT": "app"}
    if token:
        headers["HTTP_AUTHORIZATION"] = "Bearer " + token
    if method == "get":
        return c.get(url, **headers)
    return getattr(c, method)(url, data=json.dumps(data or {}), content_type="application/json", **headers)


def test_app_token_flow():
    c = Client(enforce_csrf_checks=True)  # ни CSRF-cookie, ни сессии
    r = app_call(c, "post", "/api/auth/register/", {"name": "Ани", "email": "ani@example.com", "password": PASSWORD})
    assert r.status_code == 201
    body = r.json()
    assert body["access"] and body["refresh"] and body["user"]["email"] == "ani@example.com"
    assert "viggo_access" not in c.cookies  # токены только в теле ответа
    assert r["Access-Control-Allow-Origin"] == APP_ORIGIN

    me = app_call(c, "get", "/api/auth/me/", token=body["access"])
    assert me.status_code == 200 and me.json()["user"]["name"] == "Ани"

    conv = app_call(c, "post", "/api/conversations/", {}, token=body["access"])
    assert conv.status_code == 201

    r2 = app_call(c, "post", "/api/auth/refresh/", {"refresh": body["refresh"]})
    assert r2.status_code == 200 and r2.json()["access"] and r2.json()["refresh"] != body["refresh"]
    # старый refresh после обмена больше не работает
    assert app_call(c, "post", "/api/auth/refresh/", {"refresh": body["refresh"]}).status_code == 401

    out = app_call(c, "post", "/api/auth/logout/", {"refresh": r2.json()["refresh"]})
    assert out.status_code == 200
    assert app_call(c, "post", "/api/auth/refresh/", {"refresh": r2.json()["refresh"]}).status_code == 401


def test_app_login_and_bad_token():
    c = Client(enforce_csrf_checks=True)
    app_call(c, "post", "/api/auth/register/", {"name": "Ани", "email": "ani@example.com", "password": PASSWORD})
    r = app_call(c, "post", "/api/auth/login/", {"email": "ani@example.com", "password": PASSWORD})
    assert r.status_code == 200 and r.json()["access"]
    assert app_call(c, "get", "/api/auth/me/", token="broken").status_code == 401


def test_cors_only_for_app_origins():
    c = Client()
    ok = c.options("/api/auth/login/", HTTP_ORIGIN="tauri://localhost",
                   HTTP_ACCESS_CONTROL_REQUEST_METHOD="POST", HTTP_ACCESS_CONTROL_REQUEST_HEADERS="content-type,x-viggo-client")
    assert ok.status_code == 204 and ok["Access-Control-Allow-Origin"] == "tauri://localhost"
    assert "X-Viggo-Client" in ok["Access-Control-Allow-Headers"]
    assert "Access-Control-Allow-Credentials" not in ok
    evil = c.options("/api/auth/login/", HTTP_ORIGIN="https://evil.example", HTTP_ACCESS_CONTROL_REQUEST_METHOD="POST")
    assert "Access-Control-Allow-Origin" not in evil


def test_bearer_request_ignores_cookies():
    """С заголовком приложения cookie сайта не используются: сессию нельзя подмешать."""
    c = client()
    register(c)  # в клиенте есть cookie сайта
    r = c.get("/api/auth/me/", HTTP_X_VIGGO_CLIENT="app")
    assert r.status_code == 401


def test_missing_model_switches_to_available(settings, monkeypatch):
    from django.core.cache import cache
    from learning import ai
    cache.clear()
    settings.MODEL_API_URL, settings.MODEL_ID = "https://api.example.com/v1", "old-model"
    used = []

    class R(FakeResp):
        text = ""

    def fake_post(url, json=None, headers=None, timeout=None, **kw):
        used.append(json["model"])
        if json["model"] == "old-model":
            r = R(404, {"error": {"code": "model_not_found"}}); r.text = "model_not_found"; return r
        return R(200, {"choices": [{"message": {"content": "Привет"}}]})

    monkeypatch.setattr(ai.requests, "post", fake_post)
    monkeypatch.setattr(ai.requests, "get", lambda url, **kw: FakeResp(200, {"data": [
        {"id": "whisper-large-v3"}, {"id": "openai/gpt-oss-120b"}, {"id": "llama-3.1-8b-instant"}]}))
    assert ai.ask_model("s", [{"role": "user", "content": "x"}]) == ("Привет", "openai/gpt-oss-120b")
    assert ai.ask_model("s", [{"role": "user", "content": "x"}]) == ("Привет", "openai/gpt-oss-120b")
    assert used == ["old-model", "openai/gpt-oss-120b", "openai/gpt-oss-120b"]  # второй раз сразу нужная
    cache.clear()


def test_resend_with_same_client_id_does_not_duplicate():
    c = client(); register(c)
    conv = post(c, "/api/conversations/").json()["conversation"]
    url = f"/api/conversations/{conv['id']}/messages/"
    first = post(c, url, {"content": "Что такое JOIN?", "client_id": "abc12345-xyz"})
    again = post(c, url, {"content": "Что такое JOIN?", "client_id": "abc12345-xyz"})
    assert first.status_code == 201 and again.status_code == 200
    assert again.json()["assistant_message"]["id"] == first.json()["assistant_message"]["id"]
    msgs = c.get(url).json()["messages"]
    assert [m["role"] for m in msgs] == ["user", "assistant"]
    assert post(c, url, {"content": "x", "client_id": "bad id!"}).status_code == 400


def test_regenerate_replaces_last_answer():
    c = client(); register(c)
    conv = post(c, "/api/conversations/").json()["conversation"]
    assert post(c, f"/api/conversations/{conv['id']}/regenerate/").status_code == 400
    old = post(c, f"/api/conversations/{conv['id']}/messages/", {"content": "Объясни циклы"}).json()
    r = post(c, f"/api/conversations/{conv['id']}/regenerate/")
    assert r.status_code == 201 and r.json()["assistant_message"]["id"] != old["assistant_message"]["id"]
    msgs = c.get(f"/api/conversations/{conv['id']}/messages/").json()["messages"]
    assert [m["role"] for m in msgs] == ["user", "assistant"]
    other = client(); register(other, "o@example.com")
    assert post(other, f"/api/conversations/{conv['id']}/regenerate/").status_code == 404


# ---------- Потоковые ответы и скорость модели ----------
def sse(pieces):
    body = b"".join(b"data: " + json.dumps({"choices": [{"delta": {"content": p}}]}).encode() + b"\n\n" for p in pieces)
    return body + b"data: [DONE]\n\n"


def mock_stream(monkeypatch, handler):
    import httpx
    from learning import ai
    monkeypatch.setattr(ai, "_async_client", lambda: httpx.AsyncClient(transport=httpx.MockTransport(handler)))


def read_events(r):
    assert r.is_async  # ответ отдаётся асинхронным потоком
    return [json.loads(line) for line in b"".join(r).decode().splitlines()]


def test_streamed_answer_arrives_in_pieces_and_is_saved(settings, monkeypatch):
    import httpx
    settings.MODEL_API_URL, settings.MODEL_ID = "https://api.example.com/v1", "openai/gpt-oss-20b"
    sent = {}

    def handler(request):
        sent.update(json.loads(request.content))
        return httpx.Response(200, content=sse(["<thi", "nk>скрыто</think>При", "вет, ", "**Амин**!"]))

    mock_stream(monkeypatch, handler)
    c = client(); register(c)
    conv = post(c, "/api/conversations/").json()["conversation"]
    r = post(c, f"/api/conversations/{conv['id']}/messages/?stream=1", {"content": "Привет", "client_id": "stream-1234"})
    assert r.status_code == 201 and "ndjson" in r["Content-Type"]
    events = read_events(r)
    assert events[0]["type"] == "start" and events[-1]["type"] == "done"
    text = "".join(e["text"] for e in events if e["type"] == "delta")
    assert text == "Привет, **Амин**!"  # рассуждения <think> вырезаны даже разрезанные по кусочкам
    done = events[-1]
    assert done["assistant_message"]["content"] == "Привет, **Амин**!" and done["demo"] is False
    assert sent["stream"] is True and sent["reasoning_effort"] == "low" and sent["include_reasoning"] is False
    assert sent["model"] == "openai/gpt-oss-20b"
    msgs = c.get(f"/api/conversations/{conv['id']}/messages/").json()["messages"]
    assert [m["role"] for m in msgs] == ["user", "assistant"]


def test_stream_retries_without_reasoning_params(settings, monkeypatch):
    import httpx
    settings.MODEL_API_URL, settings.MODEL_ID = "https://api.example.com/v1", "openai/gpt-oss-20b"
    calls = []

    def handler(request):
        body = json.loads(request.content)
        calls.append(body)
        if "reasoning_effort" in body:
            return httpx.Response(400, json={"error": {"message": "unknown field reasoning_effort"}})
        return httpx.Response(200, content=sse(["Ок"]))

    mock_stream(monkeypatch, handler)
    c = client(); register(c)
    conv = post(c, "/api/conversations/").json()["conversation"]
    events = read_events(post(c, f"/api/conversations/{conv['id']}/messages/?stream=1", {"content": "Привет"}))
    done = next(e for e in events if e["type"] == "done")
    assert done["assistant_message"]["content"] == "Ок" and len([b for b in calls if b.get("stream")]) == 2


def test_stream_falls_back_to_second_provider(settings, monkeypatch):
    import httpx
    settings.MODEL_API_URL, settings.MODEL_ID = "https://api.one.com/v1", "openai/gpt-oss-20b"
    settings.FALLBACK_API_URL, settings.FALLBACK_API_KEY, settings.FALLBACK_MODEL_ID = "https://api.two.com/v1", "k", "openai/gpt-oss-120b"

    def handler(request):
        if request.url.host == "api.one.com":
            return httpx.Response(429, json={"error": {"code": "rate_limit_exceeded"}})
        return httpx.Response(200, content=sse(["Запасной ", "ответ"]))

    mock_stream(monkeypatch, handler)
    c = client(); register(c)
    conv = post(c, "/api/conversations/").json()["conversation"]
    done = read_events(post(c, f"/api/conversations/{conv['id']}/messages/?stream=1", {"content": "Привет"}))[-1]
    assert done["assistant_message"]["content"] == "Запасной ответ" and done["demo"] is False


def test_stream_without_model_gives_demo():
    c = client(); register(c)
    conv = post(c, "/api/conversations/").json()["conversation"]
    events = read_events(post(c, f"/api/conversations/{conv['id']}/messages/?stream=1", {"content": "Привет"}))
    assert events[-1]["type"] == "done" and events[-1]["demo"] is True


def test_reasoning_effort_depends_on_question():
    from learning import ai
    assert ai.reasoning_effort([{"role": "user", "content": "Привет!"}]) == "low"
    assert ai.reasoning_effort([{"role": "user", "content": "Что такое SQL?"}]) == "medium"
    assert ai.reasoning_effort([{"role": "user", "content": "Реши уравнение x^2-5x+6=0"}]) == "medium"
    assert ai.reasoning_effort([{"role": "user", "content": "Почему не работает мой код?\n```py\nx=1\n```"}]) == "medium"
    p = ai.build_payload("llama-3.3-70b-versatile", [], [{"role": "user", "content": "hi"}])
    assert "reasoning_effort" not in p  # обычным моделям лишние параметры не шлём


# ---------- Прогресс ----------
def test_progress_counts_real_activity():
    c = client(); register(c)
    empty = c.get("/api/progress/?tz=Asia/Dushanbe").json()
    assert empty["totals"] == {"questions": 0, "conversations": 0, "active_days": 0}
    assert empty["streak"] == {"current": 0, "best": 0} and len(empty["days"]) == 14

    conv = post(c, "/api/conversations/").json()["conversation"]
    post(c, f"/api/conversations/{conv['id']}/messages/", {"content": "Объясни JOIN в SQL"})
    post(c, f"/api/conversations/{conv['id']}/messages/", {"content": "А LEFT JOIN?"})
    conv2 = post(c, "/api/conversations/").json()["conversation"]
    post(c, f"/api/conversations/{conv2['id']}/messages/", {"content": "Реши уравнение x^2 = 4"})

    d = c.get("/api/progress/?tz=bad/zone").json()
    assert d["totals"]["questions"] == 3 and d["totals"]["conversations"] == 2
    assert d["streak"]["current"] == 1 and d["week"]["questions"] == 3 and d["days"][-1]["questions"] == 3
    subj = {s["key"]: s for s in d["subjects"]}
    assert subj["sql"]["questions"] == 2 and subj["math"]["questions"] == 1
    assert d["recent"][0]["subject"] in ("sql", "math")


def test_subject_detection():
    from learning.subjects import detect
    assert detect("Объясни JOIN") == "sql"
    assert detect("Как работает цикл for в Python") == "python"
    assert detect("Present Perfect или Past Simple?") == "english"
    assert detect("Привет!") == "other"


# ---------- Память ученика о темах ----------
def test_topic_is_recorded_after_streamed_answer(settings, monkeypatch):
    import httpx
    settings.MODEL_API_URL, settings.MODEL_ID = "https://api.example.com/v1", "openai/gpt-oss-20b"
    analyses = iter([
        {"topic": "LEFT JOIN", "subject": "sql", "signal": "mistake", "mistake": "путает LEFT и INNER JOIN"},
        {"topic": "left join", "subject": "sql", "signal": "mistake", "mistake": "забывает про NULL справа"},
        {"topic": "LEFT JOIN", "subject": "sql", "signal": "understood", "mistake": ""},
    ])
    from learning import topics as batches
    monkeypatch.setattr(batches, "EVERY", 1)
    seen_prompts = []

    def handler(request):
        body = json.loads(request.content)
        if body.get("stream"):
            seen_prompts.append(body["messages"][0]["content"])
            return httpx.Response(200, content=sse(["Ответ"]))
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps({"items": [next(analyses)]}, ensure_ascii=False)}}]})

    mock_stream(monkeypatch, handler)
    c = client(); register(c)
    conv = post(c, "/api/conversations/").json()["conversation"]
    url = f"/api/conversations/{conv['id']}/messages/?stream=1"

    ev = read_events(post(c, url, {"content": "SELECT * FROM a INNER JOIN b — это же LEFT JOIN?"}))
    assert ev[-1]["type"] == "topic" and ev[-1]["topic"]["name"] == "LEFT JOIN" and ev[-1]["topic"]["status"] == "weak"
    read_events(post(c, url, {"content": "Ещё вопрос про LEFT JOIN"}))
    topics = c.get("/api/topics/").json()["topics"]
    assert len(topics) == 1 and topics[0]["mistakes"] == 2 and topics[0]["last_mistake"] == "забывает про NULL справа"
    # Следующий ответ модели уже знает про ошибку ученика
    read_events(post(c, url, {"content": "Теперь понял"}))
    assert "LEFT JOIN — забывает про NULL справа" in seen_prompts[-1]

    prog = c.get("/api/progress/").json()
    assert prog["topics"][0]["name"] == "LEFT JOIN"

    assert c.delete(f"/api/topics/{topics[0]['id']}/", HTTP_X_CSRFTOKEN=c.cookies["csrftoken"].value).status_code == 204
    assert c.get("/api/topics/").json()["topics"] == []


def test_topics_respect_auto_memory_and_clear(settings, monkeypatch):
    import httpx
    settings.MODEL_API_URL, settings.MODEL_ID = "https://api.example.com/v1", "openai/gpt-oss-20b"
    from learning import topics
    monkeypatch.setattr(topics, "EVERY", 1)
    calls, asked = [], []

    def handler(request):
        body = json.loads(request.content)
        calls.append(bool(body.get("stream")))
        asked.append(body["messages"][-1]["content"])
        if body.get("stream"):
            return httpx.Response(200, content=sse(["Ответ"]))
        return httpx.Response(200, json={"choices": [{"message": {"content": '{"items": [{"topic": "Дроби", "subject": "math", "signal": "mistake", "mistake": "сложил знаменатели"}]}'}}]})

    mock_stream(monkeypatch, handler)
    c = client(); register(c)
    csrf = {"HTTP_X_CSRFTOKEN": c.cookies["csrftoken"].value}
    conv = post(c, "/api/conversations/").json()["conversation"]
    read_events(post(c, f"/api/conversations/{conv['id']}/messages/?stream=1", {"content": "Как складывать дроби?"}))
    assert len(c.get("/api/topics/").json()["topics"]) == 1
    # «Очистить память» забывает и темы
    assert c.delete("/api/memory/", **csrf).status_code == 204
    assert c.get("/api/topics/").json()["topics"] == []
    # Запоминание выключено — тему не разбираем вовсе
    c.patch("/api/auth/me/", data=json.dumps({"auto_memory": False}), content_type="application/json", **csrf)
    calls.clear()
    read_events(post(c, f"/api/conversations/{conv['id']}/messages/?stream=1", {"content": "А вычитать?"}))
    assert calls == [True] and c.get("/api/topics/").json()["topics"] == []
    # Снова включили: вопросы, заданные без запоминания, в темы не попадают
    c.patch("/api/auth/me/", data=json.dumps({"auto_memory": True}), content_type="application/json", **csrf)
    calls.clear()
    read_events(post(c, f"/api/conversations/{conv['id']}/messages/?stream=1", {"content": "А умножать дроби?"}))
    assert calls == [True, False]
    assert "А вычитать?" not in asked[-1] and "А умножать дроби?" in asked[-1]


def test_clean_topic_rejects_junk():
    from learning.ai import clean_topic
    assert clean_topic({"topic": None}) is None
    assert clean_topic({"topic": "null"}) is None
    t = clean_topic({"topic": "  «Циклы for»  ", "subject": "hack", "signal": "weird", "mistake": "x"})
    assert t == {"topic": "Циклы for", "subject": "other", "signal": "asked", "mistake": ""}


# ---------- Вложения ----------
def upload(c, name, data, mime):
    from django.core.files.uploadedfile import SimpleUploadedFile
    return c.post("/api/upload/", {"file": SimpleUploadedFile(name, data, content_type=mime)},
                  HTTP_X_CSRFTOKEN=c.cookies["csrftoken"].value)


PNG = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
       b"\x00\x00\x00\rIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82")


def test_file_text_reaches_model_and_message(settings, monkeypatch):
    import httpx
    settings.MODEL_API_URL, settings.MODEL_ID = "https://api.example.com/v1", "openai/gpt-oss-20b"
    seen = []

    def handler(request):
        body = json.loads(request.content)
        if body.get("stream"):
            seen.append(body["messages"][-1]["content"])
            return httpx.Response(200, content=sse(["Ок"]))
        return httpx.Response(200, json={"choices": [{"message": {"content": "{}"}}]})

    mock_stream(monkeypatch, handler)
    c = client(); register(c)
    r = upload(c, "query.sql", "SELECT name FROM users;".encode(), "application/sql")
    assert r.status_code == 201
    att = r.json()["attachment"]
    assert att["kind"] == "file" and att["name"] == "query.sql"
    conv = post(c, "/api/conversations/").json()["conversation"]
    ev = read_events(post(c, f"/api/conversations/{conv['id']}/messages/?stream=1", {"content": "Что не так?", "attachments": [att["id"]]}))
    assert "SELECT name FROM users;" in seen[-1] and "[Файл «query.sql»]" in seen[-1]
    msgs = c.get(f"/api/conversations/{conv['id']}/messages/").json()["messages"]
    assert msgs[0]["attachments"][0]["name"] == "query.sql"
    # Чужое или уже использованное вложение прикрепить нельзя
    again = post(c, f"/api/conversations/{conv['id']}/messages/", {"content": "ещё", "attachments": [att["id"]]})
    assert again.status_code == 400


def test_photo_is_sent_to_vision_model_and_falls_back(settings, monkeypatch):
    import httpx
    from django.core.cache import cache
    settings.MODEL_API_URL, settings.MODEL_ID = "https://api.example.com/v1", "openai/gpt-oss-20b"
    settings.VISION_MODEL = "qwen/qwen3.8-27b"
    calls = []

    def handler(request):
        body = json.loads(request.content)
        if not body.get("stream"):
            return httpx.Response(200, json={"choices": [{"message": {"content": "{}"}}]})
        calls.append(body)
        if body["model"] == "qwen/qwen3.8-27b" and len(calls) == 1:
            return httpx.Response(200, content=sse(["Вижу фото"]))
        if isinstance(body["messages"][-1]["content"], list):
            return httpx.Response(400, json={"error": {"message": "image input not supported"}})
        return httpx.Response(200, content=sse(["Не вижу фото"]))

    mock_stream(monkeypatch, handler)
    c = client(); register(c)
    att = upload(c, "photo.png", PNG, "image/png").json()["attachment"]
    assert att["kind"] == "image"
    assert c.get(f"/api/attachments/{att['id']}/").content == PNG  # владелец видит своё фото
    conv = post(c, "/api/conversations/").json()["conversation"]
    url = f"/api/conversations/{conv['id']}/messages/?stream=1"
    done = next(e for e in read_events(post(c, url, {"attachments": [att["id"]]})) if e["type"] == "done")
    assert done["assistant_message"]["content"] == "Вижу фото"
    parts = calls[0]["messages"][-1]["content"]
    assert parts[1]["image_url"]["url"].startswith("data:image/png;base64,")
    # Модель перестала принимать фото — отвечаем без него и честно об этом говорим
    att2 = upload(c, "photo2.png", PNG, "image/png").json()["attachment"]
    done = next(e for e in read_events(post(c, url, {"content": "А это?", "attachments": [att2["id"]]})) if e["type"] == "done")
    assert done["assistant_message"]["content"] == "Не вижу фото"
    assert "посмотреть его сейчас не получилось" in calls[-1]["messages"][-1]["content"]
    assert cache.get("viggo:vision-off:qwen/qwen3.8-27b") is None  # одна неудача не выключает зрение на час
    # Чужое фото недоступно
    other = client(); register(other, email="other@example.com")
    assert other.get(f"/api/attachments/{att['id']}/").status_code == 404


def test_voice_becomes_text(settings, monkeypatch):
    from learning import ai
    settings.MODEL_API_URL = "https://api.example.com/v1"
    got = {}

    def fake_post(url, headers=None, timeout=None, files=None, data=None, **kw):
        got.update(url=url, model=data["model"], ctype=(headers or {}).get("Content-Type"), mime=files["file"][2])
        return FakeResp(200, {"text": " Что такое JOIN? "})

    monkeypatch.setattr(ai.requests, "post", fake_post)
    c = client(); register(c)
    r = upload(c, "voice.webm", b"\x1aE\xdf\xa3fake", "audio/webm;codecs=opus")
    assert r.status_code == 200 and r.json() == {"transcript": "Что такое JOIN?"}
    assert got["url"].endswith("/audio/transcriptions") and got["model"] == "whisper-large-v3-turbo"
    assert got["ctype"] is None and got["mime"] == "audio/webm"  # без JSON-заголовка: иначе Groq отвечает invalid_multipart_form


def test_upload_rejects_bad_files():
    c = client(); register(c)
    assert upload(c, "virus.exe", b"MZ", "application/x-msdownload").status_code == 415
    assert upload(c, "fake.png", b"not an image", "image/png").status_code == 415
    big = upload(c, "big.txt", b"x" * (4 * 1024 * 1024 + 10), "text/plain")
    assert big.status_code == 413


# ---------- Восстановление пароля ----------
def test_password_reset_by_email_code(settings):
    import re as _re
    from django.core import mail
    settings.EMAIL_READY = True
    c = client(); register(c)
    anon = Client()
    r = anon.post("/api/auth/reset/request/", data=json.dumps({"email": "amir@example.com"}), content_type="application/json",
                  HTTP_X_VIGGO_CLIENT="app")
    assert r.status_code == 200 and len(mail.outbox) == 1
    code = _re.search(r"\b(\d{6})\b", mail.outbox[0].body).group(1)
    # Неизвестный email — тот же ответ, письма нет
    r = anon.post("/api/auth/reset/request/", data=json.dumps({"email": "nobody@example.com"}), content_type="application/json",
                  HTTP_X_VIGGO_CLIENT="app")
    assert r.status_code == 200 and len(mail.outbox) == 1

    def confirm(code_, pwd="NewSup3rPass!x"):
        return anon.post("/api/auth/reset/confirm/", data=json.dumps({"email": "amir@example.com", "code": code_, "new_password": pwd}),
                         content_type="application/json", HTTP_X_VIGGO_CLIENT="app")
    import time
    time.sleep(1.1)  # отметка отзыва входов — с точностью до секунды
    assert confirm("000000" if code != "000000" else "111111").status_code == 400
    ok = confirm(code)
    assert ok.status_code == 200 and ok.json()["access"]
    assert confirm(code).status_code == 400  # код одноразовый
    assert c.get("/api/auth/me/").status_code == 401  # старый вход закрыт


def test_password_reset_off_without_mail(settings):
    settings.EMAIL_READY = False
    r = Client().post("/api/auth/reset/request/", data=json.dumps({"email": "a@b.c"}), content_type="application/json",
                      HTTP_X_VIGGO_CLIENT="app")
    assert r.status_code == 503 and "Telegram" in r.json()["error"]


def test_viggo_knows_its_creator(settings):
    from accounts.models import User
    from learning import ai
    settings.VIGGO_CREATOR = "Мухаммадамин"
    u = User(name="Ани", email="a@b.c")
    prompt = ai.build_system_prompt(u, [])
    assert "создал Мухаммадамин" in prompt and "Не называй своим создателем OpenAI" in prompt


def test_emergency_password_reset_command(monkeypatch):
    from django.core.management import call_command
    c = client(); register(c)
    import time
    time.sleep(1.1)  # отметка отзыва входов — с точностью до секунды
    monkeypatch.setenv("VIGGO_RESET_EMAIL", "AMIR@example.com")
    monkeypatch.setenv("VIGGO_RESET_PASSWORD", "Fresh-Pass-2026!")
    call_command("viggo_reset_password")
    r = post(client(), "/api/auth/login/", {"email": "amir@example.com", "password": "Fresh-Pass-2026!"})
    assert r.status_code == 200
    assert c.get("/api/auth/me/").status_code == 401  # старые входы закрыты


def test_logout_others_keeps_this_device():
    import time
    a = client(); register(a)
    b = client(); post(b, "/api/auth/login/", {"email": "amir@example.com", "password": PASSWORD})
    time.sleep(1.1)
    r = app_call(Client(), "post", "/api/auth/logout-others/", {}, token=app_call(Client(), "post", "/api/auth/login/",
                 {"email": "amir@example.com", "password": PASSWORD}).json()["access"])
    assert r.status_code == 200 and r.json()["access"]
    assert app_call(Client(), "get", "/api/auth/me/", token=r.json()["access"]).status_code == 200
    assert b.get("/api/auth/me/").status_code == 401


def test_app_version_endpoint(monkeypatch):
    import pages.views as pv
    monkeypatch.setattr(pv, "latest_release", lambda: {"version": "app-v12", "android": {"url": "https://x/a.apk"}})
    d = Client().get("/api/app/version/").json()
    assert d["build"] == 12 and d["android"] == "https://x/a.apk"


# ---------- Оценки ответов и набор для обучения ----------
def make_dialog(user_email="amir@example.com"):
    from accounts.models import User
    from learning.models import Conversation, Message
    u = User.objects.get(email=user_email)
    conv = Conversation.objects.create(user=u, title="SQL")
    Message.objects.create(conversation=conv, role="user", content="Привет, я Амир, почта amir@example.com, тел +992 93 123 45 67")
    Message.objects.create(conversation=conv, role="assistant", content="Привет, Амир! Чем помочь?")
    Message.objects.create(conversation=conv, role="user", content="Что делает GROUP BY? Пиши @Mansch1k")
    a = Message.objects.create(conversation=conv, role="assistant", content="GROUP BY собирает строки в группы, Амир.")
    return conv, a


def test_rate_answer_owner_only():
    c = client(); register(c)
    conv, a = make_dialog()
    r = post(c, f"/api/messages/{a.id}/rate/", {"value": 1})
    assert r.status_code == 200 and r.json()["rating"] == 1
    assert c.get(f"/api/conversations/{conv.id}/messages/").json()["messages"][-1]["rating"] == 1
    assert post(c, f"/api/messages/{a.id}/rate/", {"value": 5}).status_code == 400
    other = client(); register(other, "o@example.com", "Ола")
    assert post(other, f"/api/messages/{a.id}/rate/", {"value": -1}).status_code == 404
    user_msg = conv.messages.filter(role="user").first()
    assert post(c, f"/api/messages/{user_msg.id}/rate/", {"value": 1}).status_code == 404


def test_training_export_is_anonymized_and_owner_only(settings):
    settings.VIGGO_OWNER_EMAILS = {"boss@example.com"}
    c = client(); register(c)
    conv, a = make_dialog()
    post(c, f"/api/messages/{a.id}/rate/", {"value": 1})
    assert c.get("/api/auth/me/").json()["user"]["is_owner"] is False
    assert post(c, "/api/training/link/").status_code == 403
    assert c.get("/api/training/stats/").status_code == 403

    boss = client(); register(boss, "boss@example.com", "Босс")
    assert boss.get("/api/auth/me/").json()["user"]["is_owner"] is True
    st = boss.get("/api/training/stats/").json()
    assert st["good"] == 1 and st["ready"] is False
    url = post(boss, "/api/training/link/").json()["url"]
    path = url.split("testserver", 1)[1]
    r = Client().get(path)  # открывается в браузере без входа
    assert r.status_code == 200 and "attachment" in r["Content-Disposition"]
    rows = [json.loads(x) for x in r.content.decode().splitlines()]
    assert len(rows) == 1
    msgs = rows[0]["messages"]
    assert [m["role"] for m in msgs] == ["system", "user", "assistant", "user", "assistant"]
    text = json.dumps(msgs, ensure_ascii=False)
    assert "amir@example.com" not in text and "Амир" not in text and "123 45 67" not in text and "@Mansch1k" not in text
    assert "[имя]" in text and "[email]" in text and "[телефон]" in text and "[ник]" in text
    assert "GROUP BY" in msgs[-1]["content"]
    assert Client().get("/api/training/export/?t=bad").status_code == 403


def test_who_are_you_is_not_about_creator(settings):
    from learning import ai
    from accounts.models import User
    u = User(name="Амир")
    p = ai.build_system_prompt(u, [])
    assert "«кто ты?»" in p and "Создателя в этом ответе не упоминай" in p
    assert "\\[" in p and "«ты»" in p


def test_creator_story_is_public_only(settings):
    from learning import ai
    from accounts.models import User
    settings.VIGGO_CREATOR_ABOUT = "Публичное описание."
    p = ai.build_system_prompt(User(name="Амир"), [])
    assert "Публичное описание." in p and "ничего о нём не придумывай" in p


def test_rated_examples_survive_chat_deletion(settings):
    settings.VIGGO_OWNER_EMAILS = {"amir@example.com"}
    c = client(); register(c)
    conv, a = make_dialog()
    post(c, f"/api/messages/{a.id}/rate/", {"value": 1})
    post(c, f"/api/conversations/{conv.id}/", method="delete")
    from learning.models import Conversation
    assert not Conversation.objects.filter(pk=conv.id).exists()
    st = c.get("/api/training/stats/").json()
    assert st["good"] == 1
    url = post(c, "/api/training/link/").json()["url"].split("testserver", 1)[1]
    rows = Client().get(url).content.decode().splitlines()
    assert len(rows) == 1 and "GROUP BY" in rows[0] and "Амир" not in rows[0]


def test_unrating_removes_example():
    c = client(); register(c)
    conv, a = make_dialog()
    post(c, f"/api/messages/{a.id}/rate/", {"value": 1})
    from learning.models import TrainingExample
    assert TrainingExample.objects.count() == 1
    post(c, f"/api/messages/{a.id}/rate/", {"value": 0})
    assert TrainingExample.objects.count() == 0


# ---------- Вход через Google ----------
def _google_settings(settings):
    settings.GOOGLE_CLIENT_ID = "cid.apps.googleusercontent.com"
    settings.GOOGLE_CLIENT_SECRET = "secret"


def _id_token(**claims):
    import base64 as b64
    body = {"aud": "cid.apps.googleusercontent.com", "iss": "https://accounts.google.com", "email_verified": True, **claims}
    enc = lambda d: b64.urlsafe_b64encode(json.dumps(d).encode()).decode().rstrip("=")
    return enc({"alg": "RS256"}) + "." + enc(body) + ".sig"


def _google_login(settings, monkeypatch, email="new@gmail.com", name="Нодира"):
    import hashlib
    from accounts import google
    _google_settings(settings)
    app = client()
    verifier = "v" * 40
    r = app.post("/api/auth/google/start/", {"verifier_hash": hashlib.sha256(verifier.encode()).hexdigest()},
                 content_type="application/json", HTTP_X_VIGGO_CLIENT="app")
    assert r.status_code == 200
    state = r.json()["state"]
    assert app.post("/api/auth/google/poll/", {"state": state, "verifier": verifier}, content_type="application/json",
                    HTTP_X_VIGGO_CLIENT="app").status_code == 202
    browser = Client()
    go = browser.get(r.json()["url"].split("testserver", 1)[1])
    assert go.status_code == 302 and "accounts.google.com" in go["Location"] and state in go["Location"]

    class Resp:
        def raise_for_status(self): pass
        def json(self): return {"id_token": _id_token(email=email, given_name=name)}
    monkeypatch.setattr(google.requests, "post", lambda *a, **k: Resp())
    cb = browser.get(f"/api/auth/google/callback/?state={state}&code=abc")
    assert cb.status_code == 200 and "Готово" in cb.content.decode()
    # чужой секрет не подходит
    assert app.post("/api/auth/google/poll/", {"state": state, "verifier": "x" * 40}, content_type="application/json",
                    HTTP_X_VIGGO_CLIENT="app").status_code == 403
    done = app.post("/api/auth/google/poll/", {"state": state, "verifier": verifier}, content_type="application/json",
                    HTTP_X_VIGGO_CLIENT="app")
    assert done.status_code == 200 and done.json()["access"] and done.json()["refresh"]
    # второй раз вход не выдаётся
    assert app.post("/api/auth/google/poll/", {"state": state, "verifier": verifier}, content_type="application/json",
                    HTTP_X_VIGGO_CLIENT="app").status_code == 410
    return done.json()


def test_google_creates_passwordless_account(settings, monkeypatch):
    data = _google_login(settings, monkeypatch)
    assert data["created"] is True and data["user"]["email"] == "new@gmail.com"
    assert data["user"]["name"] == "Нодира" and data["user"]["has_password"] is False
    from accounts.models import User
    u = User.objects.get(email="new@gmail.com")
    assert not u.has_usable_password()
    # пароль можно задать без текущего
    h = {"HTTP_AUTHORIZATION": "Bearer " + data["access"]}
    r = Client().post("/api/auth/password/", {"new_password": "Новый-пароль-2026"}, content_type="application/json", **h)
    assert r.status_code == 200
    u.refresh_from_db()
    assert u.check_password("Новый-пароль-2026")


def test_google_logs_into_existing_account(settings, monkeypatch):
    c = client(); register(c)
    data = _google_login(settings, monkeypatch, email="AMIR@example.com")
    assert data["created"] is False and data["user"]["email"] == "amir@example.com"


def test_google_hidden_until_configured(settings):
    settings.GOOGLE_CLIENT_ID = ""
    assert Client().get("/api/app/version/").json()["google"] is False
    r = Client().post("/api/auth/google/start/", {"verifier_hash": "a" * 64}, content_type="application/json", HTTP_X_VIGGO_CLIENT="app")
    assert r.status_code == 503
    _google_settings(settings)
    assert Client().get("/api/app/version/").json()["google"] is True


def test_google_rejects_unverified_email(settings, monkeypatch):
    import hashlib
    from accounts import google
    _google_settings(settings)
    app = client()
    r = app.post("/api/auth/google/start/", {"verifier_hash": hashlib.sha256(b"vv").hexdigest()}, content_type="application/json", HTTP_X_VIGGO_CLIENT="app")
    state = r.json()["state"]

    class Resp:
        def raise_for_status(self): pass
        def json(self): return {"id_token": _id_token(email="x@gmail.com", email_verified=False)}
    monkeypatch.setattr(google.requests, "post", lambda *a, **k: Resp())
    Client().get(f"/api/auth/google/callback/?state={state}&code=abc")
    from accounts.models import User
    assert not User.objects.filter(email="x@gmail.com").exists()
    p = app.post("/api/auth/google/poll/", {"state": state, "verifier": "vv"}, content_type="application/json", HTTP_X_VIGGO_CLIENT="app")
    assert p.status_code == 400


# ---------- Google на Android: окно выбора аккаунта в приложении ----------
VERIFIER = "v" * 40


@pytest.fixture
def google_app(settings, monkeypatch):
    """Настоящие подписанные токены: ключ Google подменён своим."""
    import hashlib
    import time
    import jwt
    from cryptography.hazmat.primitives.asymmetric import rsa
    from accounts import google
    _google_settings(settings)
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    monkeypatch.setattr(google._keys, "get_signing_key_from_jwt", lambda t: type("K", (), {"key": key.public_key()}))
    app = client()
    r = app.post("/api/auth/google/start/", {"verifier_hash": hashlib.sha256(VERIFIER.encode()).hexdigest()},
                 content_type="application/json", HTTP_X_VIGGO_CLIENT="app")
    state = r.json()["state"]

    def send(signer=key, verifier=VERIFIER, **claims):
        now = int(time.time())
        body = {"aud": "cid.apps.googleusercontent.com", "iss": "https://accounts.google.com", "email_verified": True,
                "email": "phone@gmail.com", "given_name": "Фируз", "iat": now, "exp": now + 3600, "nonce": state, **claims}
        return app.post("/api/auth/google/token/", {"state": state, "verifier": verifier, "id_token": jwt.encode(body, signer, "RS256")},
                        content_type="application/json", HTTP_X_VIGGO_CLIENT="app")
    send.rsa = rsa
    return send


def test_google_android_signs_in_once(google_app):
    r = google_app()
    assert r.status_code == 200 and r.json()["created"] is True
    assert r.json()["access"] and r.json()["refresh"] and r.json()["user"]["email"] == "phone@gmail.com"
    assert google_app().status_code == 410  # тот же код второй раз не подходит


@pytest.mark.parametrize("bad", [
    {"aud": "other.apps.googleusercontent.com"}, {"iss": "https://evil.example"}, {"nonce": "чужой"}, {"nonce": None},
    {"exp": 1000}, {"email_verified": False}, {"email": ""},
])
def test_google_android_rejects_bad_token(google_app, bad):
    assert google_app(**bad).status_code == 400
    from accounts.models import User
    assert not User.objects.exists()


def test_google_android_rejects_foreign_signature_and_secret(google_app):
    stranger = google_app.rsa.generate_private_key(public_exponent=65537, key_size=2048)
    assert google_app(signer=stranger).status_code == 400
    assert google_app(verifier="x" * 40).status_code == 403
    assert google_app().status_code == 200


def test_google_android_switch(settings):
    _google_settings(settings)
    settings.GOOGLE_ANDROID = False
    assert Client().get("/api/app/version/").json()["google_android"] == ""
    settings.GOOGLE_ANDROID = True
    assert Client().get("/api/app/version/").json()["google_android"] == "cid.apps.googleusercontent.com"


def test_photo_survives_reasoning_param_error(settings, monkeypatch):
    """Раньше 400 из-за параметров рассуждения выключал зрение на час — теперь повторяем запрос без них."""
    import httpx
    settings.MODEL_API_URL, settings.MODEL_ID = "https://api.example.com/v1", "openai/gpt-oss-20b"
    settings.VISION_MODEL = "qwen/qwen3.8-27b"
    calls = []

    def handler(request):
        body = json.loads(request.content)
        if not body.get("stream"):
            return httpx.Response(200, json={"choices": [{"message": {"content": "{}"}}]})
        calls.append(body)
        if "reasoning_effort" in body and isinstance(body["messages"][-1]["content"], list):
            return httpx.Response(400, json={"error": {"message": "reasoning_effort is not supported", "code": "invalid_request"}})
        return httpx.Response(200, content=sse(["Красный квадрат"]))

    mock_stream(monkeypatch, handler)
    c = client(); register(c)
    att = upload(c, "photo.png", PNG, "image/png").json()["attachment"]
    conv = post(c, "/api/conversations/").json()["conversation"]
    done = next(e for e in read_events(post(c, f"/api/conversations/{conv['id']}/messages/?stream=1", {"attachments": [att["id"]]})) if e["type"] == "done")
    assert done["assistant_message"]["content"] == "Красный квадрат"
    assert isinstance(calls[-1]["messages"][-1]["content"], list) and "reasoning_effort" not in calls[-1]


# ---------- Лимиты на 24 часа и неделю ----------
def test_limits_block_and_recover(settings, monkeypatch):
    from datetime import timedelta
    from django.utils import timezone
    from accounts.models import User
    from learning.models import Usage
    settings.LIMIT_DAY_TOKENS, settings.LIMIT_WEEK_TOKENS = 1000, 3000
    settings.VIGGO_OWNER_EMAILS = set()
    c = client(); register(c)
    u = User.objects.get(email="amir@example.com")
    st = c.get("/api/usage/").json()
    assert st["day"]["percent"] == 0 and st["unlimited"] is False
    Usage.objects.create(user=u, tokens=600)
    old = Usage.objects.create(user=u, tokens=500)
    Usage.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(hours=20))
    st = c.get("/api/usage/").json()
    assert st["day"]["percent"] == 100 and st["day"]["reached"] is True
    conv = post(c, "/api/conversations/").json()["conversation"]
    r = post(c, f"/api/conversations/{conv['id']}/messages/", {"content": "Что такое SQL?"})
    assert r.status_code == 429 and r.json()["code"] == "limit" and r.json()["window"] == "day"
    assert conv_messages(c, conv["id"]) == 0  # вопрос не сохранился
    # освободится, когда старая запись выйдет из окна: через ~4 часа
    reset = timezone.datetime.fromisoformat(r.json()["reset_at"])
    assert timedelta(hours=3) < reset - timezone.now() < timedelta(hours=5)
    # прошло больше суток — снова можно
    Usage.objects.update(created_at=timezone.now() - timedelta(hours=25))
    assert c.get("/api/usage/").json()["day"]["reached"] is False
    assert c.get("/api/usage/").json()["week"]["percent"] == 37


def test_answers_spend_limit(settings, monkeypatch):
    settings.MODEL_API_URL = ""
    settings.VIGGO_OWNER_EMAILS = set()
    c = client(); register(c)
    from learning import ai
    monkeypatch.setattr(ai, "ask_model", lambda *a, **k: ("SQL — язык запросов.", "m"))
    conv = post(c, "/api/conversations/").json()["conversation"]
    assert post(c, f"/api/conversations/{conv['id']}/messages/", {"content": "Что такое SQL?"}).status_code == 201
    assert c.get("/api/usage/").json()["day"]["used"] > 0


def test_owner_has_no_limits(settings):
    from learning.models import Usage
    from accounts.models import User
    settings.LIMIT_DAY_TOKENS = 10
    settings.VIGGO_OWNER_EMAILS = {"amir@example.com"}
    c = client(); register(c)
    Usage.objects.create(user=User.objects.get(email="amir@example.com"), tokens=500)
    assert c.get("/api/usage/").json()["unlimited"] is True
    conv = post(c, "/api/conversations/").json()["conversation"]
    assert post(c, f"/api/conversations/{conv['id']}/messages/", {"content": "Привет"}).status_code == 201


def test_tester_has_no_limits_and_no_owner_rights(settings):
    from learning.models import Usage
    from accounts.models import User
    settings.LIMIT_DAY_TOKENS = 10
    settings.VIGGO_OWNER_EMAILS = set()
    settings.VIGGO_UNLIMITED_EMAILS = {"amir@example.com"}
    c = client(); register(c)
    Usage.objects.create(user=User.objects.get(email="amir@example.com"), tokens=500)
    assert c.get("/api/usage/").json()["unlimited"] is True
    conv = post(c, "/api/conversations/").json()["conversation"]
    assert post(c, f"/api/conversations/{conv['id']}/messages/", {"content": "Привет"}).status_code == 201
    # статистика и данные для обучения ему не видны
    assert c.get("/api/auth/me/").json()["user"]["is_owner"] is False
    assert c.get("/api/owner/stats/").status_code == 403
    assert c.get("/api/training/stats/").status_code == 403


def conv_messages(c, cid):
    return len(c.get(f"/api/conversations/{cid}/messages/").json()["messages"])


# ---------- Память: только важное ----------
def test_memory_keeps_only_important(settings):
    from accounts.models import User
    from learning.models import TopicProgress
    from learning.views import record_topic, remember
    c = client(); register(c)
    u = User.objects.get(email="amir@example.com")
    # разовый вопрос не попадает в прогресс и подсказку
    record_topic(u, {"topic": "Массивы", "subject": "programming", "signal": "asked", "mistake": ""})
    assert c.get("/api/topics/").json()["topics"] == []
    # ошибка — важно, запоминаем сразу
    record_topic(u, {"topic": "Рекурсия", "subject": "programming", "signal": "mistake", "mistake": "нет базового случая"})
    # тема, о которой спрашивают третий раз, тоже становится важной
    for _ in range(2):
        record_topic(u, {"topic": "Массивы", "subject": "programming", "signal": "asked", "mistake": ""})
    names = sorted(t["name"] for t in c.get("/api/topics/").json()["topics"])
    assert names == ["Массивы", "Рекурсия"]
    assert TopicProgress.objects.filter(user=u).count() == 2
    # о себе — запоминаем; условие задачи и код — нет
    assert remember(u, "Меня зовут Амир, мне сложно понять рекурсию")
    assert remember(u, "Дана строка чисел. Я учу программирование, напиши функцию sum(a, b)") == []
    assert remember(u, "def f(x):\n    return x * 2  # я учу Python") == []


# ---------- Плагины-инструменты: поиск в интернете и вычисления ----------
def test_web_plugin_adds_search_tool_and_falls_back(settings, monkeypatch):
    import httpx
    settings.MODEL_API_URL, settings.MODEL_ID = "https://api.example.com/v1", "openai/gpt-oss-20b"
    calls = []

    def handler(request):
        body = json.loads(request.content)
        if not body.get("stream"):
            return httpx.Response(200, json={"choices": [{"message": {"content": "{}"}}]})
        calls.append(body)
        if body.get("tools") and len(calls) == 1:
            return httpx.Response(400, json={"error": {"message": "tools not available"}})
        return httpx.Response(200, content=sse(["Курс сегодня 【3†L1-L2】 такой."]))

    mock_stream(monkeypatch, handler)
    c = client(); register(c)
    conv = post(c, "/api/conversations/").json()["conversation"]
    events = read_events(post(c, f"/api/conversations/{conv['id']}/messages/?stream=1", {"content": "Какой сейчас курс доллара?", "plugins": ["web", "code"]}))
    done = next(e for e in events if e["type"] == "done")
    assert calls[0]["tools"] == [{"type": "browser_search"}, {"type": "code_interpreter"}]
    assert "tools" not in calls[1]  # провайдер не принял инструменты — ответили без них
    assert "【" not in done["assistant_message"]["content"]
    assert "Поиск в интернете" in calls[0]["messages"][0]["content"]
    # без включённых плагинов инструментов нет
    calls.clear()
    read_events(post(c, f"/api/conversations/{conv['id']}/messages/?stream=1", {"content": "Что такое SQL?"}))
    assert "tools" not in calls[0]


def test_creator_answer_is_first_person():
    from learning import ai
    from accounts.models import User
    p = ai.build_system_prompt(User(name="Амир"), [])
    assert "«Меня создал" in p and "не «тебя создал»" in p


def test_owner_stats_are_numbers_and_owner_only(settings):
    settings.VIGGO_OWNER_EMAILS = {"boss@example.com"}
    c = client(); register(c)
    make_dialog()
    assert c.get("/api/owner/stats/").status_code == 403
    assert Client().get("/api/owner/stats/").status_code in (401, 403)
    boss = client(); register(boss, "boss@example.com", "Босс")
    st = boss.get("/api/owner/stats/").json()
    assert all(isinstance(v, int) for v in st.values())
    assert st["users"] == st["new_week"] == 2
    assert st["asked"] == st["active_day"] == st["active_week"] == 1
    assert st["questions"] == st["questions_week"] == 2
