import pytest
from django.core.cache import cache
from django.test import Client

from apps.accounts.models import User
from apps.classes.models import Classroom
from apps.parentinfo.models import ParentCollectionBatch, ParentCollectionResponse
from apps.students.models import Student

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def clear_throttles():
    cache.clear()


@pytest.fixture
def school():
    admin = User.objects.create_user(
        "parent_teacher", password="Admin-Sample-629!", role="SUPER_ADMIN"
    )
    viewer = User.objects.create_user(
        "parent_viewer", password="Viewer-Sample-852!", role="USER"
    )
    classroom = Classroom.objects.create(name="家长信息测试班")
    other = Classroom.objects.create(name="家长信息外班")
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


def batch_payload(**overrides):
    payload = {"name": "2026 新生信息收集", "scenario": "新生综合实践教育"}
    payload.update(overrides)
    return payload


def create_batch(client, classroom, **overrides):
    response = client.post(
        f"/api/classes/{classroom.pk}/parent-collections/",
        batch_payload(**overrides),
        content_type="application/json",
    )
    assert response.status_code == 201, response.json()
    return response.json()


def response_payload(**overrides):
    payload = {
        "source_sequence": "1",
        "fill_person": "测试家长",
        "gender": "女",
        "id_number": "440000201401010001",
        "birth_date_text": "2014.01.01",
        "registered_address": "测试户籍地址",
        "current_address": "测试现居住地址",
        "community": "测试社区",
        "father_name": "测试父亲",
        "father_phone": "13800000000",
        "mother_name": "测试母亲",
        "mother_phone": "13900000000",
        "primary_school_committee_experience": "否",
        "committee_willingness": "否",
        "allergy_history": "无",
        "physical_restriction": "无",
        "activity_eligible": "是",
        "recent_infectious_disease": "否",
        "family_structure": "完整家庭",
        "only_child": "否",
        "psychological_diagnosis": "无",
        "psychological_follow_up": "不需要",
        "nickname": "测试昵称",
        "filled_at_source": "2026-08-27 12:00",
        "last_updated_source": "",
    }
    payload.update(overrides)
    return payload


def test_parent_collection_batch_crud_version_and_permissions(school):
    admin = as_user(school["admin"])
    viewer = as_user(school["viewer"])
    classroom = school["classroom"]
    base = f"/api/classes/{classroom.pk}/parent-collections/"
    batch = create_batch(admin, classroom)
    assert batch["classroom"] == str(classroom.pk)
    assert batch["response_count"] == 0
    listing = admin.get(base)
    assert listing.status_code == 200 and listing.json()["results"][0]["id"] == batch["id"]
    duplicate = admin.post(
        base, batch_payload(), content_type="application/json"
    )
    assert duplicate.status_code == 400
    edited = admin.patch(
        f"{base}{batch['id']}/",
        {"name": "改名后的批次", "version": 1},
        content_type="application/json",
    )
    assert edited.status_code == 200 and edited.json()["version"] == 2
    stale = admin.patch(
        f"{base}{batch['id']}/",
        {"name": "再次改名", "version": 1},
        content_type="application/json",
    )
    assert stale.status_code == 409
    assert viewer.get(base).status_code == 403
    assert viewer.post(base, batch_payload(), content_type="application/json").status_code == 403


def test_parent_collection_response_upsert_and_filters(school):
    admin = as_user(school["admin"])
    viewer = as_user(school["viewer"])
    classroom = school["classroom"]
    a1 = school["a1"]
    batch = create_batch(admin, classroom)
    responses_url = f"/api/classes/{classroom.pk}/parent-collections/{batch['id']}/responses/"
    detail_url = f"{responses_url}{a1.pk}/"
    created = admin.put(
        detail_url, response_payload(), content_type="application/json"
    )
    assert created.status_code == 201, created.json()
    body = created.json()
    assert body["student"] == str(a1.pk)
    assert body["student_detail"]["name"] == "测试学生甲"
    assert body["gender"] == "女"
    assert body["psychological_diagnosis"] == "无"
    listing = admin.get(responses_url)
    assert listing.status_code == 200 and listing.json()["count"] == 1
    assert admin.get(f"{responses_url}?gender=女").json()["count"] == 1
    assert admin.get(f"{responses_url}?gender=男").json()["count"] == 0
    assert admin.get(f"{responses_url}?search=测试学生甲").json()["count"] == 1
    second = admin.put(
        f"{responses_url}{school['a2'].pk}/",
        response_payload(psychological_follow_up="需要"),
        content_type="application/json",
    )
    assert second.status_code == 201, second.json()
    needs = admin.get(
        responses_url, {"psychological_follow_up": "需要"}
    ).json()
    not_needs = admin.get(
        responses_url, {"psychological_follow_up": "不需要"}
    ).json()
    assert needs["count"] == 1
    assert needs["results"][0]["student"] == str(school["a2"].pk)
    assert not_needs["count"] == 1
    assert not_needs["results"][0]["student"] == str(a1.pk)
    updated = admin.put(
        detail_url,
        {**response_payload(), "gender": "男", "version": 1},
        content_type="application/json",
    )
    assert updated.status_code == 200 and updated.json()["gender"] == "男"
    assert updated.json()["version"] == 2
    stale = admin.put(
        detail_url, response_payload(version=1), content_type="application/json"
    )
    assert stale.status_code == 409
    assert viewer.get(responses_url).status_code == 403
    assert viewer.put(
        detail_url, response_payload(), content_type="application/json"
    ).status_code == 403


def test_parent_collection_import_is_idempotent_and_cross_class_blocked(school):
    admin = as_user(school["admin"])
    classroom = school["classroom"]
    other = school["other"]
    a1, a2 = school["a1"], school["a2"]
    outsider = school["outsider"]
    batch = create_batch(admin, classroom)
    import_url = f"/api/classes/{classroom.pk}/parent-collections/{batch['id']}/responses/import/"
    items = [
        {**response_payload(), "student_number": "001"},
        {**response_payload(), "student_number": "002", "gender": "男"},
    ]
    first = admin.post(
        import_url, {"items": items}, content_type="application/json"
    )
    assert first.status_code == 200, first.json()
    assert first.json()["created"] == 2 and first.json()["unchanged"] == 0
    second = admin.post(
        import_url, {"items": items}, content_type="application/json"
    )
    assert second.status_code == 200, second.json()
    assert second.json()["created"] == 0 and second.json()["unchanged"] == 2
    assert ParentCollectionResponse.objects.filter(batch_id=batch["id"]).count() == 2
    bad_batch = create_batch(admin, other)
    cross = admin.post(
        f"/api/classes/{classroom.pk}/parent-collections/{bad_batch['id']}/responses/import/",
        {"items": [{"student_number": "001"}]},
        content_type="application/json",
    )
    assert cross.status_code == 404
    foreign_student = admin.post(
        import_url,
        {"items": [{"student_number": "001", "student_id": str(outsider.pk)}]},
        content_type="application/json",
    )
    assert foreign_student.status_code == 200
    assert foreign_student.json()["errors"] and foreign_student.json()["created"] == 0


def test_parent_collection_archived_read_only(school):
    admin = as_user(school["admin"])
    classroom = school["classroom"]
    batch = create_batch(admin, classroom)
    classroom.archived = True
    classroom.save(update_fields=["archived"])
    base = f"/api/classes/{classroom.pk}/parent-collections/"
    assert admin.get(base).status_code == 200
    assert admin.post(base, batch_payload(), content_type="application/json").status_code == 400
    assert admin.patch(
        f"{base}{batch['id']}/", {"name": "归档改", "version": 1}, content_type="application/json"
    ).status_code == 400
    assert admin.delete(
        f"{base}{batch['id']}/", {"version": 1}, content_type="application/json"
    ).status_code == 400
