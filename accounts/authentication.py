from django.conf import settings
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError


class CookieJWTAuthentication(JWTAuthentication):
    """Берёт access-токен из httpOnly cookie.

    Если middleware только что обновил токены, берём свежий из запроса.
    CSRF проверяется отдельно: все API-представления обёрнуты в csrf_protect.
    """

    def authenticate(self, request):
        raw = getattr(request._request, "viggo_access", None) or request.COOKIES.get(settings.JWT_COOKIE_ACCESS)
        if not raw:
            return None
        try:
            validated = self.get_validated_token(raw)
        except (InvalidToken, TokenError):
            return None  # неверный или просроченный токен = просто не авторизован
        user = self.get_user(validated)
        if not user or not user.is_active:
            return None
        return user, validated

    def authenticate_header(self, request):
        return 'Bearer realm="api"'
