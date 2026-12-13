# Обучение своей модели Viggo

Два скрипта для плана «своя SQL-модель вместо gpt-oss-20b». Нужен только Python 3, без Django и без установки пакетов: работают на компьютере, в Colab и в Kaggle.

## 1. Подготовка данных — `prepare.py`

1. В приложении: **Настройки → Данные для обучения** → скачать файл. Чтобы видеть и 👎, допиши к ссылке `&bad=1`.
2. Запусти:

```bash
python training/prepare.py viggo-dataset.jsonl --exam training/exam.jsonl --extra sql_train.jsonl
```

Скрипт покажет, сколько 👍 и 👎, и соберёт `train.jsonl`: только 👍, без дублей, без слишком коротких ответов и без задач, которые есть в экзамене. Файл сразу подходит для Unsloth (формат `messages`).

`--extra` — твои SQL-задачи (те 120 из 150, что не ушли в экзамен) в том же формате, что экзамен. Можно добавить поле `explanation` — оно попадёт в ответ перед запросом.

## 2. Экзамен — `eval_sql.py`

Экзамен уже лежит в `training/exam.jsonl`: 30 новых задач (10 лёгких, 13 средних, 7 сложных), которых нет среди 150 обучающих. Никогда не учи на них модель. Каждую задачу проверяет `build_exam.py`: эталон даёт непустой результат, другое верное решение совпадает с ним, а типичная ошибка даёт другой ответ. Чтобы поменять задачи, правь `build_exam.py` и пересобери файл: `python training/build_exam.py training training/exam.jsonl`. Формат — как в `exam_example.jsonl`:

```json
{"id": "1", "question": "...", "schema": "CREATE TABLE ...; INSERT INTO ...;", "answer_sql": "SELECT ..."}
```

`schema` должна создавать таблицы и наполнять их данными: запрос модели и правильный ответ выполняются в SQLite и сравниваются по результату. Так считают точность в бенчмарке Spider: засчитан любой запрос, который вернул те же данные.

```bash
# gpt-oss-20b через Groq
export GROQ_API_KEY=...
python training/eval_sql.py training/exam.jsonl --url https://api.groq.com/openai/v1 --model openai/gpt-oss-20b --key-env GROQ_API_KEY

# своя модель: адрес и ключ печатает server/viggo_server_colab.ipynb
export VIGGO_KEY=...
python training/eval_sql.py training/exam.jsonl --url https://xxx.trycloudflare.com --model Viggo --key-env VIGGO_KEY
```

В конце — «N из 30 верно» и CSV с разбором каждой задачи. Сравни числа двух моделей: это и есть ответ, готова ли своя модель.

Проверка на примере: `python training/eval_sql.py training/exam_example.jsonl ...`

**Ограничение:** диалект SQLite. Задачи с особенностями MySQL или PostgreSQL (например, `ILIKE`, `DATE_FORMAT`) перепиши под SQLite или не бери в экзамен.
