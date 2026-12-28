import io
import zipfile
from urllib.parse import unquote

import pytest
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from docx import Document
from openpyxl import load_workbook

from apps.accounts.models import User
from apps.classes.models import Classroom
from apps.events.models import EventAttachment
from apps.files.models import FileAsset
from apps.students.models import Student

pytestmark = pytest.mark.django_db(transaction=True)


@pytest.fixture(autouse=True)
def clear_throttles():
    cache.clear()


@pytest.fixture(autouse=True)
def attachment_storage(settings, tmp_path):
    settings.DATA_DIR = tmp_path
    settings.MAX_ATTACHMENT_BYTES = 1024 * 1024
    return tmp_path


@pytest.fixture
def school():
    admin = User.objects.create_user(
        "attachment_teacher", password="Admin-Sample-629!", role="SUPER_ADMIN"
    )
    viewer = User.objects.create_user(
        "attachment_viewer", password="Viewer-Sample-852!", role="USER"
    )
    classroom = Classroom.objects.create(name="附件测试班")
    other = Classroom.objects.create(name="附件外班")
    a1 = Student.objects.create(
        classroom=classroom, student_number="001", name="甲同学", boarding="DAY"
    )
    a2 = Student.objects.create(
        classroom=classroom, student_number="002", name="乙同学", boarding="BOARDING"
    )
    outsider = Student.objects.create(
        classroom=other, student_number="001", name="外班同学", boarding="DAY"
    )
    return {
        "admin": admin,
        "viewer": viewer,
        "classroom": classroom,
        "other": other,
        "a1": a1,
        "a2": a2,
        "outsider": outsider,
    }


def as_user(user):
    client = Client()
    client.force_login(user)
    return client


def make_event(client, classroom, students, **overrides):
    payload = {
        "title": "测试事件",
        "occurrence_date": "2026-12-01",
        "date_unknown": False,
        "occurrence_period": "PM",
        "event_type": "STUDENT_CONFLICT",
        "description": "甲同学与乙同学发生口角，老师了解情况。",
        "location": "教室",
        "source": "学生本人",
        "needs_follow_up": True,
        "student_ids": [str(student.pk) for student in students],
    }
    payload.update(overrides)
    response = client.post(
        f"/api/classes/{classroom.pk}/events/",
        payload,
        content_type="application/json",
    )
    assert response.status_code == 201, response.json()
    return response.json()


def add_record(client, classroom, event, record_type="STUDENT_TALK", **overrides):
    payload = {
        "record_type": record_type,
        "actual_date": "2026-12-02",
        "date_unknown": False,
        "period": "AM",
        "content": "与甲同学谈话，了解他与乙同学争执的情况。",
        "feedback": "甲同学愿意说明经过。",
        "students": [],
    }
    payload.update(overrides)
    response = client.post(
        f"/api/classes/{classroom.pk}/events/{event['id']}/records/",
        payload,
        content_type="application/json",
    )
    assert response.status_code == 201, response.json()
    return response.json()


def upload(client, classroom, event, name, data, **extra):
    payload = {"file": SimpleUploadedFile(name, data), **extra}
    return client.post(
        f"/api/classes/{classroom.pk}/events/{event['id']}/attachments/", payload
    )


def response_bytes(response):
    if getattr(response, "streaming", False):
        return b"".join(response.streaming_content)
    return response.content


def zip_names(data):
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        assert archive.testzip() is None
        return archive.namelist()


def docx_text(data):
    document = Document(io.BytesIO(data))
    parts = [paragraph.text for paragraph in document.paragraphs]
    for table in document.tables:
        for row in table.rows:
            parts.extend(cell.text for cell in row.cells)
    return "\n".join(parts)


def test_attachment_upload_dedup_records_reorder_range_and_delete(school):
    admin = as_user(school["admin"])
    classroom = school["classroom"]
    a1, a2 = school["a1"], school["a2"]
    event = make_event(admin, classroom, [a1, a2])
    base = f"/api/classes/{classroom.pk}/events/{event['id']}/"
    record1 = add_record(admin, classroom, event, students=[str(a1.pk)])
    record2 = add_record(
        admin,
        classroom,
        event,
        record_type="STUDENT_TALK",
        students=[str(a2.pk)],
        content="与乙同学谈话。",
    )
    png = b"\x89PNG\r\n\x1a\n" + b"test-image-content" * 20
    first = upload(admin, classroom, event, "现场照片.png", png)
    assert first.status_code == 201, first.json()
    data = first.json()
    assert data["number"] == "A001"
    assert data["event_id"] == event["id"]
    assert data["original_name"] == "现场照片.png"
    assert data["category"] == "image"
    assert data["sha256"] and data["size"] == len(png)
    attachment_id = data["id"]
    attachment_obj = EventAttachment.objects.get(pk=attachment_id)
    asset_id = attachment_obj.file_id
    first_relative_path = attachment_obj.file.relative_path
    attachment_url = f"{base}attachments/{attachment_id}/"

    patch_response = admin.patch(
        attachment_url,
        {"records": [record1["id"], record2["id"]], "version": 1},
        content_type="application/json",
    )
    assert patch_response.status_code == 200, patch_response.json()
    assert set(patch_response.json()["records"]) == {record1["id"], record2["id"]}
    assert len(patch_response.json()["record_details"]) == 2
    assert patch_response.json()["linked_student_ids"] == sorted(
        [str(a1.pk), str(a2.pk)]
    )

    duplicate = upload(
        admin, classroom, event, "同一张照片的新名字.png", png, record_id=record2["id"]
    )
    assert duplicate.status_code == 200, duplicate.json()
    assert duplicate.json()["id"] == attachment_id
    assert duplicate.json()["deduplicated"] is True
    assert EventAttachment.objects.filter(event_id=event["id"]).count() == 1
    assert FileAsset.objects.count() == 1
    storage_root = school_storage_root()
    assert len(list(storage_root.rglob("*.*"))) == 1

    second = upload(admin, classroom, event, "谈话记录.pdf", b"%PDF-1.4 sample")
    assert second.status_code == 201, second.json()
    assert second.json()["number"] == "A002"
    assert second.json()["category"] == "document"
    second_id = second.json()["id"]

    listing = admin.get(f"{base}attachments/")
    assert listing.status_code == 200
    assert listing.json()["count"] == 2
    assert [item["number"] for item in listing.json()["results"]] == ["A001", "A002"]
    assert admin.get(f"{base}attachments/?category=image").json()["count"] == 1
    assert admin.get(f"{base}attachments/?record={record1['id']}").json()["count"] == 1
    assert admin.get(f"{base}attachments/?student={a1.pk}").json()["count"] == 1
    detail = admin.get(f"{base}")
    assert detail.json()["attachment_count"] == 2
    assert len(detail.json()["attachments"]) == 2

    preview = admin.get(f"{attachment_url}preview/")
    assert preview.status_code == 200
    assert response_bytes(preview) == png
    assert "inline" in preview["Content-Disposition"]
    partial_range = admin.get(f"{attachment_url}preview/", HTTP_RANGE="bytes=0-7")
    assert partial_range.status_code == 206
    assert response_bytes(partial_range) == png[:8]
    assert partial_range["Content-Range"] == f"bytes 0-7/{len(png)}"
    assert partial_range["Accept-Ranges"] == "bytes"
    suffix_range = admin.get(f"{attachment_url}preview/", HTTP_RANGE="bytes=-5")
    assert suffix_range.status_code == 206
    assert response_bytes(suffix_range) == png[-5:]
    invalid_range = admin.get(f"{attachment_url}preview/", HTTP_RANGE="bytes=999999-")
    assert invalid_range.status_code == 416
    download = admin.get(f"{attachment_url}download/")
    assert download.status_code == 200
    assert response_bytes(download) == png
    assert "attachment" in download["Content-Disposition"]

    rotated = admin.patch(
        attachment_url,
        {"rotation": 90, "source": "STUDENT_STATEMENT", "student": str(a1.pk), "version": 2},
        content_type="application/json",
    )
    assert rotated.status_code == 200, rotated.json()
    assert rotated.json()["rotation"] == 90
    assert rotated.json()["source"] == "STUDENT_STATEMENT"
    assert rotated.json()["student"] == str(a1.pk)
    bad_rotation = admin.patch(
        attachment_url,
        {"rotation": 45, "version": rotated.json()["version"]},
        content_type="application/json",
    )
    assert bad_rotation.status_code == 400
    reordered = admin.post(
        f"{base}attachments/reorder/",
        {"ids": [second_id, attachment_id]},
        content_type="application/json",
    )
    assert reordered.status_code == 200, reordered.json()
    assert [item["id"] for item in reordered.json()["results"]] == [second_id, attachment_id]
    bad_order = admin.post(
        f"{base}attachments/reorder/",
        {"ids": [attachment_id]},
        content_type="application/json",
    )
    assert bad_order.status_code == 400
    detached = admin.patch(
        attachment_url,
        {"records": [], "version": rotated.json()["version"]},
        content_type="application/json",
    )
    assert detached.status_code == 200
    assert detached.json()["records"] == []
    stale = admin.delete(
        attachment_url,
        {"version": 1},
        content_type="application/json",
    )
    assert stale.status_code == 409
    deleted = admin.delete(
        attachment_url,
        {"version": detached.json()["version"]},
        content_type="application/json",
    )
    assert deleted.status_code == 204
    assert not FileAsset.objects.filter(pk=asset_id).exists()
    assert not (storage_root / first_relative_path).exists()
    assert len(list(storage_root.rglob("*.*"))) == 1
    assert admin.get(attachment_url + "download/").status_code == 404


def school_storage_root():
    from django.conf import settings

    return settings.DATA_DIR / "attachments"


def test_attachment_permissions_validation_archived_and_cascade_cleanup(school):
    admin = as_user(school["admin"])
    viewer = as_user(school["viewer"])
    classroom = school["classroom"]
    event = make_event(admin, classroom, [school["a1"]])
    base = f"/api/classes/{classroom.pk}/events/{event['id']}/"
    admin_other = as_user(school["admin"])
    other_event = make_event(admin_other, school["other"], [school["outsider"]])
    other_record = add_record(
        admin_other, school["other"], other_event, students=[str(school["outsider"].pk)]
    )

    assert viewer.get(f"{base}attachments/").status_code == 403
    denied = viewer.post(
        f"{base}attachments/",
        {"file": SimpleUploadedFile("a.png", b"abc")},
    )
    assert denied.status_code == 403
    bad_extension = upload(admin, classroom, event, "程序.exe", b"abc")
    assert bad_extension.status_code == 400
    empty = upload(admin, classroom, event, "empty.png", b"")
    assert empty.status_code == 400
    too_large = upload(admin, classroom, event, "large.png", b"x" * (1024 * 1024 + 1))
    assert too_large.status_code == 400
    wrong_record = upload(
        admin, classroom, event, "记录.png", b"record", record_id=other_record["id"]
    )
    assert wrong_record.status_code == 400
    wrong_student = upload(
        admin,
        classroom,
        event,
        "自述.png",
        b"statement",
        source="STUDENT_STATEMENT",
        student=str(school["outsider"].pk),
    )
    assert wrong_student.status_code == 400
    bad_source = upload(
        admin, classroom, event, "来源.png", b"source", source="NO_SUCH_SOURCE"
    )
    assert bad_source.status_code == 400
    assert FileAsset.objects.count() == 0

    created = upload(
        admin,
        classroom,
        event,
        "学生自述.png",
        b"statement-photo",
        source="STUDENT_STATEMENT",
        student=str(school["a1"].pk),
    )
    assert created.status_code == 201, created.json()
    assert created.json()["source_display"] == "学生自述"
    attachment_url = f"{base}attachments/{created.json()['id']}/"
    assert viewer.get(attachment_url + "preview/").status_code == 403
    assert viewer.get(attachment_url + "download/").status_code == 403

    classroom.archived = True
    classroom.save(update_fields=["archived"])
    blocked = upload(admin, classroom, event, "归档.png", b"archived")
    assert blocked.status_code == 400
    blocked_patch = admin.patch(
        attachment_url,
        {"rotation": 90, "version": 1},
        content_type="application/json",
    )
    assert blocked_patch.status_code == 400
    blocked_delete = admin.delete(
        attachment_url, {"version": 1}, content_type="application/json"
    )
    assert blocked_delete.status_code == 400
    archived_download = admin.get(attachment_url + "download/")
    assert archived_download.status_code == 200
    assert response_bytes(archived_download) == b"statement-photo"

    classroom.archived = False
    classroom.save(update_fields=["archived"])
    event_url = f"{base}"
    assert admin.delete(event_url, {"version": 1}, content_type="application/json").status_code == 204
    assert FileAsset.objects.count() == 0
    assert not list((settings_root() / "attachments").rglob("*.*"))


def settings_root():
    from django.conf import settings

    return settings.DATA_DIR


def test_export_whole_event_contains_records_notifications_todos_and_attachments(school):
    admin = as_user(school["admin"])
    classroom = school["classroom"]
    a1, a2 = school["a1"], school["a2"]
    event = make_event(
        admin,
        classroom,
        [a1, a2],
        title="甲乙同学口角处理",
        description="甲同学与乙同学发生口角，老师分别谈话，未发生肢体冲突。",
    )
    base = f"/api/classes/{classroom.pk}/events/{event['id']}/"
    talk = add_record(
        admin,
        classroom,
        event,
        record_type="STUDENT_TALK",
        students=[str(a1.pk)],
        content="与甲同学谈话，了解他与乙同学争执。",
        feedback="甲同学表示愿意道歉。",
        next_step="观察两人相处。",
    )
    parent = add_record(
        admin,
        classroom,
        event,
        record_type="PARENT_COMMUNICATION",
        students=[str(a2.pk)],
        content="向乙同学的母亲说明情况。",
        feedback="家长表示会配合引导。",
        channel="电话",
    )
    note = admin.post(
        f"{base}notifications/",
        {
            "student": str(a2.pk),
            "relation": "MOTHER",
            "state": "NOTIFIED",
            "content": "已电话告知乙同学的母亲。",
        },
        content_type="application/json",
    )
    assert note.status_code == 201
    linked_note = admin.patch(
        f"{base}records/{parent['id']}/",
        {"notification": note.json()["id"], "version": 1},
        content_type="application/json",
    )
    assert linked_note.status_code == 200, linked_note.json()
    admin.post(
        f"{base}todos/",
        {"title": "关注两人相处", "student": str(a1.pk)},
        content_type="application/json",
    )
    image = b"image-original-bytes" * 10
    pdf = b"%PDF-1.4 direct document" * 5
    audio = b"ID3 audio-original" * 8
    statement = b"statement-original" * 6
    video = b"\x00\x00\x00\x18ftypmp42 video" * 4
    up1 = upload(admin, classroom, event, "谈话现场.png", image, record_id=talk["id"])
    up2 = upload(admin, classroom, event, "家长沟通.pdf", pdf, record_id=parent["id"])
    up3 = upload(admin, classroom, event, "谈话录音.mp3", audio, record_id=talk["id"])
    up4 = upload(
        admin,
        classroom,
        event,
        "学生自述.png",
        statement,
        source="STUDENT_STATEMENT",
        student=str(a1.pk),
    )
    up5 = upload(admin, classroom, event, "现场视频.mp4", video)
    assert [r.status_code for r in (up1, up2, up3, up4, up5)] == [201] * 5
    ids = [r.json()["id"] for r in (up1, up2, up3, up4, up5)]
    numbers = [r.json()["number"] for r in (up1, up2, up3, up4, up5)]
    assert numbers == ["A001", "A002", "A003", "A004", "A005"]

    response = admin.post(f"{base}exports/", {}, content_type="application/json")
    assert response.status_code == 200, response.content[:200]
    assert "完整材料" in unquote(response["Content-Disposition"])
    full_bytes = response_bytes(response)
    names = zip_names(full_bytes)
    assert len(names) == 8
    assert {
        "00_事件材料目录.xlsx",
        "01_事件情况及处理经过.docx",
        "02_事件处理时间线.xlsx",
    } <= set(names)
    assert "03_学生自述材料/A004_学生自述.png" in names
    assert "04_学生谈话记录/A001_谈话现场.png" in names
    assert "08_录音材料/A003_谈话录音.mp3" in names
    assert "05_家长沟通材料/A002_家长沟通.pdf" in names
    assert "09_视频材料/A005_现场视频.mp4" in names
    with zipfile.ZipFile(io.BytesIO(full_bytes)) as archive:
        assert archive.read("04_学生谈话记录/A001_谈话现场.png") == image
        assert archive.read("05_家长沟通材料/A002_家长沟通.pdf") == pdf
        assert archive.read("03_学生自述材料/A004_学生自述.png") == statement
        inner_doc = docx_text(archive.read("01_事件情况及处理经过.docx"))
        for expected in [
            event["event_number"],
            "甲同学",
            "乙同学",
            "与甲同学谈话",
            "向乙同学的母亲说明情况",
            "已电话告知乙同学的母亲。",
            "关注两人相处",
            "A001",
            "A004",
        ]:
            assert expected in inner_doc
        inner_workbook = load_workbook(
            io.BytesIO(archive.read("02_事件处理时间线.xlsx"))
        )
        assert inner_workbook.sheetnames == ["处理时间线", "通知对象", "待办事项"]
        timeline = inner_workbook["处理时间线"]
        assert timeline.cell(3, 1).value == "日期"
        assert timeline.cell(4, 3).value == "学生谈话"
        assert timeline.cell(4, 9).value == "A001、A003"
        assert timeline.cell(5, 7).value == "已通知"
        timeline_text = "\n".join(
            str(value)
            for row in timeline.iter_rows(values_only=True)
            for value in row
            if value is not None
        )
        assert "乙同学" in timeline_text
        notification_sheet = inner_workbook["通知对象"]
        assert notification_sheet.cell(3, 1).value == "学生"
        assert notification_sheet.cell(4, 1).value == "乙同学"
        assert notification_sheet.cell(4, 3).value == "已通知"
        assert "已电话告知" in notification_sheet.cell(4, 4).value
        todo_sheet = inner_workbook["待办事项"]
        assert todo_sheet.cell(3, 1).value == "待办事项"
        assert todo_sheet.cell(4, 1).value == "关注两人相处"
        assert todo_sheet.cell(4, 5).value == "无期限"
        assert todo_sheet.cell(4, 6).value == "待完成"
        inner_catalog = load_workbook(
            io.BytesIO(archive.read("00_事件材料目录.xlsx"))
        )["材料目录"]
        link_cells = [
            inner_catalog.cell(row, 10).hyperlink.target for row in range(4, 9)
        ]
        decoded = [unquote(link) for link in link_cells]
        assert set(decoded) == {
            name for name in names if name[:2] not in {"00", "01", "02"}
        }
        assert all(not link.startswith("/") for link in link_cells)

    # Even if a caller sends old selectors/kinds, the endpoint still returns the whole event.
    ignored = admin.post(
        f"{base}exports/",
        {
            "kind": "report_docx",
            "record_ids": [talk["id"]],
            "attachment_ids": [],
            "student_ids": [str(a1.pk)],
        },
        content_type="application/json",
    )
    assert ignored.status_code == 200
    assert "完整材料" in unquote(ignored["Content-Disposition"])
    ignored_bytes = response_bytes(ignored)
    assert set(zip_names(ignored_bytes)) == set(names)
    with zipfile.ZipFile(io.BytesIO(ignored_bytes)) as archive:
        ignored_doc = docx_text(archive.read("01_事件情况及处理经过.docx"))
        assert "甲同学" in ignored_doc and "乙同学" in ignored_doc
    assert (
        admin.post(
            f"/api/classes/{classroom.pk}/exports/",
            {"kind": "ledger_xlsx", "event_ids": [event["id"]]},
            content_type="application/json",
        ).status_code
        == 404
    )

def test_export_integrity_missing_and_corrupt_are_explicit(school, settings):
    admin = as_user(school["admin"])
    classroom = school["classroom"]
    event = make_event(admin, classroom, [school["a1"]])
    base = f"/api/classes/{classroom.pk}/events/{event['id']}/"
    r = upload(admin, classroom, event, "现场照片.png", b"original-photo-bytes")
    assert r.status_code == 201
    attachment = EventAttachment.objects.get(pk=r.json()["id"])
    path = settings.DATA_DIR / "attachments" / attachment.file.relative_path
    original = path.read_bytes()
    path.unlink()
    response = admin.post(f"{base}exports/", {}, content_type="application/json")
    assert response.status_code == 409, response.content
    body = response.json()
    assert "A001" in str(body["errors"]["attachments"])
    assert "现场照片.png" in str(body["errors"]["attachments"])
    path.write_bytes(b"X" * len(original))
    corrupt = admin.post(
        f"{base}exports/", {}, content_type="application/json"
    )
    assert corrupt.status_code == 409
    assert "SHA-256" in str(corrupt.json()["errors"]["attachments"])
    path.write_bytes(original)
    restored = admin.post(
        f"{base}exports/", {}, content_type="application/json"
    )
    assert restored.status_code == 200
    assert len(zip_names(response_bytes(restored))) == 4


def test_delete_rollback_keeps_original_and_student_attachment_blocks_removal(school):
    from django.db import transaction
    from apps.files.storage import attachment_path
    admin = as_user(school["admin"])
    event = make_event(admin, school["classroom"], [school["a1"], school["a2"]])
    data = upload(admin, school["classroom"], event, "self.png", b"original", student=str(school["a1"].pk)).json()
    attachment = EventAttachment.objects.get(pk=data["id"])
    path = attachment_path(attachment.file.relative_path)
    with pytest.raises(RuntimeError):
        with transaction.atomic():
            attachment.delete()
            raise RuntimeError("rollback")
    assert path.read_bytes() == b"original"
    response = admin.patch(f"/api/classes/{school['classroom'].pk}/events/{event['id']}/", {"student_ids": [str(school["a2"].pk)], "version": event["version"]}, content_type="application/json")
    assert response.status_code == 400
    EventAttachment.objects.get(pk=data["id"]).delete()
    assert not path.exists()


def test_export_detects_content_changed_after_preflight(school, monkeypatch):
    from apps.events import exports
    from apps.events.models import Event
    from apps.files.storage import attachment_path
    admin = as_user(school["admin"])
    event = make_event(admin, school["classroom"], [school["a1"]])
    data = upload(admin, school["classroom"], event, "record.pdf", b"original").json()
    attachment = EventAttachment.objects.get(pk=data["id"])
    validate = exports.validate_attachments
    def changed(items):
        validate(items)
        attachment_path(attachment.file.relative_path).write_bytes(b"modified")
    monkeypatch.setattr(exports, "validate_attachments", changed)
    with pytest.raises(exports.ExportIntegrityError):
        exports.create_event_export(Event.objects.get(pk=event["id"]))
