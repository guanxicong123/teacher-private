import uuid

from django.db import models


class ClassAffairBase(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    classroom = models.ForeignKey(
        "classes.Classroom", on_delete=models.CASCADE, related_name="%(class)s"
    )
    version = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class SeatingPlan(ClassAffairBase):
    name = models.CharField(max_length=120)

    class Meta:
        ordering = ["-created_at", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["classroom", "name"], name="seating_plan_unique_per_class"
            )
        ]


class Seat(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    plan = models.ForeignKey(
        SeatingPlan, on_delete=models.CASCADE, related_name="seats"
    )
    row = models.CharField(max_length=16)
    column = models.CharField(max_length=16)
    student = models.ForeignKey(
        "students.Student",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="seat_assignments",
    )
    note = models.CharField(max_length=200, blank=True)
    version = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["row", "column"]
        constraints = [
            models.UniqueConstraint(
                fields=["plan", "row", "column"], name="seat_unique_per_position"
            ),
            models.UniqueConstraint(
                fields=["plan", "student"],
                condition=models.Q(student__isnull=False),
                name="seat_student_once",
            ),
        ]


class ClassRole(ClassAffairBase):
    class Category(models.TextChoices):
        COMMITTEE = "committee", "班委"
        SUBJECT_REP = "subject_rep", "科代表"
        GROUP_LEADER = "group_leader", "组长"
        DORM_LEADER = "dorm_leader", "舍长"
        OTHER = "other", "其他"

    category = models.CharField(max_length=20, choices=Category.choices)
    role_name = models.CharField(max_length=120)
    student = models.ForeignKey(
        "students.Student",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="class_roles",
    )
    note = models.CharField(max_length=200, blank=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order", "role_name", "id"]


class ItemPurchase(ClassAffairBase):
    name = models.CharField(max_length=120)
    spec = models.CharField(max_length=120, blank=True)
    quantity = models.CharField(max_length=64, blank=True)
    purpose = models.CharField(max_length=200, blank=True)
    remark = models.TextField(blank=True)

    class Meta:
        ordering = ["name", "id"]


class DutyAssignment(ClassAffairBase):
    class Area(models.TextChoices):
        CLASSROOM = "classroom", "课室"
        PUBLIC_AREA = "public_area", "公区"

    weekday = models.PositiveSmallIntegerField()
    area = models.CharField(max_length=20, choices=Area.choices, default=Area.CLASSROOM)
    task = models.CharField(max_length=160)
    order = models.PositiveIntegerField(default=0)
    students = models.ManyToManyField(
        "students.Student", related_name="duty_assignments", blank=True
    )

    class Meta:
        ordering = ["weekday", "area", "order", "task"]


class DormRoom(ClassAffairBase):
    room = models.CharField(max_length=40)
    leader = models.ForeignKey(
        "students.Student", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    housekeeping_leader = models.ForeignKey(
        "students.Student", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    duty_groups = models.CharField(max_length=600, blank=True)
    # A/B rows: Monday through Friday and substitute. Cleaning: six template tasks.
    duty_a = models.JSONField(default=list, blank=True)
    duty_b = models.JSONField(default=list, blank=True)
    cleaning = models.JSONField(default=list, blank=True)

    class Meta:
        ordering = ["room"]
        constraints = [
            models.UniqueConstraint(fields=["classroom", "room"], name="dorm_room_once")
        ]


class DormBed(ClassAffairBase):
    dorm = models.ForeignKey(DormRoom, on_delete=models.CASCADE, related_name="beds")
    bed_label = models.CharField(max_length=40)
    student = models.ForeignKey(
        "students.Student",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="dorm_beds",
    )

    def release_leadership(self):
        if not self.student_id:
            return
        changed = False
        for field in ("leader_id", "housekeeping_leader_id"):
            if getattr(self.dorm, field) == self.student_id:
                setattr(self.dorm, field, None)
                changed = True
        if changed:
            self.dorm.version += 1
            self.dorm.save()

    class Meta:
        ordering = ["dorm__room", "bed_label", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["dorm", "bed_label"],
                name="dorm_position_once",
            ),
            models.UniqueConstraint(
                fields=["classroom", "student"],
                condition=models.Q(student__isnull=False),
                name="dorm_student_once",
            ),
        ]


class CourseEntry(ClassAffairBase):
    weekday = models.PositiveSmallIntegerField()
    period = models.CharField(max_length=40)
    start_time = models.CharField(max_length=20, blank=True)
    end_time = models.CharField(max_length=20, blank=True)
    subject = models.CharField(max_length=120, blank=True)
    teacher = models.CharField(max_length=80, blank=True)
    week_mode = models.CharField(max_length=20, blank=True)
    remark = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["weekday", "period", "id"]
