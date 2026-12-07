import logging

from rest_framework.views import exception_handler

log = logging.getLogger("viggo.api")


def api_exception_handler(exc, context):
    """Единый формат ошибок API: {"error": "...", "fields": {...}}"""
    response = exception_handler(exc, context)
    if response is None:
        log.exception("Необработанная ошибка API")
        from rest_framework.response import Response
        return Response({"error": "Что-то пошло не так. Попробуй ещё раз."}, status=500)

    data = response.data
    if isinstance(data, dict) and "detail" in data and len(data) == 1:
        response.data = {"error": str(data["detail"])}
    elif isinstance(data, dict):
        fields = {k: (v[0] if isinstance(v, list) and v else str(v)) for k, v in data.items()}
        first = next(iter(fields.values()), "Проверь данные")
        response.data = {"error": str(first), "fields": {k: str(v) for k, v in fields.items()}}
    else:
        response.data = {"error": str(data)}
    if response.status_code == 429:
        response.data = {"error": "Слишком много запросов. Подожди немного и попробуй снова."}
    return response
