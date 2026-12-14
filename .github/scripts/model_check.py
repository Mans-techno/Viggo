"""Проверка: пишет ли модель Viggo с включённой SQL-песочницей запросы, которые реально выполняются.

Запускает .github/workflows/model-check.yml. Создаёт временный тестовый аккаунт на указанном
сервере Viggo, задаёт вопросы по SQL с plugins=["sql"], выполняет SQL из ответов на учебной базе
песочницы (та же SEED, что в приложении) и в конце ВСЕГДА удаляет аккаунт.
Пароль случайный и нигде не печатается. Ответы модели печатаются в журнал (без личных данных).

    python .github/scripts/model_check.py https://viggo-git-<ветка>-mans-techno.vercel.app
"""
import json
import re
import secrets
import sqlite3
import sys
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[2]
SANDBOX_TABLES = {"departments", "employees", "projects", "assignments", "movies", "tickets"}

QUESTIONS = [
    ("plugins", "Объясни, как работает LEFT JOIN, с примером."),
    ("plugins", "Как посчитать среднюю зарплату в каждом отделе и оставить только отделы, где она больше 8000?"),
    ("plugins", "Дай мне задачу на GROUP BY и сразу покажи решение."),
    ("plugins", "Я запустил в SQL-песочнице запрос:\n```sql\nSELECT department_id, AVG(salary) FROM employees "
                "WHERE AVG(salary) > 8000 GROUP BY department_id;\n```\nПолучил ошибку: misuse of aggregate: AVG()\n"
                "Объясни, в чём ошибка и как её исправить."),
    ("no-plugins", "Объясни, как работает LEFT JOIN, с примером."),
]


def seed():
    js = (ROOT / "client" / "src" / "js" / "sqlbox.js").read_text(encoding="utf-8")
    return json.loads(re.search(r"var SEED = (\".*?\");\n", js, re.S).group(1))


def sql_blocks(text):
    return [b.strip() for lang, b in re.findall(r"```([\w+#.-]*)\s*\n(.*?)```", text, re.S) if lang.lower() in ("sql", "sqlite")]


def run_sql(code):
    db = sqlite3.connect(":memory:")
    db.executescript(seed())
    try:
        cur = None
        for stmt in [s for s in sqlite3_split(code)]:
            cur = db.execute(stmt)
        rows = cur.fetchall() if cur is not None and cur.description else []
        return True, f"строк: {len(rows)}"
    except sqlite3.Error as e:
        return False, str(e)


def sqlite3_split(code):
    out, buf = [], ""
    for line in code.splitlines(keepends=True):
        buf += line
        if sqlite3.complete_statement(buf):
            out.append(buf.strip()); buf = ""
    if buf.strip():
        out.append(buf.strip())
    return [s for s in out if s and not s.startswith("--")]


def main(base):
    base = base.rstrip("/")
    s = requests.Session()
    s.headers.update({"Referer": base + "/", "Origin": base})

    def post(path, data):
        return s.post(base + path, json=data, headers={"X-CSRFToken": s.cookies.get("csrftoken", "")}, timeout=90)

    s.get(base + "/api/auth/csrf/", timeout=30).raise_for_status()
    password = secrets.token_urlsafe(18) + "Aa1!"
    email = f"viggo-sandbox-check-{secrets.token_hex(4)}@example.com"
    r = post("/api/auth/register/", {"name": "Проверка песочницы", "email": email, "password": password})
    if r.status_code not in (200, 201):
        raise SystemExit(f"Регистрация не прошла: HTTP {r.status_code} {r.text[:200]}")
    print("Тестовый аккаунт создан")
    report, ok_all = [], True
    try:
        convs = {}
        for mode, q in QUESTIONS:
            if mode not in convs:
                convs[mode] = post("/api/conversations/", {}).json()["conversation"]["id"]
            body = {"content": q}
            if mode == "plugins":
                body["plugins"] = ["sql"]
            r = post(f"/api/conversations/{convs[mode]}/messages/", body)
            if r.status_code not in (200, 201):
                print(f"\n=== {mode}: {q[:60]}\nHTTP {r.status_code} {r.text[:300]}")
                ok_all = False
                continue
            data = r.json()
            text = data["assistant_message"]["content"]
            if data.get("demo"):
                print("Модель не подключена: сервер вернул демо-ответ")
                ok_all = False
                break
            blocks = sql_blocks(text)
            runs = [run_sql(b) for b in blocks]
            uses = sorted({t for b in blocks for t in SANDBOX_TABLES if re.search(rf"\b{t}\b", b, re.I)})
            mentions_run = "Запустить" in text
            item = {"mode": mode, "question": q[:80], "sql_blocks": len(blocks),
                    "ran_ok": sum(1 for ok, _ in runs if ok), "sandbox_tables": uses,
                    "says_run": mentions_run, "errors": [m for ok, m in runs if not ok]}
            report.append(item)
            print(f"\n=== {mode}: {q[:70]}")
            print(text[:2500])
            print("---", json.dumps(item, ensure_ascii=False))
    finally:
        r = post("/api/auth/delete/", {"password": password})
        gone = s.get(base + "/api/auth/me/", timeout=30).status_code in (401, 403)
        print(f"\nТестовый аккаунт удалён: {'да' if r.status_code in (200, 204) and gone else 'НЕТ, HTTP ' + str(r.status_code)}")

    plug = [x for x in report if x["mode"] == "plugins"]
    summary = {
        "answers_with_plugins": len(plug),
        "with_sql": sum(1 for x in plug if x["sql_blocks"]),
        "all_sql_ran": all(x["ran_ok"] == x["sql_blocks"] for x in plug),
        "use_sandbox_tables": sum(1 for x in plug if x["sandbox_tables"]),
        "say_run": sum(1 for x in plug if x["says_run"]),
        "without_plugins_uses_sandbox": [x["sandbox_tables"] for x in report if x["mode"] == "no-plugins"],
    }
    print("\nИТОГ", json.dumps(summary, ensure_ascii=False))
    Path("model-check.json").write_text(json.dumps({"summary": summary, "answers": report}, ensure_ascii=False, indent=2), encoding="utf-8")
    if not ok_all:
        raise SystemExit(1)


if __name__ == "__main__":
    main(sys.argv[1])
