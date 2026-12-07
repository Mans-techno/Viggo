from django.conf import settings


def site(request):
    return {"MODEL_NAME": settings.MODEL_NAME, "MODEL_VERSION": settings.MODEL_VERSION, "APP_ONLY": settings.APP_ONLY}
