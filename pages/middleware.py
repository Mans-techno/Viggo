"""Режим «только в приложении» (APP_ONLY=1).

Приложения открывают сайт с ?source=android|windows|pwa — запоминаем это в cookie.
Браузер без такой cookie на страницах чата и входа отправляется на /download/.
Это удобство, а не защита: безопасность по-прежнему обеспечивает сервер.
"""
from django.conf import settings
from django.shortcuts import redirect

APP_SOURCES = {"android", "windows", "pwa", "app"}
APP_PAGES = ("/app/", "/login/", "/register/", "/settings/")
COOKIE = "viggo_client"


class AppOnlyMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not settings.APP_ONLY:
            return self.get_response(request)
        source = request.GET.get("source", "")
        from_app = source in APP_SOURCES or request.COOKIES.get(COOKIE) == "app"
        if not from_app and request.path.startswith(APP_PAGES):
            return redirect("/download/")
        response = self.get_response(request)
        if source in APP_SOURCES:
            response.set_cookie(COOKIE, "app", max_age=60 * 60 * 24 * 365, secure=settings.JWT_COOKIE_SECURE,
                                httponly=True, samesite="Lax")
        return response
