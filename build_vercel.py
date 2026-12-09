"""Сборка на Vercel: применяем миграции к постоянной базе (collectstatic Vercel делает сам)."""
import os
import subprocess
import sys

if os.environ.get("DATABASE_URL") or os.environ.get("POSTGRES_URL"):
    subprocess.run([sys.executable, "manage.py", "migrate", "--no-input"], check=True)
    subprocess.run([sys.executable, "manage.py", "createcachetable"], check=True)  # общий кэш лимитов
    print("Миграции применены")
else:
    print("DATABASE_URL не задан: миграции пропущены, используется временная база")


# Аварийная смена пароля владельцем проекта, когда войти иначе нельзя (почта ещё не настроена).
# В Vercel задать VIGGO_RESET_EMAIL и VIGGO_RESET_PASSWORD, сделать Redeploy, затем ОБЯЗАТЕЛЬНО удалить обе переменные.
# Пароль никуда не выводится; все старые входы этого аккаунта закрываются.
if os.environ.get("VIGGO_RESET_EMAIL") and os.environ.get("VIGGO_RESET_PASSWORD") and (
        os.environ.get("DATABASE_URL") or os.environ.get("POSTGRES_URL")):
    subprocess.run([sys.executable, "manage.py", "viggo_reset_password"], check=True)

# Сводка для владельца в журнале сборки (без личных данных — только числа)
if os.environ.get("DATABASE_URL") or os.environ.get("POSTGRES_URL"):
    subprocess.run([sys.executable, "manage.py", "viggo_stats"], check=False)
