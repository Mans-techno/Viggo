"""Лимиты на ученика: сколько токенов модели можно потратить за последние 24 часа и за 7 дней.

Окна скользящие, как у Claude: токены, потраченные ровно сутки (или неделю) назад, возвращаются в лимит.
Ученик видит не токены, а проценты и время, когда лимит обновится.
"""
from datetime import timedelta

from django.conf import settings
from django.db.models import Min, Sum
from django.utils import timezone

from .models import Usage

WINDOWS = (("day", timedelta(hours=24), "LIMIT_DAY_TOKENS"), ("week", timedelta(days=7), "LIMIT_WEEK_TOKENS"))


def is_unlimited(user):
    email = (user.email or "").lower()
    return bool(user.is_staff or email in settings.VIGGO_OWNER_EMAILS or email in settings.VIGGO_UNLIMITED_EMAILS)


def estimate(*texts):
    """Если провайдер не сообщил расход, считаем примерно: в русском тексте ~3 символа на токен."""
    return max(1, sum(len(t or "") for t in texts) // 3)


def record(user, tokens):
    if tokens and tokens > 0:
        Usage.objects.create(user=user, tokens=int(tokens))


def state(user):
    now = timezone.now()
    out = {"unlimited": is_unlimited(user)}
    for name, span, setting in WINDOWS:
        limit = getattr(settings, setting, 0)
        qs = Usage.objects.filter(user=user, created_at__gt=now - span)
        agg = qs.aggregate(used=Sum("tokens"), first=Min("created_at"))
        used = agg["used"] or 0
        reset = (agg["first"] + span) if agg["first"] else None
        percent = 0 if not limit else min(100, round(used * 100 / limit))
        out[name] = {"percent": percent, "used": used, "limit": limit,
                     "reached": bool(limit) and used >= limit and not out["unlimited"],
                     "reset_at": reset.isoformat() if reset else None}
        if out[name]["reached"]:
            # когда вернётся достаточно токенов, чтобы снова спросить: убираем старые записи по одной
            free, need = used, limit
            for u in qs.order_by("created_at").values("tokens", "created_at"):
                free -= u["tokens"]
                if free < need:
                    out[name]["reset_at"] = (u["created_at"] + span).isoformat()
                    break
    return out


def blocked(user):
    """None, если можно спрашивать; иначе ответ для ученика."""
    if is_unlimited(user):
        return None
    s = state(user)
    for name in ("week", "day"):
        if s[name]["reached"]:
            text = ("Лимит на эту неделю закончился." if name == "week" else "Лимит на 24 часа закончился.")
            return {"error": text, "code": "limit", "window": name, "reset_at": s[name]["reset_at"], "usage": s}
    return None
