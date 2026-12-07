import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

application = get_wsgi_application()

# Временная база в /tmp на Vercel (пока не подключён Postgres): создаём таблицы при запуске
from django.conf import settings  # noqa: E402

if getattr(settings, "TEMP_DATABASE", False):
    from django.core.management import call_command

    call_command("migrate", interactive=False, verbosity=0)
