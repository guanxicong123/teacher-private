from django.http import FileResponse
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import AdminOnly
from apps.classes.models import Classroom
from django.shortcuts import get_object_or_404

from .attachment_views import EventScopedView
from .exports import (
    ExportBuildError,
    ExportIntegrityError,
    ExportSelectionError,
    create_class_export,
    create_event_export,
)


def _artifact_response(stream, filename, content_type):
    return FileResponse(
        stream,
        as_attachment=True,
        filename=filename,
        content_type=content_type,
    )


class EventExportView(EventScopedView):
    def post(self, request, class_id, event_id):
        self.setup_event(class_id, event_id)
        kind = str(request.data.get("kind") or "")
        if not kind:
            return Response(
                {"message": "请选择导出类型。"}, status=status.HTTP_400_BAD_REQUEST
            )
        try:
            stream, filename, content_type = create_event_export(
                self.event, kind, request.data
            )
        except ExportIntegrityError as exc:
            return Response(
                {
                    "message": str(exc),
                    "errors": {"attachments": exc.problems},
                },
                status=status.HTTP_409_CONFLICT,
            )
        except ExportSelectionError as exc:
            return Response(
                {"message": str(exc)}, status=status.HTTP_400_BAD_REQUEST
            )
        except ExportBuildError as exc:
            return Response(
                {"message": str(exc)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
        return _artifact_response(stream, filename, content_type)


class ClassExportView(APIView):
    permission_classes = [AdminOnly]

    def post(self, request, class_id):
        classroom = get_object_or_404(Classroom, pk=class_id)
        kind = str(request.data.get("kind") or "")
        if kind not in {"ledger_xlsx", "full_zip"}:
            return Response(
                {"message": "请选择班级导出类型。"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            stream, filename, content_type = create_class_export(
                classroom, kind, request.data.get("event_ids")
            )
        except ExportIntegrityError as exc:
            return Response(
                {
                    "message": str(exc),
                    "errors": {"attachments": exc.problems},
                },
                status=status.HTTP_409_CONFLICT,
            )
        except ExportSelectionError as exc:
            return Response(
                {"message": str(exc)}, status=status.HTTP_400_BAD_REQUEST
            )
        except ExportBuildError as exc:
            return Response(
                {"message": str(exc)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
        return _artifact_response(stream, filename, content_type)
