"""Короткая сводка для владельца: печатается в журнал сборки Vercel (виден только участникам проекта)."""
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db.models import Count
from django.utils import timezone

from accounts.models import User
from learning.models import Message


class Command(BaseCommand):
    help = "Сколько пользователей и сообщений"

    def handle(self, *args, **opts):
        now = timezone.now()
        users = User.objects.filter(is_active=True)
        asked = Message.objects.filter(role="user")
        active7 = asked.filter(created_at__gte=now - timedelta(days=7)).values("conversation__user").distinct().count()
        active1 = asked.filter(created_at__gte=now - timedelta(days=1)).values("conversation__user").distinct().count()
        with_q = users.annotate(n=Count("conversations__messages")).filter(n__gt=0).count()
        self.stdout.write(
            f"VIGGO-STATS пользователей={users.count()} "
            f"новых_за_сутки={users.filter(date_joined__gte=now - timedelta(days=1)).count()} "
            f"новых_за_неделю={users.filter(date_joined__gte=now - timedelta(days=7)).count()} "
            f"задавали_вопросы={with_q} активных_за_сутки={active1} активных_за_неделю={active7} "
            f"вопросов_всего={asked.count()}"
        )
