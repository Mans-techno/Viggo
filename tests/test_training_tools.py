"""Скрипты из training/: подготовка данных и SQL-экзамен (без сети и без базы)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "training"))

import eval_sql  # noqa: E402
import prepare  # noqa: E402

EXAM = [json.loads(line) for line in
        (Path(__file__).resolve().parent.parent / "training" / "exam_example.jsonl").read_text("utf-8").splitlines()]


def chat(q, a, rating=1):
    return {"rating": rating, "messages": [{"role": "user", "content": q}, {"role": "assistant", "content": a}]}


def test_extract_sql_takes_last_block_and_skips_thinking():
    reply = "<think>```sql\nSELECT 1\n```</think>Сначала так:\n```sql\nSELECT 2\n```\nИтог:\n```sql\nSELECT name FROM t\n```"
    assert eval_sql.extract_sql(reply) == "SELECT name FROM t"
    assert eval_sql.extract_sql("Ответ: SELECT a FROM t;") == "SELECT a FROM t"
    assert eval_sql.extract_sql("Не знаю") == ""


def test_check_accepts_other_wording_with_same_result():
    task = EXAM[0]
    good, _ = eval_sql.check(task, "```sql\nSELECT name FROM students WHERE NOT age <= 15\n```")
    assert good
    bad, why = eval_sql.check(task, "```sql\nSELECT name FROM students\n```")
    assert not bad and why == "другой результат"
    broken, why = eval_sql.check(task, "```sql\nSELECT nme FROM students\n```")
    assert not broken and "не выполнился" in why


def test_order_matters_only_with_order_by():
    task = EXAM[1]  # в эталоне ORDER BY
    wrong_order = "```sql\nSELECT c.name, COUNT(*) FROM clients c JOIN orders o ON o.client_id=c.id GROUP BY c.id ORDER BY 2\n```"
    assert not eval_sql.check(task, wrong_order)[0]
    task = EXAM[2]  # без ORDER BY
    assert eval_sql.check(task, "```sql\nSELECT subject, AVG(score) FROM grades GROUP BY subject ORDER BY subject DESC\n```")[0]


def test_build_drops_dislikes_short_duplicates_and_exam_questions():
    rated = [
        chat("Что делает GROUP BY?", "Группирует строки по значению столбца, чтобы считать итоги."),
        chat("Что делает  group by?", "Группирует строки по значению столбца, чтобы считать итоги."),
        chat("Привет", "Привет!"),
        chat("Плохой ответ", "Это неправильное объяснение JOIN, совсем мимо.", rating=-1),
        chat(EXAM[0]["question"], "```sql\nSELECT name FROM students WHERE age > 15\n```"),
    ]
    train, rep = prepare.build(rated, exam=EXAM)
    assert len(train) == 1
    assert rep["👍"] == 4 and rep["👎"] == 1
    assert rep["дубль"] == 1 and rep["короткий ответ"] == 1 and rep["совпал с экзаменом"] == 1


def test_task_to_example_puts_sql_in_block():
    ex = prepare.task_to_example(EXAM[0], system="Ты — Viggo")
    roles = [m["role"] for m in ex["messages"]]
    assert roles == ["system", "user", "assistant"]
    assert eval_sql.extract_sql(ex["messages"][-1]["content"]) == EXAM[0]["answer_sql"]


def test_exam_tasks_given_as_extra_do_not_leak_into_train():
    extra = [prepare.task_to_example(t) for t in EXAM]
    train, rep = prepare.build([], exam=EXAM, extra=extra)
    assert train == [] and rep["совпал с экзаменом"] == len(EXAM)
