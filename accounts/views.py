from functools import wraps
import logging
import re
import secrets
from datetime import timedelta

from django.contrib.auth import password_validation
from django.contrib.auth.hashers import check_password, make_password
from django.core.cache import cache
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.mail import send_mail
from django.utils import timezone

from .models import PasswordResetCode, User

log = logging.getLogger("viggo.auth")

from django.conf import settings
from django.contrib.auth import authenticate
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from .authentication import is_app
from .serializers import (DeleteAccountSerializer, LoginSerializer, PasswordChangeSerializer,
                          RegisterSerializer, UserSerializer)
from .tokens import blacklist, blacklist_all, clear_token_cookies, issue_tokens, rotate, set_token_cookies


def deliver(request, response, access, refresh):
    """Сайту токены кладём в httpOnly cookie, приложению отдаём в теле ответа."""
    if is_app(request):
        response.data = {**(response.data or {}), "access": access, "refresh": refresh}
        return response
    return set_token_cookies(response, access, refresh)


def given_refresh(request):
    if is_app(request):
        v = request.data.get("refresh") if hasattr(request, "data") else None
        return v if isinstance(v, str) and v else None
    return request.COOKIES.get(settings.JWT_COOKIE_REFRESH)


class SecureAPIView(APIView):
    """База для всех API.

    Сайт входит по cookie, поэтому для него CSRF включается обратно (DRF его отключает).
    Приложения ходят с токеном в заголовке и без cookie: им CSRF не нужен.
    """
    permission_classes = [IsAuthenticated]

    @classmethod
    def as_view(cls, **initkwargs):
        view = super().as_view(**initkwargs)

        def site_view(request, *args, **kwargs):  # без пометки csrf_exempt, которую ставит DRF
            return view(request, *args, **kwargs)

        protected = csrf_protect(site_view)

        @wraps(view)
        def entry(request, *args, **kwargs):
            if is_app(request):
                return view(request, *args, **kwargs)
            return protected(request, *args, **kwargs)

        entry.csrf_exempt = True
        return entry


class AuthThrottled(SecureAPIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"


@method_decorator(ensure_csrf_cookie, name="dispatch")
class CsrfView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        return Response({"ok": True})


class RegisterView(AuthThrottled):
    def post(self, request):
        s = RegisterSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        user = s.save()
        resp = Response({"user": UserSerializer(user).data}, status=status.HTTP_201_CREATED)
        return deliver(request, resp, *issue_tokens(user))


class LoginView(AuthThrottled):
    def post(self, request):
        s = LoginSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        user = authenticate(request, email=s.validated_data["email"].lower(), password=s.validated_data["password"])
        if user is None or not user.is_active:
            # Одинаковое сообщение: нельзя узнать, существует ли email
            return Response({"error": "Неверный email или пароль"}, status=status.HTTP_401_UNAUTHORIZED)
        resp = Response({"user": UserSerializer(user).data})
        return deliver(request, resp, *issue_tokens(user))


class RefreshView(AuthThrottled):
    def post(self, request):
        raw = given_refresh(request)
        pair = rotate(raw) if raw else None
        if not pair:
            resp = Response({"error": "Сессия закончилась, войди снова"}, status=401)
            return resp if is_app(request) else clear_token_cookies(resp)
        return deliver(request, Response({"ok": True}), *pair)


class LogoutView(SecureAPIView):
    permission_classes = [AllowAny]

    def post(self, request):
        raw = given_refresh(request)
        if raw:
            blacklist(raw)
        resp = Response({"ok": True})
        return resp if is_app(request) else clear_token_cookies(resp)


class MeView(SecureAPIView):
    def get(self, request):
        return Response({"user": UserSerializer(request.user).data})

    def patch(self, request):
        s = UserSerializer(request.user, data=request.data, partial=True)
        s.is_valid(raise_exception=True)
        s.save()
        return Response({"user": s.data})


class PasswordView(AuthThrottled):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        s = PasswordChangeSerializer(data=request.data, context={"request": request})
        s.is_valid(raise_exception=True)
        user = request.user
        user.set_password(s.validated_data["new_password"])
        user.save(update_fields=["password"])
        blacklist_all(user)  # выходим со всех других устройств
        return deliver(request, Response({"ok": True}), *issue_tokens(user))


class DeleteAccountView(AuthThrottled):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        s = DeleteAccountSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        given = s.validated_data["password"]
        if request.user.has_usable_password():
            if not request.user.check_password(given):
                return Response({"error": "Неверный пароль"}, status=status.HTTP_400_BAD_REQUEST)
        elif given.strip().lower() != request.user.email.lower():
            return Response({"error": "Введи свою почту, чтобы подтвердить удаление"}, status=status.HTTP_400_BAD_REQUEST)
        blacklist_all(request.user)
        request.user.delete()
        return clear_token_cookies(Response({"ok": True}))


# ---------- Восстановление пароля по коду из письма ----------
def _reset_unavailable():
    return Response({"error": "Восстановление по почте пока не включено. Напиши в Telegram @Mansch1k — поможем."},
                    status=503)


class ResetRequestView(AuthThrottled):
    """Шлёт 6-значный код на почту. Ответ одинаковый, есть такой email или нет."""

    def post(self, request):
        if not settings.EMAIL_READY:
            return _reset_unavailable()
        email = str(request.data.get("email", "")).strip().lower()[:254]
        if "@" not in email:
            return Response({"fields": {"email": "Проверь email"}}, status=400)
        if cache.get("viggo:reset-sent:" + email):
            return Response({"error": "Код уже отправлен. Новый можно запросить через минуту."}, status=429)
        cache.set("viggo:reset-sent:" + email, True, 60)
        user = User.objects.filter(email=email, is_active=True).first()
        if user:
            code = f"{secrets.randbelow(10**6):06d}"
            user.reset_codes.all().delete()
            PasswordResetCode.objects.create(user=user, code_hash=make_password(code))
            try:
                send_mail(
                    "Код для входа в Viggo",
                    f"Привет, {user.name}!\n\nТвой код для смены пароля: {code}\n\n"
                    f"Он действует {PasswordResetCode.TTL_MINUTES} минут. Если это был не ты — просто ничего не делай, "
                    "пароль останется прежним.\n\nViggo",
                    None, [email],
                )
            except Exception:
                log.exception("Не удалось отправить письмо с кодом")
                user.reset_codes.all().delete()
                return Response({"error": "Не получилось отправить письмо. Попробуй позже или напиши в Telegram @Mansch1k."},
                                status=502)
        return Response({"ok": True})


class ResetConfirmView(AuthThrottled):
    """Проверяет код и ставит новый пароль. После этого все старые входы закрываются."""

    def post(self, request):
        if not settings.EMAIL_READY:
            return _reset_unavailable()
        email = str(request.data.get("email", "")).strip().lower()[:254]
        code = re.sub(r"\D", "", str(request.data.get("code", "")))[:6]
        new_password = str(request.data.get("new_password", ""))[:128]
        bad = Response({"fields": {"code": "Неверный или устаревший код. Запроси новый."}}, status=400)
        user = User.objects.filter(email=email, is_active=True).first()
        entry = user.reset_codes.order_by("-created_at").first() if user else None
        if not entry or len(code) != 6:
            return bad
        if timezone.now() - entry.created_at > timedelta(minutes=PasswordResetCode.TTL_MINUTES) \
                or entry.attempts >= PasswordResetCode.MAX_ATTEMPTS:
            entry.delete()
            return bad
        if not check_password(code, entry.code_hash):
            entry.attempts += 1
            entry.save(update_fields=["attempts"])
            return bad
        try:
            password_validation.validate_password(new_password, user)
        except DjangoValidationError as e:
            return Response({"fields": {"new_password": " ".join(e.messages)}}, status=400)
        user.set_password(new_password)
        user.save(update_fields=["password"])
        user.reset_codes.all().delete()
        blacklist_all(user)
        resp = Response({"user": UserSerializer(user).data})
        return deliver(request, resp, *issue_tokens(user))



class LogoutOthersView(AuthThrottled):
    """Выйти на всех других устройствах: старые входы закрываются, это устройство получает новый."""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        blacklist_all(request.user)
        return deliver(request, Response({"ok": True}), *issue_tokens(request.user))
