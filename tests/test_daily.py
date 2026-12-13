"""Задача дня: текст для уведомления и диалог с задачей по слабой теме."""
import pytest

from learning import ai, daily
from learning.models import Conversation, TopicProgress
from tests.test_app import client, post, register

pytestmark = pytest.mark.django_db

URL = "/api/daily/"


def onboarded(subject="sql"):
    c = client(); register(c)
    post(c, "/api/onboarding/", {"subject": subject, "level": "beginner", "goal": "school"})
    return c


def topic(user, name, asked=3, understood=0, mistakes=2, last_mistake=""):
    return TopicProgress.objects.create(user=user, key=name.lower(), name=name, subject="sql", asked=asked,
                                        understood=understood, mistakes=mistakes, last_mistake=last_mistake)


def user_of(c):
    from accounts.models import User
    return User.objects.get(email=c.get("/api/auth/me/").json()["user"]["email"])


def test_needs_login():
    c = client()
    assert c.get(URL).status_code in (401, 403)
    assert post(c, URL).status_code in (401, 403)


def test_new_user_is_sent_to_onboarding_not_given_a_task():
    c = client(); register(c)
    d = c.get(URL).json()
    assert d["title"] == "Задача дня от Viggo" and "три вопроса" in d["text"]
    assert post(c, URL).status_code == 409
    assert c.get("/api/auth/me/").json()["user"]["needs_onboarding"] is True


def test_weak_topic_goes_first_and_shows_in_notification():
    c = onboarded()
    u = user_of(c)
    topic(u, "Подзапросы", understood=2, mistakes=0)  # понимает
    topic(u, "JOIN", last_mistake="путает LEFT JOIN и INNER JOIN")
    d = c.get(URL + "?tz=Asia/Dushanbe").json()
    assert d["topic"] == "JOIN" and "«JOIN»" in d["text"] and "ошибки" in d["text"]
    assert d["conversation"] is None
    # В уведомлении нет имени и личных данных: его видно на экране блокировки
    assert "Амир" not in d["text"]


def test_task_without_model_uses_ready_text_and_is_one_per_day():
    c = onboarded()
    topic(user_of(c), "JOIN", last_mistake="путает LEFT JOIN и INNER JOIN")
    r = post(c, URL, {"tz": "Asia/Dushanbe"})
    assert r.status_code == 201 and r.json()["created"] is True
    conv = r.json()["conversation"]
    assert conv["title"] == "Задача дня: JOIN" and conv["subject"] == "sql"
    msgs = c.get(f"/api/conversations/{conv['id']}/messages/").json()["messages"]
    assert len(msgs) == 1 and msgs[0]["role"] == "assistant" and msgs[0]["first_task"] is True
    text = msgs[0]["content"]
    assert "### Задача дня" in text and "путает LEFT JOIN" in text and "Амир" in text
    # Второй раз за день — тот же диалог
    again = post(c, URL, {"tz": "Asia/Dushanbe"})
    assert again.status_code == 200 and again.json()["conversation"]["id"] == conv["id"]
    assert c.get(URL + "?tz=Asia/Dushanbe").json()["conversation"] == conv["id"]
    # Задачу нельзя оценить и перегенерировать
    assert post(c, f"/api/messages/{msgs[0]['id']}/rate/", {"value": 1}).status_code == 404
    assert post(c, f"/api/conversations/{conv['id']}/regenerate/").status_code == 400


def test_model_writes_task_for_weak_topic_and_counts_toward_limit(monkeypatch):
    c = onboarded()
    topic(user_of(c), "JOIN", last_mistake="путает LEFT JOIN и INNER JOIN")
    seen = {}

    def fake(system, history):
        seen["system"], seen["history"] = system, history
        return "Есть таблицы `a` и `b`. Выведи все строки `a`, даже без пары в `b`.", "test-model"

    monkeypatch.setattr(ai, "ask_model", fake)
    conv = post(c, URL, {"tz": "UTC"}).json()["conversation"]
    text = c.get(f"/api/conversations/{conv['id']}/messages/").json()["messages"][0]["content"]
    assert "Выведи все строки `a`" in text and "### Задача дня" in text
    assert "JOIN" in seen["history"][0]["content"] and "путает LEFT JOIN" in seen["history"][0]["content"]
    from learning.models import Usage
    assert Usage.objects.filter(user=user_of(c)).exists()


def test_without_topics_uses_chosen_subject_task():
    c = onboarded("math")
    d = c.get(URL).json()
    assert d["topic"] is None and d["text"].startswith("Математика")
    conv = post(c, URL).json()["conversation"]
    assert conv["title"] == "Задача дня: Математика" and conv["subject"] == "math"
    text = c.get(f"/api/conversations/{conv['id']}/messages/").json()["messages"][0]["content"]
    assert "3x + 7 = 22" in text


def test_studied_today_flag():
    c = onboarded()
    assert c.get(URL).json()["studied_today"] is False
    conv = post(c, "/api/conversations/").json()["conversation"]
    post(c, f"/api/conversations/{conv['id']}/messages/", {"content": "Что такое JOIN?"})
    assert c.get(URL).json()["studied_today"] is True


def test_topic_order_prefers_weak_then_least_recent():
    c = onboarded()
    u = user_of(c)
    learning = topic(u, "Индексы", mistakes=0)
    old_weak = topic(u, "JOIN")
    new_weak = topic(u, "GROUP BY")
    TopicProgress.objects.filter(pk=new_weak.pk).update(updated_at=old_weak.updated_at.replace(year=2030))
    assert daily.pick_topic(u).name == "JOIN"
    TopicProgress.objects.filter(user=u).exclude(pk=learning.pk).delete()
    assert daily.pick_topic(u).name == "Индексы"
    assert Conversation.objects.filter(user=u).count() == 1  # только первая задача
