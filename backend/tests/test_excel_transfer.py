from io import BytesIO

import pytest
from apps.accounts.models import User
from apps.classes.models import Classroom
from apps.documents.models import ExcelImport
from apps.documents.schema import PARENT_FIELDS
from apps.parentinfo.models import ParentCollectionBatch, ParentCollectionResponse
from apps.students.models import Student
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from openpyxl import Workbook, load_workbook

pytestmark = pytest.mark.django_db


@pytest.fixture
def school():
    admin = Client()
    admin.force_login(User.objects.create(username="excel-admin", role="SUPER_ADMIN"))
    viewer = Client()
    viewer.force_login(User.objects.create(username="excel-viewer", role="USER"))
    classroom = Classroom.objects.create(name="导入测试甲班")
    other = Classroom.objects.create(name="导入测试乙班")
    batch = ParentCollectionBatch.objects.create(
        classroom=classroom, name="虚构信息采集"
    )
    return admin, viewer, classroom, other, batch


def book(headers, rows):
    wb = Workbook()
    wb.active.append(headers)
    for row in rows:
        wb.active.append(row)
    stream = BytesIO()
    wb.save(stream)
    wb.close()
    return stream.getvalue()


def url(classroom, kind="students", batch=None):
    return f"/api/classes/{classroom.pk}/excel/{kind}/" + (
        f"?batch_id={batch.pk}" if batch else ""
    )


def preview(client, classroom, content, kind="students", batch=None, clear=False):
    response = client.post(
        url(classroom, kind, batch),
        {
            "file": SimpleUploadedFile("导入.xlsx", content),
            "clear_empty": "true" if clear else "false",
        },
    )
    assert response.status_code == 201, response.content
    return response.json()


def commit(client, classroom, imported):
    return client.post(
        f"/api/classes/{classroom.pk}/excel/imports/{imported['id']}/",
        {},
        content_type="application/json",
    )


def downloaded(response):
    assert response.status_code == 200
    return b"".join(response.streaming_content)


def edited(content, change):
    wb = load_workbook(BytesIO(content))
    change(wb.active)
    stream = BytesIO()
    wb.save(stream)
    wb.close()
    return stream.getvalue()


def test_roster_external_preview_commit_repeat_and_missing_rows(school):
    admin, _, classroom, other, _ = school
    outsider = Student.objects.create(
        classroom=other, student_number="001", name="乙班同号"
    )
    original = book(
        ["学号", "姓名", "住宿安排", "课间餐标记"],
        [["001", "虚构甲", "半走读", "是"], ["002", "虚构乙", "住宿", "否"]],
    )
    imported = preview(admin, classroom, original)
    assert imported["summary"]["NEW"] == 2 and imported["can_commit"]
    assert not classroom.students.exists()
    source = admin.get(
        f"/api/classes/{classroom.pk}/excel/imports/{imported['id']}/source/"
    )
    assert downloaded(source) == original
    assert commit(admin, classroom, imported).json()["status"] == "COMMITTED"
    assert commit(admin, classroom, imported).status_code == 200
    assert classroom.students.count() == 2
    a = classroom.students.get(student_number="001")
    assert a.boarding == "HALF_DAY" and a.snack_marker
    assert a.version == 1
    repeated = preview(admin, classroom, book(["学号", "姓名"], [["001", "虚构甲"]]))
    assert repeated["summary"]["UNCHANGED"] == 1
    assert commit(admin, classroom, repeated).status_code == 200
    a.refresh_from_db()
    outsider.refresh_from_db()
    assert (
        a.version == 1
        and outsider.name == "乙班同号"
        and classroom.students.count() == 2
    )


def test_roundtrip_reorder_and_stable_identity_renames(school):
    admin, _, classroom, _, _ = school
    a = Student.objects.create(classroom=classroom, student_number="001", name="虚构甲")
    b = Student.objects.create(classroom=classroom, student_number="002", name="虚构乙")
    content = downloaded(admin.get(url(classroom)))

    def change(ws):
        first, second = [cell.value for cell in ws[2]], [cell.value for cell in ws[3]]
        first[0], first[1] = "009", "虚构甲改名"
        for index, value in enumerate(second, 1):
            ws.cell(2, index, value)
        for index, value in enumerate(first, 1):
            ws.cell(3, index, value)

    imported = preview(admin, classroom, edited(content, change))
    assert imported["summary"]["UPDATE"] == 1 and imported["summary"]["UNCHANGED"] == 1
    assert commit(admin, classroom, imported).status_code == 200
    a.refresh_from_db()
    b.refresh_from_db()
    assert a.name == "虚构甲改名" and a.student_number == "009" and a.version == 2
    assert b.version == 1 and classroom.students.count() == 2
    snapshot = ExcelImport.objects.get(pk=imported["id"]).recovery_snapshot
    assert snapshot["students"][0]["student_number"] == "001"
    stale = preview(admin, classroom, content)
    assert stale["summary"]["CONFLICT"] == 1
    assert commit(admin, classroom, stale).status_code == 400


@pytest.mark.parametrize("blank", ["", None])
def test_blank_missing_and_explicit_clear(school, blank):
    admin, _, classroom, _, batch = school
    student = Student.objects.create(
        classroom=classroom, student_number="001", name="虚构甲", snack_marker=True
    )
    response = ParentCollectionResponse.objects.create(
        batch=batch,
        student=student,
        father_name="虚构家长",
        father_phone="00123456789",
        only_child="否",
    )
    content = book(["学号", "父亲姓名"], [["001", blank]])
    imported = preview(admin, classroom, content, "parents", batch)
    assert imported["summary"]["UNCHANGED"] == 1
    assert commit(admin, classroom, imported).status_code == 200
    imported = preview(admin, classroom, content, "parents", batch, clear=True)
    assert imported["rows"][0]["changes"][0]["before"] == "虚构家长"
    assert commit(admin, classroom, imported).status_code == 200
    response.refresh_from_db()
    assert (
        response.father_name == ""
        and response.father_phone == "00123456789"
        and response.only_child == "否"
    )


@pytest.mark.parametrize(
    "rows, expected",
    [
        ([["001", "甲"], ["001", "乙"]], "CONFLICT"),
        ([["001", "甲"], ["002", ""]], "ERROR"),
        ([[1, "甲"]], "ERROR"),
        ([["001", "=1+1"]], "ERROR"),
    ],
)
def test_blocking_errors_prevent_entire_import(school, rows, expected):
    admin, _, classroom, _, _ = school
    imported = preview(admin, classroom, book(["学号", "姓名"], rows))
    assert imported["summary"][expected] > 0 and not imported["can_commit"]
    assert commit(admin, classroom, imported).status_code == 400
    assert not classroom.students.exists()


def test_stale_preview_record_class_and_batch_versions(school):
    admin, _, classroom, _, batch = school
    student = Student.objects.create(
        classroom=classroom, student_number="001", name="旧名"
    )
    content = book(["学号", "姓名"], [["001", "新名"]])
    imported = preview(admin, classroom, content)
    student.name, student.version = "后来录入", 2
    student.save()
    assert commit(admin, classroom, imported).status_code == 409
    student.refresh_from_db()
    assert student.name == "后来录入"
    imported = preview(admin, classroom, content)
    classroom.version += 1
    classroom.save()
    assert commit(admin, classroom, imported).status_code == 409
    imported = preview(
        admin,
        classroom,
        book(["学号", "父亲姓名"], [["001", "虚构家长"]]),
        "parents",
        batch,
    )
    batch.version += 1
    batch.save()
    assert commit(admin, classroom, imported).status_code == 409


def test_new_record_after_preview_is_conflict(school):
    admin, _, classroom, _, _ = school
    imported = preview(admin, classroom, book(["学号", "姓名"], [["001", "虚构甲"]]))
    Student.objects.create(classroom=classroom, student_number="001", name="后来添加")
    assert commit(admin, classroom, imported).status_code == 409
    assert classroom.students.get().name == "后来添加"


def test_parent_25_fields_text_roundtrip_and_batch_scope(school):
    admin, _, classroom, _, batch = school
    student = Student.objects.create(
        classroom=classroom, student_number="001", name="虚构甲"
    )
    fields = {key: "否" for key in PARENT_FIELDS}
    fields.update(
        id_number="001234567890123456",
        father_phone="00123456789",
        source_sequence="0001",
        psychological_follow_up="不需要",
    )
    imported = preview(
        admin,
        classroom,
        book(["学号", *PARENT_FIELDS.values()], [["001", *fields.values()]]),
        "parents",
        batch,
    )
    assert imported["summary"]["NEW"] == 1
    assert commit(admin, classroom, imported).status_code == 200
    record = ParentCollectionResponse.objects.get(batch=batch, student=student)
    assert all(getattr(record, field) == value for field, value in fields.items())
    content = downloaded(admin.get(url(classroom, "parents", batch)))
    wb = load_workbook(BytesIO(content))
    assert (
        wb.active.cell(2, 6).value == fields["id_number"]
        and wb.active.cell(2, 6).data_type == "s"
    )
    other_batch = ParentCollectionBatch.objects.create(
        classroom=classroom, name="另一批次"
    )
    wrong = preview(admin, classroom, content, "parents", other_batch)
    assert wrong["summary"]["CONFLICT"] == 1
    assert commit(admin, classroom, wrong).status_code == 400
    repeated = preview(admin, classroom, content, "parents", batch)
    assert repeated["summary"]["UNCHANGED"] == 1
    assert commit(admin, classroom, repeated).status_code == 200
    record.refresh_from_db()
    assert record.version == 1


def test_no_name_guess_or_numeric_phone_and_cross_class_ids(school):
    admin, _, classroom, other, batch = school
    student = Student.objects.create(
        classroom=classroom, student_number="001", name="同名"
    )
    outsider = Student.objects.create(
        classroom=other, student_number="001", name="同名"
    )
    assert (
        admin.post(
            url(classroom, "parents", batch),
            {"file": SimpleUploadedFile("表.xlsx", book(["填表人"], [["同名"]]))},
        ).status_code
        == 400
    )
    bad = preview(
        admin,
        classroom,
        book(["学号", "父亲手机号码"], [["001", 123456789]]),
        "parents",
        batch,
    )
    assert bad["summary"]["ERROR"] == 1
    wrong = preview(admin, classroom, downloaded(admin.get(url(other))))
    assert wrong["summary"]["CONFLICT"] == 1
    assert commit(admin, classroom, wrong).status_code == 400
    assert (
        Student.objects.get(pk=student.pk).name
        == Student.objects.get(pk=outsider.pk).name
        == "同名"
    )


def test_role_filtered_export_and_import_source_access(school):
    admin, viewer, classroom, other, batch = school
    Student.objects.create(
        classroom=classroom, student_number="001", name="=literal", snack_marker=True
    )
    public = load_workbook(BytesIO(downloaded(viewer.get(url(classroom)))))
    assert public.sheetnames == ["学生花名册", "使用说明"]
    assert [cell.value for cell in public.active[1]] == ["学号", "姓名", "住宿安排"]
    assert (
        public.active["B2"].value == "=literal" and public.active["B2"].data_type == "s"
    )
    assert viewer.get(url(classroom, "parents", batch)).status_code == 403
    assert viewer.post(url(classroom), {}).status_code == 403
    imported = preview(admin, classroom, book(["学号", "姓名"], [["002", "虚构乙"]]))
    endpoint = f"/api/classes/{classroom.pk}/excel/imports/{imported['id']}/"
    assert viewer.get(endpoint).status_code == 403
    assert viewer.get(endpoint + "source/").status_code == 403
    assert viewer.post(endpoint, {}).status_code == 403
    assert (
        admin.get(endpoint.replace(str(classroom.pk), str(other.pk))).status_code == 404
    )
    assert Client().get(url(classroom)).status_code == 401


def test_archived_empty_invalid_and_duplicate_headers(school):
    admin, _, classroom, _, _ = school
    invalid = admin.post(
        url(classroom), {"file": SimpleUploadedFile("bad.xlsx", b"invalid")}
    )
    assert invalid.status_code == 400
    duplicate = admin.post(
        url(classroom),
        {
            "file": SimpleUploadedFile(
                "bad.xlsx", book(["学号", "student_number", "姓名"], [["1", "1", "甲"]])
            )
        },
    )
    assert duplicate.status_code == 400
    empty = admin.post(
        url(classroom),
        {"file": SimpleUploadedFile("empty.xlsx", book(["学号", "姓名"], []))},
    )
    assert empty.status_code == 400
    imported = preview(admin, classroom, book(["学号", "姓名"], [["001", "甲"]]))
    classroom.archived = True
    classroom.save()
    assert commit(admin, classroom, imported).status_code == 400
    assert (
        admin.post(
            url(classroom),
            {
                "file": SimpleUploadedFile(
                    "表.xlsx", book(["学号", "姓名"], [["001", "甲"]])
                )
            },
        ).status_code
        == 400
    )
    assert admin.get(url(classroom)).status_code == 200


def test_transaction_failure_rolls_back_all_rows(school, monkeypatch):
    from apps.students.serializers import StudentAdminSerializer

    admin, _, classroom, _, _ = school
    imported = preview(
        admin, classroom, book(["学号", "姓名"], [["001", "甲"], ["002", "乙"]])
    )
    original = StudentAdminSerializer.save

    def fail_second(self, **kwargs):
        if self.validated_data["student_number"] == "002":
            raise RuntimeError("simulated failure")
        return original(self, **kwargs)

    monkeypatch.setattr(StudentAdminSerializer, "save", fail_second)
    with pytest.raises(RuntimeError):
        commit(admin, classroom, imported)
    assert not classroom.students.exists()
    assert ExcelImport.objects.get(pk=imported["id"]).status == "PREVIEW"


def test_long_parent_text_is_rejected_before_excel_can_truncate(school):
    admin, _, classroom, _, batch = school
    student = Student.objects.create(
        classroom=classroom, student_number="001", name="虚构甲"
    )
    record = ParentCollectionResponse.objects.create(
        batch=batch, student=student, registered_address="字" * 40000
    )
    response = admin.get(url(classroom, "parents", batch))
    assert response.status_code == 400
    assert "容量" in str(response.json()["errors"])
    record.refresh_from_db()
    assert len(record.registered_address) == 40000


def test_stable_id_roundtrip_without_number_column_preserves_numbers(school):
    admin, _, classroom, _, _ = school
    for number in ["001", "002"]:
        Student.objects.create(
            classroom=classroom, student_number=number, name="虚构" + number
        )
    content = downloaded(admin.get(url(classroom)))

    def change(ws):
        ws.delete_cols(1)
        ws.cell(2, 1, "更正甲")
        ws.cell(3, 1, "更正乙")

    imported = preview(admin, classroom, edited(content, change))
    assert imported["summary"]["UPDATE"] == 2 and imported["can_commit"]
    assert commit(admin, classroom, imported).status_code == 200
    assert list(classroom.students.values_list("student_number", flat=True)) == [
        "001",
        "002",
    ]


def test_incorrect_workbook_dimensions_do_not_hide_data_rows(school):
    import re
    from zipfile import ZipFile

    admin, _, classroom, _, _ = school
    content = book(["学号", "姓名"], [["001", "虚构甲"], ["002", "虚构乙"]])
    output = BytesIO()
    with ZipFile(BytesIO(content)) as source, ZipFile(output, "w") as target:
        for name in source.namelist():
            data = source.read(name)
            if name == "xl/worksheets/sheet1.xml":
                data = re.sub(
                    rb'<dimension ref="[^"]+"/>', b'<dimension ref="A1:A1"/>', data
                )
            target.writestr(name, data)
    imported = preview(admin, classroom, output.getvalue())
    assert imported["summary"]["NEW"] == 2
