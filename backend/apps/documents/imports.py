"""Preview and atomic confirmation share the same validation and identity rules."""

from collections import Counter
from uuid import UUID

from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import APIException, ValidationError

from apps.classes.models import Classroom
from apps.parentinfo.models import ParentCollectionBatch, ParentCollectionResponse
from apps.parentinfo.serializers import ParentCollectionResponseSerializer
from apps.students.models import Student
from apps.students.serializers import StudentAdminSerializer

from .models import ExcelImport
from .schema import BOARDING, LABELS, PARENT_FIELDS, STUDENT_FIELDS


class ImportConflict(APIException):
    status_code = 409
    default_detail = "预览后数据已改变，请重新上传预览。整批未写入。"


class RowProblem(Exception):
    def __init__(self, message, status="ERROR"):
        self.status = status
        super().__init__(message)


def identifier(value):
    try:
        return UUID(value)
    except (ValueError, TypeError, AttributeError) as exc:
        raise RowProblem("系统标识格式不正确，请保留系统导出的标识列。") from exc


def preview_rows(items, classroom, kind, batch=None, clear_empty=False):
    rows = []
    fields = STUDENT_FIELDS if kind == "students" else PARENT_FIELDS
    for item in items:
        values = item["input"]
        row = {
            **item,
            "status": "ERROR",
            "student_id": None,
            "record_id": None,
            "student_version": None,
            "record_version": None,
            "data": {},
            "changes": [],
            "student_number": values.get("student_number", ""),
            "name": values.get("name", ""),
            "message": "",
        }
        try:
            if item.get("parse_errors"):
                raise RowProblem(" ".join(item["parse_errors"]))
            if (
                values.get("_class_id")
                and identifier(values["_class_id"]) != classroom.pk
            ):
                raise RowProblem("系统标识属于其他班级。", "CONFLICT")
            if values.get("_batch_id") and (
                not batch or identifier(values["_batch_id"]) != batch.pk
            ):
                raise RowProblem("系统标识属于其他家长收集批次。", "CONFLICT")
            stable = bool(values.get("_student_id"))
            number = values.get("student_number", "")
            if stable:
                student = Student.objects.filter(
                    classroom=classroom, pk=identifier(values["_student_id"])
                ).first()
                if student is None:
                    raise RowProblem("系统学生标识已不存在或不属于本班。", "CONFLICT")
            elif number:
                student = Student.objects.filter(
                    classroom=classroom, student_number=number
                ).first()
            else:
                raise RowProblem(
                    "缺少学号；不会按姓名、填表序号或行号自动匹配，请补充学号。"
                )
            if kind == "parents" and student is None:
                raise RowProblem("学号不在当前班级，请先补齐花名册；不会自动创建学生。")
            record = (
                student
                if kind == "students"
                else ParentCollectionResponse.objects.filter(
                    batch=batch, student=student
                ).first()
            )
            row.update(
                {
                    "student_id": str(student.pk) if student else None,
                    "record_id": str(record.pk) if record else None,
                    "student_version": student.version if student else None,
                    "record_version": record.version if record else 0,
                }
            )
            if student and "student_number" not in values:
                row["student_number"] = student.student_number
            if kind == "parents":
                row["name"] = student.name
                if number and number != student.student_number:
                    raise RowProblem(
                        "系统标识与当前学号不一致，请重新导出核对。", "CONFLICT"
                    )
                if values.get("name") and values["name"] != student.name:
                    raise RowProblem(
                        "学号与学生姓名不一致，请核对后重新预览。", "CONFLICT"
                    )
            if stable:
                required = {"_class_id", "_record_id", "_version"} | (
                    {"_batch_id"} if batch else set()
                )
                if (
                    not required.issubset(values)
                    or not values.get("_class_id")
                    or (batch and not values.get("_batch_id"))
                ):
                    raise RowProblem("系统标识列不完整，请重新导出后修改。")
                if values["_record_id"] != (str(record.pk) if record else "") or values[
                    "_version"
                ] != str(record.version if record else 0):
                    raise RowProblem(
                        "记录版本已改变或系统记录标识不匹配，请重新导出核对。",
                        "CONFLICT",
                    )
            elif values.get("_record_id"):
                raise RowProblem("有记录标识但缺少学生标识，请保留完整系统列。")
            data = {}
            for field in fields:
                if field not in values:
                    continue
                value = values[field]
                if value == "" and record is not None and not clear_empty:
                    continue
                if kind == "students" and value == "" and record is None:
                    continue
                if field == "boarding":
                    value = {
                        **{key: key for key in BOARDING},
                        **{label: key for key, label in BOARDING.items()},
                    }.get(value, value)
                if field == "snack_marker":
                    if value.lower() in {"是", "true", "1"}:
                        value = True
                    elif value.lower() in {"否", "false", "0", ""}:
                        value = False
                    else:
                        raise RowProblem("课间餐标记请填写是或否。")
                data[field] = value
            serializer_class = (
                StudentAdminSerializer
                if kind == "students"
                else ParentCollectionResponseSerializer
            )
            serializer = serializer_class(
                record,
                data=data,
                partial=record is not None,
                context={"classroom": classroom},
            )
            if not serializer.is_valid():
                raise RowProblem(
                    " ".join(
                        f"{LABELS.get(field, field)}：{'；'.join(map(str, messages))}"
                        for field, messages in serializer.errors.items()
                    )
                )
            row["data"] = dict(serializer.validated_data)
            row["changes"] = [
                {
                    "field": field,
                    "label": LABELS[field],
                    "before": getattr(record, field, ""),
                    "after": value,
                }
                for field, value in row["data"].items()
                if getattr(record, field, "") != value
            ]
            row["name"] = (
                data.get("name", student.name if student else "")
                if kind == "students"
                else student.name
            )
            row["status"] = (
                "UNCHANGED" if not row["changes"] else ("UPDATE" if record else "NEW")
            )
            # An entirely unanswered parent row is not a submitted response.
            if kind == "parents" and record is None and not any(row["data"].values()):
                row["status"], row["changes"] = "UNCHANGED", []
        except RowProblem as exc:
            row["status"], row["message"] = exc.status, str(exc)
        rows.append(row)
    # Duplicate identities and proposed numbers must block both rows, including aliases of the same student.
    identities = Counter(row["student_id"] or row["student_number"] for row in rows)
    numbers = Counter(
        row["data"].get("student_number", row["student_number"])
        for row in rows
        if row["data"].get("student_number", row["student_number"])
    )
    for row in rows:
        key = row["student_id"] or row["student_number"]
        if identities[key] > 1 or (
            kind == "students"
            and numbers[row["data"].get("student_number", row["student_number"])] > 1
        ):
            row["status"], row["message"] = (
                "CONFLICT",
                "同一批文件重复指向同一学生或学号，请合并重复行。",
            )
    return rows


def summary(rows):
    counts = Counter(row["status"] for row in rows)
    return {
        key: counts[key] for key in ["NEW", "UPDATE", "UNCHANGED", "CONFLICT", "ERROR"]
    }


def present(imported):
    return {
        "id": str(imported.pk),
        "classroom": str(imported.classroom_id),
        "kind": imported.kind,
        "parent_batch_id": str(imported.parent_batch_id)
        if imported.parent_batch_id
        else None,
        "source_name": imported.source_name,
        "source_sha256": imported.source_sha256,
        "sheet_name": imported.sheet_name,
        "template_version": imported.template_version,
        "status": imported.status,
        "summary": imported.summary,
        "clear_empty": imported.clear_empty,
        "ignored_columns": imported.ignored_columns,
        "can_commit": imported.status == "PREVIEW"
        and not any(row["status"] in {"CONFLICT", "ERROR"} for row in imported.rows),
        "rows": [
            {
                key: row[key]
                for key in [
                    "line",
                    "status",
                    "student_number",
                    "name",
                    "message",
                    "changes",
                ]
            }
            for row in imported.rows
        ],
    }


@transaction.atomic
def commit_import(class_id, import_id):
    classroom = get_object_or_404(Classroom.objects.select_for_update(), pk=class_id)
    imported = get_object_or_404(
        ExcelImport.objects.select_for_update(), pk=import_id, classroom=classroom
    )
    if imported.status == "COMMITTED":
        return imported
    if classroom.archived:
        raise ValidationError("已归档班级须先恢复后导入。")
    if classroom.version != imported.class_version:
        raise ImportConflict()
    if any(row["status"] in {"ERROR", "CONFLICT"} for row in imported.rows):
        raise ValidationError("存在冲突或错误，整批未写入。请修正文件后重新预览。")
    batch = None
    if imported.kind == "parents":
        batch = (
            ParentCollectionBatch.objects.select_for_update()
            .filter(pk=imported.parent_batch_id, classroom=classroom)
            .first()
        )
        if batch is None or batch.version != imported.batch_version:
            raise ImportConflict()
    # All public student/parent writers take the same classroom lock before record locks.
    list(
        Student.objects.select_for_update()
        .filter(classroom=classroom)
        .values_list("pk", flat=True)
    )
    if batch:
        list(
            ParentCollectionResponse.objects.select_for_update()
            .filter(batch=batch)
            .values_list("pk", flat=True)
        )
    fresh = preview_rows(
        imported.rows, classroom, imported.kind, batch, imported.clear_empty
    )
    if fresh != imported.rows:
        raise ImportConflict()
    snapshot = {"students": [], "responses": [], "created_records": []}
    try:
        with transaction.atomic():
            for row in fresh:
                if row["status"] not in {"NEW", "UPDATE"}:
                    continue
                student = (
                    Student.objects.filter(
                        pk=row["student_id"], classroom=classroom
                    ).first()
                    if row["student_id"]
                    else None
                )
                if imported.kind == "students":
                    if student:
                        snapshot["students"].append(
                            dict(StudentAdminSerializer(student).data)
                        )
                    serializer = StudentAdminSerializer(
                        student,
                        data=row["data"],
                        partial=student is not None,
                        context={"classroom": classroom},
                    )
                    serializer.is_valid(raise_exception=True)
                    saved = serializer.save(
                        classroom=classroom,
                        version=student.version + 1 if student else 1,
                    )
                    if student is None:
                        snapshot["created_records"].append(
                            {
                                "kind": "students",
                                "id": str(saved.pk),
                                "line": row["line"],
                            }
                        )
                else:
                    record = (
                        batch.responses.filter(pk=row["record_id"]).first()
                        if row["record_id"]
                        else None
                    )
                    if record:
                        snapshot["responses"].append(
                            dict(ParentCollectionResponseSerializer(record).data)
                        )
                    serializer = ParentCollectionResponseSerializer(
                        record, data=row["data"], partial=True
                    )
                    serializer.is_valid(raise_exception=True)
                    saved = serializer.save(
                        batch=batch,
                        student=student,
                        version=record.version + 1 if record else 1,
                    )
                    if record is None:
                        snapshot["created_records"].append(
                            {
                                "kind": "parents",
                                "id": str(saved.pk),
                                "line": row["line"],
                            }
                        )
            imported.status, imported.committed_at = "COMMITTED", timezone.now()
            imported.recovery_snapshot = snapshot
            imported.save(update_fields=["status", "committed_at", "recovery_snapshot"])
    except IntegrityError as exc:
        raise ImportConflict() from exc
    return imported
