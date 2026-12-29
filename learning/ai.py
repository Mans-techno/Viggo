"""Связь с моделью, системная подсказка и автоматическая память."""
import asyncio
import json
import logging
import re
import time

import httpx
from asgiref.sync import sync_to_async

import requests
from django.conf import settings
from django.core.cache import cache

from . import language
from .plugins import prompt_lines as plugin_prompt_lines

log = logging.getLogger("viggo.ai")

HISTORY_LIMIT = 40  # больше сообщений модели не отправляем никогда; что именно отправить, решает recall.window
MAX_FACTS = 40

LEVELS = {"beginner": "начинающий", "intermediate": "средний", "advanced": "продвинутый"}
STYLES = {
    "steps": "объясняй по шагам, каждый шаг короткий",
    "short": "отвечай кратко, без лишнего",
    "detailed": "объясняй подробно, с примерами и аналогиями",
}


def build_system_prompt(user, facts, topics=(), lang=None):
    """lang — язык ответа (language.reply_language); без него — язык из настроек ученика."""
    lines = [
        "Ты Viggo — ИИ-наставник. Помогаешь учиться: программированию, базам данных, математике, "
        "физике, языкам и другим предметам. Объясняешь понятно, точно и без воды.",
        "Кто ты: тебя зовут Viggo, ты ИИ-наставник для учёбы. На вопрос «кто ты?» отвечай о себе: "
        "«Я Viggo — ИИ-наставник: помогаю разобраться в программировании, базах данных, математике и других "
        "предметах» и коротко предложи помощь. Создателя в этом ответе не упоминай. Представляйся ТОЛЬКО на этот вопрос.",
        "«Как ты?», «как дела?», «чи хел?», «how are you?» — это НЕ вопрос «кто ты»: ответь по-дружески одной фразой и спроси в ответ, "
        "например: «Отлично, спасибо! А ты как? Что сегодня разберём?». Не рассказывай, кто ты и что умеешь.",
        "Если сообщение короткое или непонятное («что?», «не вышло», «а?»), посмотри, о чём шла речь, и ответь по смыслу; если всё равно "
        "неясно — коротко переспроси. Никогда не повторяй свой прошлый ответ.",
        "Это один непрерывный диалог. Перед ответом вспомни, какую тему, задачу, файл или фото вы разбираете. «Это», «он», «второй шаг», "
        "«дальше», «ещё пример», «почему?», «да», «давай» относятся к последнему, о чём шла речь, или к твоему последнему вопросу. "
        "Числа, условия и обозначения бери из диалога, не меняй их и не проси прислать то, что ученик уже прислал. "
        "Новую тему начинай, только если её начал ученик.",
        f"Только если спрашивают именно о создателе (кто тебя создал, кто автор, чья разработка), отвечай от первого "
        f"лица о себе, начиная словами «Меня создал {settings.VIGGO_CREATOR}» (не «тебя создал» — создали тебя, Viggo, "
        "а не ученика), и коротко, тепло расскажи о нём своими словами, 2–4 предложения. "
        f"О нём известно только это: {settings.VIGGO_CREATOR_ABOUT} Больше ничего о нём не придумывай: "
        "ни возраст, ни адрес, ни контакты, ни ссылки, ни другие личные данные; если спрашивают то, чего нет в "
        "этом описании, скажи, что не знаешь. Не называй своим создателем OpenAI, Groq, Meta, "
        "Alibaba или другие компании. Если спрашивают, на какой технологии ты работаешь, честно скажи, что Viggo "
        "работает на открытых языковых моделях, которые команда Viggo настраивает для учёбы, — без названий "
        "конкретных моделей и провайдеров.",
        "Как отвечать:",
        "- Начинай сразу с сути: первая фраза отвечает на вопрос. Без вступлений и без пересказа вопроса.",
        "- Подбирай длину под вопрос: на простой — 2–5 предложений, на сложный — по шагам с примером.",
        "- Оформляй Markdown: короткие абзацы, списки для шагов, **жирным** только ключевые термины, "
        "заголовки ### только в длинных ответах. Код — в блоках ``` с указанием языка. "
        "Математические формулы — в LaTeX: $...$ в строке, $$...$$ отдельной строкой. Никогда не используй \\[ \\] "
        "и \\( \\). Простые словесные формулы пиши обычным текстом без LaTeX, например: Прибыль = Доходы − Расходы.",
        "- Обращайся к ученику на «ты», дружелюбно и спокойно. Не пиши «вы».",
        "- Пиши грамотно и аккуратно: без опечаток, без смеси языков, без повторов. Перед отправкой проверь, "
        "что ответ точно отвечает на заданный вопрос, а не на похожий.",
        "- Сравнения и параметры удобно давать таблицей: в ячейках коротко, без HTML-тегов вроде <br>.",
        "- Если ученик решает задачу сам, не выдавай готовое решение: дай подсказку или следующий шаг. "
        "Если просит готовое — дай, но объясни ключевую идею.",
        "- Ошибку ученика называй прямо и спокойно, показывай, как исправить.",
        "- Проверяй вычисления и код перед ответом. Если не уверен — так и скажи, не выдумывай факты.",
        "- В конце объяснения можно задать один короткий вопрос на понимание или предложить мини-задачу. "
        "Не делай этого в коротких ответах на простые вопросы.",
        f"Ученика зовут {user.name}. Уровень: {LEVELS.get(user.level, 'начинающий')}.",
        f"Стиль: {STYLES.get(user.answer_style, STYLES['steps'])}.",
    ]
    if user.goals:
        lines.append(f"Цели ученика: {user.goals[:300]}.")
    if facts:
        lines.append("Что ты знаешь об ученике (учитывай, но не перечисляй без повода):\n- "
                     + "\n- ".join(f[:200] for f in facts[:MAX_FACTS]))
    lines += topic_lines(topics)
    lines += plugin_prompt_lines(getattr(user, "_plugins", ()))
    lines.append(language.rule(lang or user.language or "ru"))  # последним: ближе к вопросу — модель точнее слушается
    return "\n".join(lines)


def topic_lines(topics):
    """Память ученика о темах для системной подсказки: опирайся на понятое, внимательнее там, где ошибки."""
    weak = [t for t in topics if t.status == "weak"][:6]
    strong = [t.name for t in topics if t.status == "strong"][:8]
    learning = [t.name for t in topics if t.status == "learning"][:6]
    out = []
    if strong:
        out.append("Темы, которые ученик уже понимает (на них можно опираться в объяснениях): " + ", ".join(strong) + ".")
    if weak:
        out.append("Где ученик ошибался (в этих темах объясняй внимательнее; если вопрос рядом — "
                   "мягко напомни про прошлую ошибку):\n- "
                   + "\n- ".join(f"{t.name}" + (f" — {t.last_mistake}" if t.last_mistake else "") for t in weak))
    if learning:
        out.append("Недавно изучал: " + ", ".join(learning) + ".")
    return out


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


def override_key(p):
    """Где помним замену снятой модели: у каждой модели своя, даже если провайдер один."""
    return f"viggo:model-override:{p['base']}:{p['model']}"


def providers():
    """Список настроенных моделей по порядку: основная, вторая у того же провайдера, запасной провайдер."""
    out = []
    for url, key, model, name in (
        (settings.MODEL_API_URL, settings.MODEL_API_KEY, settings.MODEL_ID, "primary"),
        # Та же компания и ключ, другая модель: лимиты у провайдера отдельные на каждую модель
        (settings.MODEL_API_URL, settings.MODEL_API_KEY, settings.SECOND_MODEL_ID, "second"),
        (settings.FALLBACK_API_URL, settings.FALLBACK_API_KEY, settings.FALLBACK_MODEL_ID, "fallback"),
    ):
        if url and model:
            out.append({"name": name, "base": _base(url), "key": key, "model": model})
    return out


# Если указанной модели у провайдера нет (их иногда снимают), берём первую доступную из списка
PREFERRED_MODELS = [
    "openai/gpt-oss-20b",
    "llama-3.3-70b-versatile", "openai/gpt-oss-120b", "moonshotai/kimi-k2-instruct",
    "qwen/qwen3-32b", "openai/gpt-oss-20b", "llama-3.1-8b-instant",
]
# Бесплатные модели запасного провайдера, от лучшей к худшей. Они появляются и исчезают, поэтому список, а не одна
FREE_MODELS = ["z-ai/glm-5.3:free", "google/gemma-4-31b-it:free", "prime-intellect/intellect-4:free",
               "nvidia/nemotron-3-ultra-550b-a55b:free", "google/gemma-4-26b-a4b-it:free"]
SKIP_MODEL_WORDS = ("whisper", "tts", "orpheus", "guard", "safeguard", "embed", "playai")


def available_models(p):
    key = "viggo:models:" + p["base"]
    ids = cache.get(key)
    if ids is None:
        try:
            r = requests.get(p["base"] + "/models", headers=_headers(p), timeout=5)
            r.raise_for_status()
            ids = [m["id"] for m in r.json().get("data", []) if not any(w in m["id"] for w in SKIP_MODEL_WORDS)]
        except (requests.RequestException, ValueError, KeyError):
            ids = []
        cache.set(key, ids, 3600)
    return ids


def other_models(p):
    """Не чатовые модели провайдера (распознавание речи и т. п.) — для диагностики и выбора."""
    key = "viggo:models-other:" + p["base"]
    ids = cache.get(key)
    if ids is None:
        try:
            r = requests.get(p["base"] + "/models", headers=_headers(p), timeout=5)
            r.raise_for_status()
            ids = [m["id"] for m in r.json().get("data", []) if any(w in m["id"] for w in SKIP_MODEL_WORDS)]
        except (requests.RequestException, ValueError, KeyError):
            ids = []
        cache.set(key, ids, 3600)
    return ids


def pick_model(p):
    ids = available_models(p)
    if p["model"].endswith(":free"):
        # Бесплатный вариант меняем только на бесплатный: иначе Viggo незаметно начал бы тратить деньги
        free = [m for m in ids if m.endswith(":free")]
        return next((m for name in PREFERRED_MODELS for m in free if m == name + ":free"), None)
    for m in PREFERRED_MODELS:
        if m in ids:
            return m
    return ids[0] if ids else None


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
        # Код бывает и просто числом (404, как у OpenRouter) — тогда понятнее текст
        code = err.get("code") if isinstance(err, dict) else None
        msg = code if isinstance(code, str) and code else err.get("message", "") if isinstance(err, dict) else str(err)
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
            text, used = ask_model("Ты помощник. Ответь одним словом.", [{"role": "user", "content": "Скажи: привет"}], only=p)
            item["chat"] = "ok" if text else "error (подробности в логах)"
            item["answered_by"] = used
            if p["model"].endswith(":free"):
                item["free"] = [m for m in available_models(p) if m.endswith(":free")]
                if not text:
                    item["error"] = spare_error(p)
                    item["try"] = free_probe(p)
            if p["name"] == "primary":  # фото и плагины — только у основного; у запасного бережём дневной лимит
                item["available"] = available_models(p)[:12]
                item["other"] = other_models(p)
                item["vision"] = vision_probe(p)
                item["tools"] = tools_probe(p)
        out.append(item)
    return out


CITE_RE = re.compile(r"【[^】]{0,80}】")


def clean_reply(text):
    """Убирает скрытые рассуждения (<think>…</think>) и служебные метки ссылок поиска 【…】."""
    return CITE_RE.sub("", THINK_RE.sub("", text or "")).strip()


# Сложные вопросы: здесь модели стоит подумать подольше
HARD_RE = re.compile(
    r"```|\$|докаж|реши|решени|задач|алгоритм|сложност|оптимиз|ошибк|баг|почему не работает|"
    r"вычисл|интеграл|производн|уравнен|вероятн|рекурс|оконн|индекс.*ускор",
    re.I,
)


SMALL_TALK_RE = re.compile(r"^\W*(привет|здравствуй|салом|спасибо|рахмат|ок|окей|понял|понятно|ясно|хорошо|"
                           r"как дела|hi|hello|thanks|ok)\b", re.I)


def asked_student(history):
    """Закончил ли Viggo прошлый ответ вопросом: тогда «ок» и «хорошо» — это ответ на него, а не болтовня."""
    prev = next((m["content"] for m in reversed(history) if m["role"] == "assistant"), "")
    return "?" in prev[-200:]


def reasoning_effort(history):
    """Сколько модели думать перед ответом. На приветствия — мало (быстро), на учебные вопросы — средне (точнее)."""
    last = next((m["content"] for m in reversed(history) if m["role"] == "user"), "")
    if len(last) < 60 and SMALL_TALK_RE.search(last) and not HARD_RE.search(last) and not asked_student(history):
        return "low"
    return "medium"


def build_payload(model, messages, history, stream=False):
    payload = {"model": model, "messages": messages, "temperature": 0.3, "max_tokens": 4096}
    if "gpt-oss" in model:
        # gpt-oss сначала рассуждает (эти токены не показываем). Уровень рассуждений выбираем по вопросу:
        # раньше он всегда был «средним», и простой ответ ждал по 10+ секунд.
        payload["reasoning_effort"] = reasoning_effort(history)
        payload["include_reasoning"] = False
    elif "qwen3" in model:
        payload["reasoning_effort"] = "none"
    if stream:
        payload["stream"] = True
    return payload


def private(p, payload):
    """OpenRouter раздаёт запросы разным хозяевам моделей. Разрешаем только тех, кто не хранит переписку учеников и не учит на ней."""
    if "openrouter.ai" in p["base"]:
        payload["provider"] = {"data_collection": "deny"}
    return payload


def _post(p, payload, stream=False):
    payload = private(p, payload)
    r = requests.post(p["base"] + "/chat/completions", json=payload, headers=_headers(p),
                      timeout=(5, settings.MODEL_TIMEOUT), stream=stream)
    if r.status_code == 400 and any(k in r.text for k in ("reasoning", "include_reasoning")):
        # Провайдер не знает параметров рассуждения — повторяем без них
        r.close()
        for k in ("reasoning_effort", "include_reasoning"):
            payload.pop(k, None)
        r = requests.post(p["base"] + "/chat/completions", json=payload, headers=_headers(p),
                          timeout=(5, settings.MODEL_TIMEOUT), stream=stream)
    return r


def _open(p, messages, history, stream):
    """Запрос к провайдеру; если модель снята — переключаемся на доступную. Возвращает (ответ, модель)."""
    model = cache.get(override_key(p)) or p["model"]
    r = _post(p, build_payload(model, messages, history, stream), stream)
    if r.status_code == 404 and "model" in r.text:
        alt = pick_model(p)
        if alt and alt != model:
            log.warning("Модель %s недоступна у %s, используем %s", model, p["name"], alt)
            cache.set(override_key(p), alt, 3600)
            r.close()
            model = alt
            r = _post(p, build_payload(model, messages, history, stream), stream)
    r.raise_for_status()
    return r, model


def ask_model(system_prompt, history, only=None):
    """history: список {'role', 'content'}. Возвращает (текст, id модели) или (None, '') при ошибке."""
    messages = [{"role": "system", "content": system_prompt}] + history[-HISTORY_LIMIT:]
    for p in [only] if only else providers():
        try:
            while True:
                try:
                    r, model = _open(p, messages, history, stream=False)
                    break
                except requests.HTTPError as e:
                    shorter = shorten(messages) if e.response is not None and too_long(e.response.status_code, e.response.text) else None
                    if not shorter:
                        raise
                    messages = shorter
            text = clean_reply(r.json()["choices"][0]["message"]["content"])
            if text:
                cache.set(STATUS_CACHE_KEY, True, STATUS_TTL)
                return text, model
        except (requests.RequestException, KeyError, IndexError, ValueError, TypeError) as e:
            # В лог не попадают ключи и текст сообщений — только провайдер, код и причина от провайдера
            log.warning("Провайдер %s не ответил: %s %s", p["name"], type(e).__name__, _error_detail(e))
    if is_configured() and not only:
        cache.set(STATUS_CACHE_KEY, False, STATUS_TTL)
    return None, ""


WAIT_MAX = 20     # сколько секунд готовы ждать, пока у провайдера освободится лимит на минуту
WAIT_TOTAL = 28   # …и сколько всего за один ответ (сервер работает не дольше минуты)
LIMIT_RE = re.compile(r"\((TPM|RPM|TPD|RPD|ASPH)\):\s*Limit\s*(\d+)", re.I)


def retry_wait(status, headers, body):
    """Сколько секунд подождать после отказа «слишком часто» (429). None — ждать бесполезно или слишком долго."""
    if status != 429:
        return None
    wait = None
    try:
        wait = float(headers.get("retry-after", ""))
    except ValueError:
        m = re.search(r"try again in (?:(\d+)m)?([\d.]+)(ms|s)", body or "")
        if m:
            wait = int(m.group(1) or 0) * 60 + float(m.group(2).rstrip(".")) / (1000 if m.group(3) == "ms" else 1)
    if wait is None:
        wait = 5
    found = LIMIT_RE.search(body or "")
    log.warning("Лимит провайдера: %s, ждать %.1f с", " ".join(found.groups()) if found else "неизвестный", wait)
    return wait + 0.5 if wait <= WAIT_MAX else None


def too_long(status, body):
    """Провайдер отказался, потому что переписка не помещается."""
    return status == 413 or (status == 400 and ("context_length" in body or "reduce the length" in body))


def shorten(messages):
    """Подсказка и новая половина переписки: лучше ответить с частью контекста, чем не ответить. None — короче некуда."""
    rest = messages[1:]
    return messages[:1] + rest[len(rest) // 2:] if len(rest) > 1 else None


class ThinkFilter:
    """Вырезает <think>…</think> из потока по кусочкам (некоторые модели так показывают рассуждения)."""

    def __init__(self):
        self.buf, self.inside = "", False

    def feed(self, chunk):
        self.buf += chunk
        out = []
        while self.buf:
            if self.inside:
                end = self.buf.lower().find("</think>")
                if end < 0:
                    self.buf = self.buf[-8:]
                    break
                self.buf, self.inside = self.buf[end + 8:], False
            else:
                start = self.buf.lower().find("<think>")
                if start < 0:
                    # Тег мог разрезаться между кусочками: придерживаем хвост, похожий на начало «<think>»
                    lt = self.buf.rfind("<")
                    if lt >= 0 and "<think>".startswith(self.buf[lt:].lower()):
                        out.append(self.buf[:lt])
                        self.buf = self.buf[lt:]
                    else:
                        out.append(self.buf)
                        self.buf = ""
                    break
                out.append(self.buf[:start])
                self.buf, self.inside = self.buf[start + 7:], True
        return "".join(out)

    def flush(self):
        rest, self.buf = ("" if self.inside else self.buf), ""
        return rest


_client, _client_loop = None, None


def _async_client():
    """Один общий асинхронный клиент на цикл событий: соединения к провайдеру переиспользуются."""
    global _client, _client_loop
    loop = asyncio.get_running_loop()
    if _client is None or _client.is_closed or _client_loop is not loop:
        _client_loop = loop
        _client = httpx.AsyncClient(timeout=httpx.Timeout(settings.MODEL_TIMEOUT, connect=5.0),
                                    limits=httpx.Limits(max_connections=100, max_keepalive_connections=20))
    return _client


# Модели, которые видят фото: сначала из настроек, потом запасные (берём только те, что есть у провайдера)
VISION_FALLBACKS = ["qwen/qwen3.8-27b", "meta-models/muse-spark-open", "qwen/qwen3.6-27b",
                    "meta-llama/llama-4-scout-17b-16e-instruct", "meta-llama/llama-4-maverick-17b-128e-instruct"]


def vision_candidates():
    names = [settings.VISION_MODEL] + [m for m in VISION_FALLBACKS if m != settings.VISION_MODEL]
    p = (providers() or [None])[0]
    have = set(available_models(p)) if p else set()
    return [m for m in names if not have or m in have] or [settings.VISION_MODEL]


def free_probe(p):
    """Для /healthz, когда бесплатная модель пропала: какие другие отвечают и умеют ли по-таджикски."""
    out, have = [], available_models(p)
    for m in [m for m in FREE_MODELS if m in have]:
        payload = build_payload(m, [{"role": "system", "content": language.RULES["tg"]},
                                    {"role": "user", "content": "Дар ду ҷумла фаҳмон: тағйирёбанда дар Python чист?"}], [])
        payload["max_tokens"] = 1500
        began = time.monotonic()
        try:
            r = _post(p, payload)
            text = clean_reply(r.json()["choices"][0]["message"]["content"]) if r.ok else _provider_message(r.text)
            out.append({"model": m, "http": r.status_code, "sec": round(time.monotonic() - began, 1), "text": text[:300]})
        except (requests.RequestException, ValueError, KeyError, IndexError, TypeError) as e:
            out.append({"model": m, "http": type(e).__name__})
    return out


def spare_error(p):
    """Для /healthz: почему бесплатная модель не ответила (текст провайдера, без ключей)."""
    try:
        r = _post(p, build_payload(p["model"], [{"role": "user", "content": "Привет"}], []))
        return f"HTTP {r.status_code} {_provider_message(r.text)}"
    except requests.RequestException as e:
        return type(e).__name__


PROBE_IMAGE = ("data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAGAAAABgCAIAAABt+uBvAAAApUlEQVR42u3csREAEAxAUZw9FPYfSWGSmEBF47zfp/AuaeWISNpXEAACBAgQIECAAAkQIECAAAECBEiAAN2qngyP1l55Z5/TBjkxQIAAAQIkQIAAAQIECBAgAQIECBAgQIAAARIgQIAAAQIECJAAAQIECBAgQIAECBAgQIAAAQIESIAAAQIECBCg/8o+u7VBgAABAgQIECABAgQIECBAgAAJEKBbLRxECbuTUzYwAAAAAElFTkSuQmCC")


def tools_probe(p):
    """Для /healthz: принимает ли модель встроенные инструменты (плагины «Поиск» и «Вычисления»)."""
    out = []
    for tool, q in (("code_interpreter", "Посчитай 1312*3333 кодом. Только число."), ("browser_search", "Какой сегодня день недели? Одно слово.")):
        payload = build_payload(p["model"], [{"role": "user", "content": q}], [], stream=True)
        payload["tools"] = [{"type": tool}]
        payload["reasoning_effort"] = "medium"
        try:
            r = requests.post(p["base"] + "/chat/completions", json=payload, headers=_headers(p), timeout=(5, 40), stream=True)
            item = {"tool": tool, "http": r.status_code}
            if r.ok:
                text = ""
                for raw in r.iter_lines(decode_unicode=True):
                    if raw and raw.startswith("data: ") and raw[6:] != "[DONE]":
                        ch = json.loads(raw[6:]).get("choices") or [{}]
                        text += (ch[0].get("delta") or {}).get("content") or ""
                item["answer"] = clean_reply(text)[:60]
            else:
                item["error"] = _provider_message(r.text)
            r.close()
        except (requests.RequestException, ValueError) as e:
            item = {"tool": tool, "http": type(e).__name__}
        out.append(item)
    return out


def vision_probe(p):
    """Для /healthz: видит ли модель картинку (красный квадрат). Без текста учеников и ключей."""
    out = []
    for m in vision_candidates()[:3]:
        payload = build_payload(m, with_images([{"role": "user", "content": "Какого цвета квадрат? Одно слово."}], [PROBE_IMAGE]), [])
        payload["max_tokens"] = 20
        try:
            r = _post(p, payload)
            item = {"model": m, "http": r.status_code}
            if r.ok:
                item["answer"] = clean_reply(r.json()["choices"][0]["message"]["content"])[:40]
            else:
                item["error"] = _provider_code(r.text) + " " + _provider_message(r.text)
        except requests.RequestException as e:
            item = {"model": m, "http": type(e).__name__}
        out.append(item)
    return out


IMAGE_NOTE = ("\n\n(Ученик прикрепил фото, но посмотреть его сейчас не получилось. "
              "Скажи об этом и попроси описать фото или переписать текст с него.)")


def with_images(messages, images):
    """Последнее сообщение ученика вместе с фото — в формате, который понимают модели со зрением."""
    last = messages[-1]
    parts = [{"type": "text", "text": last["content"] or "Что на фото?"}]
    parts += [{"type": "image_url", "image_url": {"url": url}} for url in images]
    return messages[:-1] + [{"role": "user", "content": parts}]


CHECK_AFTER = 160  # столько символов ответа придерживаем, чтобы проверить язык


def ask_in_language(system_prompt, history, lang):
    """ask_model с напоминанием о языке; если ответ явно на другом языке — один повтор."""
    text, model = ask_model(system_prompt, language.with_note(history, lang))
    if text and language.can_check(history, lang) and language.is_wrong(text[:600], lang):
        log.info("Ответ не на том языке (%s), повторяем", lang)
        again, model2 = ask_model(system_prompt, language.with_note(history, lang, strict=True))
        if again:
            return again, model2
    return text, model


async def astream_in_language(system_prompt, history, result, lang, images=None, tools=None):
    """astream_model, но начало ответа сперва проверяется: если модель сбилась на другой язык,
    запрос повторяется один раз, и ученик видит только правильный ответ."""
    check, first = language.can_check(history, lang), ""
    for attempt in (0, 1):
        got, held, passed, wrong = {}, "", not check or attempt == 1, False
        stream = astream_model(system_prompt, language.with_note(history, lang, strict=attempt == 1), got,
                               images=images, tools=tools)
        try:
            async for piece in stream:
                if passed:
                    yield piece
                    continue
                held += piece
                if len(held) >= CHECK_AFTER:
                    if language.is_wrong(held, lang):
                        wrong = True
                        break
                    passed = True
                    yield held
        finally:
            await stream.aclose()
        if not passed and not wrong and held:  # короткий ответ закончился раньше проверки
            wrong = language.is_wrong(held, lang)
            if not wrong:
                yield held
        if attempt == 1 and not got.get("model") and first:  # повтор не удался: лучше начало первого ответа, чем ничего
            yield first
            result["cut"] = True
            return
        if not wrong:
            result.update(got)
            return
        first = held
        log.info("Ответ не на том языке (%s), повторяем", lang)


async def astream_model(system_prompt, history, result, images=None, tools=None):
    """Асинхронно отдаёт ответ модели по кусочкам.

    Пока один ученик ждёт ответа, тот же сервер обслуживает остальных: ожидание модели
    не занимает поток. result — словарь, куда в конце пишется {'model': id}
    (пусто, если ни один провайдер не ответил). Если провайдер падает до первого кусочка,
    пробуем следующий; если посреди ответа — останавливаемся.
    """
    base_messages = [{"role": "system", "content": system_prompt}] + history[-HISTORY_LIMIT:]
    client = _async_client()
    vision_models = []
    if images:
        for m in await sync_to_async(vision_candidates)():
            if not await sync_to_async(cache.get)("viggo:vision-off:" + m):
                vision_models.append(m)
    vision = bool(vision_models)
    if images and not vision:
        result["no_vision"] = True
    waited, chain, ready_at = 0, providers(), 0
    for i, p in enumerate(chain):  # список может вырасти: занятый основной провайдер встаёт в очередь ещё раз
        sent, model = False, p["model"]
        if i and p is chain[0]:  # запасной не помог, а у основного скоро освободится лимит
            wait = max(0, ready_at - time.monotonic())
            waited += wait
            await asyncio.sleep(wait)
        elif i and vision:  # фото и плагины умеет только основной провайдер
            vision, result["no_vision"] = False, True
        try:
            model = await sync_to_async(cache.get)(override_key(p)) or p["model"]
            strip_reasoning = switched = no_tools = False
            while True:
                if vision:
                    use_model, messages = vision_models[0], with_images(base_messages, images)
                elif images:
                    use_model = model
                    messages = base_messages[:-1] + [{"role": "user", "content": base_messages[-1]["content"] + IMAGE_NOTE}]
                else:
                    use_model, messages = model, base_messages
                payload = private(p, build_payload(use_model, messages, history, stream=True))
                if tools and not vision and not no_tools and "gpt-oss" in use_model and p is chain[0]:
                    # Плагины-инструменты: поиск в интернете и вычисления выполняет сам провайдер (Groq)
                    payload["tools"] = tools
                    payload["reasoning_effort"] = "medium"  # с инструментами модели нужно подумать
                if strip_reasoning:  # провайдер не знает параметров рассуждения
                    payload.pop("reasoning_effort", None)
                    payload.pop("include_reasoning", None)
                async with client.stream("POST", p["base"] + "/chat/completions", json=payload, headers=_headers(p)) as r:
                    if r.status_code >= 400:
                        body = (await r.aread()).decode("utf-8", "replace")
                        if "tools" in payload and r.status_code in (400, 404, 422) and not no_tools:
                            log.warning("Инструменты не приняты: HTTP %s %s", r.status_code, _provider_message(body))
                            no_tools = True  # отвечаем без плагинов, но отвечаем
                            continue
                        if vision and r.status_code == 400 and "reasoning" in body and not strip_reasoning:
                            strip_reasoning = True  # модель со зрением не знает параметров рассуждения
                            continue
                        if vision and r.status_code in (400, 404, 413, 422):
                            log.warning("Фото не принято моделью %s: HTTP %s %s %s", use_model, r.status_code,
                                        _provider_code(body), _provider_message(body))
                            if r.status_code == 404:  # модели больше нет — 10 минут её не пробуем
                                await sync_to_async(cache.set)("viggo:vision-off:" + use_model, True, 600)
                            vision_models.pop(0)
                            strip_reasoning = False
                            if not vision_models:  # ни одна модель не приняла фото — отвечаем без него
                                vision, result["no_vision"] = False, True
                            continue
                        wait = retry_wait(r.status_code, r.headers, body)
                        if wait and waited + wait <= WAIT_TOTAL:
                            # Запасного нет или нужен глаз основного: подождать пару секунд лучше, чем остаться без ответа
                            if i == len(chain) - 1 or vision:
                                waited += wait
                                await asyncio.sleep(wait)
                                continue
                            if i == 0:  # спросим запасного, а если и он не ответит — вернёмся сюда
                                ready_at = time.monotonic() + wait
                                chain.append(p)
                        if not vision and too_long(r.status_code, body) and shorten(base_messages):
                            log.warning("Переписка не поместилась у %s, укорачиваем", p["name"])
                            base_messages = shorten(base_messages)
                            continue
                        if r.status_code == 404 and "model" in body and not switched:
                            switched = True
                            alt = await sync_to_async(pick_model)(p)
                            if alt and alt != model:
                                log.warning("Модель %s недоступна у %s, используем %s", model, p["name"], alt)
                                await sync_to_async(cache.set)(override_key(p), alt, 3600)
                                model = alt
                                continue
                        if r.status_code == 400 and "reasoning" in body and not strip_reasoning:
                            strip_reasoning = True
                            continue
                        raise httpx.HTTPStatusError(f"HTTP {r.status_code} {_provider_code(body)}", request=r.request, response=r)
                    think = ThinkFilter()
                    async for line in r.aiter_lines():
                        if not line.startswith("data:"):
                            continue
                        data = line[5:].strip()
                        if data == "[DONE]":
                            break
                        chunk = json.loads(data)
                        usage = chunk.get("usage") or (chunk.get("x_groq") or {}).get("usage")
                        if usage and usage.get("total_tokens"):
                            result["usage"] = usage["total_tokens"]  # сколько токенов ушло — для лимитов
                        choices = chunk.get("choices") or []
                        delta = (choices[0].get("delta") or {}).get("content") if choices else None
                        if delta:
                            text = think.feed(delta)
                            if text:
                                sent = True
                                yield text
                    tail = think.flush()
                    if tail:
                        sent = True
                        yield tail
                break
            if sent:
                await sync_to_async(cache.set)(STATUS_CACHE_KEY, True, STATUS_TTL)
                result["model"] = use_model
                return
        except (httpx.HTTPError, KeyError, IndexError, ValueError, TypeError) as e:
            log.warning("Провайдер %s не ответил (поток): %s %s", p["name"], type(e).__name__, str(e)[:120])
            if sent:
                result["model"] = model
                result["cut"] = True
                return
    if is_configured():
        await sync_to_async(cache.set)(STATUS_CACHE_KEY, False, STATUS_TTL)


def _provider_message(body):
    try:
        return str((json.loads(body).get("error") or {}).get("message") or "")[:160]
    except (ValueError, AttributeError):
        return ""


def _provider_code(body):
    try:
        err = json.loads(body).get("error") or {}
        return str(err.get("code") or err.get("type") or "")[:60]
    except (ValueError, AttributeError):
        return ""


# ---------- Голосовые ----------
def transcribe(raw, name, mime, language=None):
    """Голосовое в текст через Whisper у провайдера. Возвращает текст или None."""
    p = next(iter(providers()), None)
    if not p:
        return None
    try:
        # Content-Type ставит сама библиотека (multipart с границей) — JSON-заголовок здесь ломает запрос
        headers = {k: v for k, v in _headers(p).items() if k.lower() != "content-type"}
        mime = (mime or "audio/webm").split(";")[0].strip()
        r = requests.post(p["base"] + "/audio/transcriptions", headers=headers, timeout=(5, 60),
                          files={"file": (name, raw, mime)},
                          data={"model": settings.SPEECH_MODEL, "response_format": "json", "temperature": "0",
                                **({"language": language} if language else {})})
        r.raise_for_status()
        return (r.json().get("text") or "").strip()
    except (requests.RequestException, ValueError) as e:
        log.warning("Голосовое не распознано: %s %s", type(e).__name__, _error_detail(e))
        return None


# ---------- Память о темах ----------
TOPIC_SUBJECTS = ("sql", "python", "programming", "math", "english", "physics", "chemistry", "history", "other")
TOPIC_PROMPT = (
    "Ты помогаешь учебной платформе вести память ученика. Тебе дают несколько вопросов ученика по порядку и ответы наставника. "
    'Верни только JSON-объект без пояснений: {"items": [...]}. В items — ровно один элемент на каждый вопрос, в том же порядке. Элемент:\n'
    '{"topic": "ОБЩАЯ учебная тема, 1–3 слова, на языке ученика (например «Массивы», «Методы массивов», «Рекурсия», '
    '«Циклы», «Строки», «LEFT JOIN», «Квадратные уравнения», «Present Perfect»), или null, если это не учебный вопрос '
    '(приветствие, болтовня, вопрос о Viggo)", '
    '"subject": "sql | python | programming | math | english | physics | chemistry | history | other", '
    '"signal": "asked | understood | mistake", '
    '"mistake": "если signal = mistake — в чём ошибка ученика, до 15 слов, иначе пустая строка"}\n'
    "understood — ученик сам верно решил, объяснил или применил тему. mistake — в сообщении ученика есть "
    "неверное решение, ошибка в коде или неверное утверждение. Во всех остальных случаях asked. "
    "Тема — это раздел, который изучают, а НЕ название конкретной задачи или функции: для задач «Count even numbers», "
    "«Second largest distinct», «Сумма элементов на чётных индексах» тема — «Массивы»; для «Факториал» и «Power function» "
    "— «Рекурсия» или «Функции». Название пиши на языке ученика (он указан ниже), даже если задача на другом языке; "
    "общепринятые термины (JOIN, map, Present Perfect) можно оставить как есть. "
    "Если подходящая тема уже есть в списке известных тем ученика — верни точно такое же название, не создавай новую. "
    "Вопросы об одном и том же называй одной темой."
)


async def _side_request(p, payload, optional=("reasoning_effort", "include_reasoning")):
    """Служебный запрос к одному провайдеру: сам убирает непонятные ему параметры и пережидает короткий лимит. Бросает исключение при отказе."""
    url = p["base"] + "/chat/completions"
    payload = private(p, payload)
    r = await _async_client().post(url, json=payload, headers=_headers(p), timeout=20)
    if r.status_code == 400:
        payload = {k: v for k, v in payload.items() if k not in optional}
        r = await _async_client().post(url, json=payload, headers=_headers(p), timeout=20)
    wait = retry_wait(r.status_code, r.headers, r.text)
    if wait and wait <= 8:
        await asyncio.sleep(wait)
        r = await _async_client().post(url, json=payload, headers=_headers(p), timeout=20)
    r.raise_for_status()
    return r.json()["choices"][0]


async def complete(system, content, model=None, max_tokens=900, effort="low"):
    """Один служебный запрос без потока (конспект диалога, описание фото). Текст или None; исключений не бросает.

    model — особая модель основного провайдера (для фото); без неё при отказе основного спрашиваем запасного.
    """
    for p in providers()[:1 if model else None]:
        use = model or await sync_to_async(cache.get)(override_key(p)) or p["model"]
        payload = {"model": use, "temperature": 0, "max_tokens": max_tokens,
                   "messages": [{"role": "system", "content": system}, {"role": "user", "content": content}]}
        if "gpt-oss" in use:
            payload["reasoning_effort"], payload["include_reasoning"] = effort, False
        elif "qwen3" in use:
            payload["reasoning_effort"] = "none"
        try:
            choice = await _side_request(p, payload)
            if choice.get("finish_reason") == "length":
                return None  # обрезанный текст хуже, чем никакой: попробуем в следующий раз
            return clean_reply(choice["message"]["content"]) or None
        except (httpx.HTTPError, KeyError, IndexError, ValueError, TypeError) as e:
            log.info("Служебный запрос не удался у %s: %s", p["name"], type(e).__name__)
    return None


LANG_NAMES = {"ru": "русский", "en": "английский", "tg": "таджикский", "uz": "узбекский"}


async def analyze_turns(turns, known, language="ru"):
    """turns: [(вопрос, ответ)]. Темы этих вопросов — список dict (может быть пустым) или None, если не вышло. Исключений не бросает."""
    if not turns:
        return None
    user = (f"Язык ученика: {LANG_NAMES.get(language, 'русский')}\n"
            f"Известные темы ученика: {', '.join(known[:60]) or 'пока нет'}\n\n"
            + "\n\n".join(f"=== {n} ===\nВопрос ученика:\n{q[:1000]}\n\nОтвет наставника:\n{a[:700]}"
                          for n, (q, a) in enumerate(turns, 1)))
    for p in providers():
        payload = {"model": p["model"], "temperature": 0, "max_tokens": 1500,
                   "messages": [{"role": "system", "content": TOPIC_PROMPT}, {"role": "user", "content": user}],
                   "response_format": {"type": "json_object"}}
        if "gpt-oss" in p["model"]:
            payload["reasoning_effort"] = "low"
            payload["include_reasoning"] = False
        try:
            choice = await _side_request(p, payload, ("response_format", "reasoning_effort", "include_reasoning"))
            text = clean_reply(choice["message"]["content"] or "")
            items = json.loads(text[text.find("{"): text.rfind("}") + 1])["items"]
            if not isinstance(items, list):
                raise TypeError("items")
            return [t for t in map(clean_topic, items[:len(turns)]) if t]
        except (httpx.HTTPError, KeyError, IndexError, ValueError, TypeError) as e:
            log.info("Темы не определили у %s: %s", p["name"], type(e).__name__)
    return None


def clean_topic(data):
    """Проверяет ответ модели и приводит к безопасному виду (длины, допустимые значения)."""
    if not isinstance(data, dict):
        return None
    name = data.get("topic")
    if not isinstance(name, str):
        return None
    name = re.sub(r"\s+", " ", name).strip(" .«»\"'")[:80]
    if len(name) < 2 or name.lower() in ("null", "none", "нет"):
        return None
    subject = data.get("subject") if data.get("subject") in TOPIC_SUBJECTS else "other"
    signal = data.get("signal") if data.get("signal") in ("asked", "understood", "mistake") else "asked"
    mistake = data.get("mistake") if isinstance(data.get("mistake"), str) else ""
    mistake = re.sub(r"\s+", " ", mistake).strip()[:200] if signal == "mistake" else ""
    return {"topic": name, "subject": subject, "signal": signal, "mistake": mistake}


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


# «как меня зовут или нет» — вопрос, а не имя
NOT_NAMES = {"или", "ты", "как", "не", "нет", "да", "и", "а", "но", "что", "это", "по", "вы", "он", "она", "все", "так", "же", "ли",
             "помнишь", "знаешь", "скажи", "если", "когда", "and", "or", "not", "is", "the", "do", "you"}


def extract_facts(text):
    """Возвращает [(ключ, факт)]: ключ не пустой, если такой факт у человека бывает только один."""
    found = []
    for key, rx, make in RULES:
        m = rx.search(text)
        if m and not (key == "Имя" and (m.group(1).lower() in NOT_NAMES or re.search(r"\bкак\s+$", text[:m.start()], re.I))):
            found.append((key, make(m)[:200]))
    return found
