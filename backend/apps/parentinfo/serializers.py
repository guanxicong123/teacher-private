from rest_framework import serializers

from apps.students.serializers import StudentPublicSerializer
from .models import ParentCollectionBatch, ParentCollectionResponse


class ParentCollectionBatchSerializer(serializers.ModelSerializer):
    classroom = serializers.UUIDField(source="classroom_id", read_only=True)
    response_count = serializers.SerializerMethodField()

    class Meta:
        model = ParentCollectionBatch
        fields = [
            "id",
            "classroom",
            "name",
            "scenario",
            "due_date",
            "notes",
            "response_count",
            "version",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "classroom", "version", "created_at", "updated_at"]
        validators = []

    def get_response_count(self, obj):
        return len(obj.responses.all())

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("请填写批次名称。")
        return value


class ParentCollectionResponseSerializer(serializers.ModelSerializer):
    batch_id = serializers.UUIDField(read_only=True)
    student = serializers.PrimaryKeyRelatedField(read_only=True)
    student_detail = StudentPublicSerializer(source="student", read_only=True)

    class Meta:
        model = ParentCollectionResponse
        fields = [
            "id",
            "batch_id",
            "student",
            "student_detail",
            "source_sequence",
            "fill_person",
            "gender",
            "id_number",
            "birth_date_text",
            "registered_address",
            "current_address",
            "community",
            "father_name",
            "father_phone",
            "mother_name",
            "mother_phone",
            "primary_school_committee_experience",
            "committee_willingness",
            "allergy_history",
            "physical_restriction",
            "activity_eligible",
            "recent_infectious_disease",
            "family_structure",
            "only_child",
            "psychological_diagnosis",
            "psychological_follow_up",
            "nickname",
            "filled_at_source",
            "last_updated_source",
            "version",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "batch_id", "student", "version", "created_at", "updated_at"]
        validators = []
