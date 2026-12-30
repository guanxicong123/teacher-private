from rest_framework import serializers

from apps.students.models import Student
from apps.students.serializers import StudentPublicSerializer
from .models import (
    ClassRole,
    CourseEntry,
    DormBed,
    DormRoom,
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
        fields = [
            "id",
            "classroom",
            "name",
            "seat_count",
            "version",
            "created_at",
            "updated_at",
        ]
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

    def validate(self, attrs):
        model = self.Meta.model
        query = model.objects.all()
        if self.instance:
            query = query.exclude(pk=self.instance.pk)
        student = attrs.get("student", self.instance.student if self.instance else None)
        query = query.filter(plan=self.context["plan"])
        position = {
            key: attrs.get(key, getattr(self.instance, key, ""))
            for key in ("row", "column")
        }
        if query.filter(**position).exists():
            raise serializers.ValidationError("该座位或床位已存在。")
        if student and query.filter(student=student).exists():
            raise serializers.ValidationError(
                "该学生已有座位或床位，请先调整已有安排。"
            )
        return attrs

    def validate_student(self, value):
        classroom = self.context.get("classroom")
        if (
            value is not None
            and classroom is not None
            and value.classroom_id != classroom.id
        ):
            raise serializers.ValidationError("座位学生必须来自当前班级。")
        return value


class ClassRoleSerializer(serializers.ModelSerializer):
    classroom = serializers.UUIDField(source="classroom_id", read_only=True)
    category_display = serializers.CharField(
        source="get_category_display", read_only=True
    )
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
        if (
            value is not None
            and classroom is not None
            and value.classroom_id != classroom.id
        ):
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


def room_number(value):
    number = value.strip().upper()
    if not number or len(number) > 40 or not number.replace("-", "").replace("_", "").isalnum():
        raise serializers.ValidationError("宿舍号请使用文字、数字、横线或下划线，例如 D507。")
    return number


def schedule_row():
    return serializers.ListField(
        child=serializers.CharField(allow_blank=True, max_length=80),
        max_length=6, required=False,
    )


class DormRoomSerializer(serializers.ModelSerializer):
    duty_a = schedule_row()
    duty_b = schedule_row()
    cleaning = schedule_row()

    class Meta:
        model = DormRoom
        fields = ["id", "room", "leader", "housekeeping_leader", "duty_groups",
                  "duty_a", "duty_b", "cleaning", "version"]
        read_only_fields = ["id", "version"]
        validators = []

    def validate_room(self, value):
        number = room_number(value)
        query = DormRoom.objects.filter(classroom=self.context["classroom"], room=number)
        if self.instance:
            query = query.exclude(pk=self.instance.pk)
        if query.exists():
            raise serializers.ValidationError("该宿舍已存在。")
        return number

    def validate(self, attrs):
        for key in ("duty_a", "duty_b", "cleaning"):
            if attrs.get(key) and len(attrs[key]) != 6:
                raise serializers.ValidationError({key: "请提交完整的六列安排。"})
        for field in ("leader", "housekeeping_leader"):
            student = attrs.get(field)
            if student and student.classroom_id != self.context["classroom"].id:
                raise serializers.ValidationError({field: "请从本班学生中选择舍长。"})
        return attrs


class DormBedSerializer(serializers.ModelSerializer):
    room = serializers.CharField(source="dorm.room", max_length=40)
    upper = serializers.SerializerMethodField()
    student_detail = StudentBrief(source="student", read_only=True)

    class Meta:
        model = DormBed
        fields = ["id", "classroom", "room", "bed_label", "upper", "student",
                  "student_detail", "version", "created_at", "updated_at"]
        read_only_fields = ["id", "classroom", "version", "created_at", "updated_at"]
        validators = []

    def get_upper(self, bed):
        return int(bed.bed_label) % 2 == 0

    def validate_room(self, value):
        building = str(self.initial_data.get("building") or "").strip()
        return room_number(building + value if value.isdecimal() else value)

    def validate_bed_label(self, value):
        if value not in {str(n) for n in range(1, 13)}:
            raise serializers.ValidationError("床号应在 1 至 12 之间。")
        return value

    def validate(self, attrs):
        classroom = self.context["classroom"]
        beds = DormBed.objects.filter(classroom=classroom)
        student = attrs.get("student")
        if self.instance:
            beds = beds.exclude(pk=self.instance.pk)
            number = attrs.pop("dorm", {}).get("room", self.instance.dorm.room)
            label = attrs.get("bed_label", self.instance.bed_label)
            if number != self.instance.dorm.room or label != self.instance.bed_label:
                raise serializers.ValidationError("请在目标床位分配学生。")
        elif beds.filter(dorm__room=attrs["dorm"]["room"], bed_label=attrs["bed_label"]).exists():
            raise serializers.ValidationError("此床位已存在，请刷新后重试。")
        if student and student.classroom_id != classroom.id:
            raise serializers.ValidationError("宿舍学生必须来自当前班级。")
        if student and beds.filter(student=student).exists():
            raise serializers.ValidationError("该学生已有床位，请先清空原床位。")
        return attrs

    def update(self, instance, validated_data):
        if "student" in validated_data and validated_data["student"] != instance.student:
            instance.release_leadership()
        return super().update(instance, validated_data)

    def create(self, validated_data):
        # Keep the original room + bed_label import endpoint usable.
        dorm, _ = DormRoom.objects.get_or_create(
            classroom=validated_data["classroom"], **validated_data.pop("dorm")
        )
        return DormBed.objects.create(dorm=dorm, **validated_data)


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


# Public projections are explicit so future administrator fields stay private.
class PublicSeatingPlanSerializer(SeatingPlanSerializer):
    class Meta(SeatingPlanSerializer.Meta):
        fields = ["id", "classroom", "name", "seat_count"]


class PublicSeatSerializer(SeatSerializer):
    class Meta(SeatSerializer.Meta):
        fields = ["id", "plan_id", "row", "column", "student", "student_detail"]


class PublicClassRoleSerializer(ClassRoleSerializer):
    class Meta(ClassRoleSerializer.Meta):
        fields = ["id", "classroom", "category", "category_display", "role_name",
                  "student", "student_detail", "order"]


class PublicDutyAssignmentSerializer(DutyAssignmentSerializer):
    class Meta(DutyAssignmentSerializer.Meta):
        fields = ["id", "classroom", "weekday", "area", "area_display", "task",
                  "order", "students", "student_details"]


class PublicDormRoomSerializer(DormRoomSerializer):
    class Meta(DormRoomSerializer.Meta):
        fields = ["id", "room", "leader", "housekeeping_leader", "duty_groups",
                  "duty_a", "duty_b", "cleaning"]


class PublicDormBedSerializer(DormBedSerializer):
    class Meta(DormBedSerializer.Meta):
        fields = ["id", "classroom", "room", "bed_label", "upper", "student", "student_detail"]


class PublicCourseEntrySerializer(CourseEntrySerializer):
    class Meta(CourseEntrySerializer.Meta):
        fields = ["id", "classroom", "weekday", "period", "start_time", "end_time",
                  "subject", "teacher", "week_mode"]


PUBLIC_SERIALIZERS = {
    SeatingPlan: PublicSeatingPlanSerializer, Seat: PublicSeatSerializer,
    ClassRole: PublicClassRoleSerializer, DutyAssignment: PublicDutyAssignmentSerializer,
    DormRoom: PublicDormRoomSerializer, DormBed: PublicDormBedSerializer,
    CourseEntry: PublicCourseEntrySerializer,
}
