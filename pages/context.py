from django.conf import settings


def site(request):
    # Версия на сайте — номер последнего выпуска приложений, а не неизменное «v0.1»
    from .views import latest_release
    try:
        rel = latest_release()
    except Exception:  # сайт не должен падать из-за GitHub
        rel = {}
    return {"MODEL_NAME": settings.MODEL_NAME, "MODEL_VERSION": rel.get("number") or settings.MODEL_VERSION,
            "APP_RELEASE": rel, "APP_ONLY": settings.APP_ONLY}
