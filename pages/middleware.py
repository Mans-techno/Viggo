"""Режим «только в приложении» (APP_ONLY=1).

Чат, вход и настройки живут внутри приложений Android и Windows: их интерфейс
зашит в сборку и общается с сервером только через API. На сайте эти страницы
ведут на /download/ (в том числе из старых версий приложения, открывавших сайт).
"""
from django.conf import settings
from django.shortcuts import redirect

APP_PAGES = ("/app/", "/login/", "/register/", "/settings/")


class AppOnlyMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if settings.APP_ONLY and request.path.startswith(APP_PAGES):
            return redirect("/download/")
        return self.get_response(request)
