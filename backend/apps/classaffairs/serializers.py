from rest_framework import serializers

from apps.students.models import Student
from apps.students.serializers import StudentPublicSerializer
from .models import (
    ClassRole,
    CourseEntry,
    DormBed,
    DutyAssignment,
    ItemPurchase,
    Seat,
    SeatingPlan,
)


class StudentBrief(StudentPublicSerializer):
    class Meta(StudentPublicSerializer.Meta):
        fields = ["id", "student_number", "name", "boarding"]


class SeatingPlanSerializer(serializers.ModelSerializer):
    classroom = serializers.UUIDField(source="classroom_id", read_only=True)
    seat_count = serializers.SerializerMethodField()

    class Meta:
        model = SeatingPlan
        fields = ["id", "classroom", "name", "seat_count", "version", "created_at", "updated_at"]
        read_only_fields = ["id", "classroom", "version", "created_at", "updated_at"]
        validators = []

    def get_seat_count(self, obj):
        return len(obj.seats.all())

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("请填写座位表名称。")
        return value


class SeatSerializer(serializers.ModelSerializer):
    plan_id = serializers.UUIDField(read_only=True)
    student_detail = StudentBrief(source="student", read_only=True)

    class Meta:
        model = Seat
        fields = [
            "id",
            "plan_id",
            "row",
            "column",
            "student",
            "student_detail",
            "note",
            "version",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "plan_id", "version", "created_at", "updated_at"]
        validators = []

    def validate_student(self, value):
        classroom = self.context.get("classroom")
        if value is not None and classroom is not None and value.classroom_id != classroom.id:
            raise serializers.ValidationError("座位学生必须来自当前班级。")
        return value


class ClassRoleSerializer(serializers.ModelSerializer):
    classroom = serializers.UUIDField(source="classroom_id", read_only=True)
    category_display = serializers.CharField(source="get_category_display", read_only=True)
    student_detail = StudentBrief(source="student", read_only=True)

    class Meta:
        model = ClassRole
        fields = [
            "id",
            "classroom",
            "category",
            "category_display",
            "role_name",
            "student",
            "student_detail",
            "note",
            "order",
            "version",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "classroom", "version", "created_at", "updated_at"]
        validators = []

    def validate_student(self, value):
        classroom = self.context.get("classroom")
        if value is not None and classroom is not None and value.classroom_id != classroom.id:
            raise serializers.ValidationError("班干部学生必须来自当前班级。")
        return value


class ItemPurchaseSerializer(serializers.ModelSerializer):
    classroom = serializers.UUIDField(source="classroom_id", read_only=True)

    class Meta:
        model = ItemPurchase
        fields = [
            "id",
            "classroom",
            "name",
            "spec",
            "quantity",
            "purpose",
            "remark",
            "version",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "classroom", "version", "created_at", "updated_at"]
        validators = []


class DutyAssignmentSerializer(serializers.ModelSerializer):
    classroom = serializers.UUIDField(source="classroom_id", read_only=True)
    area_display = serializers.CharField(source="get_area_display", read_only=True)
    students = serializers.PrimaryKeyRelatedField(
        many=True, queryset=Student.objects.all(), required=False
    )
    student_details = StudentBrief(source="students", many=True, read_only=True)

    class Meta:
        model = DutyAssignment
        fields = [
            "id",
            "classroom",
            "weekday",
            "area",
            "area_display",
            "task",
            "order",
            "students",
            "student_details",
            "version",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "classroom", "version", "created_at", "updated_at"]
        validators = []

    def validate_students(self, value):
        classroom = self.context.get("classroom")
        if classroom is not None:
            for student in value:
                if student.classroom_id != classroom.id:
                    raise serializers.ValidationError("值日学生必须来自当前班级。")
        return value


class DormBedSerializer(serializers.ModelSerializer):
    classroom = serializers.UUIDField(source="classroom_id", read_only=True)
    student_detail = StudentBrief(source="student", read_only=True)

    class Meta:
        model = DormBed
        fields = [
            "id",
            "classroom",
            "building",
            "room",
            "bed_label",
            "upper",
            "student",
            "student_detail",
            "duty_group",
            "is_discipline_leader",
            "is_housekeeping_leader",
            "version",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "classroom", "version", "created_at", "updated_at"]
        validators = []

    def validate_student(self, value):
        classroom = self.context.get("classroom")
        if value is not None and classroom is not None and value.classroom_id != classroom.id:
            raise serializers.ValidationError("宿舍学生必须来自当前班级。")
        return value


class CourseEntrySerializer(serializers.ModelSerializer):
    classroom = serializers.UUIDField(source="classroom_id", read_only=True)

    class Meta:
        model = CourseEntry
        fields = [
            "id",
            "classroom",
            "weekday",
            "period",
            "start_time",
            "end_time",
            "subject",
            "teacher",
            "week_mode",
            "remark",
            "version",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "classroom", "version", "created_at", "updated_at"]
        validators = []
