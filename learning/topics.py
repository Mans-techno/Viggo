"""Память о темах: разбираем вопросы ученика пачкой, а не после каждого ответа.

У провайдера модели общий на всех лимит запросов в минуту, и отдельный запрос на каждый вопрос съедал половину.
Каждый вопрос в пачке оценивается отдельно, поэтому счётчики в «Прогрессе» такие же, просто обновляются чуть позже.
"""
from accounts.models import User

from . import ai
from .models import Message

EVERY = 4       # столько учебных вопросов копим
LOOK_BACK = 60  # дальше в прошлое не заглядываем


def last_message_id(user):
    return Message.objects.filter(conversation__user=user).order_by("-id").values_list("id", flat=True).first() or 0


def skip_to_now(user):
    """Всё написанное до этого момента в темы не попадёт: память очищена или запоминание выключено."""
    User.objects.filter(pk=user.pk).update(topics_upto=last_message_id(user))


def is_small_talk(text):
    return len(text) < 25 and not any(ch.isdigit() for ch in text) and bool(ai.SMALL_TALK_RE.search(text))


def pending(user):
    """[(id ответа, вопрос, ответ)] — вопросы с настоящим ответом, которые ещё не разобраны, от старых к новым."""
    upto = User.objects.filter(pk=user.pk).values_list("topics_upto", flat=True).first() or 0
    msgs = list(Message.objects.filter(conversation__user=user, id__gt=upto).order_by("-id")[:LOOK_BACK])[::-1]
    waiting, out = {}, []
    for m in msgs:
        if m.role == "user":
            waiting[m.conversation_id] = m
        elif not m.is_demo:
            q = waiting.pop(m.conversation_id, None)
            if q and q.content.strip() and not is_small_talk(q.content):
                out.append((m.id, q.content, m.content))
    return upto, out


def claim(user):
    """Забирает накопившуюся пачку. (прежняя отметка, новая отметка, вопросы) или None, если ещё рано."""
    upto, items = pending(user)
    if len(items) < EVERY:
        return None
    new = items[-1][0]
    # Условие на прежнюю отметку: два ответа одновременно не разберут одну пачку дважды
    if not User.objects.filter(pk=user.pk, topics_upto=upto).update(topics_upto=new):
        return None
    return upto, new, [(q, a) for _, q, a in items[-EVERY - 2:]]


def give_back(user, before, new):
    """Разобрать не вышло — вернём пачку, попробуем после следующего вопроса."""
    User.objects.filter(pk=user.pk, topics_upto=new).update(topics_upto=before)
