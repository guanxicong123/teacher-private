from datetime import date, timedelta

import pytest
from django.core.cache import cache
from django.test import Client
from django.utils import timezone

from apps.accounts.models import User
from apps.classes.models import Classroom
from apps.events.models import Event, EventNotification, EventRecord, EventTodo
from apps.students.models import Student

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def clear_throttles():
    cache.clear()


@pytest.fixture
def school():
    admin = User.objects.create_user(
        "event_teacher", password="Admin-Sample-629!", role="SUPER_ADMIN"
    )
    viewer = User.objects.create_user(
        "event_viewer", password="Viewer-Sample-852!", role="USER"
    )
    first = Classroom.objects.create(name="事件一班")
    second = Classroom.objects.create(name="事件二班")
    a1 = Student.objects.create(
        classroom=first, student_number="001", name="甲同学", boarding="DAY"
    )
    a2 = Student.objects.create(
        classroom=first, student_number="002", name="乙同学", boarding="BOARDING"
    )
    b1 = Student.objects.create(
        classroom=second, student_number="001", name="甲同学", boarding="HALF_DAY"
    )
    return {
        "admin": admin,
        "viewer": viewer,
        "first": first,
        "second": second,
        "a1": a1,
        "a2": a2,
        "b1": b1,
    }


def as_user(user):
    client = Client()
    client.force_login(user)
    return client


def event_payload(students, **overrides):
    payload = {
        "title": "测试事件",
        "occurrence_date": "2026-12-01",
        "date_unknown": False,
        "occurrence_period": "AM",
        "event_type": "STUDENT_CONFLICT",
        "description": "已记录的基本情况",
        "location": "教室",
        "source": "学生本人",
        "needs_follow_up": True,
        "student_ids": [str(student.pk) for student in students],
    }
    payload.update(overrides)
    return payload


def create_event(client, classroom, students, **overrides):
    return client.post(
        f"/api/classes/{classroom.pk}/events/",
        event_payload(students, **overrides),
        content_type="application/json",
    )


def event_path(classroom, event):
    return f"/api/classes/{classroom.pk}/events/{event['id']}/"


def test_event_number_resets_per_class_per_day(school, monkeypatch):
    admin = as_user(school["admin"])
    first, second = school["first"], school["second"]
    a1, a2, b1 = school["a1"], school["a2"], school["b1"]

    monkeypatch.setattr(
        "apps.events.models.timezone.localdate", lambda: date(2026, 12, 23)
    )
    created = create_event(admin, first, [a1, a2])
    assert created.status_code == 201, created.json()
    assert created.json()["event_number"] == "20261223-001"
    assert created.json()["classroom"] == str(first.pk)
    assert {item["id"] for item in created.json()["students"]} == {
        str(a1.pk),
        str(a2.pk),
    }
    second_first = create_event(admin, first, [a1], title="第二件")
    assert second_first.status_code == 201
    assert second_first.json()["event_number"] == "20261223-002"
    other_class = create_event(admin, second, [b1])
    assert other_class.status_code == 201
    assert other_class.json()["event_number"] == "20261223-001"

    monkeypatch.setattr(
        "apps.events.models.timezone.localdate", lambda: date(2026, 12, 24)
    )
    next_day = create_event(admin, first, [a1], title="次日事件")
    assert next_day.status_code == 201
    assert next_day.json()["event_number"] == "20261224-001"

    event = created.json()
    edited = admin.patch(
        event_path(first, event),
        {"title": "改标题不改号", "version": 1},
        content_type="application/json",
    )
    assert edited.status_code == 200
    assert edited.json()["event_number"] == "20261223-001"


def test_event_date_unknown_periods_and_validation(school):
    admin = as_user(school["admin"])
    classroom, a1 = school["first"], school["a1"]

    unknown = create_event(
        admin,
        classroom,
        [a1],
        occurrence_date=None,
        date_unknown=True,
        occurrence_period="UNKNOWN",
    )
    assert unknown.status_code == 201, unknown.json()
    assert unknown.json()["occurrence_date"] is None
    assert unknown.json()["date_unknown"] is True
    assert unknown.json()["occurrence_period_display"] == "时间不详"

    cleared = create_event(
        admin,
        classroom,
        [a1],
        occurrence_date="2026-12-01",
        date_unknown=True,
    )
    assert cleared.status_code == 201
    assert cleared.json()["occurrence_date"] is None

    missing_date = create_event(
        admin,
        classroom,
        [a1],
        occurrence_date=None,
        date_unknown=False,
    )
    assert missing_date.status_code == 400
    assert "occurrence_date" in missing_date.json()["errors"]

    no_students = admin.post(
        f"/api/classes/{classroom.pk}/events/",
        event_payload([]),
        content_type="application/json",
    )
    assert no_students.status_code == 400
    assert "student_ids" in no_students.json()["errors"]

    bad_student = create_event(admin, classroom, [school["b1"]])
    assert bad_student.status_code == 400
    assert "student_ids" in bad_student.json()["errors"]

    invalid_type = create_event(admin, classroom, [a1], event_type="NOT_A_TYPE")
    assert invalid_type.status_code == 400
    assert "event_type" in invalid_type.json()["errors"]
    invalid_period = create_event(admin, classroom, [a1], occurrence_period="NOON")
    assert invalid_period.status_code == 400


def test_event_access_roles_and_cross_class_isolation(school):
    admin = as_user(school["admin"])
    viewer = as_user(school["viewer"])
    first, second = school["first"], school["second"]
    a1, a2 = school["a1"], school["a2"]
    created = create_event(admin, first, [a1, a2])
    event = created.json()
    url = event_path(first, event)
    other_url = f"/api/classes/{second.pk}/events/{event['id']}/"

    listing = admin.get(f"/api/classes/{first.pk}/events/")
    assert listing.status_code == 200 and listing.json()["count"] == 1
    assert listing.json()["results"][0]["id"] == event["id"]
    assert admin.get(url).status_code == 200
    assert admin.get(other_url).status_code == 404
    assert (
        admin.get(f"/api/classes/{second.pk}/events/").json()["count"] == 0
    )
    assert (
        admin.patch(
            other_url, {"title": "跨班修改", "version": 1}, content_type="application/json"
        ).status_code
        == 404
    )

    for path in [
        f"/api/classes/{first.pk}/events/",
        url,
        f"/api/classes/{first.pk}/todos/",
        f"/api/classes/{first.pk}/students/{a1.pk}/events/",
    ]:
        assert viewer.get(path).status_code == 403
    assert (
        viewer.post(
            f"/api/classes/{first.pk}/events/",
            event_payload([a1]),
            content_type="application/json",
        ).status_code
        == 403
    )
    assert Client().get(f"/api/classes/{first.pk}/events/").status_code == 401


def test_event_edit_close_reopen_and_edit_after_close(school):
    admin = as_user(school["admin"])
    classroom, a1, a2 = school["first"], school["a1"], school["a2"]
    event = create_event(admin, classroom, [a1, a2]).json()
    url = event_path(classroom, event)
    number = event["event_number"]

    changed = admin.patch(
        url,
        {"title": "已修改标题", "version": 1},
        content_type="application/json",
    )
    assert changed.status_code == 200 and changed.json()["version"] == 2
    assert changed.json()["event_number"] == number
    stale = admin.patch(
        url, {"title": "过期修改", "version": 1}, content_type="application/json"
    )
    assert stale.status_code == 409
    missing = admin.patch(
        url, {"title": "缺版本"}, content_type="application/json"
    )
    assert missing.status_code == 400

    todo = admin.post(
        f"{url}todos/",
        {"title": "尚未完成的待办"},
        content_type="application/json",
    )
    assert todo.status_code == 201
    closed = admin.post(
        f"{url}close/",
        {"version": 2, "outcome": "已和家长沟通，学生情绪稳定"},
        content_type="application/json",
    )
    assert closed.status_code == 200, closed.json()
    assert closed.json()["status"] == "CLOSED"
    assert closed.json()["outcome"] == "已和家长沟通，学生情绪稳定"
    assert closed.json()["closed_at"] is not None
    assert closed.json()["open_todo_count"] == 1
    assert closed.json()["todos"][0]["is_done"] is False
    assert closed.json()["event_number"] == number
    assert (
        admin.post(f"{url}close/", {"version": 3}, content_type="application/json").status_code
        == 400
    )

    edited_after_close = admin.patch(
        url,
        {"title": "结案后更正", "version": 3},
        content_type="application/json",
    )
    assert edited_after_close.status_code == 200
    assert edited_after_close.json()["status"] == "CLOSED"
    assert edited_after_close.json()["version"] == 4
    assert edited_after_close.json()["event_number"] == number

    reopened = admin.post(
        f"{url}reopen/", {"version": 4}, content_type="application/json"
    )
    assert reopened.status_code == 200
    assert reopened.json()["status"] == "OPEN"
    assert reopened.json()["closed_at"] is None
    assert reopened.json()["open_todo_count"] == 1
    assert reopened.json()["event_number"] == number


def test_event_participants_shared_and_student_delete_protected(school):
    admin = as_user(school["admin"])
    classroom, a1, a2 = school["first"], school["a1"], school["a2"]
    event = create_event(admin, classroom, [a1, a2]).json()
    assert {item["id"] for item in event["students"]} == {str(a1.pk), str(a2.pk)}

    history_a1 = admin.get(
        f"/api/classes/{classroom.pk}/students/{a1.pk}/events/"
    ).json()
    history_a2 = admin.get(
        f"/api/classes/{classroom.pk}/students/{a2.pk}/events/"
    ).json()
    assert [item["id"] for item in history_a1["events"]] == [event["id"]]
    assert [item["id"] for item in history_a2["events"]] == [event["id"]]
    assert history_a1["stats"]["event_count"] == 1

    blocked_student = admin.delete(
        f"/api/classes/{classroom.pk}/students/{a1.pk}/",
        {"version": 1},
        content_type="application/json",
    )
    assert blocked_student.status_code == 409
    assert "事件" in blocked_student.json()["message"]

    created_notification = admin.post(
        f"{event_path(classroom, event)}notifications/",
        {"student": str(a2.pk), "relation": "MOTHER", "state": "PENDING"},
        content_type="application/json",
    )
    assert created_notification.status_code == 201
    remove_used = admin.patch(
        event_path(classroom, event),
        {"student_ids": [str(a1.pk)], "version": 1},
        content_type="application/json",
    )
    assert remove_used.status_code == 400
    assert "student_ids" in remove_used.json()["errors"]


def test_record_timeline_order_crud_and_after_close_edit(school):
    admin = as_user(school["admin"])
    classroom, a1, a2 = school["first"], school["a1"], school["a2"]
    event = create_event(admin, classroom, [a1, a2]).json()
    url = event_path(classroom, event)
    records_url = f"{url}records/"

    def add(record_type, actual_date, period, content, students=None, **extra):
        payload = {
            "record_type": record_type,
            "actual_date": actual_date,
            "date_unknown": actual_date is None,
            "period": period,
            "content": content,
            "students": [str(student.pk) for student in (students or [])],
            **extra,
        }
        return admin.post(records_url, payload, content_type="application/json")

    morning = add("STUDENT_TALK", "2026-12-01", "AM", "上午谈话", [a1], location="教室")
    assert morning.status_code == 201, morning.json()
    assert morning.json()["record_type_display"] == "学生谈话"
    afternoon = add("PARENT_COMMUNICATION", "2026-12-01", "PM", "下午联系家长", [a1], channel="电话")
    evening = add("SCHOOL_REPORT", "2026-12-01", "EVENING", "晚上汇报")
    unknown_period = add("SUPPLEMENT", "2026-12-01", "UNKNOWN", "时段不详补充")
    next_day = add("FOLLOW_UP", "2026-12-02", "AM", "次日回访", [a1], feedback="情绪稳定")
    unknown_date = add("STUDENT_TALK", None, "UNKNOWN", "日期待核实谈话", [a1])
    assert all(
        item.status_code == 201
        for item in [afternoon, evening, unknown_period, next_day, unknown_date]
    )

    detail = admin.get(url).json()
    ids = [item["id"] for item in detail["records"]]
    assert ids == [
        morning.json()["id"],
        afternoon.json()["id"],
        evening.json()["id"],
        unknown_period.json()["id"],
        next_day.json()["id"],
        unknown_date.json()["id"],
    ]
    assert detail["record_count"] == 6
    assert detail["latest_record"]["id"] == unknown_date.json()["id"]

    record_url = f"{records_url}{morning.json()['id']}/"
    changed = admin.patch(
        record_url,
        {"content": "更正后的谈话内容", "feedback": "学生愿意配合", "version": 1},
        content_type="application/json",
    )
    assert changed.status_code == 200 and changed.json()["version"] == 2
    assert (
        admin.patch(
            record_url, {"content": "过期", "version": 1}, content_type="application/json"
        ).status_code
        == 409
    )
    assert (
        admin.patch(
            record_url, {"content": "缺版本"}, content_type="application/json"
        ).status_code
        == 400
    )

    missing_date = admin.post(
        records_url,
        {
            "record_type": "STUDENT_TALK",
            "actual_date": None,
            "date_unknown": False,
            "period": "AM",
            "content": "没有日期且未标记待核实",
        },
        content_type="application/json",
    )
    assert missing_date.status_code == 400
    assert "actual_date" in missing_date.json()["errors"]
    assert add("STUDENT_TALK", "2026-12-03", "AM", "非参与学生", [school["b1"]]).status_code == 400
    missing_content = admin.post(
        records_url,
        {
            "record_type": "STUDENT_TALK",
            "actual_date": "2026-12-03",
            "date_unknown": False,
            "period": "AM",
        },
        content_type="application/json",
    )
    assert missing_content.status_code == 400
    assert "content" in missing_content.json()["errors"]

    closed = admin.post(
        f"{url}close/", {"version": 1}, content_type="application/json"
    )
    assert closed.status_code == 200
    edited_after_close = admin.patch(
        record_url,
        {"content": "结案后改正", "version": 2},
        content_type="application/json",
    )
    assert edited_after_close.status_code == 200
    assert admin.get(url).json()["status"] == "CLOSED"

    assert (
        admin.delete(
            record_url, {"version": 3}, content_type="application/json"
        ).status_code
        == 204
    )
    assert admin.get(record_url).status_code == 404


def test_notifications_are_per_object_and_only_four_states(school):
    admin = as_user(school["admin"])
    classroom, a1, a2 = school["first"], school["a1"], school["a2"]
    event = create_event(admin, classroom, [a1, a2]).json()
    url = event_path(classroom, event)
    notifications_url = f"{url}notifications/"

    father = admin.post(
        notifications_url,
        {"student": str(a1.pk), "relation": "FATHER", "state": "PENDING"},
        content_type="application/json",
    )
    mother = admin.post(
        notifications_url,
        {"student": str(a1.pk), "relation": "MOTHER", "state": "PENDING"},
        content_type="application/json",
    )
    guardian = admin.post(
        notifications_url,
        {"student": str(a2.pk), "relation": "GUARDIAN", "state": "PENDING"},
        content_type="application/json",
    )
    assert father.status_code == mother.status_code == guardian.status_code == 201
    assert father.json()["state_display"] == "待通知"
    assert father.json()["relation_display"] == "父亲"

    father_url = f"{notifications_url}{father.json()['id']}/"
    father_changed = admin.patch(
        father_url,
        {"state": "ATTEMPTED", "content": "电话未接通", "version": 1},
        content_type="application/json",
    )
    assert father_changed.status_code == 200
    assert father_changed.json()["state"] == "ATTEMPTED"
    assert father_changed.json()["content"] == "电话未接通"
    assert father_changed.json()["all_todos_done"] is False

    mother_url = f"{notifications_url}{mother.json()['id']}/"
    mother_deferred = admin.patch(
        mother_url,
        {"state": "DEFERRED", "version": 1},
        content_type="application/json",
    )
    assert mother_deferred.status_code == 200
    assert mother_deferred.json()["state"] == "DEFERRED"
    guardian_url = f"{notifications_url}{guardian.json()['id']}/"
    guardian_notified = admin.patch(
        guardian_url,
        {"state": "NOTIFIED", "content": "家长已回复知晓", "version": 1},
        content_type="application/json",
    )
    assert guardian_notified.status_code == 200
    assert guardian_notified.json()["state"] == "NOTIFIED"

    detail = admin.get(url).json()
    states = {
        item["relation"]: item["state"]
        for item in detail["notifications"]
        if item["student"] == str(a1.pk)
    }
    assert states == {"FATHER": "ATTEMPTED", "MOTHER": "DEFERRED"}
    assert detail["status"] == "OPEN"

    invalid_state = admin.patch(
        father_url,
        {"state": "REPLIED", "version": 2},
        content_type="application/json",
    )
    assert invalid_state.status_code == 400
    assert "state" in invalid_state.json()["errors"]
    invalid_target = admin.post(
        notifications_url,
        {"student": str(school["b1"].pk), "relation": "OTHER"},
        content_type="application/json",
    )
    assert invalid_target.status_code == 400


def test_notification_schedule_creates_and_notified_completes_linked_todo(school):
    admin = as_user(school["admin"])
    classroom, a1 = school["first"], school["a1"]
    event = create_event(admin, classroom, [a1]).json()
    url = event_path(classroom, event)
    created = admin.post(
        f"{url}notifications/",
        {"student": str(a1.pk), "relation": "MOTHER", "state": "PENDING"},
        content_type="application/json",
    )
    assert created.status_code == 201
    assert admin.get(url).json()["todos"] == []
    notification_url = f"{url}notifications/{created.json()['id']}/"
    scheduled = admin.patch(
        notification_url,
        {
            "state": "PENDING",
            "scheduled_date": (timezone.localdate() + timedelta(days=1)).isoformat(),
            "version": 1,
        },
        content_type="application/json",
    )
    assert scheduled.status_code == 200
    assert scheduled.json()["event_remaining_todos"] == 1
    detail = admin.get(url).json()
    assert len(detail["todos"]) == 1
    todo = detail["todos"][0]
    assert todo["notification"] == created.json()["id"]
    assert todo["student"] == str(a1.pk)
    assert todo["is_done"] is False

    # Re-saving an existing schedule must not create duplicate linked todos.
    rescheduled = admin.patch(
        notification_url,
        {
            "scheduled_date": (timezone.localdate() + timedelta(days=2)).isoformat(),
            "version": 2,
        },
        content_type="application/json",
    )
    assert rescheduled.status_code == 200
    assert len(admin.get(url).json()["todos"]) == 1

    notified = admin.patch(
        notification_url,
        {"state": "NOTIFIED", "content": "已联系", "version": 3},
        content_type="application/json",
    )
    assert notified.status_code == 200
    assert notified.json()["state"] == "NOTIFIED"
    assert notified.json()["event_remaining_todos"] == 0
    assert notified.json()["all_todos_done"] is True
    detail = admin.get(url).json()
    assert detail["todos"][0]["is_done"] is True
    assert detail["status"] == "OPEN"


def test_todo_manually_added_without_due_stays_visible_and_last_completion_prompts(school):
    admin = as_user(school["admin"])
    classroom, a1 = school["first"], school["a1"]
    event = create_event(admin, classroom, [a1]).json()
    url = event_path(classroom, event)
    todos_url = f"{url}todos/"
    today = timezone.localdate()

    undated = admin.post(
        todos_url, {"title": "联系家长面谈"}, content_type="application/json"
    )
    assert undated.status_code == 201
    assert undated.json()["due_date"] is None
    today_todo = admin.post(
        todos_url,
        {"title": "今天跟进", "due_date": today.isoformat(), "student": str(a1.pk)},
        content_type="application/json",
    )
    overdue_todo = admin.post(
        todos_url,
        {"title": "已逾期跟进", "due_date": (today - timedelta(days=1)).isoformat()},
        content_type="application/json",
    )
    future_todo = admin.post(
        todos_url,
        {"title": "未来跟进", "due_date": (today + timedelta(days=3)).isoformat()},
        content_type="application/json",
    )
    assert all(
        item.status_code == 201
        for item in [undated, today_todo, overdue_todo, future_todo]
    )

    class_todos = admin.get(f"/api/classes/{classroom.pk}/todos/").json()
    assert class_todos["count"] == 4
    assert admin.get(f"/api/classes/{classroom.pk}/todos/?scope=undated").json()[
        "count"
    ] == 1
    assert admin.get(f"/api/classes/{classroom.pk}/todos/?scope=today").json()[
        "count"
    ] == 1
    assert admin.get(f"/api/classes/{classroom.pk}/todos/?scope=overdue").json()[
        "count"
    ] == 1
    assert admin.get(f"/api/classes/{classroom.pk}/todos/?scope=upcoming").json()[
        "count"
    ] == 1

    def complete(item, expected_remaining, expected_prompt):
        response = admin.patch(
            f"{todos_url}{item.json()['id']}/",
            {"is_done": True, "version": 1},
            content_type="application/json",
        )
        assert response.status_code == 200, response.json()
        assert response.json()["event_remaining_todos"] == expected_remaining
        assert response.json()["all_todos_done"] is expected_prompt
        return response.json()

    complete(undated, 3, False)
    assert admin.get(url).json()["status"] == "OPEN"
    complete(today_todo, 2, False)
    complete(overdue_todo, 1, False)
    final = complete(future_todo, 0, True)
    assert final["is_done"] is True
    assert final["completed_at"] is not None
    detail = admin.get(url).json()
    assert detail["status"] == "OPEN"
    assert detail["open_todo_count"] == 0
    assert detail["todo_count"] == 4

    # Toggling back and forth remains an explicit todo action, never an event close.
    todo_url = f"{todos_url}{future_todo.json()['id']}/"
    reopened_todo = admin.patch(
        todo_url, {"is_done": False, "version": 2}, content_type="application/json"
    )
    assert reopened_todo.status_code == 200
    assert reopened_todo.json()["completed_at"] is None
    assert reopened_todo.json()["all_todos_done"] is False
    closed = admin.post(
        f"{url}close/",
        {"version": 1, "outcome": "已和家长确认，先结束本次跟进"},
        content_type="application/json",
    )
    assert closed.status_code == 200
    assert closed.json()["status"] == "CLOSED"
    assert closed.json()["open_todo_count"] == 1
    assert closed.json()["todos"][0]["is_done"] is False


def test_event_search_filters_and_date_types(school):
    admin = as_user(school["admin"])
    classroom, a1, a2 = school["first"], school["a1"], school["a2"]
    list_url = f"/api/classes/{classroom.pk}/events/"
    ev1 = create_event(
        admin,
        classroom,
        [a1],
        title="十一月课堂纪律",
        occurrence_date="2026-11-10",
        occurrence_period="PM",
        description="描述关键词甲",
        event_type="CLASS_DISCIPLINE",
    ).json()
    ev2 = create_event(
        admin,
        classroom,
        [a2],
        title="日期待核实事项",
        occurrence_date=None,
        date_unknown=True,
        description="另一件事",
        event_type="STUDY_STATUS",
    ).json()
    ev3 = create_event(
        admin,
        classroom,
        [a1, a2],
        title="已经结案的宿舍问题",
        occurrence_date="2026-12-05",
        event_type="DORM_DISCIPLINE",
    ).json()
    admin.post(
        event_path(classroom, ev1) + "close/",
        {"version": 1},
        content_type="application/json",
    )
    r1 = admin.post(
        event_path(classroom, ev1) + "records/",
        {
            "record_type": "STUDENT_TALK",
            "actual_date": "2026-12-08",
            "date_unknown": False,
            "period": "AM",
            "content": "跨月回访关键词乙",
            "students": [str(a1.pk)],
        },
        content_type="application/json",
    )
    r2 = admin.post(
        event_path(classroom, ev1) + "records/",
        {
            "record_type": "STUDENT_TALK",
            "actual_date": "2026-12-09",
            "date_unknown": False,
            "period": "AM",
            "content": "另一条也包含跨月回访关键词乙",
            "students": [str(a1.pk)],
        },
        content_type="application/json",
    )
    assert r1.status_code == r2.status_code == 201
    n = admin.post(
        event_path(classroom, ev1) + "notifications/",
        {
            "student": str(a1.pk),
            "relation": "MOTHER",
            "state": "ATTEMPTED",
            "content": "家长沟通独特词丙",
        },
        content_type="application/json",
    )
    assert n.status_code == 201

    def ids(query):
        response = admin.get(list_url, query)
        assert response.status_code == 200, response.json()
        return [item["id"] for item in response.json()["results"]]

    assert set(ids({"search": "甲同学"})) == {ev1["id"], ev3["id"]}
    assert ids({"search": ev1["event_number"]}) == [ev1["id"]]
    assert set(ids({"search": "跨月回访关键词乙"})) == {ev1["id"]}
    assert ids({"search": "家长沟通独特词丙"}) == [ev1["id"]]
    assert ids({"event_type": "STUDY_STATUS"}) == [ev2["id"]]
    assert ids({"status": "CLOSED"}) == [ev1["id"]]
    assert set(ids({"student": str(a2.pk)})) == {ev2["id"], ev3["id"]}
    assert ids({"occurrence_from": "2026-12-01"}) == [ev3["id"]]
    assert ids({"record_date_from": "2026-12-08", "record_date_to": "2026-12-09"}) == [
        ev1["id"]
    ]
    assert ids({"occurrence_from": "2026-12-01", "occurrence_to": "2026-12-31"}) == [
        ev3["id"]
    ]
    assert ids({"date_unknown": "true"}) == [ev2["id"]]
    invalid = admin.get(list_url, {"occurrence_from": "not-a-date"})
    assert invalid.status_code == 400


def test_student_cross_event_history_only_counts_targeted_and_shared_records(school):
    admin = as_user(school["admin"])
    viewer = as_user(school["viewer"])
    classroom, a1, a2, b1 = (
        school["first"],
        school["a1"],
        school["a2"],
        school["b1"],
    )
    shared_event = create_event(admin, classroom, [a1, a2], title="甲乙共同事件").json()
    other_event = create_event(admin, classroom, [a2], title="只有乙的事件").json()

    def add_record(event, record_type, content, student_ids=None, **extra):
        return admin.post(
            f"/api/classes/{classroom.pk}/events/{event['id']}/records/",
            {
                "record_type": record_type,
                "actual_date": "2026-12-10",
                "date_unknown": False,
                "period": "AM",
                "content": content,
                "students": [str(item.pk) for item in (student_ids or [])],
                **extra,
            },
            content_type="application/json",
        )

    assert add_record(shared_event, "STUDENT_TALK", "只谈甲", [a1]).status_code == 201
    assert add_record(shared_event, "STUDENT_TALK", "只谈乙", [a2]).status_code == 201
    assert add_record(shared_event, "SCHOOL_REPORT", "全事件共用记录").status_code == 201
    notification = admin.post(
        f"/api/classes/{classroom.pk}/events/{shared_event['id']}/notifications/",
        {
            "student": str(a1.pk),
            "relation": "FATHER",
            "state": "ATTEMPTED",
            "content": "甲家长未接",
        },
        content_type="application/json",
    ).json()
    parent_record = add_record(
        shared_event,
        "PARENT_COMMUNICATION",
        "联系甲家长",
        [a1],
        notification=notification["id"],
    )
    assert parent_record.status_code == 201
    assert add_record(other_event, "FOLLOW_UP", "乙的回访", [a2]).status_code == 201

    history_url = f"/api/classes/{classroom.pk}/students/{a1.pk}/events/"
    first = admin.get(history_url)
    assert first.status_code == 200
    data = first.json()
    assert data["student"]["id"] == str(a1.pk)
    assert [item["id"] for item in data["events"]] == [shared_event["id"]]
    contents = [item["content"] for item in data["timeline"]]
    assert contents == ["只谈甲", "联系甲家长", "全事件共用记录"] or set(contents) == {
        "只谈甲",
        "联系甲家长",
        "全事件共用记录",
    }
    assert "只谈乙" not in contents
    assert "乙的回访" not in contents
    scopes = {item["content"]: item["applies_scope"] for item in data["timeline"]}
    assert scopes["全事件共用记录"] == "shared"
    assert scopes["只谈甲"] == "targeted"
    assert data["stats"]["event_count"] == 1
    assert data["stats"]["record_count"] == 3
    assert data["stats"]["type_counts"]["STUDENT_TALK"] == 1

    second = admin.get(
        f"/api/classes/{classroom.pk}/students/{a2.pk}/events/"
    ).json()
    assert {item["id"] for item in second["events"]} == {
        shared_event["id"],
        other_event["id"],
    }
    second_contents = {item["content"] for item in second["timeline"]}
    assert {"只谈乙", "全事件共用记录", "乙的回访"} <= second_contents
    assert "只谈甲" not in second_contents
    assert "联系甲家长" not in second_contents

    assert viewer.get(history_url).status_code == 403
    assert (
        admin.get(
            f"/api/classes/{classroom.pk}/students/{b1.pk}/events/"
        ).status_code
        == 404
    )


def test_archived_class_blocks_event_writes_but_keeps_admin_reads(school):
    admin = as_user(school["admin"])
    classroom, a1 = school["first"], school["a1"]
    event = create_event(admin, classroom, [a1]).json()
    record = admin.post(
        f"/api/classes/{classroom.pk}/events/{event['id']}/records/",
        {
            "record_type": "STUDENT_TALK",
            "actual_date": "2026-12-01",
            "date_unknown": False,
            "period": "AM",
            "content": "原记录",
        },
        content_type="application/json",
    ).json()
    classroom.archived = True
    classroom.save(update_fields=["archived"])
    url = event_path(classroom, event)

    assert admin.get(f"/api/classes/{classroom.pk}/events/").status_code == 200
    assert admin.get(url).status_code == 200
    rejected_new = admin.post(
        f"/api/classes/{classroom.pk}/events/",
        event_payload([a1]),
        content_type="application/json",
    )
    assert rejected_new.status_code == 400
    assert "已归档" in rejected_new.json()["message"]
    assert (
        admin.patch(
            url, {"title": "归档期修改", "version": 1}, content_type="application/json"
        ).status_code
        == 400
    )
    assert (
        admin.post(
            f"{url}records/",
            {
                "record_type": "STUDENT_TALK",
                "actual_date": "2026-12-01",
                "date_unknown": False,
                "period": "AM",
                "content": "归档期新记录",
            },
            content_type="application/json",
        ).status_code
        == 400
    )
    assert (
        admin.patch(
            f"{url}records/{record['id']}/",
            {"content": "归档期修改", "version": 1},
            content_type="application/json",
        ).status_code
        == 400
    )
    assert (
        admin.post(
            f"{url}todos/", {"title": "归档期待办"}, content_type="application/json"
        ).status_code
        == 400
    )
    assert (
        admin.post(
            f"{url}close/", {"version": 1}, content_type="application/json"
        ).status_code
        == 400
    )


def test_event_delete_requires_version_and_removes_children(school):
    admin = as_user(school["admin"])
    classroom, a1 = school["first"], school["a1"]
    event = create_event(admin, classroom, [a1]).json()
    url = event_path(classroom, event)
    assert (
        admin.post(
            f"{url}records/",
            {
                "record_type": "STUDENT_TALK",
                "actual_date": "2026-12-01",
                "date_unknown": False,
                "period": "AM",
                "content": "记录",
            },
            content_type="application/json",
        ).status_code
        == 201
    )
    assert (
        admin.post(
            f"{url}notifications/",
            {"student": str(a1.pk), "relation": "FATHER", "state": "PENDING"},
            content_type="application/json",
        ).status_code
        == 201
    )
    assert (
        admin.post(
            f"{url}todos/", {"title": "待办"}, content_type="application/json"
        ).status_code
        == 201
    )
    assert (
        admin.delete(
            url, {"version": 2}, content_type="application/json"
        ).status_code
        == 409
    )
    assert (
        admin.delete(
            url, {"version": 1}, content_type="application/json"
        ).status_code
        == 204
    )
    assert not Event.objects.filter(pk=event["id"]).exists()
    assert not EventRecord.objects.filter(event_id=event["id"]).exists()
    assert not EventNotification.objects.filter(event_id=event["id"]).exists()
    assert not EventTodo.objects.filter(event_id=event["id"]).exists()
    assert admin.get(url).status_code == 404
