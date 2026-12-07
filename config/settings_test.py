import os

os.environ.setdefault("DJANGO_TESTING", "1")
os.environ.pop("MODEL_API_URL", None)

from .settings import *  # noqa: E402,F401,F403
