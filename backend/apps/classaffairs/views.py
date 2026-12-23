from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from rest_framework import status, viewsets
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.response import Response

from apps.accounts.permissions import AdminOnly
from apps.classes.models import Classroom
from .models import (
    ClassRole,
    CourseEntry,
    DormBed,
    DutyAssignment,
    ItemPurchase,
    Seat,
    SeatingPlan,
)
from .serializers import (
    ClassRoleSerializer,
    CourseEntrySerializer,
    DormBedSerializer,
    DutyAssignmentSerializer,
    ItemPurchaseSerializer,
    SeatSerializer,
    SeatingPlanSerializer,
)


class ClassAffairConflict(APIException):
    status_code = 409
    default_detail = "记录已被其他操作更新，请刷新后重试。"


class ClassroomArchived(APIException):
    status_code = 400
    default_detail = "已归档班级须先恢复后编辑。"


class ClassAffairViewSet(viewsets.ModelViewSet):
    permission_classes = [AdminOnly]
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]
    model = None

    def get_classroom(self):
        if not hasattr(self, "_classroom"):
            self._classroom = get_object_or_404(
                Classroom, pk=self.kwargs["class_id"]
            )
        return self._classroom

    def get_queryset(self):
        return self.model.objects.filter(classroom=self.get_classroom())

    def get_serializer_context(self):
        return {**super().get_serializer_context(), "classroom": self.get_classroom()}

    def ensure_writable(self):
        if self.get_classroom().archived:
            raise ClassroomArchived()

    def checked_version(self, instance):
        version = self.request.data.get("version")
        if isinstance(version, bool) or not isinstance(version, int):
            raise ValidationError({"version": "请提交当前记录版本。"})
        if version != instance.version:
            raise ClassAffairConflict()

    def create(self, request, *args, **kwargs):
        self.ensure_writable()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(classroom=self.get_classroom(), version=1)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @transaction.atomic
    def partial_update(self, request, *args, **kwargs):
        self.ensure_writable()
        instance = get_object_or_404(
            self.get_queryset().select_for_update(), pk=kwargs["pk"]
        )
        self.checked_version(instance)
        serializer = self.get_serializer(instance, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save(version=instance.version + 1)
        return Response(serializer.data)

    @transaction.atomic
    def destroy(self, request, *args, **kwargs):
        self.ensure_writable()
        instance = get_object_or_404(
            self.get_queryset().select_for_update(), pk=kwargs["pk"]
        )
        self.checked_version(instance)
        instance.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class SeatingPlanViewSet(ClassAffairViewSet):
    model = SeatingPlan
    serializer_class = SeatingPlanSerializer


class ClassRoleViewSet(ClassAffairViewSet):
    model = ClassRole
    serializer_class = ClassRoleSerializer


class ItemPurchaseViewSet(ClassAffairViewSet):
    model = ItemPurchase
    serializer_class = ItemPurchaseSerializer


class DutyAssignmentViewSet(ClassAffairViewSet):
    model = DutyAssignment
    serializer_class = DutyAssignmentSerializer


class DormBedViewSet(ClassAffairViewSet):
    model = DormBed
    serializer_class = DormBedSerializer


class CourseEntryViewSet(ClassAffairViewSet):
    model = CourseEntry
    serializer_class = CourseEntrySerializer


class SeatViewSet(ClassAffairViewSet):
    model = Seat
    serializer_class = SeatSerializer

    def get_plan(self):
        if not hasattr(self, "_plan"):
            self._plan = get_object_or_404(
                SeatingPlan,
                pk=self.kwargs["plan_id"],
                classroom=self.get_classroom(),
            )
        return self._plan

    def get_queryset(self):
        return Seat.objects.filter(plan=self.get_plan()).select_related("student")

    def get_serializer_context(self):
        return {**super().get_serializer_context(), "plan": self.get_plan()}

    def create(self, request, *args, **kwargs):
        self.ensure_writable()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(plan=self.get_plan(), version=1)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    def partial_update(self, request, *args, **kwargs):
        self.ensure_writable()
        instance = get_object_or_404(
            self.get_queryset().select_for_update(), pk=kwargs["pk"]
        )
        self.checked_version(instance)
        serializer = self.get_serializer(instance, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save(version=instance.version + 1)
        return Response(serializer.data)

    def destroy(self, request, *args, **kwargs):
        self.ensure_writable()
        instance = get_object_or_404(
            self.get_queryset().select_for_update(), pk=kwargs["pk"]
        )
        self.checked_version(instance)
        instance.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
