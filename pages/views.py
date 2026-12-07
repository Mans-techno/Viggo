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


# Статусы честные: «ready» — модель уверенно объясняет, «basic» — помогает на базовом уровне, «soon» — пока нет
SUBJECTS = [
    {"name": "Python", "icon": "Py", "status": "ready", "level": "С нуля до функций и классов",
     "text": "Переменные, циклы, функции, разбор ошибок в твоём коде."},
    {"name": "SQL", "icon": "DB", "status": "ready", "level": "От SELECT до оконных функций",
     "text": "Первый навык модели Viggo: запросы, JOIN, группировка."},
    {"name": "Математика", "icon": "∑", "status": "basic", "level": "Школьная программа",
     "text": "Алгебра и геометрия с решением по шагам."},
    {"name": "Английский язык", "icon": "En", "status": "basic", "level": "A1–B1",
     "text": "Грамматика, слова и практика в диалоге."},
    {"name": "Физика", "icon": "φ", "status": "soon", "level": "Школьная программа",
     "text": "Законы и задачи на понятных примерах."},
    {"name": "Химия", "icon": "Ch", "status": "soon", "level": "Школьная программа",
     "text": "Реакции, формулы и задачи."},
    {"name": "Другие предметы", "icon": "?", "status": "basic", "level": "Любой уровень", "wide": True,
     "text": "История, биология, подготовка к экзаменам — спроси о чём угодно, Viggo попробует помочь."},
]

landing = _page("v2/landing.html", subjects=SUBJECTS)
download = _page("v2/download.html")
privacy = _page("v2/privacy.html")
terms = _page("v2/terms.html")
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
