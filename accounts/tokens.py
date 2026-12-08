"""Выдача JWT и работа с cookie, в которых они живут."""
from django.conf import settings
from django.utils import timezone
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.tokens import OutstandingToken, RefreshToken
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken


def issue_tokens(user):
    refresh = RefreshToken.for_user(user)
    return str(refresh.access_token), str(refresh)


def rotate(refresh_raw):
    """Обменивает refresh на новую пару. Старый refresh попадает в чёрный список."""
    s = TokenRefreshSerializer(data={"refresh": refresh_raw})
    try:
        s.is_valid(raise_exception=True)
    except Exception:
        return None
    data = s.validated_data
    return data["access"], data.get("refresh", refresh_raw)


def blacklist(refresh_raw):
    try:
        RefreshToken(refresh_raw).blacklist()
    except TokenError:
        pass


def blacklist_all(user):
    """Выход со всех устройств: например, после смены пароля.

    Refresh-токены попадают в чёрный список, а уже выданные access-токены (живут 15 минут)
    перестают приниматься сразу — по отметке tokens_valid_after.
    """
    for t in OutstandingToken.objects.filter(user=user):
        BlacklistedToken.objects.get_or_create(token=t)
    user.tokens_valid_after = timezone.now().replace(microsecond=0)
    user.save(update_fields=["tokens_valid_after"])


def _cookie_kwargs(max_age):
    return dict(
        max_age=int(max_age),
        httponly=True,
        secure=settings.JWT_COOKIE_SECURE,
        samesite=settings.JWT_COOKIE_SAMESITE,
        path="/",
    )


def set_token_cookies(response, access, refresh):
    jwt = settings.SIMPLE_JWT
    response.set_cookie(settings.JWT_COOKIE_ACCESS, access, **_cookie_kwargs(jwt["ACCESS_TOKEN_LIFETIME"].total_seconds()))
    response.set_cookie(settings.JWT_COOKIE_REFRESH, refresh, **_cookie_kwargs(jwt["REFRESH_TOKEN_LIFETIME"].total_seconds()))
    return response


def clear_token_cookies(response):
    for name in (settings.JWT_COOKIE_ACCESS, settings.JWT_COOKIE_REFRESH):
        response.delete_cookie(name, path="/", samesite=settings.JWT_COOKIE_SAMESITE)
    return response
