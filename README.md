# Viggo — ИИ-наставник для учёбы

Django-приложение: сайт, регистрация и вход по JWT, чат с твоей моделью, память о пользователе, настройки и помощь. Работает на компьютере и телефоне.

## Структура

| Папка | Что внутри |
|---|---|
| `config/` | Настройки Django, адреса (urls), WSGI |
| `accounts/` | Пользователь, JWT, CSRF, middleware, регистрация/вход/выход, настройки, смена пароля, удаление аккаунта |
| `learning/` | Диалоги, сообщения, память, связь с моделью (`ai.py`) |
| `pages/` | Страницы: главная, вход, регистрация, чат, настройки, помощь, 404/500 |
| `templates/`, `static/` | HTML, CSS, JS |
| `server/viggo_server_colab.ipynb` | Запускает твою модель в Colab и выдаёт адрес для сайта |
| `tests/` | 17 тестов: вход, CSRF, JWT, изоляция данных, память |

## Безопасность

**Вход (JWT)**
- После входа сервер кладёт два токена в **httpOnly cookie** (JavaScript их не видит, поэтому XSS не может их украсть): access на 15 минут и refresh на 30 дней.
- **Ротация:** при каждом обновлении выдаётся новый refresh, старый попадает в **чёрный список**. Украденный старый токен не сработает.
- Выход, смена пароля и удаление аккаунта отзывают токены. Смена пароля выкидывает все другие устройства.
- `JWTCookieMiddleware` сам обновляет просроченный access, поэтому пользователь не вылетает каждые 15 минут.

**CSRF**
- Встроенный `CsrfViewMiddleware` Django плюс `csrf_protect` на каждом API. DRF по умолчанию это отключает, в проекте защита включена обратно.
- JS берёт токен из cookie `csrftoken` и отправляет в заголовке `X-CSRFToken`. Cookie с флагом `SameSite=Lax`.

**Middleware**
| Middleware | Что делает |
|---|---|
| `RequestIDMiddleware` | id каждого запроса в логах и в заголовке `X-Request-ID` |
| `SecurityHeadersMiddleware` | Content-Security-Policy (только свои скрипты), Permissions-Policy, no-store для API |
| `JWTCookieMiddleware` | Пользователь из JWT, тихое обновление токенов |
| `LoginRequiredPagesMiddleware` | `/app/` и `/settings/` только после входа |

**Ещё**
- Пароли: хэш PBKDF2 и проверка надёжности (длина, частые пароли, только цифры, похожесть на email).
- Ограничение частоты: вход и регистрация — 10 в минуту, сообщения — 20 в минуту.
- Одинаковая ошибка для «нет такого email» и «неверный пароль»: нельзя проверить, зарегистрирован ли человек.
- Все запросы к диалогам и памяти фильтруются по владельцу: чужое = 404.
- В продакшене: HTTPS-редирект, HSTS, Secure cookie, защита от фреймов. Админка спрятана на секретном пути `ADMIN_PATH`.

## Запуск у себя

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows (на Mac/Linux: source .venv/bin/activate)
pip install -r requirements-dev.txt
copy .env.example .env          # на Mac/Linux: cp .env.example .env
python manage.py migrate
python manage.py createsuperuser   # аккаунт для админки
python manage.py runserver
```
Открой http://127.0.0.1:8000. Тесты: `pytest`.

## Запуск в интернете (Vercel)

Сайт живёт на Vercel: каждый push в `main` выкладывается автоматически.

1. **База обязательна.** Vercel → проект → Storage → Create Database → Neon (Free) → подключить к проекту. Переменная `DATABASE_URL` появится сама, миграции применяются при сборке (`build_vercel.py`). Без базы сайт работает на временной SQLite: аккаунты теряются.
2. Переменные окружения: `SECRET_KEY`, `JWT_SIGNING_KEY`, `ADMIN_PATH`, `MODEL_NAME`, `MODEL_VERSION` и модель (ниже). Необязательно: `REDIS_URL` — общие лимиты запросов.
3. На своём сервере вместо Vercel: `pip install -r requirements.txt`, `gunicorn config.wsgi`, Postgres в `DATABASE_URL`.

## Подключение модели

Подходит любой OpenAI-совместимый API (см. `.env.example`):

- **Сейчас — Groq:** `MODEL_API_URL=https://api.groq.com/openai/v1`, `MODEL_ID=llama-3.3-70b-versatile`, `MODEL_API_KEY` — ключ из console.groq.com.
- **Своя модель:** `server/viggo_server_colab.ipynb` в Colab выдаёт адрес и ключ. Поставь её основной, а Groq перенеси в `FALLBACK_API_URL` / `FALLBACK_API_KEY` / `FALLBACK_MODEL_ID` — он ответит, если своя модель не в сети.

Пока модель не настроена, чат работает в демо-режиме: диалоги и память сохраняются, демо-ответы в контекст модели не попадают.

## Новая версия модели
Обучил и загрузил адаптер → поменяй `ADAPTER` в Colab-ноутбуке и `MODEL_VERSION` в переменных окружения.

## Что дальше
- Подтверждение email и восстановление пароля (нужен почтовый сервис).
- Redis для лимитов, если серверов станет несколько.
- Потоковые ответы (текст появляется по мере генерации).
