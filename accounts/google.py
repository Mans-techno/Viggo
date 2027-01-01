"""Вход через Google без пароля.

Google не пускает вход внутри встроенных браузеров приложений, поэтому вход идёт в обычном браузере:
1. Приложение придумывает секрет (verifier), отправляет на сервер его хэш и получает ссылку.
2. Ссылка открывается в браузере телефона или компьютера, человек выбирает аккаунт Google.
3. Google возвращает его на /api/auth/google/callback/: сервер узнаёт почту и находит или создаёт аккаунт.
4. Приложение каждые пару секунд спрашивает /api/auth/google/poll/ с секретом и получает свой вход.
Без секрета вход забрать нельзя, даже зная ссылку.

На Android браузер не нужен: телефон сам показывает окно выбора аккаунта и отдаёт id_token,
приложение присылает его на /api/auth/google/token/. Этот токен пришёл не от Google напрямую,
поэтому здесь обязательно проверяются подпись, получатель и одноразовый код (nonce = state).
"""
import base64
import hashlib
import json
import logging
import secrets
from urllib.parse import urlencode

import jwt
import requests
from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.http import HttpResponseRedirect
from django.shortcuts import render
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .models import User
from .serializers import UserSerializer
from .tokens import issue_tokens
from .views import AuthThrottled, SecureAPIView, deliver

log = logging.getLogger("viggo.auth")

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
TTL = 600  # 10 минут на вход
PREFIX = "viggo:google:"
ISSUERS = ("https://accounts.google.com", "accounts.google.com")
_keys = jwt.PyJWKClient("https://www.googleapis.com/oauth2/v3/certs", cache_keys=True, lifespan=3600, timeout=10)


def enabled():
    return bool(settings.GOOGLE_CLIENT_ID and settings.GOOGLE_CLIENT_SECRET)


def _redirect_uri(request):
    return request.build_absolute_uri("/api/auth/google/callback/")


def _hash(verifier):
    return hashlib.sha256(verifier.encode()).hexdigest()


class StartView(AuthThrottled):
    """Приложение начинает вход: присылает хэш своего секрета, получает ссылку для браузера."""

    def post(self, request):
        if not enabled():
            return Response({"error": "Вход через Google пока не включён"}, status=503)
        h = request.data.get("verifier_hash")
        if not isinstance(h, str) or len(h) != 64 or any(c not in "0123456789abcdef" for c in h):
            return Response({"error": "Неверный запрос"}, status=400)
        state = secrets.token_urlsafe(24)
        cache.set(PREFIX + state, {"hash": h, "status": "pending"}, TTL)
        return Response({"state": state, "url": request.build_absolute_uri("/api/auth/google/go/?s=" + state)})


def go(request):
    """Открывается в браузере: отправляет к Google."""
    state = request.GET.get("s", "")
    if not enabled() or not cache.get(PREFIX + state):
        return render(request, "v2/google_done.html", {"ok": False, "error": "Ссылка устарела. Вернись в Viggo и нажми «Продолжить с Google» ещё раз."}, status=400)
    params = {"client_id": settings.GOOGLE_CLIENT_ID, "redirect_uri": _redirect_uri(request), "response_type": "code",
              "scope": "openid email profile", "state": state, "prompt": "select_account"}
    return HttpResponseRedirect(AUTH_URL + "?" + urlencode(params))


def _claims(id_token):
    """id_token получен прямо от Google по HTTPS, поэтому достаточно прочитать его содержимое (OpenID, п. 3.1.3.7)."""
    payload = id_token.split(".")[1]
    payload += "=" * (-len(payload) % 4)
    return json.loads(base64.urlsafe_b64decode(payload))


class GoogleError(Exception):
    """Текст можно показать ученику."""


def _account(claims):
    """Находит или создаёт аккаунт по подтверждённой почте Google. Возвращает (user, created)."""
    email = (claims.get("email") or "").lower()
    if claims.get("aud") != settings.GOOGLE_CLIENT_ID or claims.get("iss") not in ISSUERS or not email:
        raise GoogleError("Не получилось войти через Google")
    if claims.get("email_verified") not in (True, "true"):
        raise GoogleError("У этого аккаунта Google не подтверждена почта")
    with transaction.atomic():
        user = User.objects.filter(email=email).first()
        created = False
        if not user:
            name = (claims.get("given_name") or claims.get("name") or email.split("@")[0]).strip()[:60]
            user = User.objects.create_user(email=email, password=None, name=name or "Ученик")
            created = True
    if not user.is_active:
        raise GoogleError("Этот аккаунт отключён")
    return user, created


def _verified_claims(id_token):
    """Проверяет подпись Google, срок и получателя токена, который прислало приложение."""
    key = _keys.get_signing_key_from_jwt(id_token).key
    return jwt.decode(id_token, key, algorithms=["RS256"], audience=settings.GOOGLE_CLIENT_ID, leeway=30,
                      options={"require": ["exp", "iat", "aud", "iss", "nonce"]})


def callback(request):
    state = request.GET.get("state", "")
    rec = cache.get(PREFIX + state)
    if not rec:
        return render(request, "v2/google_done.html", {"ok": False, "error": "Вход занял слишком много времени. Вернись в Viggo и попробуй ещё раз."}, status=400)
    if request.GET.get("error") or not request.GET.get("code"):
        cache.set(PREFIX + state, {**rec, "status": "error", "error": "Вход через Google отменён"}, TTL)
        return render(request, "v2/google_done.html", {"ok": False, "error": "Вход отменён. Вернись в Viggo, чтобы попробовать снова."})
    try:
        r = requests.post(TOKEN_URL, data={"code": request.GET["code"], "client_id": settings.GOOGLE_CLIENT_ID,
                                           "client_secret": settings.GOOGLE_CLIENT_SECRET,
                                           "redirect_uri": _redirect_uri(request), "grant_type": "authorization_code"},
                          timeout=10)
        r.raise_for_status()
        claims = _claims(r.json()["id_token"])
    except (requests.RequestException, KeyError, ValueError, IndexError) as e:
        log.warning("Google: не удалось обменять код: %s", type(e).__name__)
        cache.set(PREFIX + state, {**rec, "status": "error", "error": "Google не ответил. Попробуй ещё раз."}, TTL)
        return render(request, "v2/google_done.html", {"ok": False, "error": "Google не ответил. Вернись в Viggo и попробуй ещё раз."})

    try:
        user, created = _account(claims)
    except GoogleError as e:
        cache.set(PREFIX + state, {**rec, "status": "error", "error": str(e)}, TTL)
        return render(request, "v2/google_done.html", {"ok": False, "error": str(e)})
    cache.set(PREFIX + state, {**rec, "status": "done", "user": user.pk, "created": created}, TTL)
    return render(request, "v2/google_done.html", {"ok": True, "name": user.name})


class PollView(SecureAPIView):
    """Приложение ждёт, пока человек войдёт в браузере. Отдаёт вход один раз и только владельцу секрета."""
    permission_classes = [AllowAny]

    def post(self, request):
        state, verifier = request.data.get("state"), request.data.get("verifier")
        if not isinstance(state, str) or not isinstance(verifier, str):
            return Response({"error": "Неверный запрос"}, status=400)
        rec = cache.get(PREFIX + state)
        if not rec:
            return Response({"status": "expired", "error": "Время входа вышло. Попробуй ещё раз."}, status=410)
        if not secrets.compare_digest(rec["hash"], _hash(verifier)):
            return Response({"error": "Неверный запрос"}, status=403)
        if rec["status"] == "pending":
            return Response({"status": "pending"}, status=202)
        cache.delete(PREFIX + state)  # вход выдаём один раз
        if rec["status"] == "error":
            return Response({"status": "error", "error": rec.get("error", "Не получилось войти")}, status=400)
        user = User.objects.get(pk=rec["user"])
        resp = Response({"status": "done", "created": rec.get("created", False), "user": UserSerializer(user).data})
        return deliver(request, resp, *issue_tokens(user))


class TokenView(AuthThrottled):
    """Вход на Android без браузера: приложение присылает id_token, который выдал телефон."""

    def post(self, request):
        if not enabled():
            return Response({"error": "Вход через Google пока не включён"}, status=503)
        state, verifier, id_token = (request.data.get(k) for k in ("state", "verifier", "id_token"))
        if not all(isinstance(v, str) and v for v in (state, verifier, id_token)) or len(id_token) > 8000:
            return Response({"error": "Неверный запрос"}, status=400)
        rec = cache.get(PREFIX + state)
        if not rec or rec["status"] != "pending":
            return Response({"error": "Время входа вышло. Попробуй ещё раз."}, status=410)
        if not secrets.compare_digest(rec["hash"], _hash(verifier)):
            return Response({"error": "Неверный запрос"}, status=403)
        try:
            claims = _verified_claims(id_token)
        except jwt.PyJWKClientConnectionError:
            log.warning("Google: не удалось получить ключи подписи")
            return Response({"error": "Google не ответил. Попробуй ещё раз."}, status=502)
        except jwt.PyJWTError as e:
            log.warning("Google: токен приложения отклонён: %s", type(e).__name__)
            return Response({"error": "Не получилось войти через Google"}, status=400)
        if not secrets.compare_digest(str(claims.get("nonce")).encode(), state.encode()):
            return Response({"error": "Не получилось войти через Google"}, status=400)
        cache.delete(PREFIX + state)  # один код — один вход
        try:
            user, created = _account(claims)
        except GoogleError as e:
            return Response({"error": str(e)}, status=400)
        return deliver(request, Response({"status": "done", "created": created, "user": UserSerializer(user).data}), *issue_tokens(user))
