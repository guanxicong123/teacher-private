import pytest
from django.core.cache import cache
from django.test import Client

from apps.accounts.models import Installation, User
from apps.accounts.services import initialize_accounts
from apps.classes.models import Classroom

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def clear_throttles(settings):
    cache.clear()
    settings.ALLOW_SETUP = True


@pytest.fixture
def accounts():
    initialize_accounts("teacher", "Admin-Sample-629!", "viewer", "Viewer-Sample-852!")
    return User.objects.get(username="teacher"), User.objects.get(username="viewer")


def csrf(client):
    return {"HTTP_X_CSRFTOKEN": client.get("/api/auth/session/").json()["csrf_token"]}


def test_setup_is_atomic_and_only_runs_once():
    client = Client(enforce_csrf_checks=True)
    headers = csrf(client)
    payload = {
        "admin_username": "teacher",
        "admin_password": "Admin-Sample-629!",
        "user_username": "viewer",
        "user_password": "123",
    }
    assert (
        client.post(
            "/api/auth/setup/", payload, content_type="application/json", **headers
        ).status_code
        == 400
    )
    assert User.objects.count() == 0
    payload["user_password"] = "Viewer-Sample-852!"
    response = client.post(
        "/api/auth/setup/", payload, content_type="application/json", **headers
    )
    assert response.status_code == 201
    assert response.json()["user"]["role"] == "SUPER_ADMIN"
    assert User.objects.count() == 2
    assert Installation.objects.get(pk=1).initialized
    assert (
        client.post(
            "/api/auth/setup/", payload, content_type="application/json", **csrf(client)
        ).status_code
        == 403
    )
    assert User.objects.get(username="teacher").check_password("Admin-Sample-629!")


def test_server_setup_is_cli_only(settings):
    settings.ALLOW_SETUP = False
    client = Client()
    assert not client.get("/api/auth/session/").json()["setup_required"]
    assert (
        client.post("/api/auth/setup/", {}, content_type="application/json").status_code
        == 403
    )


def test_login_logout_and_csrf(accounts):
    client = Client(enforce_csrf_checks=True)
    assert client.get("/api/classes/").status_code == 401
    credentials = {"username": "teacher", "password": "Admin-Sample-629!"}
    assert client.post("/api/auth/login/", credentials).status_code == 403
    headers = csrf(client)
    session_before = client.cookies.get("sessionid")
    response = client.post("/api/auth/login/", credentials, **headers)
    assert response.status_code == 200
    assert client.cookies["sessionid"].value != session_before
    assert (
        client.post(
            "/api/classes/", {"name": "测试班"}, content_type="application/json"
        ).status_code
        == 403
    )
    assert client.get("/api/classes/").status_code == 200
    assert client.post("/api/auth/logout/", **csrf(client)).status_code == 200
    assert client.get("/api/classes/").status_code == 401


@pytest.mark.parametrize("method", ["post", "patch", "delete"])
def test_user_cannot_modify_classes(accounts, method):
    classroom = Classroom.objects.create(name="同名班", description="管理员私人备注")
    client = Client()
    client.force_login(accounts[1])
    target = "/api/classes/" if method == "post" else f"/api/classes/{classroom.pk}/"
    assert (
        getattr(client, method)(
            target, {"name": "修改", "version": 1}, content_type="application/json"
        ).status_code
        == 403
    )
    data = client.get(f"/api/classes/{classroom.pk}/").json()
    assert set(data) == {"id", "name", "archived"}
    assert "管理员私人备注" not in client.get("/api/classes/").content.decode()


def test_class_edit_archive_restore_and_stale_delete(accounts):
    client = Client()
    client.force_login(accounts[0])
    created = client.post(
        "/api/classes/",
        {"name": "717班", "description": "教师备注"},
        content_type="application/json",
    )
    assert created.status_code == 201
    classroom = created.json()
    url = f"/api/classes/{classroom['id']}/"
    changed = client.patch(
        url, {"name": "718班", "version": 1}, content_type="application/json"
    )
    assert changed.json()["version"] == 2
    assert (
        client.patch(
            url, {"name": "旧数据", "version": 1}, content_type="application/json"
        ).status_code
        == 409
    )
    assert (
        client.patch(
            url, {"archived": True, "version": 2}, content_type="application/json"
        ).status_code
        == 200
    )
    assert (
        client.patch(
            url, {"name": "归档期间修改", "version": 3}, content_type="application/json"
        ).status_code
        == 400
    )
    assert client.get("/api/classes/?archived=true").json()["count"] == 1
    assert (
        client.patch(
            url, {"archived": False, "version": 3}, content_type="application/json"
        ).status_code
        == 200
    )
    assert (
        client.delete(url, {"version": 1}, content_type="application/json").status_code
        == 409
    )
    assert (
        client.delete(url, {"version": 4}, content_type="application/json").status_code
        == 204
    )
    assert client.get(url).status_code == 404


def test_class_validation_and_search(accounts):
    client = Client()
    client.force_login(accounts[0])
    assert (
        client.post(
            "/api/classes/", {"name": "  "}, content_type="application/json"
        ).status_code
        == 400
    )
    Classroom.objects.create(name="717班")
    Classroom.objects.create(name="718班")
    assert client.get("/api/classes/?search=717").json()["count"] == 1
    assert (
        client.get("/api/classes/00000000-0000-0000-0000-000000000000/").status_code
        == 404
    )
    assert (
        client.get("/api/classes/------------------------------------/").status_code
        == 404
    )


def test_disabled_account_and_bad_password(accounts):
    client = Client()
    assert (
        client.post(
            "/api/auth/login/", {"username": "teacher", "password": "wrong"}
        ).status_code
        == 400
    )
    accounts[0].is_active = False
    accounts[0].save()
    assert (
        client.post(
            "/api/auth/login/", {"username": "teacher", "password": "Admin-Sample-629!"}
        ).status_code
        == 400
    )


def test_unknown_api_is_json_404():
    response = Client().get("/api/private-or-missing/")
    assert response.status_code == 404
    assert response["Content-Type"].startswith("application/json")
