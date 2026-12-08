from django.conf import settings
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError


def is_app(request):
    """Запрос из приложения: токен в заголовке или явная метка клиента.

    Оба заголовка нестандартные, браузер не отправит их с чужого сайта без
    CORS-разрешения, а оно выдаётся только приложениям Viggo.
    """
    return bool(bearer_token(request)) or request.META.get("HTTP_X_VIGGO_CLIENT") == "app"


def bearer_token(request):
    """Токен из заголовка Authorization: Bearer … (так входит приложение)."""
    h = request.META.get("HTTP_AUTHORIZATION", "")
    if h.startswith("Bearer "):
        return h[7:].strip() or None
    return None


class _Base(JWTAuthentication):
    def _user_for(self, raw):
        try:
            validated = self.get_validated_token(raw)
        except (InvalidToken, TokenError):
            return None  # неверный или просроченный токен = просто не авторизован
        user = self.get_user(validated)
        if not user or not user.is_active:
            return None
        cutoff = user.tokens_valid_after
        if cutoff and int(validated.get("iat", 0)) < int(cutoff.timestamp()):
            return None  # вход выдан до смены пароля
        return user, validated

    def authenticate_header(self, request):
        return 'Bearer realm="api"'


class BearerJWTAuthentication(_Base):
    """Приложения Android и Windows: токен в заголовке, cookie не используются."""

    def authenticate(self, request):
        raw = bearer_token(request._request)
        return self._user_for(raw) if raw else None


class CookieJWTAuthentication(_Base):
    """Берёт access-токен из httpOnly cookie.

    Если в запросе есть заголовок Bearer, cookie не смотрим: так запрос
    с чужого сайта не сможет подмешать сессию из cookie.
    """

    def authenticate(self, request):
        if is_app(request._request):
            return None
        raw = getattr(request._request, "viggo_access", None) or request.COOKIES.get(settings.JWT_COOKIE_ACCESS)
        return self._user_for(raw) if raw else None
