"""Первый запуск: три вопроса и первая задача."""
import pytest

from learning import onboarding
from tests.test_app import client, post, register

pytestmark = pytest.mark.django_db

URL = "/api/onboarding/"


def test_new_user_needs_onboarding_and_gets_first_task():
    c = client()
    assert register(c).json()["user"]["needs_onboarding"] is True
    r = post(c, URL, {"subject": "sql", "level": "intermediate", "goal": "exam"})
    assert r.status_code == 201
    d = r.json()
    assert d["user"]["needs_onboarding"] is False
    assert d["user"]["level"] == "intermediate" and d["user"]["goals"] == "Подготовиться к экзамену"
    conv = d["conversation"]
    assert conv["subject"] == "sql" and conv["title"] == "Первая задача: SQL и базы данных"
    msgs = c.get(f"/api/conversations/{conv['id']}/messages/").json()["messages"]
    assert len(msgs) == 1 and msgs[0]["role"] == "assistant" and msgs[0]["first_task"] is True
    assert "grades" in msgs[0]["content"] and "Амир" in msgs[0]["content"]
    facts = [f["text"] for f in c.get("/api/memory/").json()["facts"]]
    assert facts == ["Изучает: SQL и базы данных"]
    assert c.get("/api/auth/me/").json()["user"]["needs_onboarding"] is False
    # Второй раз не проходится
    assert post(c, URL, {"subject": "math", "level": "beginner", "goal": "school"}).status_code == 409


def test_onboarding_validates_and_needs_login():
    assert post(client(), URL, {"subject": "sql", "level": "beginner", "goal": "exam"}).status_code in (401, 403)
    c = client(); register(c)
    assert post(c, URL, {"subject": "алхимия", "level": "beginner", "goal": "exam"}).status_code == 400
    assert post(c, URL, {"subject": "sql", "level": "guru", "goal": "exam"}).status_code == 400
    assert post(c, URL, {"subject": "sql", "level": "beginner"}).status_code == 400


def test_user_with_messages_skips_onboarding():
    c = client(); register(c)
    conv = post(c, "/api/conversations/").json()["conversation"]
    post(c, f"/api/conversations/{conv['id']}/messages/", {"content": "Объясни циклы"})
    assert c.get("/api/auth/me/").json()["user"]["needs_onboarding"] is False
    assert post(c, URL, {"subject": "python", "level": "beginner", "goal": "work"}).status_code == 409


def test_other_subject_asks_instead_of_task_and_keeps_own_goals():
    c = client(); register(c)
    post(c, "/api/auth/me/", {"goals": "Сдать ЕНТ"}, method="patch")
    d = post(c, URL, {"subject": "other", "level": "advanced", "goal": "interest"}).json()
    assert d["user"]["goals"] == "Сдать ЕНТ" and d["user"]["level"] == "advanced"
    assert d["conversation"]["subject"] == "" and d["conversation"]["title"] == "Первая задача"
    msg = c.get(f"/api/conversations/{d['conversation']['id']}/messages/").json()["messages"][0]
    assert "что ты сейчас изучаешь" in msg["content"]
    assert c.get("/api/memory/").json()["facts"] == []


def test_first_task_is_not_rated_or_regenerated_but_reaches_model():
    c = client(); register(c)
    conv = post(c, URL, {"subject": "math", "level": "beginner", "goal": "school"}).json()["conversation"]
    task = c.get(f"/api/conversations/{conv['id']}/messages/").json()["messages"][0]
    assert post(c, f"/api/messages/{task['id']}/rate/", {"value": 1}).status_code == 404
    assert post(c, f"/api/conversations/{conv['id']}/regenerate/").status_code == 400
    assert len(c.get(f"/api/conversations/{conv['id']}/messages/").json()["messages"]) == 1
    # Ответ ученика: задача остаётся в истории, которую видит модель
    r = post(c, f"/api/conversations/{conv['id']}/messages/", {"content": "x = 5"})
    assert r.status_code == 201
    from learning.models import Conversation
    from learning.views import context_for
    db_conv = Conversation.objects.get(pk=conv["id"])
    _, history = context_for(db_conv, db_conv.user)
    assert history[0]["role"] == "assistant" and "3x + 7 = 22" in str(history[0]["content"])


def test_every_subject_and_level_has_a_task():
    for subject in onboarding.SUBJECTS:
        for level in onboarding.LEVELS:
            for goal in onboarding.GOALS:
                text = onboarding.first_message("Амир Каримов", subject, level, goal)
                assert text.startswith("Отлично, Амир!")
                if subject != "other":
                    assert onboarding.TASKS[subject][level] in text
