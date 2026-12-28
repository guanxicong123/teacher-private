from django.db import IntegrityError, transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import serializers, status, viewsets
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import AdminOnly
from apps.classes.models import Classroom
from apps.students.models import Student
from .models import ParentCollectionBatch, ParentCollectionResponse
from .serializers import (
    ParentCollectionBatchSerializer,
    ParentCollectionResponseSerializer,
)


class ParentCollectionConflict(APIException):
    status_code = 409
    default_detail = "记录已被其他操作更新，请刷新后重试。"


class ClassroomArchived(APIException):
    status_code = 400
    default_detail = "已归档班级须先恢复后编辑。"


class ParentCollectionBatchViewSet(viewsets.ModelViewSet):
    permission_classes = [AdminOnly]
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_classroom(self):
        if not hasattr(self, "_classroom"):
            self._classroom = get_object_or_404(
                Classroom, pk=self.kwargs["class_id"]
            )
        return self._classroom

    def get_queryset(self):
        queryset = ParentCollectionBatch.objects.filter(
            classroom=self.get_classroom()
        ).prefetch_related("responses")
        query = self.request.query_params.get("search", "").strip()
        if query:
            queryset = queryset.filter(
                Q(name__icontains=query) | Q(scenario__icontains=query)
            )
        return queryset

    def get_serializer_class(self):
        return ParentCollectionBatchSerializer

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
            raise ParentCollectionConflict()

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        self.ensure_writable()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            with transaction.atomic():
                serializer.save(classroom=self.get_classroom(), version=1)
        except IntegrityError as exc:
            raise ValidationError(
                {"name": ["该班级已存在同名收集批次。"]}
            ) from exc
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
        try:
            serializer.save(version=instance.version + 1)
        except IntegrityError as exc:
            raise ValidationError(
                {"name": ["该班级已存在同名收集批次。"]}
            ) from exc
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


class ParentCollectionResponseView(APIView):
    permission_classes = [AdminOnly]

    def setup_batch(self, class_id, batch_id):
        classes = Classroom.objects.all()
        batches = ParentCollectionBatch.objects.all()
        if self.request.method == "PUT":
            classes, batches = classes.select_for_update(), batches.select_for_update()
        self.classroom = get_object_or_404(classes, pk=class_id)
        self.batch = get_object_or_404(
            batches,
            pk=batch_id,
            classroom=self.classroom,
        )

    def response_queryset(self):
        return self.batch.responses.select_related("student")

    def get(self, request, class_id, batch_id, student_id=None):
        self.setup_batch(class_id, batch_id)
        if student_id is not None:
            response = get_object_or_404(
                self.response_queryset(), student_id=student_id
            )
            return Response(
                ParentCollectionResponseSerializer(
                    response, context={"request": request}
                ).data
            )
        queryset = self.response_queryset()
        query = request.query_params.get("search", "").strip()
        if query:
            queryset = queryset.filter(
                Q(student__name__icontains=query)
                | Q(student__student_number__icontains=query)
                | Q(fill_person__icontains=query)
            )
        for field in (
            "gender",
            "committee_willingness",
            "psychological_follow_up",
            "only_child",
        ):
            value = request.query_params.get(field, "").strip()
            if value:
                # These are short categorical answers (e.g. 需要 / 不需要);
                # substring matching makes 需要 also match 不需要.
                queryset = queryset.filter(**{field: value})
        data = ParentCollectionResponseSerializer(
            queryset, many=True, context={"request": request}
        ).data
        return Response({"count": len(data), "results": data})

    def put(self, request, class_id, batch_id, student_id):
        with transaction.atomic():
            self.setup_batch(class_id, batch_id)
            if self.classroom.archived:
                raise ClassroomArchived()
            student = get_object_or_404(Student, pk=student_id, classroom=self.classroom)
            existing = (
                self.response_queryset().select_for_update(of=("self",))
                .filter(student=student).first()
            )
            serializer = ParentCollectionResponseSerializer(
                existing, data=request.data, context={"request": request}
            )
            serializer.is_valid(raise_exception=True)
            if existing is None:
                response = serializer.save(
                    batch=self.batch, student=student, version=1
                )
                status_code = status.HTTP_201_CREATED
            else:
                version = request.data.get("version")
                if isinstance(version, bool) or not isinstance(version, int):
                    raise ValidationError({"version": "请提交当前记录版本。"})
                if version != existing.version:
                    raise ParentCollectionConflict()
                response = serializer.save(version=existing.version + 1)
                status_code = status.HTTP_200_OK
            return Response(
                ParentCollectionResponseSerializer(
                    self.response_queryset().get(pk=response.pk),
                    context={"request": request},
                ).data,
                status=status_code,
            )


RESPONSE_FIELDS = [
    "source_sequence",
    "fill_person",
    "gender",
    "id_number",
    "birth_date_text",
    "registered_address",
    "current_address",
    "community",
    "father_name",
    "father_phone",
    "mother_name",
    "mother_phone",
    "primary_school_committee_experience",
    "committee_willingness",
    "allergy_history",
    "physical_restriction",
    "activity_eligible",
    "recent_infectious_disease",
    "family_structure",
    "only_child",
    "psychological_diagnosis",
    "psychological_follow_up",
    "nickname",
    "filled_at_source",
    "last_updated_source",
]


class ParentCollectionResponseImport(APIView):
    permission_classes = [AdminOnly]

    def post(self, request, class_id, batch_id):
        with transaction.atomic():
            classroom = get_object_or_404(
                Classroom.objects.select_for_update(), pk=class_id
            )
            if classroom.archived:
                raise ClassroomArchived()
            batch = get_object_or_404(
                ParentCollectionBatch.objects.select_for_update(),
                pk=batch_id, classroom=classroom
            )
            items = request.data.get("items")
            if not isinstance(items, list) or not items:
                raise ValidationError({"items": "请提交要导入的记录列表。"})
            created = 0
            updated = 0
            unchanged = 0
            errors = []
            for index, item in enumerate(items):
                if not isinstance(item, dict):
                    errors.append({"index": index, "message": "记录格式不正确。"})
                    continue
                student_number = str(
                    item.get("student_number") or item.get("学号") or ""
                ).strip()
                student_id = item.get("student_id")
                try:
                    if student_id:
                        student = get_object_or_404(
                            Student, pk=student_id, classroom=classroom
                        )
                    elif student_number:
                        student = get_object_or_404(
                            Student,
                            classroom=classroom,
                            student_number=student_number,
                        )
                    else:
                        raise ValidationError("缺少学生学号或编号。")
                    existing = batch.responses.filter(student=student).first()
                    is_new = existing is None
                    changed = False
                    if existing is None:
                        existing = ParentCollectionResponse(
                            batch=batch, student=student, version=1
                        )
                    for field in RESPONSE_FIELDS:
                        value = item.get(field)
                        if value is None:
                            continue
                        value = "" if value is None else str(value)
                        current = getattr(existing, field, "")
                        if current != value:
                            changed = True
                            setattr(existing, field, value)
                    if not changed:
                        unchanged += 1
                    elif is_new:
                        created += 1
                        existing.save()
                    else:
                        existing.version += 1
                        updated += 1
                        existing.save()
                except Exception as exc:
                    errors.append(
                        {
                            "index": index,
                            "student_number": student_number,
                            "message": str(exc),
                        }
                    )
            return Response(
                {
                    "created": created,
                    "updated": updated,
                    "unchanged": unchanged,
                    "errors": errors,
                }
            )
