"""Первый запуск: три вопроса (предмет, уровень, цель) и сразу первая задача.

Задачи заготовлены заранее: первая задача появляется мгновенно, даже если модель не в сети,
и не тратит лимит ученика. Ответ ученика проверяет уже модель — задача лежит в диалоге
обычным сообщением Viggo, поэтому модель её видит.
"""
from django.db import transaction

from .models import Conversation, MemoryFact, Message

FIRST_TASK_MODEL = "viggo:first-task"  # пометка сообщения: его не оценивают и не перегенерируют

SUBJECTS = {
    "sql": "SQL и базы данных",
    "python": "Python",
    "math": "Математика",
    "english": "Английский",
    "physics": "Физика",
    "chemistry": "Химия",
    "other": "Другое",
}
LEVELS = {"beginner": "Начинающий", "intermediate": "Средний", "advanced": "Продвинутый"}
GOALS = {
    "exam": "Подготовиться к экзамену",
    "school": "Подтянуть учёбу в школе или вузе",
    "work": "Для работы или своего проекта",
    "interest": "Просто интересно",
}

TASKS = {
    "sql": {
        "beginner": "Есть таблица `students` со столбцами `id`, `name`, `age`, `city`.\n\n"
                    "Напиши запрос, который выведет имена всех учеников из города Душанбе.",
        "intermediate": "Есть таблицы `students(id, name)` и `grades(student_id, subject, score)`.\n\n"
                        "Выведи имя каждого ученика и его средний балл, но только тех, у кого средний балл выше 4.",
        "advanced": "Есть таблица `orders(id, customer_id, amount, created_at)`.\n\n"
                    "Для каждого клиента выведи его самый крупный заказ: `customer_id`, `id` заказа и `amount`. "
                    "Попробуй решить с помощью оконной функции.",
    },
    "python": {
        "beginner": "Напиши программу, которая просит ввести целое число и печатает, чётное оно или нечётное.",
        "intermediate": "Напиши функцию `count_words(words)`: она получает список слов и возвращает словарь "
                        "«слово → сколько раз встретилось».\n\n"
                        "Пример: `count_words([\"кот\", \"пёс\", \"кот\"])` вернёт `{\"кот\": 2, \"пёс\": 1}`.",
        "advanced": "Напиши декоратор `@timer`: он печатает, сколько секунд выполнялась функция, и возвращает её "
                    "результат. Декоратор должен работать с любыми аргументами и сохранять имя функции.",
    },
    "math": {
        "beginner": "Реши уравнение: $3x + 7 = 22$.\n\nНапиши, чему равен $x$ и как ты это нашёл.",
        "intermediate": "Реши квадратное уравнение: $x^2 - 5x + 6 = 0$.",
        "advanced": "Найди производную функции $f(x) = x^2 \\sin x$.",
    },
    "english": {
        "beginner": "Вставь нужную форму глагола *to be*:\n\n"
                    "1. My brother ___ a student.\n2. We ___ from Dushanbe.\n3. I ___ twelve years old.",
        "intermediate": "Переведи на английский. Подумай, где нужен Present Perfect, а где Past Simple:\n\n"
                        "1. Я уже сделал домашнее задание.\n2. Вчера я сделал домашнее задание.",
        "advanced": "Перепиши в косвенной речи:\n\n*She said, \"I will call you tomorrow.\"*",
    },
    "physics": {
        "beginner": "Велосипедист проехал 30 км за 2 часа. С какой средней скоростью он ехал?\n\n"
                    "Ответ дай в км/ч и в м/с.",
        "intermediate": "Тело массой 2 кг лежит на гладкой горизонтальной поверхности. На него действует сила 10 Н.\n\n"
                        "С каким ускорением оно движется и какую скорость наберёт за 3 секунды из состояния покоя?",
        "advanced": "Мяч бросили вертикально вверх со скоростью 20 м/с. На какую наибольшую высоту он поднимется и "
                    "через сколько секунд вернётся в точку броска?\n\n"
                    "Считай $g = 10$ м/с², сопротивление воздуха не учитывай.",
    },
    "chemistry": {
        "beginner": "Сколько атомов каждого элемента в одной молекуле серной кислоты H₂SO₄?",
        "intermediate": "Расставь коэффициенты: H₂ + O₂ → H₂O.\n\n"
                        "Сколько моль воды получится из 4 моль водорода?",
        "advanced": "Сколько граммов хлорида натрия NaCl и сколько граммов воды нужно, чтобы приготовить 200 г "
                    "раствора с массовой долей соли 5%?",
    },
}


def first_message(name, subject, level, goal):
    """Текст первого сообщения Viggo: короткое приветствие и задача (или вопрос, если предмет «Другое»)."""
    first = (name or "").split(" ")[0]
    hello = f"Отлично{', ' + first if first else ''}! "
    if subject == "other":
        return (hello + "Расскажи в паре слов, что ты сейчас изучаешь или с какой темой нужна помощь. "
                "Я объясню и дам первую задачу под твой уровень.")
    why = " Раз ты готовишься к экзамену, сразу начнём с типичной задачи." if goal == "exam" else ""
    return (f"{hello}Начнём: {SUBJECTS[subject]}, уровень «{LEVELS[level]}».{why}\n\n"
            f"### Первая задача\n\n{TASKS[subject][level]}\n\n"
            "Напиши своё решение сюда — я проверю и подскажу, если что-то не так. "
            "Если не знаешь, с чего начать, напиши «подскажи».")


def needs_onboarding(user):
    """Новый ученик: ещё нет ни одного сообщения ни в одном диалоге."""
    return not Message.objects.filter(conversation__user=user).exists()


def complete(user, subject, level, goal):
    """Сохраняет ответы в профиль и память и создаёт диалог с первой задачей."""
    with transaction.atomic():
        fields = ["level"]
        user.level = level
        if not user.goals:
            user.goals = GOALS[goal]
            fields.append("goals")
        user.save(update_fields=fields)
        if subject != "other":
            # Предмет у ученика один — заменяем, а не копим. Вручную: ученик выбрал сам, автопамять его не вытеснит
            user.memory.filter(key="Предмет").delete()
            MemoryFact.objects.create(user=user, key="Предмет", text=f"Изучает: {SUBJECTS[subject]}", source="manual")
        title = "Первая задача" + (f": {SUBJECTS[subject]}" if subject != "other" else "")
        conv = Conversation.objects.create(user=user, title=title[:80], subject="" if subject == "other" else subject)
        Message.objects.create(conversation=conv, role="assistant", model=FIRST_TASK_MODEL,
                               content=first_message(user.name, subject, level, goal))
    return conv
