from django.conf import settings
from django.contrib.auth import authenticate
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from .serializers import (DeleteAccountSerializer, LoginSerializer, PasswordChangeSerializer,
                          RegisterSerializer, UserSerializer)
from .tokens import blacklist, blacklist_all, clear_token_cookies, issue_tokens, rotate, set_token_cookies


@method_decorator(csrf_protect, name="dispatch")
class SecureAPIView(APIView):
    """База для всех API: DRF по умолчанию отключает CSRF, здесь мы его включаем обратно."""
    permission_classes = [IsAuthenticated]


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
        return set_token_cookies(resp, *issue_tokens(user))


class LoginView(AuthThrottled):
    def post(self, request):
        s = LoginSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        user = authenticate(request, email=s.validated_data["email"].lower(), password=s.validated_data["password"])
        if user is None or not user.is_active:
            # Одинаковое сообщение: нельзя узнать, существует ли email
            return Response({"error": "Неверный email или пароль"}, status=status.HTTP_401_UNAUTHORIZED)
        resp = Response({"user": UserSerializer(user).data})
        return set_token_cookies(resp, *issue_tokens(user))


class RefreshView(AuthThrottled):
    def post(self, request):
        raw = request.COOKIES.get(settings.JWT_COOKIE_REFRESH)
        pair = rotate(raw) if raw else None
        if not pair:
            return clear_token_cookies(Response({"error": "Сессия закончилась, войди снова"}, status=401))
        return set_token_cookies(Response({"ok": True}), *pair)


class LogoutView(SecureAPIView):
    permission_classes = [AllowAny]

    def post(self, request):
        raw = request.COOKIES.get(settings.JWT_COOKIE_REFRESH)
        if raw:
            blacklist(raw)
        return clear_token_cookies(Response({"ok": True}))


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
        return set_token_cookies(Response({"ok": True}), *issue_tokens(user))


class DeleteAccountView(AuthThrottled):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        s = DeleteAccountSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        if not request.user.check_password(s.validated_data["password"]):
            return Response({"error": "Неверный пароль"}, status=status.HTTP_400_BAD_REQUEST)
        blacklist_all(request.user)
        request.user.delete()
        return clear_token_cookies(Response({"ok": True}))
