"""Смена пароля из переменных окружения VIGGO_RESET_EMAIL и VIGGO_RESET_PASSWORD (см. build_vercel.py)."""
import os

from django.contrib.auth import password_validation
from django.core.management.base import BaseCommand, CommandError

from accounts.models import User
from accounts.tokens import blacklist_all


class Command(BaseCommand):
    help = "Ставит новый пароль аккаунту из переменных окружения"

    def handle(self, *args, **opts):
        email = os.environ.get("VIGGO_RESET_EMAIL", "").strip().lower()
        password = os.environ.get("VIGGO_RESET_PASSWORD", "")
        user = User.objects.filter(email=email).first()
        if not user:
            self.stdout.write("Сброс пароля: аккаунт с таким email не найден — ничего не изменено")
            return
        try:
            password_validation.validate_password(password, user)
        except Exception as e:
            raise CommandError("Сброс пароля: пароль слишком простой — " + " ".join(getattr(e, "messages", [str(e)])))
        user.set_password(password)
        user.is_active = True
        user.save(update_fields=["password", "is_active"])
        blacklist_all(user)
        self.stdout.write("Сброс пароля: пароль изменён. Удали VIGGO_RESET_EMAIL и VIGGO_RESET_PASSWORD в Vercel.")
