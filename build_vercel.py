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
