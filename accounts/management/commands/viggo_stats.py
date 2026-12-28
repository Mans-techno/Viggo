"""Короткая сводка для владельца: печатается в журнал сборки Vercel (виден только участникам проекта)."""
from django.core.management.base import BaseCommand

from accounts.models import User
from django.conf import settings
from learning.stats import summary


class Command(BaseCommand):
    help = "Сколько пользователей и сообщений"

    def handle(self, *args, **opts):
        s = summary()
        self.stdout.write(
            f"VIGGO-STATS пользователей={s['users']} новых_за_сутки={s['new_day']} новых_за_неделю={s['new_week']} "
            f"задавали_вопросы={s['asked']} активных_за_сутки={s['active_day']} активных_за_неделю={s['active_week']} "
            f"вопросов_всего={s['questions']} вопросов_за_неделю={s['questions_week']} "
            f"тестировщиков_без_лимита={User.objects.filter(is_active=True, email__in=settings.VIGGO_UNLIMITED_EMAILS).count()}"
        )
