import uuid

from django.db import models


class Student(models.Model):
    class Boarding(models.TextChoices):
        DAY = "DAY", "走读"
        BOARDING = "BOARDING", "住宿"
        HALF_DAY = "HALF_DAY", "半走读"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    classroom = models.ForeignKey(
        "classes.Classroom", on_delete=models.PROTECT, related_name="students"
    )
    student_number = models.CharField(max_length=64)
    name = models.CharField(max_length=80)
    boarding = models.CharField(
        max_length=16, choices=Boarding.choices, default=Boarding.DAY
    )
    snack_marker = models.BooleanField(default=False)
    version = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["student_number", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["classroom", "student_number"],
                name="student_number_unique_per_class",
            )
        ]
