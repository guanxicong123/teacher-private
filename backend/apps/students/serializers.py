from rest_framework import serializers

from .models import Student


class StudentPublicSerializer(serializers.ModelSerializer):
    class Meta:
        model = Student
        fields = ["id", "classroom", "student_number", "name", "boarding"]


class StudentAdminSerializer(serializers.ModelSerializer):
    class Meta:
        model = Student
        fields = [
            "id",
            "classroom",
            "student_number",
            "name",
            "boarding",
            "snack_marker",
            "version",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "classroom",
            "version",
            "created_at",
            "updated_at",
        ]
        # The classroom comes from the nested URL, never from request data.
        validators = []

    def validate_student_number(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("请填写学号。")
        return value

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("请填写姓名。")
        return value

    def validate(self, attrs):
        classroom = self.context["classroom"]
        number = attrs.get(
            "student_number",
            self.instance.student_number if self.instance is not None else None,
        )
        if number is not None:
            duplicates = Student.objects.filter(
                classroom=classroom, student_number=number
            )
            if self.instance is not None:
                duplicates = duplicates.exclude(pk=self.instance.pk)
            if duplicates.exists():
                raise serializers.ValidationError(
                    {"student_number": ["该班级已存在相同学号。"]}
                )
        return attrs
