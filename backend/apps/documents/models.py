import uuid

from django.conf import settings
from django.core.serializers.json import DjangoJSONEncoder
from django.db import models


class ExcelImport(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    classroom = models.ForeignKey("classes.Classroom", on_delete=models.PROTECT)
    kind = models.CharField(
        max_length=16, choices=[("students", "花名册"), ("parents", "家长信息")]
    )
    parent_batch_id = models.UUIDField(null=True, blank=True)
    class_version = models.PositiveIntegerField()
    batch_version = models.PositiveIntegerField(null=True, blank=True)
    source_name = models.CharField(max_length=255)
    source_content = models.BinaryField(editable=False)
    source_sha256 = models.CharField(max_length=64)
    template_version = models.CharField(max_length=32, default="teacher-excel-v1")
    sheet_name = models.CharField(max_length=80)
    clear_empty = models.BooleanField(default=False)
    rows = models.JSONField(default=list)
    ignored_columns = models.JSONField(default=list)
    status = models.CharField(
        max_length=16,
        default="PREVIEW",
        choices=[("PREVIEW", "预览"), ("COMMITTED", "已提交")],
    )
    summary = models.JSONField(default=dict)
    recovery_snapshot = models.JSONField(default=dict, encoder=DjangoJSONEncoder)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL
    )
    created_at = models.DateTimeField(auto_now_add=True)
    committed_at = models.DateTimeField(null=True, blank=True)
