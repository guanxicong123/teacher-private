import uuid
from datetime import date

from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import AdminOnly
from apps.classes.models import Classroom
from apps.students.models import Student
from .models import Event, EventNotification, EventRecord, EventTodo, next_event_number
from .serializers import (
    EventDetailSerializer,
    EventListSerializer,
    EventNotificationSerializer,
    EventRecordSerializer,
    EventTodoSerializer,
    EventWriteSerializer,
    record_sort_key,
)
from .services import sync_notification_todos


class EventConflict(APIException):
    status_code = 409
    default_detail = "事件记录已被其他操作更新，请刷新后重试。"


class EventArchived(APIException):
    status_code = 400
    default_detail = "已归档班级须先恢复后编辑。"


def get_classroom(class_id):
    return get_object_or_404(Classroom, pk=class_id)


def get_event(classroom, event_id):
    return get_object_or_404(
        Event.objects.select_related("classroom"), pk=event_id, classroom=classroom
    )


def ensure_writable(classroom):
    if classroom.archived:
        raise EventArchived()


def check_version(instance, data):
    version = data.get("version")
    if isinstance(version, bool) or not isinstance(version, int):
        raise ValidationError({"version": "请提交当前记录版本。"})
    if version != instance.version:
        raise EventConflict()


def parse_date_param(value, field):
    if value in (None, ""):
        return None
    try:
        return date.fromisoformat(str(value))
    except (TypeError, ValueError) as exc:
        raise ValidationError({field: "日期格式应为 YYYY-MM-DD。"}) from exc


def parse_uuid_param(value, field):
    if not value:
        return None
    try:
        return uuid.UUID(str(value))
    except (TypeError, ValueError) as exc:
        raise ValidationError({field: "编号格式不正确。"}) from exc


def summary_after_notification(notification, before_open):
    remaining = notification.event.todos.filter(is_done=False).count()
    just_completed = (
        notification.state == EventNotification.State.NOTIFIED
        and before_open > 0
        and remaining < before_open
    )
    return {
        "event_remaining_todos": remaining,
        "all_todos_done": bool(
            just_completed
            and remaining == 0
            and notification.event.status == Event.Status.OPEN
        ),
    }


class EventViewSet(viewsets.ModelViewSet):
    permission_classes = [AdminOnly]
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]
    lookup_value_regex = (
        "[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
    )

    def get_classroom(self):
        if not hasattr(self, "_classroom"):
            self._classroom = get_classroom(self.kwargs["class_id"])
        return self._classroom

    def base_queryset(self):
        return (
            Event.objects.filter(classroom=self.get_classroom())
            .select_related("classroom")
            .prefetch_related(
                "students",
                "records__students",
                "notifications__student",
                "todos__student",
                "attachments__file",
                "attachments__student",
                "attachments__records__students",
            )
        )

    def get_queryset(self):
        queryset = self.base_queryset()
        if self.action != "list":
            return queryset
        params = self.request.query_params
        query = params.get("search", "").strip()
        if query:
            queryset = queryset.filter(
                Q(event_number__icontains=query)
                | Q(title__icontains=query)
                | Q(description__icontains=query)
                | Q(location__icontains=query)
                | Q(source__icontains=query)
                | Q(students__student_number__icontains=query)
                | Q(students__name__icontains=query)
                | Q(records__content__icontains=query)
                | Q(records__feedback__icontains=query)
                | Q(records__result__icontains=query)
                | Q(records__next_step__icontains=query)
                | Q(notifications__content__icontains=query)
                | Q(attachments__file__original_name__icontains=query)
            ).distinct()
        student_id = parse_uuid_param(params.get("student"), "student")
        if student_id:
            queryset = queryset.filter(students__id=student_id).distinct()
        event_type = params.get("event_type")
        if event_type:
            queryset = queryset.filter(event_type=event_type)
        event_status = params.get("status")
        if event_status:
            queryset = queryset.filter(status=event_status)
        occurrence_from = parse_date_param(
            params.get("occurrence_from"), "occurrence_from"
        )
        occurrence_to = parse_date_param(params.get("occurrence_to"), "occurrence_to")
        if occurrence_from:
            queryset = queryset.filter(occurrence_date__gte=occurrence_from)
        if occurrence_to:
            queryset = queryset.filter(occurrence_date__lte=occurrence_to)
        if params.get("date_unknown") in {"true", "false"}:
            queryset = queryset.filter(
                date_unknown=params.get("date_unknown") == "true"
            )
        record_from = parse_date_param(
            params.get("record_date_from"), "record_date_from"
        )
        record_to = parse_date_param(params.get("record_date_to"), "record_date_to")
        record_filters = {}
        if record_from:
            record_filters["records__actual_date__gte"] = record_from
        if record_to:
            record_filters["records__actual_date__lte"] = record_to
        if record_filters:
            queryset = queryset.filter(**record_filters).distinct()
        return queryset

    def get_serializer_class(self):
        if self.action == "list":
            return EventListSerializer
        if self.action == "retrieve":
            return EventDetailSerializer
        return EventWriteSerializer

    def get_serializer_context(self):
        return {**super().get_serializer_context(), "classroom": self.get_classroom()}

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        classroom = get_object_or_404(
            Classroom.objects.select_for_update(), pk=self.kwargs["class_id"]
        )
        self._classroom = classroom
        ensure_writable(classroom)
        serializer = EventWriteSerializer(
            data=request.data, context=self.get_serializer_context()
        )
        serializer.is_valid(raise_exception=True)
        event = serializer.save(
            classroom=classroom,
            event_number=next_event_number(classroom),
            version=1,
            status=Event.Status.OPEN,
        )
        instance = self.base_queryset().get(pk=event.pk)
        return Response(
            EventDetailSerializer(instance, context=self.get_serializer_context()).data,
            status=status.HTTP_201_CREATED,
        )

    @transaction.atomic
    def partial_update(self, request, *args, **kwargs):
        classroom = self.get_classroom()
        ensure_writable(classroom)
        instance = get_object_or_404(
            self.base_queryset().select_for_update(), pk=kwargs["pk"]
        )
        check_version(instance, request.data)
        serializer = EventWriteSerializer(
            instance, data=request.data, partial=True, context=self.get_serializer_context()
        )
        serializer.is_valid(raise_exception=True)
        serializer.save(version=instance.version + 1)
        refreshed = self.base_queryset().get(pk=instance.pk)
        return Response(
            EventDetailSerializer(refreshed, context=self.get_serializer_context()).data
        )

    @transaction.atomic
    def destroy(self, request, *args, **kwargs):
        classroom = self.get_classroom()
        ensure_writable(classroom)
        instance = get_object_or_404(
            self.base_queryset().select_for_update(), pk=kwargs["pk"]
        )
        check_version(instance, request.data)
        instance.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["post"], url_path="close")
    def close(self, request, pk=None, class_id=None):
        with transaction.atomic():
            classroom = self.get_classroom()
            ensure_writable(classroom)
            instance = get_object_or_404(
                Event.objects.select_for_update(), pk=pk, classroom=classroom
            )
            check_version(instance, request.data)
            if instance.status == Event.Status.CLOSED:
                raise ValidationError({"status": ["事件已结案。"]})
            if "outcome" in request.data:
                instance.outcome = str(request.data.get("outcome") or "").strip()
            instance.status = Event.Status.CLOSED
            instance.closed_at = timezone.now()
            instance.version += 1
            instance.save()
            refreshed = self.base_queryset().get(pk=instance.pk)
            return Response(
                EventDetailSerializer(
                    refreshed, context=self.get_serializer_context()
                ).data
            )

    @action(detail=True, methods=["post"], url_path="reopen")
    def reopen(self, request, pk=None, class_id=None):
        with transaction.atomic():
            classroom = self.get_classroom()
            ensure_writable(classroom)
            instance = get_object_or_404(
                Event.objects.select_for_update(), pk=pk, classroom=classroom
            )
            check_version(instance, request.data)
            if instance.status == Event.Status.OPEN:
                raise ValidationError({"status": ["事件仍在跟进中。"]})
            instance.status = Event.Status.OPEN
            instance.closed_at = None
            instance.version += 1
            instance.save()
            refreshed = self.base_queryset().get(pk=instance.pk)
            return Response(
                EventDetailSerializer(
                    refreshed, context=self.get_serializer_context()
                ).data
            )


class EventScopedView(APIView):
    permission_classes = [AdminOnly]

    def setup_event(self, class_id, event_id):
        self.classroom = get_classroom(class_id)
        self.event = get_event(self.classroom, event_id)

    def serializer_context(self):
        return {"request": self.request, "event": self.event, "classroom": self.classroom}


class EventRecordListCreate(EventScopedView):
    def get(self, request, class_id, event_id):
        self.setup_event(class_id, event_id)
        records = sorted(self.event.records.all(), key=record_sort_key)
        return Response(
            EventRecordSerializer(records, many=True, context=self.serializer_context()).data
        )

    def post(self, request, class_id, event_id):
        with transaction.atomic():
            self.setup_event(class_id, event_id)
            ensure_writable(self.classroom)
            serializer = EventRecordSerializer(
                data=request.data, context=self.serializer_context()
            )
            serializer.is_valid(raise_exception=True)
            record = serializer.save(event=self.event, version=1)
            return Response(
                EventRecordSerializer(record, context=self.serializer_context()).data,
                status=status.HTTP_201_CREATED,
            )


class EventRecordDetail(EventScopedView):
    def get(self, request, class_id, event_id, record_id):
        self.setup_event(class_id, event_id)
        record = get_object_or_404(
            EventRecord.objects.prefetch_related("students"),
            pk=record_id,
            event=self.event,
        )
        return Response(
            EventRecordSerializer(record, context=self.serializer_context()).data
        )

    def patch(self, request, class_id, event_id, record_id):
        with transaction.atomic():
            self.setup_event(class_id, event_id)
            ensure_writable(self.classroom)
            record = get_object_or_404(
                EventRecord.objects.select_for_update(),
                pk=record_id,
                event=self.event,
            )
            check_version(record, request.data)
            serializer = EventRecordSerializer(
                record, data=request.data, partial=True, context=self.serializer_context()
            )
            serializer.is_valid(raise_exception=True)
            record = serializer.save(version=record.version + 1)
            return Response(
                EventRecordSerializer(record, context=self.serializer_context()).data
            )

    def delete(self, request, class_id, event_id, record_id):
        with transaction.atomic():
            self.setup_event(class_id, event_id)
            ensure_writable(self.classroom)
            record = get_object_or_404(
                EventRecord.objects.select_for_update(),
                pk=record_id,
                event=self.event,
            )
            check_version(record, request.data)
            record.delete()
            return Response(status=status.HTTP_204_NO_CONTENT)


class EventNotificationListCreate(EventScopedView):
    def get(self, request, class_id, event_id):
        self.setup_event(class_id, event_id)
        return Response(
            EventNotificationSerializer(
                self.event.notifications.all(),
                many=True,
                context=self.serializer_context(),
            ).data
        )

    def post(self, request, class_id, event_id):
        with transaction.atomic():
            self.setup_event(class_id, event_id)
            ensure_writable(self.classroom)
            before_open = self.event.todos.filter(is_done=False).count()
            serializer = EventNotificationSerializer(
                data=request.data, context=self.serializer_context()
            )
            serializer.is_valid(raise_exception=True)
            notification = serializer.save(event=self.event, version=1)
            sync_notification_todos(notification)
            data = dict(
                EventNotificationSerializer(
                    notification, context=self.serializer_context()
                ).data
            )
            data.update(summary_after_notification(notification, before_open))
            return Response(data, status=status.HTTP_201_CREATED)


class EventNotificationDetail(EventScopedView):
    def patch(self, request, class_id, event_id, notification_id):
        with transaction.atomic():
            self.setup_event(class_id, event_id)
            ensure_writable(self.classroom)
            notification = get_object_or_404(
                EventNotification.objects.select_for_update(),
                pk=notification_id,
                event=self.event,
            )
            check_version(notification, request.data)
            before_open = self.event.todos.filter(is_done=False).count()
            serializer = EventNotificationSerializer(
                notification,
                data=request.data,
                partial=True,
                context=self.serializer_context(),
            )
            serializer.is_valid(raise_exception=True)
            notification = serializer.save(version=notification.version + 1)
            sync_notification_todos(notification)
            data = dict(
                EventNotificationSerializer(
                    notification, context=self.serializer_context()
                ).data
            )
            data.update(summary_after_notification(notification, before_open))
            return Response(data)

    def delete(self, request, class_id, event_id, notification_id):
        with transaction.atomic():
            self.setup_event(class_id, event_id)
            ensure_writable(self.classroom)
            notification = get_object_or_404(
                EventNotification.objects.select_for_update(),
                pk=notification_id,
                event=self.event,
            )
            check_version(notification, request.data)
            notification.delete()
            return Response(status=status.HTTP_204_NO_CONTENT)


class EventTodoListCreate(EventScopedView):
    def get(self, request, class_id, event_id):
        self.setup_event(class_id, event_id)
        todos = list(self.event.todos.all())
        if request.query_params.get("open") == "true":
            todos = [todo for todo in todos if not todo.is_done]
        return Response(
            EventTodoSerializer(todos, many=True, context=self.serializer_context()).data
        )

    def post(self, request, class_id, event_id):
        with transaction.atomic():
            self.setup_event(class_id, event_id)
            ensure_writable(self.classroom)
            serializer = EventTodoSerializer(
                data=request.data, context=self.serializer_context()
            )
            serializer.is_valid(raise_exception=True)
            todo = serializer.save(
                event=self.event,
                version=1,
                is_done=False,
                completed_at=None,
            )
            data = dict(
                EventTodoSerializer(todo, context=self.serializer_context()).data
            )
            data["event_remaining_todos"] = self.event.todos.filter(is_done=False).count()
            data["all_todos_done"] = False
            return Response(data, status=status.HTTP_201_CREATED)


class EventTodoDetail(EventScopedView):
    def patch(self, request, class_id, event_id, todo_id):
        with transaction.atomic():
            self.setup_event(class_id, event_id)
            ensure_writable(self.classroom)
            todo = get_object_or_404(
                EventTodo.objects.select_for_update(),
                pk=todo_id,
                event=self.event,
            )
            check_version(todo, request.data)
            was_done = todo.is_done
            serializer = EventTodoSerializer(
                todo,
                data=request.data,
                partial=True,
                context=self.serializer_context(),
            )
            serializer.is_valid(raise_exception=True)
            todo = serializer.save(version=todo.version + 1)
            if todo.is_done and not was_done:
                todo.completed_at = timezone.now()
                todo.save(update_fields=["completed_at", "updated_at"])
            elif not todo.is_done and was_done:
                todo.completed_at = None
                todo.save(update_fields=["completed_at", "updated_at"])
            remaining = self.event.todos.filter(is_done=False).count()
            just_completed = todo.is_done and not was_done
            all_done = (
                just_completed
                and remaining == 0
                and self.event.todos.count() > 0
                and self.event.status == Event.Status.OPEN
            )
            data = dict(
                EventTodoSerializer(todo, context=self.serializer_context()).data
            )
            data["event_remaining_todos"] = remaining
            data["all_todos_done"] = all_done
            return Response(data)

    def delete(self, request, class_id, event_id, todo_id):
        with transaction.atomic():
            self.setup_event(class_id, event_id)
            ensure_writable(self.classroom)
            todo = get_object_or_404(
                EventTodo.objects.select_for_update(),
                pk=todo_id,
                event=self.event,
            )
            check_version(todo, request.data)
            todo.delete()
            return Response(status=status.HTTP_204_NO_CONTENT)


class ClassTodoListView(APIView):
    permission_classes = [AdminOnly]

    def get(self, request, class_id):
        classroom = get_classroom(class_id)
        queryset = EventTodo.objects.filter(event__classroom=classroom).select_related(
            "event", "student", "notification"
        )
        if request.query_params.get("all") != "true":
            queryset = queryset.filter(is_done=False)
        today = timezone.localdate()
        scope = request.query_params.get("scope", "all")
        if scope == "today":
            queryset = queryset.filter(due_date=today)
        elif scope == "overdue":
            queryset = queryset.filter(due_date__lt=today)
        elif scope == "undated":
            queryset = queryset.filter(due_date__isnull=True)
        elif scope == "upcoming":
            queryset = queryset.filter(due_date__gt=today)
        todos = list(queryset)
        todos.sort(
            key=lambda todo: (
                todo.is_done,
                1 if todo.due_date is None else 0,
                todo.due_date or date.max,
                todo.created_at,
                str(todo.id),
            )
        )
        data = EventTodoSerializer(
            todos, many=True, context={"request": request}
        ).data
        return Response({"today": today.isoformat(), "count": len(data), "results": data})


class StudentEventHistoryView(APIView):
    permission_classes = [AdminOnly]

    def get(self, request, class_id, student_id):
        classroom = get_classroom(class_id)
        student = get_object_or_404(Student, pk=student_id, classroom=classroom)
        events = list(
            Event.objects.filter(classroom=classroom, students=student)
            .select_related("classroom")
            .prefetch_related(
                "students",
                "records__students",
                "records__notification__student",
                "todos",
                "notifications__student",
                "attachments",
            )
        )
        timeline = []
        for event in events:
            for record in event.records.all():
                record_students = list(record.students.all())
                if record_students:
                    if student not in record_students:
                        continue
                    scope = "targeted"
                elif record.notification_id:
                    if record.notification.student_id != student.id:
                        continue
                    scope = "targeted"
                else:
                    scope = "shared"
                item = dict(
                    EventRecordSerializer(
                        record, context={"request": request}
                    ).data
                )
                item["applies_scope"] = scope
                timeline.append((record, item))
        timeline.sort(key=lambda pair: record_sort_key(pair[0]))
        event_data = EventListSerializer(
            events, many=True, context={"request": request}
        ).data
        type_counts = {}
        for record, _item in timeline:
            type_counts[record.record_type] = type_counts.get(record.record_type, 0) + 1
        return Response(
            {
                "student": {
                    "id": str(student.id),
                    "student_number": student.student_number,
                    "name": student.name,
                    "boarding": student.boarding,
                },
                "stats": {
                    "event_count": len(events),
                    "record_count": len(timeline),
                    "type_counts": type_counts,
                },
                "events": event_data,
                "timeline": [item for _record, item in timeline],
            }
        )
