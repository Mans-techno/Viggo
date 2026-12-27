"""Режим «только в приложении» (APP_ONLY=1).

Чат, вход и настройки живут внутри приложений Android и Windows: их интерфейс
зашит в сборку и общается с сервером только через API. На сайте эти страницы
ведут на /download/ (в том числе из старых версий приложения, открывавших сайт).
"""
from django.conf import settings
from django.shortcuts import redirect
from django.utils.cache import patch_vary_headers

from .i18n import COOKIE, LANGS, detect

APP_PAGES = ("/app/", "/login/", "/register/", "/settings/")


class AppOnlyMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if settings.APP_ONLY and request.path.startswith(APP_PAGES):
            return redirect("/download/")
        return self.get_response(request)


class SiteLanguageMiddleware:
    """Определяет язык сайта и запоминает выбор из переключателя (?lang=) на год."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.site_lang = detect(request)
        response = self.get_response(request)
        if request.GET.get("lang") in LANGS:
            response.set_cookie(COOKIE, request.site_lang, max_age=31536000, samesite="Lax",
                                secure=request.is_secure(), httponly=True)
        if response.get("Content-Type", "").startswith("text/html"):
            patch_vary_headers(response, ("Accept-Language", "Cookie"))
        return response
