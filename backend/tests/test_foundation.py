import importlib
from types import SimpleNamespace

import pytest
from django.apps import apps
from django.db import connection
from django.core.cache import cache
from django.test import Client

from apps.accounts.models import User
from apps.classes.models import Classroom

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def clear_throttles():
    cache.clear()


@pytest.fixture
def accounts():
    User.objects.create_user(
        "teacher", password="Admin-Sample-629!", role="SUPER_ADMIN"
    )
    User.objects.create_user("viewer", password="Viewer-Sample-852!", role="USER")
    return User.objects.get(username="teacher"), User.objects.get(username="viewer")


def csrf(client):
    return {"HTTP_X_CSRFTOKEN": client.get("/api/auth/session/").json()["csrf_token"]}


def seed_defaults():
    migration = importlib.import_module(
        "apps.accounts.migrations.0003_default_accounts"
    )
    migration.create_default_accounts(apps, SimpleNamespace(connection=connection))


def test_default_accounts_are_hashed_and_do_not_reset_changed_password():
    User.objects.all().delete()
    seed_defaults()
    assert User.objects.count() == 2
    admin = User.objects.get(username="admin")
    viewer = User.objects.get(username="user")
    assert admin.role == "SUPER_ADMIN"
    assert admin.check_password("admin123456")
    assert admin.password != "admin123456"
    assert viewer.role == "USER"
    assert viewer.check_password("user123456")
    admin.set_password("Changed-Admin-592!")
    admin.save(update_fields=["password"])
    seed_defaults()
    assert User.objects.get(username="admin").check_password("Changed-Admin-592!")
    assert User.objects.count() == 2


def test_default_migration_preserves_existing_accounts():
    User.objects.all().delete()
    account = User.objects.create_user(
        "existing-teacher", password="Existing-592!", role="SUPER_ADMIN"
    )
    seed_defaults()
    assert User.objects.count() == 1
    assert User.objects.get(pk=account.pk).check_password("Existing-592!")
    client = Client()
    assert not client.get("/api/auth/session/").json()["setup_required"]
    assert (
        client.post("/api/auth/setup/", {}, content_type="application/json").status_code
        == 404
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
    assert set(data) == {"id", "name", "archived", "semester_start_date"}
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


@pytest.mark.parametrize("index", [0, 1])
def test_change_own_password_preserves_current_session_and_invalidates_other_sessions(
    accounts, index
):
    account = accounts[index]
    old_password = ["Admin-Sample-629!", "Viewer-Sample-852!"][index]
    client = Client(enforce_csrf_checks=True)
    other = Client()
    client.force_login(account)
    other.force_login(account)
    headers = csrf(client)
    payload = {
        "old_password": old_password,
        "new_password": "Updated-Password-592!",
        "new_password_confirm": "Updated-Password-592!",
    }
    assert (
        client.post(
            "/api/auth/password/", payload, content_type="application/json"
        ).status_code
        == 403
    )
    invalid = dict(payload, old_password="incorrect")
    assert (
        client.post(
            "/api/auth/password/", invalid, content_type="application/json", **headers
        ).status_code
        == 400
    )
    invalid = dict(payload, new_password_confirm="different")
    assert (
        client.post(
            "/api/auth/password/", invalid, content_type="application/json", **headers
        ).status_code
        == 400
    )
    invalid = dict(payload, new_password="123", new_password_confirm="123")
    assert (
        client.post(
            "/api/auth/password/", invalid, content_type="application/json", **headers
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/api/auth/password/", payload, content_type="application/json", **headers
        ).status_code
        == 200
    )
    account.refresh_from_db()
    assert account.check_password("Updated-Password-592!")
    assert client.get("/api/classes/").status_code == 200
    assert other.get("/api/classes/").status_code == 401
    other_account = accounts[1 - index]
    other_account.refresh_from_db()
    assert other_account.check_password(
        ["Viewer-Sample-852!", "Admin-Sample-629!"][index]
    )
    client.post("/api/auth/logout/", **csrf(client))
    assert (
        client.post(
            "/api/auth/login/",
            {"username": account.username, "password": old_password},
            **csrf(client),
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/api/auth/login/",
            {"username": account.username, "password": "Updated-Password-592!"},
            **csrf(client),
        ).status_code
        == 200
    )


def test_password_change_requires_login():
    assert (
        Client()
        .post("/api/auth/password/", {}, content_type="application/json")
        .status_code
        == 401
    )
