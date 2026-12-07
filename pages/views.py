from django.conf import settings
from django.http import Http404, HttpResponse
from django.shortcuts import render
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET


def _page(template, **ctx):
    @require_GET
    @ensure_csrf_cookie
    def view(request):
        return render(request, template, ctx)
    return view


landing = _page("landing.html")
login = _page("auth.html", mode="login")
register = _page("auth.html", mode="register")
app = _page("app.html")
settings_page = _page("settings.html")
help_page = _page("help.html")


def not_found(request, exception=None):
    return render(request, "error.html", {"code": 404, "text": "Такой страницы нет."}, status=404)


def server_error(request):
    return render(request, "error.html", {"code": 500, "text": "Что-то сломалось. Мы уже разбираемся."}, status=500)


@require_GET
def robots_txt(request):
    # Личные разделы и API не индексируются
    lines = ["User-agent: *", "Disallow: /app/", "Disallow: /settings/", "Disallow: /api/", "Allow: /"]
    return HttpResponse("\n".join(lines) + "\n", content_type="text/plain")


@require_GET
def ui_kit(request):
    # Служебная витрина компонентов: только в режиме разработки или для администратора
    if not (settings.DEBUG or (request.user.is_authenticated and request.user.is_staff)):
        raise Http404
    return render(request, "v2/ui.html")
