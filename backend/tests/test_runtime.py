from types import SimpleNamespace

import pytest

from config import runtime


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("host", ["127.0.0.1", "127.0.0.2", "0.0.0.0"])
def test_server_check_with_domain_only_allowed_host(settings, tmp_path, host):
    settings.ALLOWED_HOSTS = ["teacher.example.invalid"]
    settings.WEB_DIR = tmp_path
    (tmp_path / "index.html").write_text('<div id="app"></div>', encoding="utf-8")
    runtime.serve(
        SimpleNamespace(mode="server", host=host, port=0, check=True, no_browser=True)
    )


@pytest.mark.django_db(transaction=True)
def test_desktop_check_leaves_running_instance_untouched(
    settings, tmp_path, monkeypatch
):
    settings.DATA_DIR = tmp_path
    settings.WEB_DIR = tmp_path
    (tmp_path / "index.html").write_text('<div id="app"></div>', encoding="utf-8")
    instance = tmp_path / "instance.json"
    instance.write_text('{"port": 18680}', encoding="utf-8")

    def reject_lock():
        raise AssertionError("Verification must not acquire the production mutex")

    monkeypatch.setattr(runtime, "windows_lock", reject_lock)
    monkeypatch.setattr(runtime, "prepare_database", lambda: None)
    runtime.serve(
        SimpleNamespace(
            mode="desktop", host="127.0.0.1", port=0, check=True, no_browser=True
        )
    )
    assert instance.read_text(encoding="utf-8") == '{"port": 18680}'
