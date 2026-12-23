import pytest
from django.core.cache import cache
from django.test import Client

from apps.accounts.models import User
from apps.classes.models import Classroom
from apps.students.models import Student

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def clear_throttles():
    cache.clear()


@pytest.fixture
def school():
    admin = User.objects.create_user(
        "teacher", password="Admin-Sample-629!", role="SUPER_ADMIN"
    )
    viewer = User.objects.create_user("viewer", password="Viewer-Sample-852!", role="USER")
    first = Classroom.objects.create(name="一班")
    second = Classroom.objects.create(name="二班")
    return {"admin": admin, "viewer": viewer, "first": first, "second": second}


def as_user(user):
    client = Client()
    client.force_login(user)
    return client


def collection(classroom):
    return f"/api/classes/{classroom.pk}/students/"


def detail(classroom, student):
    return f"{collection(classroom)}{student.pk}/"


def test_student_crud_role_filtering_and_versions(school):
    admin = as_user(school["admin"])
    classroom = school["first"]
    created = admin.post(
        collection(classroom),
        {
            "student_number": "00123",
            "name": "张三",
            "boarding": "BOARDING",
            "snack_marker": True,
        },
        content_type="application/json",
    )
    assert created.status_code == 201
    data = created.json()
    assert data["student_number"] == "00123"
    assert data["name"] == "张三"
    assert data["boarding"] == "BOARDING"
    assert data["snack_marker"] is True
    assert data["classroom"] == str(classroom.pk)
    assert data["version"] == 1
    student = Student.objects.get(pk=data["id"])
    url = detail(classroom, student)

    listing = admin.get(collection(classroom)).json()
    assert listing["count"] == 1
    assert listing["results"][0]["id"] == data["id"]
    assert admin.get(url).json()["student_number"] == "00123"

    viewer = as_user(school["viewer"])
    public_listing = viewer.get(collection(classroom))
    assert public_listing.status_code == 200
    assert public_listing.json()["results"][0] == {
        "id": data["id"],
        "classroom": str(classroom.pk),
        "student_number": "00123",
        "name": "张三",
        "boarding": "BOARDING",
    }
    public_detail = viewer.get(url)
    assert set(public_detail.json()) == {
        "id",
        "classroom",
        "student_number",
        "name",
        "boarding",
    }
    assert "snack_marker" not in public_detail.content.decode()

    for method, payload in [
        ("post", {"student_number": "009", "name": "越权"}),
        ("patch", {"name": "越权", "version": 1}),
        ("delete", {"version": 1}),
    ]:
        target = collection(classroom) if method == "post" else url
        response = getattr(viewer, method)(
            target, payload, content_type="application/json"
        )
        assert response.status_code == 403

    changed = admin.patch(
        url,
        {"name": "张三丰", "snack_marker": False, "version": 1},
        content_type="application/json",
    )
    assert changed.status_code == 200
    assert changed.json()["name"] == "张三丰"
    assert changed.json()["snack_marker"] is False
    assert changed.json()["version"] == 2
    assert (
        admin.patch(
            url, {"name": "过期修改", "version": 1}, content_type="application/json"
        ).status_code
        == 409
    )
    assert (
        admin.patch(
            url, {"name": "缺少版本"}, content_type="application/json"
        ).status_code
        == 400
    )
    assert (
        admin.delete(
            url, {"version": 1}, content_type="application/json"
        ).status_code
        == 409
    )
    assert (
        admin.delete(
            url, {"version": 2}, content_type="application/json"
        ).status_code
        == 204
    )
    assert admin.get(url).status_code == 404


def test_student_number_unique_within_class_but_reusable_across_classes(school):
    admin = as_user(school["admin"])
    first, second = school["first"], school["second"]

    first_student = admin.post(
        collection(first),
        {"student_number": "001", "name": "张三", "boarding": "DAY"},
        content_type="application/json",
    )
    assert first_student.status_code == 201
    assert first_student.json()["student_number"] == "001"
    second_student = admin.post(
        collection(first),
        {"student_number": "002", "name": "张三", "boarding": "BOARDING"},
        content_type="application/json",
    )
    assert second_student.status_code == 201
    trimmed = admin.post(
        collection(first),
        {"student_number": " 003 ", "name": "李四", "boarding": "DAY"},
        content_type="application/json",
    )
    assert trimmed.status_code == 201
    assert trimmed.json()["student_number"] == "003"
    half_day = admin.post(
        collection(first),
        {"student_number": "004", "name": "王五", "boarding": "HALF_DAY"},
        content_type="application/json",
    )
    assert half_day.status_code == 201
    assert half_day.json()["boarding"] == "HALF_DAY"

    duplicate = admin.post(
        collection(first),
        {"student_number": "001", "name": "另一位同学"},
        content_type="application/json",
    )
    assert duplicate.status_code == 400
    assert "student_number" in duplicate.json()["errors"]

    cross_class = admin.post(
        collection(second),
        {"student_number": "001", "name": "二班同号", "boarding": "DAY"},
        content_type="application/json",
    )
    assert cross_class.status_code == 201
    assert cross_class.json()["student_number"] == "001"

    second_id = second_student.json()["id"]
    conflicting_patch = admin.patch(
        f"{collection(first)}{second_id}/",
        {"student_number": "001", "version": 1},
        content_type="application/json",
    )
    assert conflicting_patch.status_code == 400
    assert "student_number" in conflicting_patch.json()["errors"]

    by_name = admin.get(collection(first), {"search": "张"}).json()
    assert by_name["count"] == 2
    by_number = admin.get(collection(first), {"search": "003"}).json()
    assert by_number["count"] == 1
    assert by_number["results"][0]["name"] == "李四"
    assert admin.get(collection(second), {"search": "003"}).json()["count"] == 0


def test_cross_class_student_access_is_not_found(school):
    admin = as_user(school["admin"])
    first, second = school["first"], school["second"]
    student = Student.objects.create(
        classroom=first, student_number="001", name="张三", boarding="DAY"
    )
    wrong_collection = collection(second)
    wrong_detail = detail(second, student)

    assert admin.get(wrong_collection).json()["count"] == 0
    assert admin.get(wrong_detail).status_code == 404
    assert (
        admin.patch(
            wrong_detail,
            {"name": "跨班修改", "version": 1},
            content_type="application/json",
        ).status_code
        == 404
    )
    assert (
        admin.delete(
            wrong_detail, {"version": 1}, content_type="application/json"
        ).status_code
        == 404
    )
    student.refresh_from_db()
    assert student.name == "张三"

    viewer = as_user(school["viewer"])
    assert viewer.get(wrong_detail).status_code == 404


def test_archived_class_blocks_student_writes_but_allows_reads(school):
    admin = as_user(school["admin"])
    classroom = school["first"]
    student = Student.objects.create(
        classroom=classroom, student_number="001", name="张三", boarding="DAY"
    )
    classroom.archived = True
    classroom.save(update_fields=["archived"])
    url = detail(classroom, student)

    assert admin.get(collection(classroom)).json()["count"] == 1
    assert admin.get(url).status_code == 200
    created = admin.post(
        collection(classroom),
        {"student_number": "002", "name": "李四"},
        content_type="application/json",
    )
    assert created.status_code == 400
    assert "已归档" in created.json()["message"]
    assert (
        admin.patch(
            url, {"name": "归档期修改", "version": 1}, content_type="application/json"
        ).status_code
        == 400
    )
    assert (
        admin.delete(
            url, {"version": 1}, content_type="application/json"
        ).status_code
        == 400
    )
    assert Student.objects.filter(classroom=classroom).count() == 1
    student.refresh_from_db()
    assert student.name == "张三"


def test_student_input_validation(school):
    admin = as_user(school["admin"])
    url = collection(school["first"])
    for payload in [
        {"student_number": "   ", "name": "张三"},
        {"student_number": "001", "name": "   "},
        {"student_number": "001", "name": "张三", "boarding": "UNKNOWN"},
        {"student_number": "001", "name": "张三", "snack_marker": "不确定"},
    ]:
        response = admin.post(url, payload, content_type="application/json")
        assert response.status_code == 400, (payload, response.json())
    assert Student.objects.count() == 0
    assert Client().get(url).status_code == 401
    assert Client().post(url, {"student_number": "001", "name": "未登录"}).status_code == 401


def test_class_delete_reports_student_impact_and_requires_removal(school):
    admin = as_user(school["admin"])
    viewer = as_user(school["viewer"])
    classroom = school["first"]
    first = Student.objects.create(
        classroom=classroom, student_number="001", name="张三", boarding="DAY"
    )
    Student.objects.create(
        classroom=classroom, student_number="002", name="李四", boarding="BOARDING"
    )
    class_url = f"/api/classes/{classroom.pk}/"

    assert admin.get(class_url).json()["student_count"] == 2
    assert "student_count" not in viewer.get(class_url).json()
    blocked = admin.delete(
        class_url, {"version": classroom.version}, content_type="application/json"
    )
    assert blocked.status_code == 409
    assert "2 名学生" in blocked.json()["message"]
    assert Classroom.objects.filter(pk=classroom.pk).exists()
    assert Student.objects.filter(classroom=classroom).count() == 2

    assert (
        admin.delete(
            detail(classroom, first), {"version": 1}, content_type="application/json"
        ).status_code
        == 204
    )
    blocked = admin.delete(
        class_url, {"version": classroom.version}, content_type="application/json"
    )
    assert blocked.status_code == 409
    assert "1 名学生" in blocked.json()["message"]

    Student.objects.filter(classroom=classroom).delete()
    assert (
        admin.delete(
            class_url, {"version": classroom.version}, content_type="application/json"
        ).status_code
        == 204
    )
    assert not Classroom.objects.filter(pk=classroom.pk).exists()
