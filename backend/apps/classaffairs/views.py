from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import status, viewsets
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.response import Response

from apps.accounts.models import User
from apps.accounts.permissions import AdminOnly, AdminWrite
from apps.classes.models import Classroom
from .models import (
    ClassRole,
    CourseEntry,
    DormBed,
    DormRoom,
    DutyAssignment,
    ItemPurchase,
    Seat,
    SeatingPlan,
)
from .serializers import (
    PUBLIC_SERIALIZERS,
    ClassRoleSerializer,
    CourseEntrySerializer,
    DormBedSerializer,
    DormRoomSerializer,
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
    permission_classes = [AdminWrite]
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]
    model = None

    def get_serializer_class(self):
        if self.request.user.role == User.Role.USER:
            return PUBLIC_SERIALIZERS[self.model]
        return super().get_serializer_class()

    def get_classroom(self):
        if not hasattr(self, "_classroom"):
            self._classroom = get_object_or_404(Classroom, pk=self.kwargs["class_id"])
        return self._classroom

    def get_queryset(self):
        return self.model.objects.filter(classroom=self.get_classroom())

    def get_serializer_context(self):
        return {**super().get_serializer_context(), "classroom": self.get_classroom()}

    def ensure_writable(self):
        self._classroom = get_object_or_404(
            Classroom.objects.select_for_update(), pk=self.kwargs["class_id"]
        )
        if self.get_classroom().archived:
            raise ClassroomArchived()

    def checked_version(self, instance):
        version = self.request.data.get("version")
        if isinstance(version, bool) or not isinstance(version, int):
            raise ValidationError({"version": "请提交当前记录版本。"})
        if version != instance.version:
            raise ClassAffairConflict()

    @transaction.atomic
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
            self.get_queryset().select_for_update(of=("self",)), pk=kwargs["pk"]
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
            self.get_queryset().select_for_update(of=("self",)), pk=kwargs["pk"]
        )
        self.checked_version(instance)
        self.perform_destroy(instance)
        return Response(status=status.HTTP_204_NO_CONTENT)


class SeatingPlanViewSet(ClassAffairViewSet):
    model = SeatingPlan
    serializer_class = SeatingPlanSerializer


class ClassRoleViewSet(ClassAffairViewSet):
    model = ClassRole
    serializer_class = ClassRoleSerializer


class ItemPurchaseViewSet(ClassAffairViewSet):
    permission_classes = [AdminOnly]
    model = ItemPurchase
    serializer_class = ItemPurchaseSerializer


class DutyAssignmentViewSet(ClassAffairViewSet):
    model = DutyAssignment
    serializer_class = DutyAssignmentSerializer


class DormRoomViewSet(ClassAffairViewSet):
    model = DormRoom
    serializer_class = DormRoomSerializer

    def perform_destroy(self, instance):
        if instance.beds.filter(student__isnull=False).exists():
            raise ValidationError("请先清空已入住的床位。")
        super().perform_destroy(instance)


class DormBedViewSet(ClassAffairViewSet):
    model = DormBed
    serializer_class = DormBedSerializer

    def get_queryset(self):
        return super().get_queryset().select_related("student", "dorm")

    def perform_destroy(self, instance):
        instance.release_leadership()
        super().perform_destroy(instance)


class CourseEntryViewSet(ClassAffairViewSet):
    model = CourseEntry
    serializer_class = CourseEntrySerializer


class SeatViewSet(ClassAffairViewSet):
    model = Seat
    serializer_class = SeatSerializer

    @transaction.atomic
    def swap(self, request, *args, **kwargs):
        self.ensure_writable()
        source = get_object_or_404(
            self.get_queryset().select_for_update(of=("self",)), pk=kwargs["pk"]
        )
        self.checked_version(source)
        row, column = (
            str(request.data.get("row", "")).strip(),
            str(request.data.get("column", "")).strip(),
        )
        if not row or not column or len(row) > 16 or len(column) > 16:
            raise ValidationError("座位位置无效。")
        target = self.get_queryset().filter(row=row, column=column).first()
        if target and target.pk == source.pk:
            return Response(self.get_serializer(source).data)
        if (target.version if target else None) != request.data.get("target_version"):
            raise ClassAffairConflict()
        occupant, student = (target.student if target else None), source.student
        source.student = None
        source.save(update_fields=["student"])
        if target:
            target.student = student
            target.version += 1
            target.save()
        else:
            Seat.objects.create(
                plan=source.plan, row=row, column=column, student=student
            )
        source.student = occupant
        source.version += 1
        source.save()
        return Response(self.get_serializer(source).data)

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

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        self.ensure_writable()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(plan=self.get_plan(), version=1)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @transaction.atomic
    def partial_update(self, request, *args, **kwargs):
        self.ensure_writable()
        instance = get_object_or_404(
            self.get_queryset().select_for_update(of=("self",)), pk=kwargs["pk"]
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
            self.get_queryset().select_for_update(of=("self",)), pk=kwargs["pk"]
        )
        self.checked_version(instance)
        instance.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
