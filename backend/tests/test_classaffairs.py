import pytest
import io
from django.core.cache import cache
from django.test import Client
from openpyxl import load_workbook

from apps.accounts.models import User
from apps.classes.models import Classroom
from apps.classaffairs.models import ClassRole, CourseEntry, DormBed, DutyAssignment, ItemPurchase, Seat, SeatingPlan
from apps.students.models import Student

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def clear_throttles():
    cache.clear()


@pytest.fixture
def school():
    admin = User.objects.create_user(
        "affairs_teacher", password="Admin-Sample-629!", role="SUPER_ADMIN"
    )
    viewer = User.objects.create_user(
        "affairs_viewer", password="Viewer-Sample-852!", role="USER"
    )
    classroom = Classroom.objects.create(name="班务测试班")
    other = Classroom.objects.create(name="班务外班")
    a1 = Student.objects.create(
        classroom=classroom, student_number="001", name="测试学生甲", boarding="DAY"
    )
    a2 = Student.objects.create(
        classroom=classroom, student_number="002", name="测试学生乙", boarding="BOARDING"
    )
    outsider = Student.objects.create(
        classroom=other, student_number="001", name="外班学生", boarding="DAY"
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


def response_bytes(response):
    if getattr(response, "streaming", False):
        return b"".join(response.streaming_content)
    return response.content


def test_class_affairs_crud_and_permissions(school):
    admin = as_user(school["admin"])
    viewer = as_user(school["viewer"])
    classroom = school["classroom"]
    a1, a2 = school["a1"], school["a2"]
    base = f"/api/classes/{classroom.pk}/class-affairs/"

    role = admin.post(
        f"{base}roles/",
        {"category": "committee", "role_name": "班长", "student": str(a1.pk)},
        content_type="application/json",
    )
    assert role.status_code == 201, role.json()
    assert role.json()["category_display"] == "班委"
    assert role.json()["student_detail"]["name"] == "测试学生甲"
    edited = admin.patch(
        f"{base}roles/{role.json()['id']}/",
        {"role_name": "正班长", "version": 1},
        content_type="application/json",
    )
    assert edited.status_code == 200 and edited.json()["version"] == 2
    assert viewer.get(f"{base}roles/").status_code == 200
    assert viewer.post(
        f"{base}roles/",
        {"category": "committee", "role_name": "纪律委员", "student": str(a2.pk)},
        content_type="application/json",
    ).status_code == 403

    item = admin.post(
        f"{base}items/",
        {"name": "拖把", "spec": "加厚", "quantity": "10", "purpose": "清洁"},
        content_type="application/json",
    )
    assert item.status_code == 201
    assert ItemPurchase.objects.count() == 1

    duty = admin.post(
        f"{base}duties/",
        {"weekday": 1, "area": "classroom", "task": "扫地", "students": [str(a1.pk), str(a2.pk)]},
        content_type="application/json",
    )
    assert duty.status_code == 201, duty.json()
    assert duty.json()["student_details"] and len(duty.json()["student_details"]) == 2
    assert DutyAssignment.objects.count() == 1

    bed = admin.post(
        f"{base}dorm-beds/",
        {"building": "D", "room": "D502", "bed_label": "1", "upper": False, "student": str(a2.pk)},
        content_type="application/json",
    )
    assert bed.status_code == 201, bed.json()
    assert DormBed.objects.count() == 1

    course = admin.post(
        f"{base}courses/",
        {"weekday": 1, "period": "1", "subject": "数学"},
        content_type="application/json",
    )
    assert course.status_code == 201
    assert CourseEntry.objects.count() == 1

    plan = admin.post(
        f"{base}seating-plans/",
        {"name": "1217更新"},
        content_type="application/json",
    )
    assert plan.status_code == 201, plan.json()
    seat = admin.post(
        f"{base}seating-plans/{plan.json()['id']}/seats/",
        {"row": "3", "column": "E", "student": str(a1.pk)},
        content_type="application/json",
    )
    assert seat.status_code == 201, seat.json()
    assert Seat.objects.count() == 1
    assert SeatingPlan.objects.count() == 1


def test_class_affairs_foreign_student_and_archived_blocked(school):
    admin = as_user(school["admin"])
    classroom = school["classroom"]
    outsider = school["outsider"]
    base = f"/api/classes/{classroom.pk}/class-affairs/"
    bad_role = admin.post(
        f"{base}roles/",
        {"category": "committee", "role_name": "外班班长", "student": str(outsider.pk)},
        content_type="application/json",
    )
    assert bad_role.status_code == 400
    bad_duty = admin.post(
        f"{base}duties/",
        {"weekday": 2, "area": "public_area", "task": "外班值日", "students": [str(outsider.pk)]},
        content_type="application/json",
    )
    assert bad_duty.status_code == 400

    role = admin.post(
        f"{base}roles/",
        {"category": "committee", "role_name": "学习委员", "student": None},
        content_type="application/json",
    )
    assert role.status_code == 201
    classroom.archived = True
    classroom.save(update_fields=["archived"])
    assert admin.get(f"{base}roles/").status_code == 200
    assert admin.post(
        f"{base}roles/",
        {"category": "committee", "role_name": "生活委员"},
        content_type="application/json",
    ).status_code == 400
    assert admin.patch(
        f"{base}roles/{role.json()['id']}/",
        {"role_name": "改", "version": 1},
        content_type="application/json",
    ).status_code == 400
    assert admin.delete(
        f"{base}roles/{role.json()['id']}/",
        {"version": 1},
        content_type="application/json",
    ).status_code == 400


def test_class_affairs_original_template_export(school):
    admin = as_user(school["admin"])
    viewer = as_user(school["viewer"])
    classroom = school["classroom"]
    a1, a2 = school["a1"], school["a2"]
    base = f"/api/classes/{classroom.pk}/class-affairs/"
    admin.post(
        f"{base}roles/",
        {"category": "committee", "role_name": "班长", "student": str(a1.pk)},
        content_type="application/json",
    )
    admin.post(
        f"{base}roles/",
        {"category": "committee", "role_name": "劳动委员", "student": str(a2.pk)},
        content_type="application/json",
    )
    admin.post(
        f"{base}duties/",
        {"weekday": 1, "area": "classroom", "task": "黑板", "students": [str(a1.pk)]},
        content_type="application/json",
    )
    admin.post(
        f"{base}duties/",
        {"weekday": 2, "area": "public_area", "task": "道路落叶打扫", "students": [str(a2.pk)]},
        content_type="application/json",
    )
    admin.post(
        f"{base}items/",
        {"name": "拖把", "spec": "加厚", "quantity": "10", "purpose": "清洁"},
        content_type="application/json",
    )
    plan = admin.post(
        f"{base}seating-plans/",
        {"name": "1217更新"},
        content_type="application/json",
    )
    admin.post(
        f"{base}seating-plans/{plan.json()['id']}/seats/",
        {"row": "3", "column": "E", "student": str(a1.pk)},
        content_type="application/json",
    )
    admin.post(
        f"{base}courses/",
        {"weekday": 1, "period": "1", "subject": "数学", "teacher": "测试老师"},
        content_type="application/json",
    )
    admin.post(
        f"{base}courses/",
        {"weekday": 1, "period": "2", "subject": "道法", "week_mode": "单"},
        content_type="application/json",
    )
    admin.post(
        f"{base}courses/",
        {"weekday": 1, "period": "2", "subject": "历史", "week_mode": "双"},
        content_type="application/json",
    )
    admin.post(
        f"{base}dorm-beds/",
        {"building": "D", "room": "D502", "bed_label": "1", "upper": False, "student": str(a2.pk)},
        content_type="application/json",
    )

    duty_response = admin.get(f"{base}exports/值日表x2/")
    assert duty_response.status_code == 200
    duty_wb = load_workbook(io.BytesIO(response_bytes(duty_response)))["值日表x2"]
    assert duty_wb["B2"].value == "测试学生乙"
    assert duty_wb["C4"].value == "测试学生甲"
    assert duty_wb["D10"].value == "测试学生乙"

    cadre_response = admin.get(f"{base}exports/班干部/")
    assert cadre_response.status_code == 200
    cadre_wb = load_workbook(io.BytesIO(response_bytes(cadre_response)))["班干部"]
    assert cadre_wb["B2"].value == "测试学生甲"
    assert cadre_wb["D4"].value == "测试学生乙"

    items_response = admin.get(f"{base}exports/物品购置/")
    assert items_response.status_code == 200
    items_wb = load_workbook(io.BytesIO(response_bytes(items_response)))["物品购置"]
    assert items_wb["B3"].value == "拖把"
    assert items_wb["E3"].value == "清洁"

    seat_response = admin.get(f"{base}exports/座位表x3/")
    assert seat_response.status_code == 200
    seat_wb = load_workbook(io.BytesIO(response_bytes(seat_response)))["座位表x3"]
    assert seat_wb["H13"].value == "讲台"
    assert seat_wb["C14"].value == "前门" and seat_wb["B14"].value == "阳台前门"
    assert seat_wb["C12"].value is None
    assert "测试学生甲" in [seat_wb[cell].value for cell in ("E3", "G13")]

    course_response = admin.get(f"{base}exports/课程表X1/")
    assert course_response.status_code == 200
    course_wb = load_workbook(io.BytesIO(response_bytes(course_response)))["课程表X1"]
    assert course_wb["D5"].value == "数学 测试老师"
    assert course_wb["D6"].value == "道法（单）\n历史（双）"

    dorm_response = admin.get(f"{base}exports/D502宿舍/")
    assert dorm_response.status_code == 200
    dorm_wb = load_workbook(io.BytesIO(response_bytes(dorm_response)))["D502宿舍"]
    assert dorm_wb["C12"].value == "测试学生乙"

    clean_response = admin.get(f"{base}exports/清洁考勤/")
    assert clean_response.status_code == 200
    clean_wb = load_workbook(io.BytesIO(response_bytes(clean_response)))["清洁考勤"]
    assert clean_wb["B5"].value == "测试学生甲"
    assert clean_wb["J7"].value == "测试学生乙"

    assert viewer.get(f"{base}exports/值日表x2/").status_code == 200
    assert admin.get(f"{base}exports/不存在/").status_code == 404


@pytest.mark.django_db(transaction=True)
def test_seat_transactions_swap_and_allocation_uniqueness(school):
    client = as_user(school["admin"])
    base = f"/api/classes/{school['classroom'].pk}/class-affairs/"
    plan = client.post(base+"seating-plans/", {"name":"回归座位"}, content_type="application/json").json()
    seats = base+f"seating-plans/{plan['id']}/seats/"
    first = client.post(seats, {"row":"5","column":"C","student":str(school["a1"].pk)}, content_type="application/json").json()
    assert client.post(seats, {"row":"6","column":"C","student":str(school["a1"].pk)}, content_type="application/json").status_code == 400
    second = client.post(seats, {"row":"6","column":"C","student":str(school["a2"].pk)}, content_type="application/json").json()
    swap = client.post(seats+first["id"]+"/swap/", {"row":"6","column":"C","version":1,"target_version":1}, content_type="application/json")
    assert swap.status_code == 200, swap.content
    assert Seat.objects.get(pk=first["id"]).student_id == school["a2"].pk
    assert client.patch(seats+first["id"]+"/", {"note":"已换座","version":2}, content_type="application/json").status_code == 200
    assert client.delete(seats+first["id"]+"/", {"version":3}, content_type="application/json").status_code == 204
    payload = {"building":"D","room":"502","bed_label":"1","student":str(school["a1"].pk)}
    assert client.post(base+"dorm-beds/", payload, content_type="application/json").status_code == 201
    assert client.post(base+"dorm-beds/", dict(payload, student=str(school["a2"].pk)), content_type="application/json").status_code == 400
    assert client.post(base+"dorm-beds/", dict(payload, bed_label="2"), content_type="application/json").status_code == 400


def test_exports_keep_all_names_and_reject_overflow(school):
    from apps.classaffairs.exports import export_class_affairs_sheet
    classroom, a, b = school["classroom"], school["a1"], school["a2"]
    for student in [a,b]:
        ClassRole.objects.create(classroom=classroom, category="committee", role_name="班长",student=student)
    ClassRole.objects.create(classroom=classroom,category="committee",role_name="课室劳动委员",student=a)
    ClassRole.objects.create(classroom=classroom,category="committee",role_name="公区劳动委员",student=b)
    for task in ["道路落叶打扫","花坛、下水道垃圾清理"]:
        duty=DutyAssignment.objects.create(classroom=classroom, weekday=1, area="public_area",task=task)
        duty.students.add(a if task=="道路落叶打扫" else b)
    duty=DutyAssignment.objects.create(classroom=classroom,weekday=1,area="classroom",task="课室扫+拖地（1-3组）")
    duty.students.add(a)
    wb=load_workbook(export_class_affairs_sheet(classroom,"班干部"))
    assert a.name in wb.active["B2"].value and b.name in wb.active["B2"].value
    ws=load_workbook(export_class_affairs_sheet(classroom,"值日表x2")).active
    assert a.name in ws["C10"].value and b.name in ws["C10"].value
    ws=load_workbook(export_class_affairs_sheet(classroom,"清洁考勤")).active
    for offset in [0,15,30]:
        assert ws[f"C{5+offset}"].value == a.name
        assert ws[f"B{2+offset}"].value == a.name
        assert ws[f"J{2+offset}"].value == b.name
    assert a.name in load_workbook(export_class_affairs_sheet(classroom,"值日表x2")).active["B2"].value
    assert b.name in load_workbook(export_class_affairs_sheet(classroom,"值日表x2")).active["B2"].value
    road = DutyAssignment.objects.get(classroom=classroom, task="道路落叶打扫")
    road.students.add(b)
    ws = load_workbook(export_class_affairs_sheet(classroom,"清洁考勤")).active
    for offset in [0,15,30]:
        assert ws[f"J{5+offset}"].value == a.name
        assert ws[f"K{5+offset}"].value == b.name
    for index in range(6): ItemPurchase.objects.create(classroom=classroom,name=f"物品{index}")
    with pytest.raises(ValueError): export_class_affairs_sheet(classroom,"物品购置")


def test_items_overflow_returns_actionable_error(school):
    classroom = school["classroom"]
    for index in range(6):
        ItemPurchase.objects.create(classroom=classroom, name=f"项目{index}")
    response = as_user(school["admin"]).get(f"/api/classes/{classroom.pk}/class-affairs/exports/物品购置/")
    assert response.status_code == 400
    assert "5" in response.json()["message"]


def test_room_occupancy_leadership_and_schedule(school):
    client = as_user(school["admin"])
    base = f"/api/classes/{school['classroom'].pk}/class-affairs/"
    rooms, beds = base + "dorm-rooms/", base + "dorm-beds/"
    student, other = str(school["a1"].pk), str(school["a2"].pk)
    fmt = {"content_type": "application/json"}
    new = client.post(rooms, {"room": " d508 "}, **fmt)
    assert new.status_code == 201 and new.json()["room"] == "D508"
    assert not DormBed.objects.exists()
    url = rooms + new.json()["id"] + "/"
    assert client.post(rooms, {"room": "D508"}, **fmt).status_code == 400
    assert client.post(beds, {"room": "D508", "bed_label": "13"}, **fmt).status_code == 400
    bed = client.post(beds, {"room": "D508", "bed_label": "2", "upper": False, "student": student}, **fmt)
    assert bed.status_code == 201 and bed.json()["upper"] is True
    assert "building" not in bed.json() and "duty_group" not in bed.json()
    assert client.delete(url, {"version": 1}, **fmt).status_code == 400
    assert client.patch(url, {"leader": str(school["outsider"].pk), "version": 1}, **fmt).status_code == 400
    assert client.patch(url, {"duty_a": ["one"], "version": 1}, **fmt).status_code == 400
    data = {
        "leader": student, "housekeeping_leader": student, "version": 1,
        "duty_groups": "按周轮换", "duty_a": ["甲", "", "", "", "", "轮流"],
        "cleaning": ["全体", "", "", "", "", "=原样文字"],
    }
    result = client.patch(url, data, **fmt)
    assert result.status_code == 200, result.json()
    resp = client.get(base + "exports/D508宿舍/")
    sheet = load_workbook(io.BytesIO(response_bytes(resp)))["D508宿舍"]
    assert sheet["C11"].value == "测试学生甲"
    assert "测试学生甲" in sheet["A2"].value and "测试学生甲" in sheet["A3"].value
    assert "按周轮换" in sheet["A4"].value
    assert sheet["B16"].value == "甲" and sheet["G16"].value == "轮流"
    assert sheet["C16"].value is None and sheet["G17"].value is None
    assert sheet["B20"].value == "全体" and sheet["G20"].data_type == "s"
    bed_url = beds + bed.json()["id"] + "/"
    assert client.patch(bed_url, {"student": other, "version": 1}, **fmt).status_code == 200
    room = client.get(url).json()
    assert room["leader"] is None and room["housekeeping_leader"] is None
    assert room["duty_a"] == data["duty_a"] and room["cleaning"] == data["cleaning"]
    assert client.patch(url, {"version": 2, "room": "D509"}, **fmt).status_code == 409
    assert client.delete(bed_url, {"version": 2}, **fmt).status_code == 204
    assert client.get(url).json()["duty_groups"] == "按周轮换"
    assert client.delete(url, {"version": room["version"]}, **fmt).status_code == 204


def test_course_axis_uses_actual_times(school):
    from apps.classaffairs.exports import export_class_affairs_sheet

    classroom = school["classroom"]
    for day in (1, 2):
        CourseEntry.objects.create(classroom=classroom, period="1", weekday=day,
                                   subject="美术", start_time="08:10", end_time="08:50")
    sheet = load_workbook(export_class_affairs_sheet(classroom, "课程表X1")).active
    assert sheet["B5"].value == "1\n08:10-08:50"
    assert sheet["D5"].value == sheet["E5"].value == "美术"
    CourseEntry.objects.create(classroom=classroom, period="1", weekday=3,
                               subject="数学", start_time="08:20", end_time="09:00")
    sheet = load_workbook(export_class_affairs_sheet(classroom, "课程表X1")).active
    assert "08:10-08:50" in sheet["D5"].value
    assert "08:20-09:00" in sheet["F5"].value


def test_dorm_export_wraps_long_arrangements_without_changing_columns(school):
    from apps.classaffairs.models import DormRoom
    from apps.classaffairs.exports import export_class_affairs_sheet, TEMPLATE_PATH
    classroom = school["classroom"]
    room = DormRoom.objects.create(
        classroom=classroom, room="D509", duty_groups="第一组\n第二组\n第三组",
        duty_a=["虚构同学甲、虚构同学乙、虚构同学丙", "", "", "", "", ""],
        duty_b=["共同清洁\n轮流检查\n整理工具", "", "", "", "", ""],
        cleaning=["虚构同学丁、虚构同学戊、虚构同学己", "", "", "", "", ""],
    )
    original = load_workbook(TEMPLATE_PATH)["D507"]
    sheet = load_workbook(export_class_affairs_sheet(classroom, "D509宿舍")).active
    for row in [4, 16, 17, 20]:
        baseline = original.row_dimensions[row].height or original.sheet_format.defaultRowHeight
        assert sheet.row_dimensions[row].height > baseline
    assert sheet["B16"].value == room.duty_a[0]
    assert sheet["B20"].value == room.cleaning[0]
    for column in "BCDEFG":
        assert sheet.column_dimensions[column].width == original.column_dimensions[column].width
    assert sheet.page_setup.orientation == original.page_setup.orientation
    room.duty_groups = "\n".join(["轮值"] * 80)
    room.save()
    with pytest.raises(ValueError, match="显示容量"):
        export_class_affairs_sheet(classroom, "D509宿舍")


def test_room_leaders_can_be_any_class_student_without_changing_beds(school):
    from apps.classaffairs.models import DormRoom
    admin = as_user(school["admin"])
    viewer = as_user(school["viewer"])
    base = f"/api/classes/{school['classroom'].pk}/class-affairs/"
    fmt = {"content_type": "application/json"}
    created = admin.post(base + "dorm-rooms/", {
        "room": "D507", "leader": str(school["a1"].pk),
        "housekeeping_leader": str(school["a2"].pk),
    }, **fmt)
    assert created.status_code == 201, created.content
    url = base + "dorm-rooms/" + created.json()["id"] + "/"
    assert not DormBed.objects.exists()
    room = DormRoom.objects.get(pk=created.json()["id"])
    assert room.leader_id == school["a1"].pk and room.housekeeping_leader_id == school["a2"].pk
    bed = DormBed.objects.create(classroom=school["classroom"], dorm=room, bed_label="1", student=school["a2"])
    beds_before = list(DormBed.objects.values())
    for field in ["leader", "housekeeping_leader"]:
        denied = admin.patch(url, {field: str(school["outsider"].pk), "version": 1}, **fmt)
        assert denied.status_code == 400
    assert viewer.patch(url, {"leader": str(school["a1"].pk), "version": 1}, **fmt).status_code == 403
    updated = admin.patch(url, {"housekeeping_leader": str(school["a1"].pk), "version": 1}, **fmt)
    assert updated.status_code == 200
    assert list(DormBed.objects.values()) == beds_before
    sheet = load_workbook(io.BytesIO(response_bytes(admin.get(base + "exports/D507宿舍/"))))["D507宿舍"]
    assert school["a1"].name in sheet["A2"].value and school["a1"].name in sheet["A3"].value
    assert sheet["C12"].value == school["a2"].name
    assert admin.patch(url, {"leader": None, "version": 1}, **fmt).status_code == 409
    school["classroom"].archived = True
    school["classroom"].save()
    assert admin.patch(url, {"leader": None, "version": 2}, **fmt).status_code == 400
    assert list(DormBed.objects.values()) == beds_before
