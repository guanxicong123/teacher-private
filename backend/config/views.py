from django.conf import settings
from django.db import connection
from django.http import FileResponse, JsonResponse
from django.views.decorators.cache import never_cache
from rest_framework.views import exception_handler


def api_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is not None:
        details = response.data
        message = (
            details.get("detail", "请检查填写内容。")
            if isinstance(details, dict)
            else "请求未能完成。"
        )
        response.data = {"message": str(message), "errors": details}
    return response


def csrf_failure(request, reason=""):
    return JsonResponse({"message": "页面凭据已失效，请刷新后重试。"}, status=403)


@never_cache
def health(request):
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1")
    return JsonResponse({"status": "ok", "application": "teacher-assistant"})


@never_cache
def spa(request, route=""):
    if route.startswith(("api/", "assets/")) or route in {"api", "assets"}:
        return JsonResponse({"message": "接口或文件不存在。"}, status=404)
    index = settings.WEB_DIR / "index.html"
    if not index.is_file():
        return JsonResponse(
            {"message": "请先构建前端，或使用 Vue 开发入口。"}, status=503
        )
    return FileResponse(index.open("rb"), content_type="text/html; charset=utf-8")
