"""Экзамен по SQL для любой модели с OpenAI-совместимым API.

Модель получает задачу, её SQL выполняется в SQLite на тех же таблицах, что и правильный ответ,
и результаты сравниваются. Так считают «точность по выполнению» (execution accuracy) в бенчмарке Spider:
засчитывается запрос, который возвращает те же данные, даже если написан иначе.

    # gpt-oss-20b через Groq
    python training/eval_sql.py training/exam.jsonl --url https://api.groq.com/openai/v1 --model openai/gpt-oss-20b --key-env GROQ_API_KEY
    # своя модель из server/viggo_server_colab.ipynb
    python training/eval_sql.py training/exam.jsonl --url https://xxx.trycloudflare.com --model Viggo --key-env VIGGO_KEY

Формат экзамена (одна задача на строку):
{"id": "1", "question": "...", "schema": "CREATE TABLE ...; INSERT INTO ...;", "answer_sql": "SELECT ..."}
"""
import argparse
import csv
import json
import os
import re
import sqlite3
import sys
import time
import urllib.error
import urllib.request

from prepare import read_jsonl

PROMPT = ("Реши задачу по SQL (диалект SQLite). Сначала коротко объясни, потом дай один итоговый запрос "
          "в блоке ```sql```.\n\n{question}\n\nТаблицы:\n```sql\n{schema}\n```")


def extract_sql(text):
    """Последний блок ```sql``` из ответа; без блока — последний запрос, начинающийся с SELECT/WITH."""
    text = re.sub(r"(?s)<think>.*?</think>", "", text or "")
    blocks = re.findall(r"```(?:sql|sqlite)?\s*\n?(.*?)```", text, re.S | re.I)
    if blocks:
        return blocks[-1].strip()
    found = re.findall(r"(?is)\b((?:with|select)\b.*?)(?:;|$)", text)
    return found[-1].strip() if found else ""


def run(schema, sql):
    db = sqlite3.connect(":memory:")
    try:
        db.executescript(schema)
        return db.execute(sql).fetchall()
    finally:
        db.close()


def same_result(expected_sql, got_rows, expected_rows):
    """Строки сравниваются как мультимножество; порядок важен, только если в эталоне есть ORDER BY."""
    norm = lambda rows: [tuple(round(v, 4) if isinstance(v, float) else v for v in r) for r in rows]
    exp, got = norm(expected_rows), norm(got_rows)
    if re.search(r"(?i)\border\s+by\b", expected_sql):
        return exp == got
    return sorted(exp, key=repr) == sorted(got, key=repr)


def check(task, reply):
    """(верно?, причина) для одного ответа модели."""
    sql = extract_sql(reply)
    if not sql:
        return False, "нет SQL в ответе"
    try:
        expected = run(task["schema"], task["answer_sql"])
    except sqlite3.Error as e:
        return False, f"ошибка в эталоне: {e}"
    try:
        got = run(task["schema"], sql)
    except sqlite3.Error as e:
        return False, f"запрос модели не выполнился: {e}"
    return (True, "верно") if same_result(task["answer_sql"], got, expected) else (False, "другой результат")


def ask(url, model, key, question, schema, timeout=120):
    base = url.rstrip("/")
    base = base if base.endswith("/v1") else base + "/v1"
    body = json.dumps({"model": model, "temperature": 0, "max_tokens": 1500, "messages": [
        {"role": "user", "content": PROMPT.format(question=question, schema=schema)}]}).encode()
    req = urllib.request.Request(base + "/chat/completions", data=body, headers={
        "Content-Type": "application/json", "Authorization": f"Bearer {key}"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.load(r)["choices"][0]["message"].get("content") or ""
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < 2:  # лимит запросов у Groq: ждём и пробуем ещё
                time.sleep(20)
                continue
            raise


def main(argv=None):
    p = argparse.ArgumentParser(description="Экзамен по SQL для модели")
    p.add_argument("exam")
    p.add_argument("--url", required=True, help="адрес API, например https://api.groq.com/openai/v1")
    p.add_argument("--model", required=True)
    p.add_argument("--key-env", default="MODEL_API_KEY", help="имя переменной окружения с ключом")
    p.add_argument("--out", help="CSV с разбором по задачам (по умолчанию results-<модель>.csv)")
    p.add_argument("--pause", type=float, default=2.0, help="секунд между запросами (бесплатный Groq ограничивает частоту)")
    args = p.parse_args(argv)

    key = os.environ.get(args.key_env, "")
    if not key:
        sys.exit(f"Нет ключа: задай переменную окружения {args.key_env}")
    tasks = read_jsonl(args.exam)
    out = args.out or "results-" + re.sub(r"\W+", "_", args.model) + ".csv"
    ok = 0
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "верно", "причина", "sql_модели"])
        for i, t in enumerate(tasks, 1):
            try:
                reply = ask(args.url, args.model, key, t["question"], t["schema"])
                good, why = check(t, reply)
            except Exception as e:  # сеть, таймаут: задача не засчитана, экзамен идёт дальше
                reply, good, why = "", False, f"ошибка запроса: {e}"
            ok += good
            w.writerow([t.get("id", i), int(good), why, extract_sql(reply)])
            print(f"[{i}/{len(tasks)}] {'✓' if good else '✗'} {t.get('id', i)}: {why}")
            time.sleep(args.pause)
    print(f"\n{args.model}: {ok} из {len(tasks)} верно ({100 * ok / max(len(tasks), 1):.0f}%). Разбор: {out}")


if __name__ == "__main__":
    main()
