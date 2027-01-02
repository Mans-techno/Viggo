from django.conf import settings

from .i18n import LANGS, format_date


def site(request):
    # Версия на сайте — номер последнего выпуска приложений, а не неизменное «v0.1»
    from .views import latest_release
    try:
        rel = latest_release()
    except Exception:  # сайт не должен падать из-за GitHub
        rel = {}
    lang = getattr(request, "site_lang", "ru")
    if rel.get("published"):
        rel = {**rel, "date": format_date(rel["published"], lang)}
    page = request.build_absolute_uri(request.path)
    # У каждой языковой версии свой главный адрес; остальные параметры (метки рекламы) отбрасываем
    chosen = request.GET.get("lang")
    return {"CANONICAL": f"{page}?lang={chosen}" if chosen in LANGS else page,
            "SITE_ROOT": request.build_absolute_uri("/").rstrip("/"),
            "GOOGLE_SITE_VERIFICATION": settings.GOOGLE_SITE_VERIFICATION,
            "MODEL_NAME": settings.MODEL_NAME, "MODEL_VERSION": rel.get("number") or settings.MODEL_VERSION,
            "APP_RELEASE": rel, "APP_ONLY": settings.APP_ONLY,
            "LANG": lang, "SITE_URL": page}
