"""Сводка для владельца Viggo: только числа, без имён, почт и текстов."""
from datetime import timedelta

from django.utils import timezone


def summary():
    from accounts.models import User
    from .models import Message
    now = timezone.now()
    day, week = now - timedelta(days=1), now - timedelta(days=7)
    users = User.objects.filter(is_active=True)
    asked = Message.objects.filter(role="user", conversation__user__is_active=True)

    def people(qs):
        return qs.order_by().values("conversation__user").distinct().count()

    return {
        "users": users.count(),
        "new_day": users.filter(date_joined__gte=day).count(),
        "new_week": users.filter(date_joined__gte=week).count(),
        "asked": people(asked),
        "active_day": people(asked.filter(created_at__gte=day)),
        "active_week": people(asked.filter(created_at__gte=week)),
        "questions": asked.count(),
        "questions_week": asked.filter(created_at__gte=week).count(),
    }
