from django.db import IntegrityError, transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import serializers, status, viewsets
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.response import Response

from apps.accounts.models import User
from apps.accounts.permissions import AdminWrite
from apps.classes.models import Classroom
from .models import Student
from .serializers import StudentAdminSerializer, StudentPublicSerializer


class StudentConflict(APIException):
    status_code = 409
    default_detail = "学生记录已被其他操作更新，请刷新后重试。"


class ClassroomArchived(APIException):
    status_code = 400
    default_detail = "已归档班级须先恢复后编辑。"


class StudentInUse(APIException):
    status_code = 409
    default_detail = "该学生仍关联事件记录，不能删除。"


class StudentViewSet(viewsets.ModelViewSet):
    permission_classes = [AdminWrite]
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_classroom(self):
        if not hasattr(self, "_classroom"):
            self._classroom = get_object_or_404(
                Classroom, pk=self.kwargs["class_id"]
            )
        return self._classroom

    def get_queryset(self):
        queryset = Student.objects.filter(classroom=self.get_classroom())
        query = self.request.query_params.get("search", "").strip()
        if query:
            queryset = queryset.filter(
                Q(name__icontains=query) | Q(student_number__icontains=query)
            )
        return queryset

    def get_serializer_class(self):
        if self.request.user.role == User.Role.USER:
            return StudentPublicSerializer
        return StudentAdminSerializer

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
            raise StudentConflict()

    def duplicate_number_error(self):
        return ValidationError({"student_number": ["该班级已存在相同学号。"]})

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        self.ensure_writable()
        return super().create(request, *args, **kwargs)

    def perform_create(self, serializer):
        try:
            with transaction.atomic():
                serializer.save(classroom=self.get_classroom(), version=1)
        except IntegrityError as exc:
            raise self.duplicate_number_error() from exc

    @transaction.atomic
    def partial_update(self, request, *args, **kwargs):
        self.ensure_writable()
        instance = get_object_or_404(
            self.get_queryset().select_for_update(), pk=kwargs["pk"]
        )
        self.checked_version(instance)
        serializer = self.get_serializer(instance, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        try:
            with transaction.atomic():
                serializer.save(version=instance.version + 1)
        except IntegrityError as exc:
            raise self.duplicate_number_error() from exc
        return Response(serializer.data)

    @transaction.atomic
    def destroy(self, request, *args, **kwargs):
        self.ensure_writable()
        instance = get_object_or_404(
            self.get_queryset().select_for_update(), pk=kwargs["pk"]
        )
        self.checked_version(instance)
        if instance.events.exists():
            raise StudentInUse()
        instance.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
