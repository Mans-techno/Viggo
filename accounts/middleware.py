"""Middleware Viggo.

RequestIDMiddleware        — id запроса в логах и в заголовке X-Request-ID
SecurityHeadersMiddleware  — CSP и другие защитные заголовки
JWTCookieMiddleware        — читает JWT из cookie, сам обновляет просроченный access
LoginRequiredPagesMiddleware — закрытые страницы только после входа
"""
import logging
import time
import uuid

from django.conf import settings
from django.contrib.auth.models import AnonymousUser
from django.shortcuts import redirect
from django.utils.http import urlencode
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError

from .tokens import clear_token_cookies, rotate, set_token_cookies

log = logging.getLogger("viggo.request")


class RequestIDMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        rid = uuid.uuid4().hex[:12]
        request.request_id = rid
        start = time.monotonic()
        response = self.get_response(request)
        response["X-Request-ID"] = rid
        ms = int((time.monotonic() - start) * 1000)
        if request.path.startswith("/api/"):
            log.info("%s %s %s %sms id=%s", request.method, request.path, response.status_code, ms, rid)
        return response


CSP = "; ".join([
    "default-src 'self'",
    "script-src 'self'",
    "style-src 'self' https://fonts.googleapis.com",
    "font-src 'self' https://fonts.gstatic.com",
    "img-src 'self' data:",
    "connect-src 'self'",
    "frame-ancestors 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "object-src 'none'",
])


class SecurityHeadersMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if not request.path.startswith("/" + settings.ADMIN_PATH):
            response.setdefault("Content-Security-Policy", CSP)
        response.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=(), payment=()")
        if request.path.startswith("/api/"):
            response["Cache-Control"] = "no-store"
        return response


SELF_MANAGED = {"/api/auth/login/", "/api/auth/register/", "/api/auth/refresh/", "/api/auth/logout/"}


class JWTCookieMiddleware:
    """Ставит request.user по JWT из cookie.

    Если access просрочен, а refresh ещё живой, тихо выдаёт новую пару
    (старый refresh уходит в чёрный список) и кладёт её в ответ.
    """

    def __init__(self, get_response):
        self.get_response = get_response
        self.jwt = JWTAuthentication()

    def _user_from(self, raw):
        try:
            token = self.jwt.get_validated_token(raw)
            user = self.jwt.get_user(token)
            return user if user and user.is_active else None
        except (InvalidToken, TokenError, Exception):
            return None

    def __call__(self, request):
        new_pair = None
        clear = False
        access = request.COOKIES.get(settings.JWT_COOKIE_ACCESS)
        refresh = request.COOKIES.get(settings.JWT_COOKIE_REFRESH)
        user = self._user_from(access) if access else None

        # Обновляем токены только при открытии страницы. Если обновлять и в API, несколько
        # параллельных запросов обновляют один и тот же refresh: первый успевает, остальные
        # получают «токен в чёрном списке» и стирают свежие cookie — человека выкидывает на вход.
        # Для API это делает api.js: один запрос /api/auth/refresh/ и повтор.
        is_page = request.method == "GET" and not request.path.startswith(("/api/", "/static/"))
        if user is None and refresh and is_page and request.path not in SELF_MANAGED:
            new_pair = rotate(refresh)
            if new_pair:
                request.viggo_access = new_pair[0]
                user = self._user_from(new_pair[0])
            else:
                clear = True  # refresh недействителен: убираем мусорные cookie

        if user is not None:
            request.user = user
        elif not request.path.startswith("/" + settings.ADMIN_PATH):
            # Сессии Django используются только в админке, на сайте — только JWT
            request.user = AnonymousUser()

        response = self.get_response(request)
        if new_pair:
            set_token_cookies(response, *new_pair)
        elif clear:
            clear_token_cookies(response)
        return response


class LoginRequiredPagesMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path.startswith(settings.LOGIN_REQUIRED_PREFIXES) and not request.user.is_authenticated:
            return redirect(f"{settings.LOGIN_URL}?{urlencode({'next': request.get_full_path()})}")
        if request.path in ("/login/", "/register/") and request.user.is_authenticated:
            return redirect("/app/")
        return self.get_response(request)
