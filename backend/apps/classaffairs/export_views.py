from django.http import FileResponse
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import AdminOnly
from apps.classes.models import Classroom
from .exports import TemplateCapacityError, export_class_affairs_sheet


class ClassAffairsExportView(APIView):
    permission_classes = [AdminOnly]

    def get(self, request, class_id, sheet_name):
        classroom = get_object_or_404(Classroom, pk=class_id)
        try:
            stream = export_class_affairs_sheet(classroom, sheet_name)
        except FileNotFoundError:
            return Response(
                {"message": "班务模板缺失，请先构建模板。"},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except TemplateCapacityError as exc:
            return Response({"message": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        except ValueError as exc:
            return Response({"message": str(exc)}, status=status.HTTP_404_NOT_FOUND)
        return FileResponse(
            stream,
            as_attachment=True,
            filename=f"{classroom.name}_{sheet_name}.xlsx",
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
