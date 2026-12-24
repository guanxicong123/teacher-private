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
    assert viewer.get(f"{base}roles/").status_code == 403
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

    assert viewer.get(f"{base}exports/值日表x2/").status_code == 403
    assert admin.get(f"{base}exports/不存在/").status_code == 404
