"""Проверка на настоящей модели: помнит ли Viggo начало длинного чата и фото.

Создаёт временный аккаунт, ведёт диалог длиннее окна памяти, спрашивает о самом начале и в конце ВСЕГДА удаляет аккаунт.
    python .github/scripts/memory_check.py https://viggo-blue.vercel.app
"""
import io
import json
import secrets
import sys
import time

import requests
from PIL import Image, ImageDraw, ImageFont

SMALL = ["Сколько будет 12 * 3?", "А 100 / 4?", "Столица Франции?", "Что такое переменная? Одним предложением.", "7 в квадрате?",
         "Сколько минут в часе?", "Как по-английски «книга»?", "Корень из 81?", "Что такое цикл? Одним предложением.",
         "Сколько дней в неделе?", "15% от 200?", "Что такое функция? Одним предложением.", "Сколько граммов в килограмме?", "9 * 8?"]


def picture():
    im = Image.new("RGB", (900, 300), "white")
    ImageDraw.Draw(im).text((60, 90), "7x + 12 = 61", fill="black", font=ImageFont.load_default(110))
    buf = io.BytesIO(); im.save(buf, "JPEG", quality=90)
    return buf.getvalue()


def main(base, only_topics=False):
    base = base.rstrip("/")
    s = requests.Session()
    s.headers.update({"Referer": base + "/", "Origin": base})
    head = lambda: {"X-CSRFToken": s.cookies.get("csrftoken", "")}
    post = lambda path, data: s.post(base + path, json=data, headers=head(), timeout=120)
    s.get(base + "/api/auth/csrf/", timeout=30).raise_for_status()
    password = secrets.token_urlsafe(18) + "Aa1!"
    r = post("/api/auth/register/", {"name": "Проверка памяти", "email": f"viggo-memory-check-{secrets.token_hex(4)}@example.com", "password": password})
    if r.status_code not in (200, 201):
        raise SystemExit(f"Регистрация не прошла: HTTP {r.status_code} {r.text[:200]}")
    results, lost = {}, []

    def ask(cid, text, **extra):
        r = post(f"/api/conversations/{cid}/messages/?stream=1", {"content": text, **extra})
        done = next((e for e in map(json.loads, filter(None, r.text.splitlines())) if e.get("type") == "done"), None) if r.ok else None
        answer = done["assistant_message"]["content"] if done and not done.get("demo") else f"(нет ответа: HTTP {r.status_code})"
        if answer.startswith("(нет ответа"):
            lost.append(text)
        print(f"\n> {text}\n{answer[:500]}")
        time.sleep(8)  # примерно как живой ученик
        return answer

    new = lambda: post("/api/conversations/", {}).json()["conversation"]["id"]
    try:
        cid = new()
        for q in ("Что такое LEFT JOIN в SQL? Кратко.", "LEFT JOIN возвращает только совпавшие строки обеих таблиц, а остальные выбрасывает.",
                  "Покажи короткий пример LEFT JOIN.", "Чем LEFT JOIN отличается от INNER JOIN? Одним предложением."):
            ask(cid, q)
        found = s.get(base + "/api/topics/", timeout=30).json()["topics"]
        print("\nТемы:", json.dumps([{k: t[k] for k in ("name", "asked", "understood", "mistakes", "last_mistake")} for t in found], ensure_ascii=False))
        results["topics"] = any("JOIN" in t["name"].upper() for t in found)
        if only_topics:  # короткая проверка: у провайдера модели всего 100 запросов в день на всех учеников
            raise StopIteration
        cid = new()
        ask(cid, "Запомни условие, решать будем позже: в магазин привезли 438 кг яблок, продали 159 кг, остальное разложили в ящики по 9 кг. Просто скажи «ок».")
        for q in SMALL:
            ask(cid, q)
        a = ask(cid, "Вернёмся к задаче про яблоки. Сколько килограммов привезли и сколько вышло ящиков?")
        results["long_chat"] = "438" in a and "31" in a
        cid = new()
        up = s.post(base + "/api/upload/", files={"file": ("task.jpg", picture(), "image/jpeg")}, headers=head(), timeout=60).json()
        att = (up.get("attachment") or up).get("id")
        ask(cid, "Реши", attachments=[att])
        ask(cid, "Спасибо!")
        a = ask(cid, "Какое точно уравнение было на фото?")
        results["photo"] = all(x in a.replace(" ", "") for x in ("7x", "12", "61"))
    except StopIteration:
        pass
    finally:
        r = post("/api/auth/delete/", {"password": password})
        print("\nТестовый аккаунт удалён:", "да" if r.status_code in (200, 204) else f"НЕТ, HTTP {r.status_code}")
    print("ИТОГ", json.dumps(results), "| без ответа:", len(lost))
    if not (len(results) == (1 if only_topics else 3) and all(results.values())):
        raise SystemExit(1)


if __name__ == "__main__":
    main(sys.argv[1], "topics" in sys.argv[2:])
