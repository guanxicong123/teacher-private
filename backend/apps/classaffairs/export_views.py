from uuid import UUID

from django.http import FileResponse
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.accounts.permissions import AuthenticatedRole
from apps.classes.models import Classroom
from .models import DormRoom, SeatingPlan
from .exports import TemplateCapacityError, export_class_affairs_sheet


class ClassAffairsExportView(APIView):
    permission_classes = [AuthenticatedRole]

    def get(self, request, class_id, sheet_name):
        classroom = get_object_or_404(Classroom, pk=class_id)
        if request.user.role == User.Role.USER:
            public_sheet = sheet_name in {"班干部", "值日表x2", "清洁考勤", "座位表x3", "课程表X1"}
            room = "D507" if sheet_name == "D507" else sheet_name[:-2] if sheet_name.endswith("宿舍") else None
            if not public_sheet and not (room and DormRoom.objects.filter(classroom=classroom, room=room).exists()):
                return Response({"message": "无权导出该班务表。"}, status=status.HTTP_403_FORBIDDEN)
        seating_plan = None
        if sheet_name == "座位表x3" and "plan_id" in request.query_params:
            try:
                plan_id = UUID(request.query_params["plan_id"])
            except ValueError:
                return Response({"message": "座位表标识无效。"}, status=status.HTTP_400_BAD_REQUEST)
            seating_plan = get_object_or_404(SeatingPlan, pk=plan_id, classroom=classroom)
        try:
            stream = export_class_affairs_sheet(classroom, sheet_name, seating_plan=seating_plan)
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
