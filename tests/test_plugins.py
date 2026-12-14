"""Плагины приложения: SQL-песочница и подсказка модели о ней."""
import json
import re
import sqlite3
from pathlib import Path

import pytest

from learning import ai, plugins
from tests.test_app import client, post, register

ROOT = Path(__file__).resolve().parent.parent


def sandbox_seed():
    js = (ROOT / "client" / "src" / "js" / "sqlbox.js").read_text(encoding="utf-8")
    m = re.search(r"var SEED = (\".*?\");\n", js, re.S)
    assert m, "SEED не найден в sqlbox.js"
    return json.loads(m.group(1))


def test_from_request_keeps_only_known():
    assert plugins.from_request({"plugins": ["sql", "evil", "sql"]}) == ("sql",)
    assert plugins.from_request({"plugins": "sql"}) == ()
    assert plugins.from_request({}) == ()
    assert plugins.from_request(None) == ()


def test_seed_runs_and_matches_prompt_tables():
    db = sqlite3.connect(":memory:")
    db.executescript(sandbox_seed())
    for name, cols, _ in plugins.SQL_TABLES:
        got = [r[1] for r in db.execute(f"PRAGMA table_info({name})")]
        assert got == [c.strip() for c in cols.split(",")], name
        assert db.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0] > 0, name
    tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert tables == {t[0] for t in plugins.SQL_TABLES}


def test_sandbox_tables_differ_from_model_exam():
    # Экзамен модели не должен пересекаться с учебной базой, иначе замер станет нечестным
    exam = (ROOT / "training" / "exam.jsonl").read_text(encoding="utf-8")
    for name, _, _ in plugins.SQL_TABLES:
        assert not re.search(rf"\b{name}\b", exam), name


@pytest.fixture
def captured(monkeypatch):
    seen = []

    def fake_ask(system, history):
        seen.append(system)
        return "Ответ", "test-model"

    monkeypatch.setattr(ai, "ask_model", fake_ask)
    return seen


@pytest.mark.django_db
def test_prompt_mentions_sandbox_only_when_enabled(captured):
    c = client(); register(c)
    cid = post(c, "/api/conversations/").json()["conversation"]["id"]
    post(c, f"/api/conversations/{cid}/messages/", {"content": "Что такое JOIN?", "plugins": ["sql"]})
    assert "SQL-песочница" in captured[-1] and "employees(" in captured[-1]
    post(c, f"/api/conversations/{cid}/messages/", {"content": "А LEFT JOIN?"})
    assert "SQL-песочница" not in captured[-1]


@pytest.mark.django_db
def test_regenerate_keeps_plugins(captured):
    c = client(); register(c)
    cid = post(c, "/api/conversations/").json()["conversation"]["id"]
    post(c, f"/api/conversations/{cid}/messages/", {"content": "Пример GROUP BY"})
    r = post(c, f"/api/conversations/{cid}/regenerate/", {"plugins": ["sql"]})
    assert r.status_code == 201
    assert "SQL-песочница" in captured[-1]
