from django.core.cache import cache
from django.db import connection
from django.http import JsonResponse


def health(request):
    db_status = "ok"
    cache_status = "ok"
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception:  # noqa: BLE001 - never leak exception details
        db_status = "error"
    try:
        cache.set("health:ping", "ok", 10)
        if cache.get("health:ping") != "ok":
            cache_status = "degraded"
    except Exception:  # noqa: BLE001
        cache_status = "degraded"
    if db_status != "ok":
        return JsonResponse(
            {"status": "unavailable", "db": "error", "cache": cache_status}, status=503
        )
    return JsonResponse({"status": "ok", "db": "ok", "cache": cache_status})
