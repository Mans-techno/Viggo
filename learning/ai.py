"""Связь с моделью, системная подсказка и автоматическая память."""
import logging
import re

import requests
from django.conf import settings
from django.core.cache import cache

log = logging.getLogger("viggo.ai")

HISTORY_LIMIT = 20
MAX_FACTS = 40

LEVELS = {"beginner": "начинающий", "intermediate": "средний", "advanced": "продвинутый"}
STYLES = {
    "steps": "объясняй по шагам, каждый шаг короткий",
    "short": "отвечай кратко, без лишнего",
    "detailed": "объясняй подробно, с примерами и аналогиями",
}
LANGS = {"ru": "русском", "en": "английском", "tg": "таджикском"}


def build_system_prompt(user, facts):
    lines = [
        "Ты Viggo — ИИ-наставник для обучения. Помогаешь учиться чему угодно: программированию, "
        "базам данных, математике, физике, языкам, истории и другим предметам.",
        "Правила: не выдавай готовый ответ сразу, если ученик решает задачу сам — сначала подскажи; "
        "проверяй понимание вопросом в конце; честно говори, если не уверен; код показывай в блоках ```.",
        f"Ученика зовут {user.name}. Уровень: {LEVELS.get(user.level, 'начинающий')}.",
        f"Стиль: {STYLES.get(user.answer_style, STYLES['steps'])}.",
        f"Отвечай на {LANGS.get(user.language, 'русском')} языке, если ученик сам не пишет на другом.",
    ]
    if user.goals:
        lines.append(f"Цели ученика: {user.goals[:300]}.")
    if facts:
        lines.append("Что ты помнишь об ученике:\n- " + "\n- ".join(f[:200] for f in facts[:MAX_FACTS]))
    return "\n".join(lines)


def demo_reply(user, facts):
    remembered = ("Я помню: " + "; ".join(facts[:5]) + ".") if facts else "Расскажи о себе, и я это запомню."
    return (
        f"{user.name}, сейчас модель Viggo не подключена к серверу, поэтому это демо-ответ.\n\n"
        "Диалоги и память уже сохраняются в твоём аккаунте. " + remembered
    )


# ---------- Провайдеры модели ----------
# Основной: MODEL_API_URL / MODEL_API_KEY / MODEL_ID (своя модель или временно Groq/OpenRouter).
# Запасной: FALLBACK_API_URL / FALLBACK_API_KEY / FALLBACK_MODEL_ID — отвечает, если основной недоступен.
# Любой OpenAI-совместимый API: https://api.groq.com/openai/v1, https://openrouter.ai/api/v1, свой сервер.
THINK_RE = re.compile(r"<think>.*?</think>", re.S | re.I)
STATUS_CACHE_KEY = "viggo:model_online"
STATUS_TTL = 60


def _base(url):
    url = (url or "").rstrip("/")
    return url if url.endswith("/v1") else url + "/v1"


def providers():
    """Список настроенных провайдеров по порядку: основной, затем запасной."""
    out = []
    for url, key, model, name in (
        (settings.MODEL_API_URL, settings.MODEL_API_KEY, settings.MODEL_ID, "primary"),
        (settings.FALLBACK_API_URL, settings.FALLBACK_API_KEY, settings.FALLBACK_MODEL_ID, "fallback"),
    ):
        if url and model:
            out.append({"name": name, "base": _base(url), "key": key, "model": model})
    return out


def _headers(p):
    h = {"Content-Type": "application/json"}
    if p["key"]:
        h["Authorization"] = f"Bearer {p['key']}"
    if "openrouter.ai" in p["base"]:
        h["X-Title"] = "Viggo"  # OpenRouter просит название приложения
    return h


def is_configured():
    return bool(providers())


def model_online():
    """Есть ли живой провайдер. Результат кэшируется на минуту, чтобы не тормозить страницы."""
    if not is_configured():
        return False
    cached = cache.get(STATUS_CACHE_KEY)
    if cached is not None:
        return cached
    online = False
    for p in providers():
        # /v1/models есть у Groq/OpenRouter, /health — у нашего сервера из Colab
        for url in (p["base"] + "/models", p["base"][:-3] + "/health"):
            try:
                if requests.get(url, headers=_headers(p), timeout=4).ok:
                    online = True
                    break
            except requests.RequestException:
                continue
        if online:
            break
    cache.set(STATUS_CACHE_KEY, online, STATUS_TTL)
    return online


def _error_detail(e):
    """Код ответа и короткое сообщение провайдера (например «invalid_api_key»)."""
    resp = getattr(e, "response", None)
    if resp is None:
        return ""
    try:
        err = resp.json().get("error", {})
        msg = err.get("code") or err.get("message", "") if isinstance(err, dict) else str(err)
    except ValueError:
        msg = ""
    return f"HTTP {resp.status_code} {str(msg)[:120]}".strip()


def status(deep=False):
    """Для /healthz: настроен ли провайдер и что он отвечает (без ключей)."""
    out = []
    for p in providers():
        try:
            r = requests.get(p["base"] + "/models", headers=_headers(p), timeout=5)
            code = r.status_code
        except requests.RequestException as e:
            code = type(e).__name__
        item = {"name": p["name"], "host": p["base"].split("/")[2], "model": p["model"], "http": code}
        if deep:
            # Один короткий ответ модели: проверяет ключ, модель и формат запроса целиком
            try:
                r = requests.post(p["base"] + "/chat/completions", headers=_headers(p), timeout=20, json={
                    "model": p["model"], "max_tokens": 5,
                    "messages": [{"role": "user", "content": "Ответь одним словом: привет"}]})
                r.raise_for_status()
                item["chat"] = "ok"
            except requests.RequestException as e:
                item["chat"] = _error_detail(e) or type(e).__name__
        out.append(item)
    return out


def clean_reply(text):
    """Убирает скрытые рассуждения (<think>…</think>), которые выдают некоторые модели."""
    return THINK_RE.sub("", text or "").strip()


def ask_model(system_prompt, history):
    """history: список {'role', 'content'}. Возвращает (текст, id модели) или (None, '') при ошибке."""
    messages = [{"role": "system", "content": system_prompt}] + history[-HISTORY_LIMIT:]
    for p in providers():
        payload = {"model": p["model"], "messages": messages, "max_tokens": 1200, "temperature": 0.4}
        try:
            r = requests.post(p["base"] + "/chat/completions", json=payload,
                              headers=_headers(p), timeout=settings.MODEL_TIMEOUT)
            r.raise_for_status()
            text = clean_reply(r.json()["choices"][0]["message"]["content"])
            if text:
                cache.set(STATUS_CACHE_KEY, True, STATUS_TTL)
                return text, p["model"]
        except (requests.RequestException, KeyError, IndexError, ValueError, TypeError) as e:
            # В лог не попадают ключи и текст сообщений — только провайдер, код и причина от провайдера
            log.warning("Провайдер %s не ответил: %s %s", p["name"], type(e).__name__, _error_detail(e))
    if is_configured():
        cache.set(STATUS_CACHE_KEY, False, STATUS_TTL)
    return None, ""


# ---------- Автопамять: простые правила, без отправки данных куда-либо ----------
NAME = r"([A-ZА-ЯЁ][a-zа-яё\-]{1,29})"
RULES = [
    ("Имя", re.compile(r"\bменя зовут\s+" + NAME, re.I), lambda m: f"Имя: {m.group(1)}"),
    ("Имя", re.compile(r"\bmy name is\s+" + NAME, re.I), lambda m: f"Имя: {m.group(1)}"),
    ("Возраст", re.compile(r"\bмне\s+(\d{1,2})\s*(год|года|лет)\b", re.I), lambda m: f"Возраст: {m.group(1)}"),
    ("Уровень", re.compile(r"\bя\s+(только\s+)?(начал|начала|начинаю|новичок)", re.I), lambda m: "Уровень: начинающий"),
    ("", re.compile(r"\bя\s+(учу|изучаю|прохожу|готовлюсь к)\s+([^.,!?\n]{2,50})", re.I),
     lambda m: f"Изучает: {m.group(2).strip()}"),
    ("Учёба", re.compile(r"\bя\s+учусь\s+(в|на)\s+([^.,!?\n]{2,50})", re.I), lambda m: f"Учится {m.group(1)} {m.group(2).strip()}"),
    ("Работа", re.compile(r"\bя\s+работаю\s+([^.,!?\n]{2,50})", re.I), lambda m: f"Работает {m.group(1).strip()}"),
    ("", re.compile(r"\bмне\s+(сложно|трудно|непонятно)\s+([^.!?\n]{2,60})", re.I),
     lambda m: f"Трудности: {m.group(2).strip()}"),
]


def extract_facts(text):
    """Возвращает [(ключ, факт)]: ключ не пустой, если такой факт у человека бывает только один."""
    found = []
    for key, rx, make in RULES:
        m = rx.search(text)
        if m:
            found.append((key, make(m)[:200]))
    return found
