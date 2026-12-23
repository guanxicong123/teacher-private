import uuid

from django.db import models


class ParentCollectionBatch(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    classroom = models.ForeignKey(
        "classes.Classroom",
        on_delete=models.PROTECT,
        related_name="parent_collection_batches",
    )
    name = models.CharField(max_length=120)
    scenario = models.CharField(max_length=200, blank=True)
    due_date = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)
    version = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["classroom", "name"],
                name="parent_collection_batch_unique_per_class",
            )
        ]

    def __str__(self):
        return self.name


class ParentCollectionResponse(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    batch = models.ForeignKey(
        ParentCollectionBatch, on_delete=models.CASCADE, related_name="responses"
    )
    student = models.ForeignKey(
        "students.Student",
        on_delete=models.PROTECT,
        related_name="parent_collection_responses",
    )
    source_sequence = models.CharField(max_length=32, blank=True)
    fill_person = models.CharField(max_length=80, blank=True)
    gender = models.CharField(max_length=32, blank=True)
    id_number = models.CharField(max_length=64, blank=True)
    birth_date_text = models.CharField(max_length=64, blank=True)
    registered_address = models.TextField(blank=True)
    current_address = models.TextField(blank=True)
    community = models.CharField(max_length=200, blank=True)
    father_name = models.CharField(max_length=80, blank=True)
    father_phone = models.CharField(max_length=64, blank=True)
    mother_name = models.CharField(max_length=80, blank=True)
    mother_phone = models.CharField(max_length=64, blank=True)
    primary_school_committee_experience = models.CharField(max_length=200, blank=True)
    committee_willingness = models.CharField(max_length=200, blank=True)
    allergy_history = models.TextField(blank=True)
    physical_restriction = models.TextField(blank=True)
    activity_eligible = models.TextField(blank=True)
    recent_infectious_disease = models.TextField(blank=True)
    family_structure = models.CharField(max_length=80, blank=True)
    only_child = models.CharField(max_length=32, blank=True)
    psychological_diagnosis = models.TextField(blank=True)
    psychological_follow_up = models.CharField(max_length=200, blank=True)
    nickname = models.CharField(max_length=80, blank=True)
    filled_at_source = models.CharField(max_length=64, blank=True)
    last_updated_source = models.CharField(max_length=64, blank=True)
    version = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["student__student_number", "student_id"]
        constraints = [
            models.UniqueConstraint(
                fields=["batch", "student"],
                name="parent_collection_response_unique_per_batch_student",
            )
        ]

    def __str__(self):
        return f"{self.batch.name}/{self.student.student_number}"
