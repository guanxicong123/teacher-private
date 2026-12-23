from django.http import FileResponse
from rest_framework import status
from rest_framework.response import Response

from .attachment_views import EventScopedView
from .exports import (
    ExportBuildError,
    ExportIntegrityError,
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
    """One action exports one whole event; request body cannot narrow the scope."""

    def post(self, request, class_id, event_id):
        self.setup_event(class_id, event_id)
        try:
            stream, filename, content_type = create_event_export(self.event)
        except ExportIntegrityError as exc:
            return Response(
                {
                    "message": str(exc),
                    "errors": {"attachments": exc.problems},
                },
                status=status.HTTP_409_CONFLICT,
            )
        except ExportBuildError as exc:
            return Response(
                {"message": str(exc)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
        return _artifact_response(stream, filename, content_type)
