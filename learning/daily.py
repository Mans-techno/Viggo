"""Задача дня: раз в день — короткая задача по теме, где ученик ошибался.

Тему берём из памяти ученика о темах (TopicProgress): сначала слабые, потом те, что он недавно изучал.
Если тем ещё нет — по предмету, который он выбрал в первом запуске. Задачу пишет модель;
если модель не в сети или лимит исчерпан, Viggo даёт готовое задание без модели.

Напоминание показывает сам телефон (Android, без серверных рассылок): приложение раз в день
показывает уведомление с текстом из preview(). Нажатие открывает приложение, и оно просит
create() — сервер создаёт диалог с задачей. Одна задача в день: повторный запрос вернёт тот же диалог.
"""
from datetime import datetime, time
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from . import ai, limits, onboarding
from .models import IMPORTANT_TOPIC, Conversation, Message

DAILY_TASK_MODEL = "viggo:daily-task"  # пометка сообщения: как первую задачу, его не оценивают и не перегенерируют
NOTIFY_TITLE = "Задача дня от Viggo"

# Предмет из первого запуска хранится в памяти как «Изучает: SQL и базы данных»
_SUBJECT_BY_NAME = {name: key for key, name in onboarding.SUBJECTS.items()}


def zone(name):
    try:
        return ZoneInfo(name or settings.TIME_ZONE)
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo(settings.TIME_ZONE)


def day_start(tz):
    """Начало сегодняшнего дня у ученика (по его часовому поясу)."""
    today = timezone.now().astimezone(tz).date()
    return datetime.combine(today, time.min, tzinfo=tz)


def chosen_subject(user):
    fact = user.memory.filter(key="Предмет").first()
    if not fact:
        return None
    return _SUBJECT_BY_NAME.get(fact.text.replace("Изучает:", "").strip())


def pick_topic(user):
    """Тема для задачи: слабая (дольше всех без повторения), иначе недавно изучаемая. None — тем нет."""
    topics = list(user.topics.order_by("updated_at"))  # сначала те, к которым давно не возвращался
    for wanted in ("weak", "learning"):
        for t in topics:
            if t.status == wanted:
                return t
    return None


def today_message(user, tz):
    return (Message.objects.filter(conversation__user=user, model=DAILY_TASK_MODEL, created_at__gte=day_start(tz))
            .select_related("conversation").order_by("-created_at").first())


def studied_today(user, tz):
    return Message.objects.filter(conversation__user=user, role="user", created_at__gte=day_start(tz)).exists()


def preview(user, tz):
    """Что показать в уведомлении. Короткий текст без личных данных: его видно на экране блокировки."""
    topic = pick_topic(user)
    subject = chosen_subject(user)
    if onboarding.needs_onboarding(user):
        text = "Ответь на три вопроса — и Viggo сразу даст первую задачу под твой уровень."
    elif topic and topic.status == "weak":
        text = f"Тема «{topic.name}»: тут были ошибки. Пять минут — и закрепишь."
    elif topic:
        text = f"Повторим тему «{topic.name}»? Одна короткая задача на пять минут."
    elif subject:
        text = f"{onboarding.SUBJECTS[subject]}: одна короткая задача на пять минут."
    else:
        text = "Одна короткая задача на пять минут — чтобы не терять темп."
    done = today_message(user, tz)
    return {
        "title": NOTIFY_TITLE,
        "text": text,
        "topic": topic.name if topic else None,
        "studied_today": studied_today(user, tz),
        "conversation": done.conversation_id if done else None,
    }


def _ask_task(user, topic):
    """Условие задачи от модели или None. Тратит лимит ученика, как обычный ответ."""
    if limits.blocked(user):
        return None
    mistake = f" Последняя его ошибка в этой теме: {topic.last_mistake}." if topic.last_mistake else ""
    request = (f"Составь одну короткую задачу (на 5–10 минут) по теме «{topic.name}».{mistake} "
               "Задача должна проверить именно то место, где ученик ошибается. "
               "Напиши только условие: 2–6 строк, Markdown, без решения, без подсказок, без ответа "
               "и без вступления.")
    facts = list(user.memory.values_list("text", flat=True))
    history = [{"role": "user", "content": request}]
    text, _ = ai.ask_model(ai.build_system_prompt(user, facts, list(user.topics.filter(IMPORTANT_TOPIC)[:60])), history)
    if not text:
        return None
    limits.record(user, limits.estimate(request, text) + 1500)
    return text.strip()


def task_message(user, topic, subject, task):
    first = (user.name or "").split(" ")[0]
    hello = f"{first}, вот задача дня." if first else "Вот задача дня."
    if topic:
        why = (f" В теме «{topic.name}» у тебя были ошибки — закрепим её." if topic.status == "weak"
               else f" Повторим тему «{topic.name}».")
        if task:
            body = task
        else:
            body = (f"Объясни своими словами главное в теме «{topic.name}» и приведи свой пример. "
                    "Я проверю и дам задачу посложнее.")
            if topic.last_mistake:
                body += f"\n\nВ прошлый раз было так: *{topic.last_mistake}*. Обрати на это внимание."
        return f"{hello}{why}\n\n### Задача дня\n\n{body}\n\nНапиши решение сюда — я проверю."
    if subject:
        return (f"{hello} {onboarding.SUBJECTS[subject]}, уровень «{onboarding.LEVELS.get(user.level, 'Начинающий')}».\n\n"
                f"### Задача дня\n\n{onboarding.TASKS[subject][user.level if user.level in onboarding.LEVELS else 'beginner']}"
                "\n\nНапиши решение сюда — я проверю.")
    return (f"{hello}\n\nНапиши, какую тему ты сейчас изучаешь, — и я дам короткую задачу на пять минут. "
            "Так Viggo запомнит, что тебе подтянуть, и следующие задачи будут точнее.")


def create(user, tz):
    """Диалог с задачей дня. Возвращает (диалог, создан ли сейчас)."""
    existing = today_message(user, tz)
    if existing:
        return existing.conversation, False
    topic = pick_topic(user)
    subject = None if topic else chosen_subject(user)
    task = _ask_task(user, topic) if topic else None
    title = "Задача дня" + (f": {topic.name}" if topic else (f": {onboarding.SUBJECTS[subject]}" if subject else ""))
    with transaction.atomic():
        conv = Conversation.objects.create(user=user, title=title[:80],
                                           subject=(topic.subject if topic and topic.subject != "other" else subject or ""))
        Message.objects.create(conversation=conv, role="assistant", model=DAILY_TASK_MODEL,
                               content=task_message(user, topic, subject, task))
    return conv, True
