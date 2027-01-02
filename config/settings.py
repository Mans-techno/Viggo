"""Настройки Viggo. Все секреты и адреса берутся из переменных окружения (см. .env.example)."""
import os
from datetime import timedelta
from pathlib import Path

import dj_database_url
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent

# Локально читаем переменные из файла .env (на сервере они задаются в панели хостинга)
_env_file = BASE_DIR / ".env"
if _env_file.exists():
    for _line in _env_file.read_text(encoding="utf-8").splitlines():
        _line = _line.strip()
        if _line and not _line.startswith("#") and "=" in _line:
            _k, _v = _line.split("=", 1)
            os.environ.setdefault(_k.strip(), _v.strip())


def env_bool(name, default=False):
    v = os.environ.get(name)
    return default if v is None else v.strip().lower() in ("1", "true", "yes", "on")


def env_list(name, default=""):
    return [x.strip() for x in os.environ.get(name, default).split(",") if x.strip()]


DEBUG = env_bool("DEBUG", False)
SECRET_KEY = os.environ.get("SECRET_KEY", "")
if not SECRET_KEY:
    if DEBUG or os.environ.get("DJANGO_TESTING"):
        SECRET_KEY = "dev-insecure-key-only-for-local-use"
    else:
        raise ImproperlyConfigured("Задай SECRET_KEY в переменных окружения.")

ON_VERCEL = bool(os.environ.get("VERCEL"))
ALLOWED_HOSTS = env_list("ALLOWED_HOSTS", "localhost,127.0.0.1,testserver")
CSRF_TRUSTED_ORIGINS = env_list("CSRF_TRUSTED_ORIGINS")
if ON_VERCEL:
    ALLOWED_HOSTS += [".vercel.app"]
    CSRF_TRUSTED_ORIGINS += ["https://*.vercel.app"]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",
    "accounts",
    "learning",
    "pages",
]

MIDDLEWARE = [
    "accounts.middleware.RequestIDMiddleware",
    "config.cors.AppCorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "accounts.middleware.SecurityHeadersMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "accounts.middleware.JWTCookieMiddleware",
    "pages.middleware.SiteLanguageMiddleware",
    "pages.middleware.AppOnlyMiddleware",
    "accounts.middleware.LoginRequiredPagesMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "pages.context.site",
            ],
        },
    },
]
WSGI_APPLICATION = "config.wsgi.application"

# На Vercel база берётся из DATABASE_URL (Neon/Postgres). Без неё — временная SQLite в /tmp:
# сайт работает, но данные стираются при перезапуске функции. Только для первого показа!
_default_db = "sqlite:////tmp/viggo.sqlite3" if ON_VERCEL else f"sqlite:///{BASE_DIR / 'db.sqlite3'}"
TEMP_DATABASE = ON_VERCEL and not (os.environ.get("DATABASE_URL") or os.environ.get("POSTGRES_URL"))
DATABASES = {
    "default": dj_database_url.parse(
        os.environ.get("DATABASE_URL") or os.environ.get("POSTGRES_URL") or _default_db,
        conn_max_age=60, conn_health_checks=True,  # соединение с базой живёт между запросами: −100 мс на каждый
    )
}

AUTH_USER_MODEL = "accounts.User"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "ru"
TIME_ZONE = "Asia/Dushanbe"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"
        if not DEBUG and not os.environ.get("DJANGO_TESTING")
        else "django.contrib.staticfiles.storage.StaticFilesStorage"
    },
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
DATA_UPLOAD_MAX_MEMORY_SIZE = 64 * 1024

# Лимиты запросов и кэш. С REDIS_URL (Upstash/свой сервер) лимиты общие для всех копий сервера;
# без него у каждой копии свой счётчик в памяти — на Vercel это слабая защита.
REDIS_URL = os.environ.get("REDIS_URL", "")
# Без Redis, но с Postgres — кэш в таблице базы: лимиты всё равно общие для всех копий сервера.
_HAS_DB = bool(os.environ.get("DATABASE_URL") or os.environ.get("POSTGRES_URL"))
if REDIS_URL:
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.redis.RedisCache", "LOCATION": REDIS_URL}}
elif _HAS_DB and not os.environ.get("DJANGO_TESTING"):
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.db.DatabaseCache", "LOCATION": "viggo_cache",
                          "OPTIONS": {"MAX_ENTRIES": 20000}}}  # по умолчанию 300: при росте пропадали бы лимиты и входы через Google
else:
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}

# ---------- API и JWT ----------
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "accounts.authentication.BearerJWTAuthentication",  # приложения
        "accounts.authentication.CookieJWTAuthentication",  # сайт
    ],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": "60/min",
        "user": "240/min",
        "auth": os.environ.get("THROTTLE_AUTH", "10/min"),
        "chat": os.environ.get("THROTTLE_CHAT", "20/min"),
    },
    "EXCEPTION_HANDLER": "accounts.exceptions.api_exception_handler",
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=int(os.environ.get("ACCESS_TTL_MIN", "15"))),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=int(os.environ.get("REFRESH_TTL_DAYS", "90"))),  # в приложении входят редко
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": True,
    "ALGORITHM": "HS256",
    "SIGNING_KEY": os.environ.get("JWT_SIGNING_KEY") or SECRET_KEY,
    "AUTH_HEADER_TYPES": ("Bearer",),
}

# Имена и параметры cookie с токенами: httpOnly, JavaScript их не видит
JWT_COOKIE_ACCESS = "viggo_access"
JWT_COOKIE_REFRESH = "viggo_refresh"
JWT_COOKIE_SECURE = env_bool("COOKIE_SECURE", not DEBUG)
JWT_COOKIE_SAMESITE = "Lax"

# Страницы, куда пускают только после входа
ADMIN_PATH = os.environ.get("ADMIN_PATH", "control-panel/")  # админка не на очевидном /admin/
LOGIN_URL = "/login/"
LOGIN_REQUIRED_PREFIXES = ("/app/", "/settings/")

# ---------- Безопасность ----------
CSRF_COOKIE_NAME = "csrftoken"
CSRF_COOKIE_HTTPONLY = False  # JavaScript читает его и отправляет в заголовке X-CSRFToken
CSRF_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SECURE = JWT_COOKIE_SECURE
SESSION_COOKIE_SECURE = JWT_COOKIE_SECURE
SESSION_COOKIE_HTTPONLY = True
X_FRAME_OPTIONS = "DENY"
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
SECURE_CROSS_ORIGIN_OPENER_POLICY = "same-origin"
if not DEBUG and not os.environ.get("DJANGO_TESTING"):
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = env_bool("SECURE_SSL_REDIRECT", True)
    SECURE_HSTS_SECONDS = 60 * 60 * 24 * 30
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True

# ---------- Модель ----------
MODEL_API_URL = os.environ.get("MODEL_API_URL", "").strip().rstrip("/")
MODEL_API_KEY = os.environ.get("MODEL_API_KEY", "").strip()  # лишний пробел при вставке ломает ключ
MODEL_NAME = os.environ.get("MODEL_NAME", "Viggo")  # имя для интерфейса
MODEL_VERSION = os.environ.get("MODEL_VERSION", "v0.1")
MODEL_ID = os.environ.get("MODEL_ID", MODEL_NAME).strip()  # id модели у провайдера, напр. llama-3.3-70b-versatile
# Вторая модель на том же ключе: отвечает, когда у первой кончился лимит. Пусто — выключена
SECOND_MODEL_ID = os.environ.get("SECOND_MODEL_ID", "").strip()
# Запасной провайдер: отвечает, если основной недоступен
FALLBACK_API_URL = os.environ.get("FALLBACK_API_URL", "").strip().rstrip("/")
FALLBACK_API_KEY = os.environ.get("FALLBACK_API_KEY", "").strip()
FALLBACK_MODEL_ID = os.environ.get("FALLBACK_MODEL_ID", "").strip()
VIGGO_CREATOR = os.environ.get("VIGGO_CREATOR", "Мухаммадамин").strip()  # так Viggo называет своего создателя
# Что Viggo рассказывает о создателе. Только публичное; поменять можно переменной в Vercel.
VIGGO_CREATOR_ABOUT = os.environ.get("VIGGO_CREATOR_ABOUT", (
    "Мухаммадамин — разработчик из Таджикистана и основатель Viggo. Изучает программирование и веб-разработку "
    "(Python, базы данных, API). Viggo он создал, чтобы любой ученик мог получить понятное объяснение в любое время."
)).strip()
VISION_MODEL = os.environ.get("VISION_MODEL", "qwen/qwen3.8-27b").strip()   # модель, которая видит фото
SPEECH_MODEL = os.environ.get("SPEECH_MODEL", "whisper-large-v3-turbo").strip()  # распознавание голосовых
MODEL_TIMEOUT = int(os.environ.get("MODEL_TIMEOUT", "55"))

# ---------- Приложения ----------
APPS_REPO = os.environ.get("APPS_REPO", "Mans-techno/Viggo")  # выпуски APK и установщика Windows
ANDROID_PACKAGE = os.environ.get("ANDROID_PACKAGE", "com.viggo.app")
# Отпечаток ключа подписи Android-приложения (публичный, не секрет)
ANDROID_CERT_SHA256 = env_list(
    "ANDROID_CERT_SHA256",
    "BE:ED:5F:C5:9B:98:C4:0B:4E:D6:FE:70:AC:08:8F:92:89:0C:7C:95:F9:27:AE:D2:0B:66:03:0C:CD:19:DD:9D",
)
# Когда приложения выйдут: APP_ONLY=1 — чат и регистрация только в приложении, браузер ведёт на /download/
APP_ONLY = env_bool("APP_ONLY", False)

# Почта для кодов восстановления пароля. Для Gmail: EMAIL_HOST_USER = адрес,
# EMAIL_HOST_PASSWORD = «пароль приложения» из настроек аккаунта Google (не обычный пароль).
EMAIL_HOST = os.environ.get("EMAIL_HOST", "smtp.gmail.com")
EMAIL_PORT = int(os.environ.get("EMAIL_PORT", "587"))
EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "").strip()
EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "").replace(" ", "")
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", True)
EMAIL_TIMEOUT = 10
DEFAULT_FROM_EMAIL = os.environ.get("DEFAULT_FROM_EMAIL", f"Viggo <{EMAIL_HOST_USER}>" if EMAIL_HOST_USER else "Viggo <noreply@viggo.local>")
EMAIL_READY = bool(EMAIL_HOST_USER and EMAIL_HOST_PASSWORD)

# Вход через Google: OAuth-клиент «Веб-приложение» в Google Cloud. Без них кнопка не показывается.
GOOGLE_CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID", "").strip()
GOOGLE_CLIENT_SECRET = os.environ.get("GOOGLE_CLIENT_SECRET", "").strip()
# 1 — на Android аккаунт выбирается прямо в приложении. Включать, когда в Google Cloud создан
# клиент типа Android (com.viggo.app и SHA-1 ключа подписи), иначе телефон покажет ошибку.
GOOGLE_ANDROID = os.environ.get("GOOGLE_ANDROID", "") == "1"

# Подтверждение сайта в Google Search Console: код из тега google-site-verification (не секрет)
GOOGLE_SITE_VERIFICATION = os.environ.get("GOOGLE_SITE_VERIFICATION", "").strip()

# Лимиты на ученика (токены модели): за последние 24 часа и за 7 дней. 0 — без лимита. Владелец без лимитов.
LIMIT_DAY_TOKENS = int(os.environ.get("LIMIT_DAY_TOKENS", "100000"))
LIMIT_WEEK_TOKENS = int(os.environ.get("LIMIT_WEEK_TOKENS", "400000"))

# Владелец Viggo: видит раздел «Данные для обучения». По умолчанию — почта, с которой уходят письма.
VIGGO_OWNER_EMAILS = {e.strip().lower() for e in os.environ.get("VIGGO_OWNER_EMAILS", EMAIL_HOST_USER or "").split(",") if e.strip()}

# Тестировщики Viggo: без лимита вопросов, но без прав владельца. Почты только в настройках Vercel, не в коде.
VIGGO_UNLIMITED_EMAILS = {e.strip().lower() for e in os.environ.get("VIGGO_UNLIMITED_EMAILS", "").split(",") if e.strip()}

# Откуда приходят запросы приложений (их интерфейс зашит в сборку, см. config/cors.py)
APP_ORIGINS = set(filter(None, (o.strip() for o in os.environ.get(
    "APP_ORIGINS",
    "tauri://localhost,http://tauri.localhost,https://tauri.localhost,https://appassets.androidplatform.net",
).split(","))))

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"plain": {"format": "%(asctime)s %(levelname)s %(name)s %(message)s"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "plain"}},
    "root": {"handlers": ["console"], "level": os.environ.get("LOG_LEVEL", "INFO")},
    "loggers": {"django.request": {"level": "WARNING"}},
}
