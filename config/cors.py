"""CORS для приложений Viggo.

Интерфейс приложений загружается из самой сборки (не с сайта), поэтому у него свой
origin: tauri://localhost / http://tauri.localhost (Windows) и
https://appassets.androidplatform.net (Android). Только им разрешаем звать /api/.
Cookie через CORS не передаются (нет Allow-Credentials): приложение входит по токену.
"""
from django.conf import settings
from django.http import HttpResponse

ALLOW_HEADERS = "Authorization, Content-Type, X-Viggo-Client"
ALLOW_METHODS = "GET, POST, PATCH, DELETE, OPTIONS"


class AppCorsMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        origin = request.META.get("HTTP_ORIGIN", "")
        allowed = request.path.startswith("/api/") and origin in settings.APP_ORIGINS
        if allowed and request.method == "OPTIONS":
            response = HttpResponse(status=204)
        else:
            response = self.get_response(request)
        if allowed:
            response["Access-Control-Allow-Origin"] = origin
            response["Access-Control-Allow-Headers"] = ALLOW_HEADERS
            response["Access-Control-Allow-Methods"] = ALLOW_METHODS
            response["Access-Control-Max-Age"] = "86400"
            response["Vary"] = ", ".join(filter(None, [response.get("Vary"), "Origin"]))
        return response
