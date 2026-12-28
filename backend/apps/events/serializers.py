from datetime import date

from rest_framework import serializers

from apps.students.models import Student
from .models import (
    Event,
    EventAttachment,
    EventNotification,
    EventRecord,
    EventTodo,
)


PERIOD_ORDER = {"AM": 0, "PM": 1, "EVENING": 2, "UNKNOWN": 3}


def record_sort_key(record):
    unknown = record.date_unknown or record.actual_date is None
    return (
        1 if unknown else 0,
        date.max if unknown else record.actual_date,
        PERIOD_ORDER.get(record.period, 3),
        record.created_at,
        str(record.id),
    )


class StudentBriefSerializer(serializers.ModelSerializer):
    class Meta:
        model = Student
        fields = ["id", "student_number", "name", "boarding"]


class EventNotificationSerializer(serializers.ModelSerializer):
    student_detail = StudentBriefSerializer(source="student", read_only=True)
    relation_display = serializers.CharField(
        source="get_relation_display", read_only=True
    )
    state_display = serializers.CharField(source="get_state_display", read_only=True)

    class Meta:
        model = EventNotification
        fields = [
            "id",
            "event",
            "student",
            "student_detail",
            "relation",
            "relation_display",
            "state",
            "state_display",
            "content",
            "reason",
            "scheduled_date",
            "version",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "event", "version", "created_at", "updated_at"]

    def validate_student(self, value):
        event = self.context["event"]
        if not event.students.filter(pk=value.pk).exists():
            raise serializers.ValidationError("通知对象必须是本事件的参与学生。")
        return value

    def validate(self, attrs):
        instance = getattr(self, "instance", None)
        student = attrs.get(
            "student", instance.student if instance is not None else None
        )
        event = self.context["event"]
        if student is not None and not event.students.filter(pk=student.pk).exists():
            raise serializers.ValidationError(
                {"student": "通知对象必须是本事件的参与学生。"}
            )
        return attrs


class AttachmentRecordBriefSerializer(serializers.ModelSerializer):
    record_type_display = serializers.CharField(
        source="get_record_type_display", read_only=True
    )
    period_display = serializers.CharField(source="get_period_display", read_only=True)
    students = serializers.PrimaryKeyRelatedField(many=True, read_only=True)

    class Meta:
        model = EventRecord
        fields = [
            "id",
            "record_type",
            "record_type_display",
            "actual_date",
            "date_unknown",
            "period",
            "period_display",
            "content",
            "students",
        ]


class EventAttachmentSerializer(serializers.ModelSerializer):
    event_id = serializers.UUIDField(read_only=True)
    number = serializers.CharField(read_only=True)
    original_name = serializers.CharField(source="file.original_name", read_only=True)
    extension = serializers.CharField(source="file.extension", read_only=True)
    size = serializers.IntegerField(source="file.size", read_only=True)
    sha256 = serializers.CharField(source="file.sha256", read_only=True)
    content_type = serializers.CharField(source="file.content_type", read_only=True)
    category = serializers.CharField(source="file.category", read_only=True)
    source_display = serializers.CharField(source="get_source_display", read_only=True)
    student_detail = StudentBriefSerializer(source="student", read_only=True)
    records = serializers.PrimaryKeyRelatedField(
        many=True, queryset=EventRecord.objects.all(), required=False
    )
    record_details = serializers.SerializerMethodField()
    linked_student_ids = serializers.SerializerMethodField()

    class Meta:
        model = EventAttachment
        fields = [
            "id",
            "event_id",
            "number",
            "original_name",
            "extension",
            "size",
            "sha256",
            "content_type",
            "category",
            "source",
            "source_display",
            "student",
            "student_detail",
            "records",
            "record_details",
            "linked_student_ids",
            "sort_order",
            "rotation",
            "version",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "event_id",
            "number",
            "version",
            "created_at",
            "updated_at",
        ]

    def get_record_details(self, obj):
        records = sorted(obj.records.all(), key=record_sort_key)
        return AttachmentRecordBriefSerializer(
            records, many=True, context=self.context
        ).data

    def get_linked_student_ids(self, obj):
        ids = set()
        if obj.student_id:
            ids.add(str(obj.student_id))
        for record in obj.records.all():
            ids.update(str(student.id) for student in record.students.all())
        return sorted(ids)

    def validate_records(self, value):
        event = self.context["event"]
        for record in value:
            if record.event_id != event.id:
                raise serializers.ValidationError("关联的处理记录必须属于本事件。")
        return value

    def validate_student(self, value):
        if (
            value is not None
            and not self.context["event"].students.filter(pk=value.pk).exists()
        ):
            raise serializers.ValidationError("附件指定学生必须是本事件的参与学生。")
        return value

    def validate_rotation(self, value):
        if isinstance(value, bool) or value not in {0, 90, 180, 270}:
            raise serializers.ValidationError("图片旋转角度只能是 0、90、180 或 270。")
        return value


class EventTodoSerializer(serializers.ModelSerializer):
    event_id = serializers.UUIDField(source="event.id", read_only=True)
    event_number = serializers.CharField(source="event.event_number", read_only=True)
    event_title = serializers.CharField(source="event.title", read_only=True)
    student_detail = StudentBriefSerializer(source="student", read_only=True)

    class Meta:
        model = EventTodo
        fields = [
            "id",
            "event_id",
            "event_number",
            "event_title",
            "student",
            "student_detail",
            "notification",
            "title",
            "note",
            "due_date",
            "is_done",
            "completed_at",
            "version",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "event_id",
            "event_number",
            "event_title",
            "completed_at",
            "version",
            "created_at",
            "updated_at",
        ]

    def validate_title(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("请填写待办内容。")
        return value

    def validate(self, attrs):
        instance = getattr(self, "instance", None)
        event = self.context["event"]
        student = attrs.get(
            "student", instance.student if instance is not None else None
        )
        notification = attrs.get(
            "notification", instance.notification if instance is not None else None
        )
        if student is not None and not event.students.filter(pk=student.pk).exists():
            raise serializers.ValidationError(
                {"student": "待办关联学生必须是本事件的参与学生。"}
            )
        if notification is not None and notification.event_id != event.id:
            raise serializers.ValidationError(
                {"notification": "待办关联的通知必须属于本事件。"}
            )
        if notification is not None and student is None:
            attrs["student"] = notification.student
        return attrs


class EventRecordSerializer(serializers.ModelSerializer):
    event_id = serializers.UUIDField(source="event.id", read_only=True)
    event_number = serializers.CharField(source="event.event_number", read_only=True)
    event_title = serializers.CharField(source="event.title", read_only=True)
    record_type_display = serializers.CharField(
        source="get_record_type_display", read_only=True
    )
    period_display = serializers.CharField(source="get_period_display", read_only=True)
    students = serializers.PrimaryKeyRelatedField(
        many=True, queryset=Student.objects.all(), required=False
    )

    class Meta:
        model = EventRecord
        fields = [
            "id",
            "event_id",
            "event_number",
            "event_title",
            "record_type",
            "record_type_display",
            "actual_date",
            "date_unknown",
            "period",
            "period_display",
            "content",
            "feedback",
            "result",
            "next_step",
            "location",
            "counterpart",
            "channel",
            "participants_text",
            "measures",
            "linked_counseling",
            "continue_follow_up",
            "notification",
            "students",
            "version",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "event_id",
            "event_number",
            "event_title",
            "version",
            "created_at",
            "updated_at",
        ]

    def validate(self, attrs):
        instance = getattr(self, "instance", None)
        event = self.context["event"]
        date_unknown = attrs.get(
            "date_unknown",
            instance.date_unknown if instance is not None else False,
        )
        actual_date = attrs.get(
            "actual_date",
            instance.actual_date if instance is not None else None,
        )
        if date_unknown:
            attrs["actual_date"] = None
        elif actual_date is None:
            raise serializers.ValidationError(
                {"actual_date": "请填写实际处理日期，或选择日期待核实。"}
            )

        students = attrs.get(
            "students",
            list(instance.students.all()) if instance is not None else None,
        )
        if students is not None:
            for student in students:
                if not event.students.filter(pk=student.pk).exists():
                    raise serializers.ValidationError(
                        {"students": "处理记录关联学生必须是本事件的参与学生。"}
                    )

        notification = attrs.get(
            "notification",
            instance.notification if instance is not None else None,
        )
        if notification is not None:
            if notification.event_id != event.id:
                raise serializers.ValidationError(
                    {"notification": "关联通知必须属于本事件。"}
                )
            if "students" not in attrs and (
                instance is None or attrs.get("notification") is not None
            ):
                attrs["students"] = [notification.student]
                if not event.students.filter(pk=notification.student.pk).exists():
                    raise serializers.ValidationError(
                        {"notification": "通知对象必须是本事件的参与学生。"}
                    )
        return attrs


class EventWriteSerializer(serializers.ModelSerializer):
    student_ids = serializers.PrimaryKeyRelatedField(
        source="students", many=True, queryset=Student.objects.all()
    )

    class Meta:
        model = Event
        fields = [
            "title",
            "occurrence_date",
            "date_unknown",
            "occurrence_period",
            "event_type",
            "description",
            "location",
            "source",
            "needs_follow_up",
            "student_ids",
        ]

    def validate_title(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("请填写事件标题。")
        return value

    def validate_description(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("请填写事件描述。")
        return value

    def validate(self, attrs):
        instance = getattr(self, "instance", None)
        classroom = self.context["classroom"]
        students = attrs.get(
            "students",
            list(instance.students.all()) if instance is not None else None,
        )
        if not students:
            raise serializers.ValidationError(
                {"student_ids": ["请至少选择一名参与学生。"]}
            )
        for student in students:
            if student.classroom_id != classroom.id:
                raise serializers.ValidationError(
                    {"student_ids": ["参与学生必须来自当前班级。"]}
                )
        if instance is not None:
            old_ids = set(instance.students.values_list("id", flat=True))
            new_ids = {student.id for student in students}
            removed = old_ids - new_ids
            if removed:
                has_notifications = EventNotification.objects.filter(
                    event=instance, student_id__in=removed
                ).exists()
                has_todos = EventTodo.objects.filter(
                    event=instance, student_id__in=removed
                ).exists()
                has_records = EventRecord.objects.filter(
                    event=instance, students__id__in=removed
                ).exists()
                if (
                    has_notifications
                    or has_todos
                    or has_records
                    or instance.attachments.filter(student_id__in=removed).exists()
                ):
                    raise serializers.ValidationError(
                        {
                            "student_ids": [
                                "该学生已关联通知、待办或处理记录，不能从参与学生中移除。"
                            ]
                        }
                    )

        date_unknown = attrs.get(
            "date_unknown",
            instance.date_unknown if instance is not None else False,
        )
        occurrence_date = attrs.get(
            "occurrence_date",
            instance.occurrence_date if instance is not None else None,
        )
        if date_unknown:
            attrs["occurrence_date"] = None
        elif occurrence_date is None:
            raise serializers.ValidationError(
                {"occurrence_date": "请填写发生日期，或选择日期待核实。"}
            )
        return attrs


class EventListSerializer(serializers.ModelSerializer):
    classroom = serializers.UUIDField(source="classroom_id", read_only=True)
    event_type_display = serializers.CharField(
        source="get_event_type_display", read_only=True
    )
    occurrence_period_display = serializers.CharField(
        source="get_occurrence_period_display", read_only=True
    )
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    students = StudentBriefSerializer(many=True, read_only=True)
    record_count = serializers.SerializerMethodField()
    todo_count = serializers.SerializerMethodField()
    open_todo_count = serializers.SerializerMethodField()
    notification_count = serializers.SerializerMethodField()
    attachment_count = serializers.SerializerMethodField()
    latest_record = serializers.SerializerMethodField()

    class Meta:
        model = Event
        fields = [
            "id",
            "classroom",
            "event_number",
            "title",
            "occurrence_date",
            "date_unknown",
            "occurrence_period",
            "occurrence_period_display",
            "event_type",
            "event_type_display",
            "status",
            "status_display",
            "needs_follow_up",
            "version",
            "created_at",
            "updated_at",
            "closed_at",
            "outcome",
            "students",
            "record_count",
            "todo_count",
            "open_todo_count",
            "notification_count",
            "attachment_count",
            "latest_record",
        ]
        read_only_fields = fields

    def get_record_count(self, obj):
        return len(obj.records.all())

    def get_todo_count(self, obj):
        return len(obj.todos.all())

    def get_open_todo_count(self, obj):
        return sum(1 for todo in obj.todos.all() if not todo.is_done)

    def get_notification_count(self, obj):
        return len(obj.notifications.all())

    def get_attachment_count(self, obj):
        return len(obj.attachments.all())

    def get_latest_record(self, obj):
        records = sorted(obj.records.all(), key=record_sort_key)
        if not records:
            return None
        return EventRecordSerializer(records[-1], context=self.context).data


class EventDetailSerializer(EventListSerializer):
    records = serializers.SerializerMethodField()
    notifications = serializers.SerializerMethodField()
    todos = serializers.SerializerMethodField()
    attachments = serializers.SerializerMethodField()

    class Meta(EventListSerializer.Meta):
        fields = EventListSerializer.Meta.fields + [
            "description",
            "location",
            "source",
            "records",
            "notifications",
            "todos",
            "attachments",
        ]
        read_only_fields = fields

    def get_records(self, obj):
        records = sorted(obj.records.all(), key=record_sort_key)
        return EventRecordSerializer(records, many=True, context=self.context).data

    def get_notifications(self, obj):
        return EventNotificationSerializer(
            obj.notifications.all(), many=True, context=self.context
        ).data

    def get_todos(self, obj):
        return EventTodoSerializer(
            obj.todos.all(), many=True, context=self.context
        ).data

    def get_attachments(self, obj):
        return EventAttachmentSerializer(
            obj.attachments.all(), many=True, context=self.context
        ).data
