"""Плагины приложения: что ученик включил у себя и что об этом знать модели.

Сами плагины работают в приложении (client/src/js/plugins.js и файл плагина). Приложение присылает
список включённых с каждым вопросом (поле plugins), а здесь — строки для системной подсказки,
чтобы модель ими пользовалась. Неизвестные id молча отбрасываются.
"""

# Учебная база SQL-песочницы. Держать в согласии с SEED в client/src/js/sqlbox.js
# (это проверяет tests/test_plugins.py).
SQL_TABLES = [
    ("departments", "id, name, city", "отделы компании"),
    ("employees", "id, name, department_id, position, salary, hired", "сотрудники; department_id может быть NULL"),
    ("projects", "id, title, budget, start_date", "проекты"),
    ("assignments", "employee_id, project_id, hours", "часы сотрудников по проектам"),
    ("movies", "id, title, year, genre, rating, minutes", "фильмы"),
    ("tickets", "id, movie_id, sold_on, price, seats", "продажи билетов; дата — текст ГГГГ-ММ-ДД"),
]


def _sql_lines():
    tables = "\n".join(f"- {name}({cols}) — {about}" for name, cols, about in SQL_TABLES)
    return [
        "У ученика в приложении включена SQL-песочница: под каждым блоком ```sql есть кнопка «Запустить», "
        "запрос выполняется в SQLite на учебной базе, и ученик сразу видит результат. Таблицы учебной базы:\n"
        + tables,
        "Когда даёшь пример или задачу по SQL, по возможности пиши запрос для этих таблиц и для SQLite "
        "(без функций других СУБД), в блоке ```sql, и предлагай нажать «Запустить». Если ученик спрашивает "
        "про свою базу или другую СУБД, отвечай про неё, как обычно.",
    ]


KNOWN = {"sql": _sql_lines}


def from_request(data):
    """Включённые плагины из тела запроса: только известные id, без повторов, в постоянном порядке."""
    raw = data.get("plugins") if hasattr(data, "get") else None
    if not isinstance(raw, (list, tuple)):
        return ()
    asked = {str(x) for x in raw[:20]}
    return tuple(k for k in KNOWN if k in asked)


def prompt_lines(active):
    out = []
    for key in active or ():
        if key in KNOWN:
            out += KNOWN[key]()
    return out
