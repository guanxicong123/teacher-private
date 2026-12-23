import uuid

from django.conf import settings
from django.db import models


class FileAsset(models.Model):
    class Category(models.TextChoices):
        IMAGE = "image", "图片"
        DOCUMENT = "document", "文档"
        AUDIO = "audio", "录音"
        VIDEO = "video", "视频"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    original_name = models.CharField(max_length=255)
    extension = models.CharField(max_length=16)
    relative_path = models.CharField(max_length=500, unique=True)
    size = models.PositiveBigIntegerField()
    sha256 = models.CharField(max_length=64, db_index=True)
    content_type = models.CharField(max_length=120)
    category = models.CharField(max_length=16, choices=Category.choices)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="uploaded_file_assets",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]

    def __str__(self):
        return self.original_name
