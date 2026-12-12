"""Подготовка данных для обучения своей модели Viggo.

Берёт файл из приложения (Настройки → Данные для обучения, лучше с оценками 👎: ?bad=1)
и экзамен из SQL-задач, считает 👍/👎 и собирает train.jsonl без дублей и без экзаменационных задач.

    python training/prepare.py viggo-dataset.jsonl --exam training/exam.jsonl --extra sql_tasks_train.jsonl

Только стандартная библиотека Python: работает в Colab, Kaggle и на компьютере без Django.
"""
import argparse
import json
import re
import sys
from collections import Counter

MIN_ANSWER_CHARS = 20  # совсем короткие ответы («Да», «Привет!») модель ничему не научат


def norm(text):
    """Текст для сравнения: нижний регистр, без лишних пробелов и знаков."""
    return re.sub(r"\W+", " ", (text or "").lower()).strip()


def read_jsonl(path):
    rows = []
    with open(path, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as e:
                sys.exit(f"{path}, строка {n}: не JSON ({e})")
    return rows


def last_user(messages):
    for m in reversed(messages):
        if m.get("role") == "user":
            return m.get("content", "")
    return ""


def answer(messages):
    return messages[-1].get("content", "") if messages and messages[-1].get("role") == "assistant" else ""


def task_to_example(task, system=None):
    """SQL-задача {"question", "answer_sql", "schema"?} → пример в формате чата."""
    q = task["question"].strip()
    if task.get("schema"):
        q += "\n\nТаблицы:\n```sql\n" + task["schema"].strip() + "\n```"
    msgs = [{"role": "system", "content": system}] if system else []
    explain = task.get("explanation", "").strip()
    reply = (explain + "\n\n" if explain else "") + "```sql\n" + task["answer_sql"].strip() + "\n```"
    return {"messages": msgs + [{"role": "user", "content": q}, {"role": "assistant", "content": reply}]}


def build(rated, exam=(), extra=()):
    """Возвращает (train, отчёт). rated — строки из приложения, exam — задачи экзамена, extra — свои задачи."""
    report = Counter()
    exam_q = {norm(t["question"]) for t in exam}
    seen, train = set(), []
    for row in list(rated) + list(extra):
        msgs = row.get("messages") or []
        rating = row.get("rating", 1)
        report["👍" if rating == 1 else "👎"] += 1
        if rating != 1:
            continue  # 👎 не учим, но считаем
        q, a = last_user(msgs), answer(msgs)
        if len(a.strip()) < MIN_ANSWER_CHARS:
            report["короткий ответ"] += 1
            continue
        nq = norm(q)
        if any(nq == e or nq.startswith(e + " таблицы") for e in exam_q):
            report["совпал с экзаменом"] += 1  # иначе экзамен покажет зубрёжку, а не умение
            continue
        key = (norm(q), norm(a))
        if key in seen:
            report["дубль"] += 1
            continue
        seen.add(key)
        train.append({"messages": msgs})
    report["в train"] = len(train)
    return train, report


def main(argv=None):
    p = argparse.ArgumentParser(description="Подсчёт оценок и сборка train.jsonl")
    p.add_argument("dataset", help="viggo-dataset.jsonl из приложения")
    p.add_argument("--exam", help="экзамен: JSONL с SQL-задачами, которые нельзя давать модели при обучении")
    p.add_argument("--extra", action="append", default=[],
                   help="свои SQL-задачи в том же формате, что экзамен (можно несколько раз)")
    p.add_argument("--out", default="train.jsonl")
    args = p.parse_args(argv)

    rated = read_jsonl(args.dataset)
    exam = read_jsonl(args.exam) if args.exam else []
    system = next((m["content"] for r in rated for m in r.get("messages", [])[:1] if m.get("role") == "system"), None)
    extra = [task_to_example(t, system) for path in args.extra for t in read_jsonl(path)]
    train, rep = build(rated, exam, extra)

    with open(args.out, "w", encoding="utf-8") as f:
        for row in train:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    print(f"Оценки из приложения: 👍 {sum(r.get('rating', 1) == 1 for r in rated)}, "
          f"👎 {sum(r.get('rating', 1) != 1 for r in rated)}")
    if not any("rating" in r for r in rated):
        print("  (в файле нет 👎: скачай ссылку с ?bad=1, чтобы видеть оба числа)")
    print(f"Свои задачи: {len(extra)}, экзамен: {len(exam)}")
    for k in ("короткий ответ", "совпал с экзаменом", "дубль"):
        if rep[k]:
            print(f"Отброшено ({k}): {rep[k]}")
    print(f"Готово, примеров в {args.out}: {rep['в train']}")


if __name__ == "__main__":
    main()
