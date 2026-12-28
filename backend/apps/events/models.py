import uuid

from django.db import models, transaction
from django.db.models.signals import post_delete
from django.dispatch import receiver
from django.utils import timezone

from apps.files.storage import delete_file


class Event(models.Model):
    class Status(models.TextChoices):
        OPEN = "OPEN", "跟进中"
        CLOSED = "CLOSED", "已结案"

    class Period(models.TextChoices):
        AM = "AM", "上午"
        PM = "PM", "下午"
        EVENING = "EVENING", "晚上"
        UNKNOWN = "UNKNOWN", "时间不详"

    class Type(models.TextChoices):
        STUDENT_CONFLICT = "STUDENT_CONFLICT", "同学矛盾"
        CLASS_DISCIPLINE = "CLASS_DISCIPLINE", "课堂违纪"
        DORM_DISCIPLINE = "DORM_DISCIPLINE", "宿舍违纪"
        ACCIDENT_INJURY = "ACCIDENT_INJURY", "意外受伤"
        STUDY_STATUS = "STUDY_STATUS", "学习状态"
        PSYCHOLOGICAL_CARE = "PSYCHOLOGICAL_CARE", "心理关爱"
        ATTENDANCE_ISSUE = "ATTENDANCE_ISSUE", "出勤异常"
        LOST_PROPERTY = "LOST_PROPERTY", "物品遗失"
        SAFETY_HEALTH = "SAFETY_HEALTH", "安全卫生"
        HOME_SCHOOL = "HOME_SCHOOL", "家校事务"
        OTHER = "OTHER", "其他"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    classroom = models.ForeignKey(
        "classes.Classroom", on_delete=models.PROTECT, related_name="events"
    )
    event_number = models.CharField(max_length=32)
    title = models.CharField(max_length=200)
    occurrence_date = models.DateField(null=True, blank=True)
    date_unknown = models.BooleanField(default=False)
    occurrence_period = models.CharField(
        max_length=16, choices=Period.choices, default=Period.UNKNOWN
    )
    event_type = models.CharField(max_length=40, choices=Type.choices)
    description = models.TextField()
    location = models.CharField(max_length=200, blank=True)
    source = models.CharField(max_length=200, blank=True)
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.OPEN
    )
    needs_follow_up = models.BooleanField(default=True)
    outcome = models.TextField(blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    version = models.PositiveIntegerField(default=1)
    attachment_sequence = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    students = models.ManyToManyField(
        "students.Student", related_name="events", blank=True
    )

    class Meta:
        ordering = ["-created_at", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["classroom", "event_number"],
                name="event_number_unique_per_class",
            )
        ]


class EventNotification(models.Model):
    class Relation(models.TextChoices):
        FATHER = "FATHER", "父亲"
        MOTHER = "MOTHER", "母亲"
        GUARDIAN = "GUARDIAN", "监护人"
        OTHER = "OTHER", "其他"

    class State(models.TextChoices):
        PENDING = "PENDING", "待通知"
        DEFERRED = "DEFERRED", "暂不通知"
        ATTEMPTED = "ATTEMPTED", "已尝试联系"
        NOTIFIED = "NOTIFIED", "已通知"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    event = models.ForeignKey(
        Event, on_delete=models.CASCADE, related_name="notifications"
    )
    student = models.ForeignKey(
        "students.Student",
        on_delete=models.PROTECT,
        related_name="event_notifications",
    )
    relation = models.CharField(max_length=16, choices=Relation.choices)
    state = models.CharField(
        max_length=16, choices=State.choices, default=State.PENDING
    )
    content = models.TextField(blank=True)
    reason = models.TextField(blank=True)
    scheduled_date = models.DateField(null=True, blank=True)
    version = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["created_at", "id"]


class EventRecord(models.Model):
    class RecordType(models.TextChoices):
        STUDENT_TALK = "STUDENT_TALK", "学生谈话"
        PARENT_COMMUNICATION = "PARENT_COMMUNICATION", "家长沟通"
        TEACHER_COMMUNICATION = "TEACHER_COMMUNICATION", "科任沟通"
        SCHOOL_REPORT = "SCHOOL_REPORT", "校内汇报"
        ON_SITE_HANDLING = "ON_SITE_HANDLING", "现场处理"
        EDUCATION_HANDLING = "EDUCATION_HANDLING", "教育处理"
        STUDENT_STATEMENT = "STUDENT_STATEMENT", "学生自述"
        PSYCHOLOGICAL_COUNSELING = "PSYCHOLOGICAL_COUNSELING", "心理辅导"
        MEDICAL_HANDOVER = "MEDICAL_HANDOVER", "医疗及交接"
        FOLLOW_UP = "FOLLOW_UP", "后续回访"
        SUPPLEMENT = "SUPPLEMENT", "补充说明"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="records")
    record_type = models.CharField(max_length=32, choices=RecordType.choices)
    actual_date = models.DateField(null=True, blank=True)
    date_unknown = models.BooleanField(default=False)
    period = models.CharField(
        max_length=16, choices=Event.Period.choices, default=Event.Period.UNKNOWN
    )
    content = models.TextField()
    feedback = models.TextField(blank=True)
    result = models.TextField(blank=True)
    next_step = models.TextField(blank=True)
    location = models.CharField(max_length=200, blank=True)
    counterpart = models.CharField(max_length=120, blank=True)
    channel = models.CharField(max_length=80, blank=True)
    participants_text = models.TextField(blank=True)
    measures = models.TextField(blank=True)
    linked_counseling = models.TextField(blank=True)
    continue_follow_up = models.BooleanField(null=True, blank=True)
    notification = models.ForeignKey(
        EventNotification,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="records",
    )
    students = models.ManyToManyField(
        "students.Student", related_name="event_records", blank=True
    )
    version = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["created_at", "id"]


class EventTodo(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="todos")
    student = models.ForeignKey(
        "students.Student",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="event_todos",
    )
    notification = models.ForeignKey(
        EventNotification,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="todos",
    )
    title = models.CharField(max_length=200)
    note = models.TextField(blank=True)
    due_date = models.DateField(null=True, blank=True)
    is_done = models.BooleanField(default=False)
    completed_at = models.DateTimeField(null=True, blank=True)
    version = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["is_done", "due_date", "created_at", "id"]


class EventAttachment(models.Model):
    class Source(models.TextChoices):
        EVENT = "EVENT", "事件原始材料"
        STUDENT_STATEMENT = "STUDENT_STATEMENT", "学生自述"
        OTHER = "OTHER", "其他"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    event = models.ForeignKey(
        Event, on_delete=models.CASCADE, related_name="attachments"
    )
    file = models.OneToOneField(
        "files.FileAsset",
        on_delete=models.PROTECT,
        related_name="event_attachment",
    )
    number = models.CharField(max_length=16)
    sort_order = models.PositiveIntegerField(default=0)
    rotation = models.PositiveSmallIntegerField(default=0)
    source = models.CharField(
        max_length=24, choices=Source.choices, default=Source.EVENT
    )
    student = models.ForeignKey(
        "students.Student",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="event_attachments",
    )
    records = models.ManyToManyField(
        EventRecord, related_name="attachments", blank=True
    )
    version = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["sort_order", "number", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["event", "number"],
                name="event_attachment_number_unique",
            )
        ]


@receiver(post_delete, sender=EventAttachment)
def delete_event_attachment_file(sender, instance, **kwargs):
    """An asset belongs to exactly one event attachment; remove it with the link."""
    asset = instance.file
    relative_path = asset.relative_path
    try:
        asset.delete()
    except Exception:
        pass
    transaction.on_commit(lambda: delete_file(relative_path))


def next_event_number(classroom, day=None):
    """Return the next class-scoped daily event number (caller holds a class lock)."""
    day = day or timezone.localdate()
    prefix = day.strftime("%Y%m%d") + "-"
    numbers = Event.objects.filter(
        classroom=classroom, event_number__startswith=prefix
    ).values_list("event_number", flat=True)
    highest = 0
    for number in numbers:
        try:
            highest = max(highest, int(number[len(prefix) :]))
        except ValueError:
            continue
    return f"{prefix}{highest + 1:03d}"
