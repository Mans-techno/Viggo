"""Набор данных для обучения своей модели Viggo из ответов, которые ученики оценили 👍.

Каждая строка JSONL — один пример в формате чата (как у OpenAI и Unsloth):
{"messages": [{"role": "system", ...}, {"role": "user", ...}, {"role": "assistant", ...}]}

Перед выгрузкой убираем личное: почты, телефоны, ники и имя ученика.
"""
import json
import re

from django.conf import settings
from django.core import signing

from .models import Message, TrainingExample

CONTEXT_TURNS = 3  # сколько прошлых пар «вопрос — ответ» брать для контекста
SALT = "viggo.training.export"
LINK_AGE = 600  # секунд

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE_RE = re.compile(r"(?<!\w)\+?\d[\d\s()-]{7,}\d(?!\w)")
HANDLE_RE = re.compile(r"(?<![\w@])@[A-Za-z0-9_]{4,}")


def system_prompt():
    creator = getattr(settings, "VIGGO_CREATOR", "") or "команда Viggo"
    return (f"Ты — Viggo, ИИ-репетитор. Тебя создал {creator}. Объясняй понятно и по шагам, "
            "подстраивайся под уровень ученика, отвечай на языке вопроса.")


def clean(text, names=()):
    text = EMAIL_RE.sub("[email]", text)
    text = PHONE_RE.sub("[телефон]", text)
    text = HANDLE_RE.sub("[ник]", text)
    for name in names:
        if name and len(name) >= 3:
            text = re.sub(r"(?i)(?<!\w)" + re.escape(name) + r"(?!\w)", "[имя]", text)
    return text


def _names(user):
    full = (user.name or "").strip()
    return [full] + [p for p in full.split() if len(p) >= 3] if full else []


def _example(msg):
    """Пример для одного оценённого ответа или None, если его нельзя использовать."""
    earlier = list(
        Message.objects.filter(conversation_id=msg.conversation_id, is_demo=False)
        .filter(created_at__lte=msg.created_at).exclude(pk=msg.pk)
        .prefetch_related("attachments").order_by("-created_at", "-id")[: CONTEXT_TURNS * 2 + 1]
    )
    earlier.reverse()
    if not earlier or earlier[-1].role != "user" or earlier[-1].attachments.exists():
        return None  # ответ на фото или файл без текста файла учить нельзя
    names = _names(msg.conversation.user)
    turns = []
    for m in earlier:
        if m.attachments.exists():
            continue
        if turns and turns[-1]["role"] == m.role:
            turns.pop()  # два подряд от одной стороны — оставляем последнее
        turns.append({"role": m.role, "content": clean(m.content, names)})
    while turns and turns[0]["role"] != "user":
        turns.pop(0)
    if not turns or not msg.content.strip():
        return None
    return [{"role": "system", "content": system_prompt()}] + turns + [
        {"role": "assistant", "content": clean(msg.content, names)}]


def snapshot(msg):
    """Сохранить или убрать обезличенную копию после оценки ответа."""
    if msg.rating == 0:
        TrainingExample.objects.filter(message_id=msg.id).delete()
        return None
    ex = _example(msg)
    if not ex:
        TrainingExample.objects.filter(message_id=msg.id).delete()
        return None
    obj, _ = TrainingExample.objects.update_or_create(
        message_id=msg.id, defaults={"rating": msg.rating, "messages": ex, "model": msg.model or ""})
    return obj


def sync():
    """Оценки, поставленные до появления копий: дописываем недостающие."""
    have = set(TrainingExample.objects.values_list("message_id", flat=True))
    qs = Message.objects.filter(role="assistant", is_demo=False).exclude(rating=0).exclude(pk__in=have)
    for msg in qs.select_related("conversation__user"):
        snapshot(msg)


def export_jsonl(include_bad=False):
    sync()
    qs = TrainingExample.objects.all() if include_bad else TrainingExample.objects.filter(rating=1)
    lines = []
    for ex in qs:
        row = {"messages": ex.messages}
        if include_bad:
            row["rating"] = ex.rating
        lines.append(json.dumps(row, ensure_ascii=False))
    return "\n".join(lines) + ("\n" if lines else "")


def stats():
    sync()
    good = TrainingExample.objects.filter(rating=1).count()
    return {"good": good, "bad": TrainingExample.objects.filter(rating=-1).count(),
            "answers": Message.objects.filter(role="assistant", is_demo=False).count(),
            "goal": 500, "ready": good >= 500}


def sign(user_id):
    return signing.TimestampSigner(salt=SALT).sign(str(user_id))


def unsign(token):
    try:
        return int(signing.TimestampSigner(salt=SALT).unsign(token, max_age=LINK_AGE))
    except (signing.BadSignature, ValueError):
        return None
