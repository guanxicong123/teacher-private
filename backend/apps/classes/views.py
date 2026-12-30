from django.db import transaction
from django.db.models import ProtectedError
from django.shortcuts import get_object_or_404
from rest_framework import serializers, status, viewsets
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.response import Response

from apps.accounts.models import User
from apps.accounts.permissions import AdminWrite
from .models import Classroom


class Conflict(APIException):
    status_code = 409
    default_detail = "班级已被其他操作更新，请刷新后重试。"


class ClassroomInUse(APIException):
    status_code = 409
    default_detail = "班级下仍有学生，不能删除。请先移除学生，或将班级归档。"


class ClassroomSerializer(serializers.ModelSerializer):
    student_count = serializers.SerializerMethodField()

    class Meta:
        model = Classroom
        fields = [
            "id",
            "name",
            "description",
            "semester_start_date",
            "archived",
            "version",
            "student_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def get_student_count(self, obj):
        return obj.students.count()


class PublicClassroomSerializer(serializers.ModelSerializer):
    class Meta:
        model = Classroom
        fields = ["id", "name", "archived", "semester_start_date"]


class ClassroomViewSet(viewsets.ModelViewSet):
    permission_classes = [AdminWrite]
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]
    lookup_value_regex = (
        "[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
    )

    def get_queryset(self):
        queryset = Classroom.objects.all()
        query = self.request.query_params.get("search", "").strip()
        if query:
            queryset = queryset.filter(name__icontains=query)
        archived = self.request.query_params.get("archived")
        if archived in {"true", "false"}:
            queryset = queryset.filter(archived=archived == "true")
        return queryset

    def get_serializer_class(self):
        if self.request.user.role == User.Role.USER:
            return PublicClassroomSerializer
        return ClassroomSerializer

    def perform_create(self, serializer):
        serializer.save(version=1, archived=False)

    def checked_version(self, instance):
        version = self.request.data.get("version")
        if isinstance(version, bool) or not isinstance(version, int):
            raise ValidationError({"version": "请提交当前记录版本。"})
        if version != instance.version:
            raise Conflict()

    @transaction.atomic
    def partial_update(self, request, *args, **kwargs):
        instance = get_object_or_404(
            self.get_queryset().select_for_update(), pk=kwargs["pk"]
        )
        self.checked_version(instance)
        if instance.archived and set(request.data) != {"version", "archived"}:
            raise ValidationError("已归档班级须先恢复后编辑。")
        serializer = self.get_serializer(instance, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save(version=instance.version + 1)
        return Response(serializer.data)

    @transaction.atomic
    def destroy(self, request, *args, **kwargs):
        instance = get_object_or_404(
            self.get_queryset().select_for_update(), pk=kwargs["pk"]
        )
        self.checked_version(instance)
        student_count = instance.students.count()
        if student_count:
            raise ClassroomInUse(
                f"该班级下仍有 {student_count} 名学生，不能删除。"
                "请先移除学生，或将班级归档。"
            )
        try:
            instance.delete()
        except ProtectedError as exc:
            raise ClassroomInUse(
                "该班级下仍有关联记录，不能删除。请先处理关联记录，或将班级归档。"
            ) from exc
        return Response(status=status.HTTP_204_NO_CONTENT)
