import re
import json
import logging

import requests
from django.conf import settings
from django.contrib.staticfiles import finders
from django.core.cache import cache
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import render
from django.templatetags.static import static
from django.utils.html import escape
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_safe

from .i18n import LANGS, translate


def _page(template, **ctx):
    @require_GET
    @ensure_csrf_cookie
    def view(request):
        return render(request, template, ctx)
    return view


# Статусы честные: «ready» — модель уверенно объясняет, «basic» — помогает на базовом уровне, «soon» — пока нет
SUBJECTS = [
    {"name": "Python", "icon": "Py", "status": "ready", "level": "С нуля до функций и классов",
     "text": "Переменные, циклы, функции, разбор ошибок в твоём коде."},
    {"name": "SQL", "icon": "DB", "status": "ready", "level": "От SELECT до оконных функций",
     "text": "Первый навык модели Viggo: запросы, JOIN, группировка."},
    {"name": "Математика", "icon": "∑", "status": "basic", "level": "Школьная программа",
     "text": "Алгебра и геометрия с решением по шагам."},
    {"name": "Английский язык", "icon": "En", "status": "basic", "level": "A1–B1",
     "text": "Грамматика, слова и практика в диалоге."},
    {"name": "Физика", "icon": "φ", "status": "soon", "level": "Школьная программа",
     "text": "Законы и задачи на понятных примерах."},
    {"name": "Химия", "icon": "Ch", "status": "soon", "level": "Школьная программа",
     "text": "Реакции, формулы и задачи."},
    {"name": "Другие предметы", "icon": "?", "status": "basic", "level": "Любой уровень", "wide": True,
     "text": "История, биология, подготовка к экзаменам — спроси о чём угодно, Viggo попробует помочь."},
]

landing = _page("v2/landing.html", subjects=SUBJECTS)
about = _page("v2/about.html")
privacy = _page("v2/privacy.html")
terms = _page("v2/terms.html")
login = _page("v2/auth.html", mode="login")
register = _page("v2/auth.html", mode="register")
app = _page("v2/app.html")
settings_page = _page("settings.html")
help_page = _page("v2/help.html")


def _lang(request):
    return getattr(request, "site_lang", "ru")


def not_found(request, exception=None):
    return render(request, "error.html", {"code": 404, "text": translate("Такой страницы нет.", _lang(request))}, status=404)


def server_error(request):
    return render(request, "error.html", {"code": 500, "text": translate("Что-то сломалось. Мы уже разбираемся.", _lang(request))}, status=500)


@require_GET
def robots_txt(request):
    # Личные разделы и API не индексируются
    lines = ["User-agent: *", "Disallow: /app/", "Disallow: /settings/", "Disallow: /api/", "Allow: /",
             "", "Sitemap: " + request.build_absolute_uri("/sitemap.xml")]
    return HttpResponse("\n".join(lines) + "\n", content_type="text/plain")


SITEMAP = ("/", "/about/", "/download/", "/help/", "/privacy/", "/terms/")


@require_GET
def sitemap_xml(request):
    """Карта сайта для поисковиков: каждая страница и её версии на трёх языках."""
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">']
    for path in SITEMAP:
        url = escape(request.build_absolute_uri(path))
        links = "".join(f'<xhtml:link rel="alternate" hreflang="{code}" href="{url}?lang={code}"/>' for code in LANGS)
        links += f'<xhtml:link rel="alternate" hreflang="x-default" href="{url}"/>'
        out += [f"<url><loc>{loc}</loc>{links}</url>" for loc in (url, *(f"{url}?lang={code}" for code in LANGS))]
    return HttpResponse("\n".join(out + ["</urlset>"]) + "\n", content_type="application/xml")


@require_GET
def ui_kit(request):
    # Служебная витрина компонентов: только в режиме разработки или для администратора
    if not (settings.DEBUG or (request.user.is_authenticated and request.user.is_staff)):
        raise Http404
    return render(request, "v2/ui.html")


# ---------- Приложение: PWA, Android, Windows ----------
log = logging.getLogger("viggo.pages")
offline = _page("v2/offline.html")


@require_GET
def manifest(request):
    data = {
        "name": "Viggo — AI-наставник", "short_name": "Viggo", "lang": "ru",
        "description": "Персональный AI-наставник для учёбы",
        "start_url": "/app/?source=pwa", "scope": "/", "display": "standalone",
        "background_color": "#0A0A0B", "theme_color": "#0A0A0B",
        "icons": [
            {"src": static("icons/icon-192.png"), "sizes": "192x192", "type": "image/png"},
            {"src": static("icons/icon-512.png"), "sizes": "512x512", "type": "image/png"},
            {"src": static("icons/maskable-512.png"), "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
        ],
    }
    return HttpResponse(json.dumps(data, ensure_ascii=False), content_type="application/manifest+json")


@require_safe
def favicon(request, name, kind):
    """Значок с постоянным адресом в корне сайта: там его ищут Яндекс, Google и браузеры."""
    with open(finders.find(f"img/{name}"), "rb") as f:
        resp = HttpResponse(f.read(), content_type=kind)
    resp["Cache-Control"] = "public, max-age=86400"
    return resp


@require_GET
def service_worker(request):
    # Отдаём с корня сайта, чтобы worker управлял всеми страницами
    with open(finders.find("pwa/sw.js"), encoding="utf-8") as f:
        resp = HttpResponse(f.read(), content_type="application/javascript")
    resp["Cache-Control"] = "no-cache"
    return resp


@require_GET
def assetlinks(request):
    # Связь сайта и Android-приложения: без неё в приложении видна адресная строка
    if not settings.ANDROID_PACKAGE or not settings.ANDROID_CERT_SHA256:
        return JsonResponse([], safe=False)
    return JsonResponse([{
        "relation": ["delegate_permission/common.handle_all_urls"],
        "target": {"namespace": "android_app", "package_name": settings.ANDROID_PACKAGE,
                   "sha256_cert_fingerprints": settings.ANDROID_CERT_SHA256},
    }], safe=False)


def latest_release():
    """Файлы последнего выпуска приложений на GitHub. Кэш 10 минут; при ошибке — пусто."""
    cached = cache.get("viggo:release:v3")
    if cached is not None:
        return cached
    found = {}
    try:
        r = requests.get(f"https://api.github.com/repos/{settings.APPS_REPO}/releases/latest",
                         headers={"Accept": "application/vnd.github+json"}, timeout=4)
        if r.ok:
            for a in r.json().get("assets", []):
                name = a.get("name", "")
                kind = "android" if name.endswith(".apk") else "windows" if name.endswith(".exe") else None
                if kind:
                    found[kind] = {"url": a["browser_download_url"], "size_mb": round(a.get("size", 0) / 1048576, 1)}
            data = r.json()
            found["version"] = data.get("tag_name", "")
            num = re.search(r"(\d+)$", found["version"])
            if num:
                found["number"] = "0.3." + num.group(1)  # как в «О приложении»: 0.3.<номер сборки>
            if data.get("published_at"):
                found["published"] = data["published_at"][:10]  # 2026-12-25; в дату на языке сайта — pages/context.py
    except (requests.RequestException, ValueError, KeyError) as e:
        log.warning("Не удалось получить выпуск приложений: %s", type(e).__name__)
    if found.get("android") or found.get("windows"):
        cache.set("viggo:release:last", found, 60 * 60 * 24 * 30)
        cache.set("viggo:release:v3", found, 600)
        return found
    # GitHub не ответил или ограничил запросы: отдаём прошлые ссылки, чтобы Viggo всегда можно было скачать
    found = cache.get("viggo:release:last") or {}
    cache.set("viggo:release:v3", found, 60)
    return found


@require_GET
@ensure_csrf_cookie
def download(request):
    return render(request, "v2/download.html", {"release": latest_release()})


@require_GET
def healthz(request):
    """Проверка работы сервиса: база и модель. Без ключей и личных данных; кэш на минуту."""
    from django.db import connection
    from learning import ai

    deep = request.GET.get("deep") == "1"
    key = "viggo:healthz:deep" if deep else "viggo:healthz"
    data = cache.get(key)
    if data is None:
        try:
            with connection.cursor() as cur:
                cur.execute("SELECT 1")
            db = True
        except Exception:  # noqa: BLE001 — здесь важен только факт «работает/нет»
            db = False
        data = {"db": db, "db_engine": connection.vendor, "model": ai.status(deep=deep)}
        cache.set(key, data, 600 if deep else 60)  # глубокая проверка тратит лимит модели — не чаще раза в 10 минут
    return JsonResponse(data)
